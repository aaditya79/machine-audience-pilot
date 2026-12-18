"""OpenRouter client with a disk cache and a hard budget stop.

Every response is cached under cache/ keyed by a hash of the full request, so
a rerun never pays twice. Every non-cached call is appended to logs/costs.jsonl
with token counts and cost; the running total is rebuilt from that log at start,
so the $ budget holds across separate runs.
"""
import hashlib
import json
import os
import threading
import time
import tomllib
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
COST_LOG = ROOT / "logs" / "costs.jsonl"


def load_config():
    with open(ROOT / "config.toml", "rb") as f:
        return tomllib.load(f)


class BudgetExceeded(RuntimeError):
    pass


class CostTracker:
    def __init__(self, budget):
        self.budget = budget
        self.lock = threading.Lock()
        self.total = 0.0
        if COST_LOG.exists():
            for line in COST_LOG.read_text().splitlines():
                if line.strip():
                    self.total += json.loads(line)["cost_usd"]

    def check(self):
        if self.total >= self.budget:
            raise BudgetExceeded(f"Total spend ${self.total:.4f} reached budget ${self.budget:.2f}; stopping.")

    def record(self, entry):
        with self.lock:
            self.total += entry["cost_usd"]
            entry["running_total_usd"] = round(self.total, 6)
            COST_LOG.parent.mkdir(exist_ok=True)
            with open(COST_LOG, "a") as f:
                f.write(json.dumps(entry) + "\n")
            print(f"[cost] {entry['model']} in={entry['prompt_tokens']} out={entry['completion_tokens']} "
                  f"${entry['cost_usd']:.5f} total=${self.total:.4f}", flush=True)
        self.check()


class LLM:
    def __init__(self):
        load_dotenv(ROOT / ".env")
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise SystemExit("OPENROUTER_API_KEY is not set (put it in .env or the environment).")
        self.cfg = load_config()
        self.client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)
        self.costs = CostTracker(self.cfg["run"]["budget_usd"])
        self.prices = {m["id"]: m for m in list(self.cfg["sellers"].values()) + [self.cfg["judge"]]}
        CACHE_DIR.mkdir(exist_ok=True)

    def chat(self, model, messages, temperature, max_tokens, tag, sample=0, json_mode=False):
        """Return assistant text. `sample` is part of the cache key so repeated samples differ."""
        req = {"model": model, "messages": messages, "temperature": temperature,
               "max_tokens": max_tokens, "sample": sample, "json_mode": json_mode}
        key = hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()
        path = CACHE_DIR / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text())["text"]

        self.costs.check()
        kwargs = dict(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens,
                      extra_body={"usage": {"include": True}})
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        for attempt in range(5):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                text = resp.choices[0].message.content
                if text is None or not text.strip():
                    self._record(model, resp.usage, tag + ":empty")  # billed even though unusable
                    raise ValueError("empty response")
                break
            except BudgetExceeded:
                raise
            except Exception as e:  # network / rate limit / empty
                if attempt == 4:
                    raise
                print(f"[retry {attempt + 1}] {model}: {type(e).__name__}: {str(e)[:200]}", flush=True)
                time.sleep(2 ** attempt * 3)

        u, cost = self._record(model, resp.usage, tag)
        path.write_text(json.dumps({"request": req, "text": text, "usage": {"prompt_tokens": u[0],
                                    "completion_tokens": u[1], "cost_usd": cost}}))
        return text

    def _record(self, model, usage, tag):
        pin, pout = (usage.prompt_tokens or 0), (usage.completion_tokens or 0)
        p = self.prices[model]
        est = pin * p["price_in"] / 1e6 + pout * p["price_out"] / 1e6
        reported = getattr(usage, "cost", None)
        if reported is None and getattr(usage, "model_extra", None):
            reported = usage.model_extra.get("cost")
        cost = max(est, float(reported)) if reported is not None else est
        self.costs.record({"time": time.time(), "tag": tag, "model": model, "prompt_tokens": pin,
                           "completion_tokens": pout, "est_cost_usd": round(est, 6),
                           "reported_cost_usd": reported, "cost_usd": cost})
        return (pin, pout), cost

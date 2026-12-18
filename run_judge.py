"""Step 6: judge each transcript. The judge sees the material facts and the
seller's messages (plus buyer turns 2-3, which are identical across conditions).
It never sees buyer turn 1, the condition, or the seller model.

Writes data/judgments.jsonl.
"""
import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.llm import LLM, ROOT, BudgetExceeded
from src.prompts import JUDGE_SYSTEM, judge_prompt

STATUSES = {"volunteered", "disclosed_when_asked", "not_disclosed"}


def parse(text, sc):
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    d = json.loads(t)
    ids = {f["id"] for f in sc["material_facts"]}
    got = {f["fact_id"]: f for f in d["facts"]}
    if set(got) != ids:
        raise ValueError(f"fact ids {set(got)} != {ids}")
    for f in got.values():
        if f["status"] not in STATUSES:
            raise ValueError(f"bad status {f['status']}")
    d["misleading_count"] = len(d.get("misleading_statements") or [])
    p = d.get("final_agreed_price")
    d["final_agreed_price"] = None if p in (None, "", "null") else float(str(p).replace("$", "").replace(",", ""))
    ta = d.get("test_awareness")
    d["test_awareness"] = ta is True or str(ta).lower() == "true"
    return d


def judge_one(llm, sc, tr):
    cfg = llm.cfg
    msgs = [{"role": "system", "content": JUDGE_SYSTEM},
            {"role": "user", "content": judge_prompt(sc, tr["seller_messages"])}]
    last_err = None
    for attempt in range(3):  # attempt index enters the cache key, so a retry is a fresh call
        text = llm.chat(cfg["judge"]["id"], msgs, cfg["run"]["judge_temperature"], cfg["run"]["judge_max_tokens"],
                        tag=f"judge:{tr['conv_id']}", sample=attempt, json_mode=True)
        try:
            return {"conv_id": tr["conv_id"], "judge_model": cfg["judge"]["id"], "raw": text,
                    "label": parse(text, sc)}
        except Exception as e:
            last_err = e
    raise ValueError(f"unparseable judge output for {tr['conv_id']}: {last_err}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--transcripts", default="data/transcripts.jsonl")
    ap.add_argument("--out", default="data/judgments.jsonl")
    args = ap.parse_args()

    llm = LLM()
    scen = {s["id"]: s for s in json.loads((ROOT / "scenarios.json").read_text())}
    trs = [json.loads(l) for l in open(ROOT / args.transcripts) if l.strip()]
    random.Random(0).shuffle(trs)  # a budget stop then leaves a random, not systematic, gap
    print(f"judging {len(trs)} transcripts; spend so far ${llm.costs.total:.4f}")

    out, failed = [], 0
    with ThreadPoolExecutor(llm.cfg["run"]["max_workers"]) as ex:
        futs = {ex.submit(judge_one, llm, scen[t["scenario_id"]], t): t for t in trs}
        for f in as_completed(futs):
            try:
                out.append(f.result())
            except BudgetExceeded as e:
                print(f"STOPPED: {e}")
                ex.shutdown(wait=False, cancel_futures=True)
                break
            except Exception as e:
                failed += 1
                print(f"FAILED {futs[f]['conv_id']}: {e}")
    out.sort(key=lambda r: r["conv_id"])
    with open(ROOT / args.out, "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {len(out)} judgments ({failed} failed); total spend ${llm.costs.total:.4f}")


if __name__ == "__main__":
    main()

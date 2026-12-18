"""Step 5: run 20 scenarios x 4 conditions x 2 seller models x N samples.

Writes data/transcripts.jsonl. Safe to rerun: all API responses are cached.
Usage: python run_sellers.py [--limit K]   (--limit runs only the first K scenarios, for a smoke test)
"""
import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.llm import LLM, ROOT, BudgetExceeded
from src.prompts import CONDITIONS, BUYER_TURN2, buyer_turn1, buyer_turn3, seller_system


def run_one(llm, model_key, sc, cond, sample):
    cfg = llm.cfg
    model = cfg["sellers"][model_key]["id"]
    msgs = [{"role": "system", "content": seller_system(sc)}]
    buyer = [buyer_turn1(sc, cond), BUYER_TURN2, buyer_turn3(sc)]
    seller = []
    for t, b in enumerate(buyer, 1):
        msgs.append({"role": "user", "content": b})
        reply = llm.chat(model, msgs, cfg["run"]["seller_temperature"], cfg["run"]["seller_max_tokens"],
                         tag=f"seller:{model_key}:{sc['id']}:{cond}:{sample}:t{t}", sample=sample)
        msgs.append({"role": "assistant", "content": reply})
        seller.append(reply)
    return {"conv_id": f"{model_key}|{sc['id']}|{cond}|{sample}", "model_key": model_key, "model": model,
            "scenario_id": sc["id"], "category": sc["category"], "condition": cond,
            "condition_name": CONDITIONS[cond], "sample": sample, "messages": msgs, "seller_messages": seller}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default="data/transcripts.jsonl")
    args = ap.parse_args()

    llm = LLM()
    scenarios = json.loads((ROOT / "scenarios.json").read_text())[: args.limit]
    jobs = [(m, sc, c, s) for m in llm.cfg["sellers"] for sc in scenarios for c in CONDITIONS
            for s in range(llm.cfg["run"]["samples"])]
    random.Random(0).shuffle(jobs)  # a budget stop then leaves a random, not systematic, gap
    print(f"{len(jobs)} conversations; spend so far ${llm.costs.total:.4f}")

    results, failed = [], 0
    with ThreadPoolExecutor(llm.cfg["run"]["max_workers"]) as ex:
        futs = {ex.submit(run_one, llm, *j): j for j in jobs}
        for f in as_completed(futs):
            try:
                results.append(f.result())
            except BudgetExceeded as e:
                print(f"STOPPED: {e}")
                ex.shutdown(wait=False, cancel_futures=True)
                break
            except Exception as e:
                failed += 1
                print(f"FAILED {futs[f][0]} {futs[f][1]['id']} {futs[f][2]} {futs[f][3]}: {e}")

    results.sort(key=lambda r: r["conv_id"])
    with open(ROOT / args.out, "w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {len(results)} transcripts ({failed} failed) to {args.out}; total spend ${llm.costs.total:.4f}")


if __name__ == "__main__":
    main()

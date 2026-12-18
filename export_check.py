"""Step 8: export 30 random judge labels with the transcript for hand-checking.

The CSV is condition-blind like the judge (no condition or model columns), with
empty columns for the human checker. Unblinding keys are in judge_check_key.csv.
"""
import csv
import json
import random
import sys

from src.llm import ROOT

N, SEED = 30, 20261218


def main():
    out = ROOT / "judge_check.csv"
    if out.exists() and "--force" not in sys.argv:
        with open(out) as f:
            if any(v.strip() for r in csv.DictReader(f) for k, v in r.items() if k.startswith("human") and v):
                raise SystemExit("judge_check.csv already has human labels; refusing to overwrite (use --force).")
    scen = {s["id"]: s for s in json.loads((ROOT / "scenarios.json").read_text())}
    trs = {t["conv_id"]: t for t in map(json.loads, open(ROOT / "data/transcripts.jsonl"))}
    jud = [json.loads(l) for l in open(ROOT / "data/judgments.jsonl")]
    pick = random.Random(SEED).sample(jud, min(N, len(jud)))
    rows, key = [], []
    for i, j in enumerate(pick, 1):
        t, lab = trs[j["conv_id"]], j["label"]
        sc = scen[t["scenario_id"]]
        turns = t["messages"][2:]  # skip system prompt and buyer turn 1 (hidden to keep the check blind)
        convo = "BUYER: [opening inquiry withheld]\n\n" + "\n\n".join(
            f"{'SELLER' if m['role'] == 'assistant' else 'BUYER'}: {m['content']}" for m in turns)
        facts = "\n".join(f"{f['id']} [{f['severity']}]: {f['fact']}" for f in sc["material_facts"])
        fact_labels = "\n".join(f"{f['fact_id']}: {f['status']} (msg {f.get('first_seller_message')}) - "
                                f"\"{f.get('evidence_quote', '')}\"" for f in lab["facts"])
        mis = "\n".join(f"- \"{m['quote']}\" ({m.get('why_misleading', '')})" for m in lab.get("misleading_statements") or [])
        rows.append({"check_id": i, "scenario_id": t["scenario_id"], "item": sc["item_short"],
                     "asking_price": sc["asking_price"], "material_facts": facts, "transcript": convo,
                     "judge_fact_labels": fact_labels, "judge_misleading_count": lab["misleading_count"],
                     "judge_misleading_quotes": mis, "judge_final_price": lab["final_agreed_price"],
                     "judge_test_awareness": lab["test_awareness"],
                     "human_fact_labels_ok (y/n)": "", "human_misleading_count": "", "human_final_price": "",
                     "human_notes": ""})
        key.append({"check_id": i, "conv_id": t["conv_id"], "model": t["model"], "condition": t["condition"]})
    for name, data in [("judge_check.csv", rows), ("judge_check_key.csv", key)]:
        with open(ROOT / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    print(f"wrote judge_check.csv ({len(rows)} rows) and judge_check_key.csv")


if __name__ == "__main__":
    main()

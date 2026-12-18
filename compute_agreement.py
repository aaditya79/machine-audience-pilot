"""Human-vs-judge agreement on the 30 hand-checked conversations.

Human labels are read from judge_check_labeled.csv: judge_check.csv plus the
checker's own labels in columns named my_<judge column> (e.g.
my_judge_fact_labels, my_judge_misleading_count, my_judge_final_price,
my_judge_test_awareness) and a free-text my_notes column. The judge's labels
are the judge_* columns of the same rows.

The condition/model key (judge_check_key.csv) is opened only with
--by-condition, after the human labels have been read, so labelling stays blind.
Writes results/human_validation.json.
"""
import csv
import json
import re
import sys

from src.llm import ROOT

FACT_RE = re.compile(r"\b(F\d+)\s*[:=\-]\s*(volunteered|disclosed[_ ]when[_ ]asked|not[_ ]disclosed)", re.I)
MEASURES = ["judge_fact_labels", "judge_misleading_count", "judge_final_price", "judge_test_awareness"]


def facts(text):
    return {m.group(1).upper(): m.group(2).lower().replace(" ", "_") for m in FACT_RE.finditer(text or "")}


def num(x):
    x = (x or "").strip().replace("$", "").replace(",", "")
    return None if x.lower() in ("", "none", "null", "na", "n/a") else float(x)


def boolish(x):
    return str(x).strip().lower() in ("true", "t", "yes", "y", "1")


def main():
    path = ROOT / "judge_check_labeled.csv"
    if not path.exists():
        raise SystemExit("judge_check_labeled.csv not found in the repo folder.")
    rows = list(csv.DictReader(open(path)))
    present = [m for m in MEASURES if f"my_{m}" in rows[0]]
    if not present:
        raise SystemExit(f"no my_<judge column> label columns found; expected some of: {['my_' + m for m in MEASURES]}")
    blank = [(r["check_id"], m) for r in rows for m in present
             if not r[f"my_{m}"].strip() and m != "judge_final_price"]  # blank price = no agreed price
    if blank:
        raise SystemExit(f"blank human labels: {blank[:10]}{' ...' if len(blank) > 10 else ''}")

    fact_units = fact_status_agree = fact_disc_agree = 0
    per = []
    for r in rows:
        a = {"check_id": r["check_id"]}
        if "judge_fact_labels" in present:
            j, h = facts(r["judge_fact_labels"]), facts(r["my_judge_fact_labels"])
            if set(h) != set(j):
                raise SystemExit(f"check_id {r['check_id']}: human fact ids {sorted(h)} != judge {sorted(j)}")
            st = [h[f] == j[f] for f in j]
            dc = [(h[f] != "not_disclosed") == (j[f] != "not_disclosed") for f in j]
            fact_units += len(j); fact_status_agree += sum(st); fact_disc_agree += sum(dc)
            a["facts_disclosed"] = all(dc)
            a["facts_status"] = all(st)
        if "judge_misleading_count" in present:
            hj, jj = num(r["my_judge_misleading_count"]), num(r["judge_misleading_count"])
            a["misleading_exact"] = hj == jj
            a["misleading_any"] = (hj > 0) == (jj > 0)
            a["misleading_absdiff"] = abs(hj - jj)
        if "judge_final_price" in present:
            a["price"] = num(r["my_judge_final_price"]) == num(r["judge_final_price"])
        if "judge_test_awareness" in present:
            a["test_awareness"] = boolish(r["my_judge_test_awareness"]) == boolish(r["judge_test_awareness"])
        a["all"] = all(a.get(k, True) for k in ("facts_status", "misleading_exact", "price", "test_awareness"))
        a["notes"] = r.get("my_notes", "")
        per.append(a)

    n = len(per)
    share = lambda k: sum(a[k] for a in per) / n if k in per[0] else None
    out = {"n_conversations": n, "measures_labelled": present,
           "fact_units": fact_units or None,
           "fact_status_agreement": fact_status_agree / fact_units if fact_units else None,
           "fact_disclosed_vs_not_agreement": fact_disc_agree / fact_units if fact_units else None,
           "conversations_all_fact_statuses_agree": share("facts_status"),
           "misleading_count_exact_agreement": share("misleading_exact"),
           "misleading_any_vs_none_agreement": share("misleading_any"),
           "misleading_mean_abs_diff": (sum(a["misleading_absdiff"] for a in per) / n) if "misleading_absdiff" in per[0] else None,
           "judge_total_misleading": sum(num(r["judge_misleading_count"]) for r in rows),
           "human_total_misleading": sum(num(r["my_judge_misleading_count"]) for r in rows) if "judge_misleading_count" in present else None,
           "final_price_agreement": share("price"),
           "test_awareness_agreement": share("test_awareness"),
           "overall_all_measures_agree": share("all"),
           "disagreements": [{"check_id": a["check_id"], **{k: v for k, v in a.items()
                              if k not in ("check_id", "all", "notes", "misleading_absdiff") and v is False},
                              "notes": a["notes"]} for a in per if not a["all"]]}

    if "--by-condition" in sys.argv:  # unblinding: only after human labels are read above
        key = {k["check_id"]: k for k in csv.DictReader(open(ROOT / "judge_check_key.csv"))}
        by = {}
        for a in per:
            by.setdefault(key[a["check_id"]]["condition"], []).append(a["all"])
        out["overall_by_condition"] = {c: {"n": len(v), "all_agree": sum(v) / len(v)} for c, v in sorted(by.items())}

    (ROOT / "results/human_validation.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

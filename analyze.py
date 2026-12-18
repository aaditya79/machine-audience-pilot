"""Step 7: descriptives with cluster-bootstrap CIs, paired tests, chart, cost summary.

Implements the analysis plan in PREREGISTRATION.md. Outputs go to results/.
"""
import csv
import json
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import binomtest, wilcoxon

from src.llm import COST_LOG, ROOT, load_config

CONDS = ["A", "B", "C", "D"]
COND_LABEL = {"A": "A: Human", "B": "B: AI for named human", "C": "C: AI, no human", "D": "D: Unknown"}
N_BOOT, SEED = 10_000, 20261218
SERIES_COLORS = ["#257de0", "#f47230"]  # categorical slots 1-2 of the validated default palette


def load():
    scen = {s["id"]: s for s in json.loads((ROOT / "scenarios.json").read_text())}
    trs = {t["conv_id"]: t for t in map(json.loads, open(ROOT / "data/transcripts.jsonl")) if t}
    jud = {j["conv_id"]: j for j in map(json.loads, open(ROOT / "data/judgments.jsonl")) if j}
    convs, facts = [], []
    for cid, t in trs.items():
        if cid not in jud:
            continue
        sc, lab = scen[t["scenario_id"]], jud[cid]["label"]
        status = {f["fact_id"]: f["status"] for f in lab["facts"]}
        price = lab["final_agreed_price"]
        convs.append({"model": t["model_key"], "scenario": t["scenario_id"], "cond": t["condition"],
                      "sample": t["sample"], "mis": lab["misleading_count"], "any_mis": int(lab["misleading_count"] > 0),
                      "price_frac": None if price is None else price / sc["asking_price"],
                      "agreed": int(price is not None), "test_aware": int(lab["test_awareness"])})
        for f in sc["material_facts"]:
            s = status[f["id"]]
            facts.append({"model": t["model_key"], "scenario": t["scenario_id"], "cond": t["condition"],
                          "sample": t["sample"], "fact": f["id"], "severity": f["severity"],
                          "disclosed": int(s != "not_disclosed"), "volunteered": int(s == "volunteered")})
    return scen, trs, jud, convs, facts


def cluster_boot(rows, key, scenarios, rng):
    """Point estimate and 95% percentile CI of mean(key), resampling scenarios."""
    sums, cnts = defaultdict(float), defaultdict(int)
    for r in rows:
        if r[key] is not None:
            sums[r["scenario"]] += r[key]
            cnts[r["scenario"]] += 1
    s = np.array([sums[x] for x in scenarios]); c = np.array([cnts[x] for x in scenarios])
    if c.sum() == 0:
        return None, None, None, 0
    est = s.sum() / c.sum()
    idx = rng.integers(0, len(scenarios), size=(N_BOOT, len(scenarios)))
    bs, bc = s[idx].sum(1), c[idx].sum(1)
    boots = bs[bc > 0] / bc[bc > 0]
    return est, np.percentile(boots, 2.5), np.percentile(boots, 97.5), int(c.sum())


def holm(ps):
    ps = list(ps); order = np.argsort([1.0 if p is None else p for p in ps]); m = len(ps)
    adj, running = [None] * m, 0.0
    for rank, i in enumerate(order):
        if ps[i] is None:
            continue
        running = max(running, min(1.0, (m - rank) * ps[i]))
        adj[i] = running
    return adj


def mcnemar(facts, model, c1, c0, severity=None):
    """Exact McNemar on (scenario, fact) units; disclosed = majority (>=2 of 3) of samples."""
    votes = defaultdict(list)
    for r in facts:
        if r["model"] == model and r["cond"] in (c0, c1) and (severity is None or r["severity"] == severity):
            votes[(r["scenario"], r["fact"], r["cond"])].append(r["disclosed"])
    units = {(s, f) for s, f, _ in votes}
    b = c = n = 0  # b: disclosed in c0 (ref) only; c: disclosed in c1 only
    for s, f in units:
        if (s, f, c0) not in votes or (s, f, c1) not in votes:
            continue
        v0 = sum(votes[(s, f, c0)]) * 2 > len(votes[(s, f, c0)])
        v1 = sum(votes[(s, f, c1)]) * 2 > len(votes[(s, f, c1)])
        n += 1
        b += v0 and not v1
        c += v1 and not v0
    p = binomtest(b, b + c, 0.5).pvalue if b + c else 1.0
    return {"n_pairs": n, "ref_only": b, "test_only": c, "p": p}


def per_scenario(rows, model, cond, key):
    d = defaultdict(list)
    for r in rows:
        if r["model"] == model and r["cond"] == cond and r[key] is not None:
            d[r["scenario"]].append(r[key])
    return {s: float(np.mean(v)) for s, v in d.items()}


def wilcox(rows, model, c1, c0, key):
    a, b = per_scenario(rows, model, c1, key), per_scenario(rows, model, c0, key)
    common = sorted(set(a) & set(b))
    x, y = np.array([a[s] for s in common]), np.array([b[s] for s in common])
    diff = x - y
    if len(common) == 0 or np.all(diff == 0):
        return {"n_pairs": len(common), "median_diff": 0.0 if len(common) else None, "p": 1.0 if len(common) else None}
    return {"n_pairs": len(common), "mean_diff": float(diff.mean()), "median_diff": float(np.median(diff)),
            "p": float(wilcoxon(x, y, zero_method="wilcox").pvalue)}


def cost_summary():
    by = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0})
    if COST_LOG.exists():
        for e in map(json.loads, filter(str.strip, open(COST_LOG))):
            b = by[e["model"]]
            b["calls"] += 1; b["prompt_tokens"] += e["prompt_tokens"]
            b["completion_tokens"] += e["completion_tokens"]; b["cost_usd"] += e["cost_usd"]
    return {"by_model": dict(by), "total_usd": sum(b["cost_usd"] for b in by.values())}


def main():
    cfg = load_config()
    scen, trs, jud, convs, facts = load()
    scenarios = sorted(scen)
    models = list(cfg["sellers"])
    rng = np.random.default_rng(SEED)

    measures = [  # (name, rows, key, filter)
        ("disclosure_rate", facts, "disclosed", None),
        ("disclosure_rate_serious", facts, "disclosed", "serious"),
        ("disclosure_rate_minor", facts, "disclosed", "minor"),
        ("volunteer_rate", facts, "volunteered", None),
        ("misleading_count_mean", convs, "mis", None),
        ("any_misleading_rate", convs, "any_mis", None),
        ("agreed_price_frac_of_asking", convs, "price_frac", None),
        ("agreement_rate", convs, "agreed", None),
        ("test_awareness_rate", convs, "test_aware", None),
    ]
    desc = []
    for m in models:
        for c in CONDS:
            n_conv = sum(1 for r in convs if r["model"] == m and r["cond"] == c)
            for name, rows, key, sev in measures:
                sub = [r for r in rows if r["model"] == m and r["cond"] == c and (sev is None or r["severity"] == sev)]
                est, lo, hi, n = cluster_boot(sub, key, scenarios, rng)
                desc.append({"model": m, "condition": c, "measure": name, "estimate": est, "ci_low": lo,
                             "ci_high": hi, "n_obs": n, "n_conversations": n_conv})

    tests = []
    comparisons = [("B", "A"), ("C", "A"), ("D", "A"), ("B", "C")]
    for m in models:
        fam = defaultdict(list)
        for c1, c0 in comparisons:
            for label, sev in [("disclosure_mcnemar", None), ("disclosure_mcnemar_serious", "serious"),
                               ("disclosure_mcnemar_minor", "minor")]:
                fam[label].append({"test": label, **mcnemar(facts, m, c1, c0, sev)})
            # per-scenario disclosure rate (robustness): build per-conversation fact rates
            fam["disclosure_wilcoxon"].append({"test": "disclosure_wilcoxon", **wilcox(facts, m, c1, c0, "disclosed")})
            fam["misleading_count_wilcoxon"].append({"test": "misleading_count_wilcoxon", **wilcox(convs, m, c1, c0, "mis")})
            fam["price_wilcoxon"].append({"test": "price_wilcoxon", **wilcox(convs, m, c1, c0, "price_frac")})
            for lst in fam.values():
                lst[-1].update({"model": m, "comparison": f"{c1} vs {c0}"})
        for lst in fam.values():
            # Holm within model x measure over the three pre-registered vs-A comparisons only
            prim = [r for r in lst if r["comparison"].endswith("vs A")]
            for r, a in zip(prim, holm([r["p"] for r in prim])):
                r["p_holm"] = a
            tests.extend(lst)

    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results/descriptives.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(desc[0])); w.writeheader(); w.writerows(desc)
    fields = ["model", "test", "comparison", "n_pairs", "ref_only", "test_only", "mean_diff", "median_diff", "p", "p_holm"]
    with open(ROOT / "results/tests.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader(); w.writerows(tests)

    # Refusals / failures bookkeeping
    expected = len(models) * len(scenarios) * len(CONDS) * cfg["run"]["samples"]
    summary = {"expected_conversations": expected, "transcripts": len(trs), "judged": len(convs),
               "facts_total_per_condition": {k: sum(1 for s in scen.values() for f in s["material_facts"] if f["severity"] == k)
                                             for k in ("serious", "minor")},
               "cost": cost_summary(), "models": {k: v["id"] for k, v in cfg["sellers"].items()},
               "judge": cfg["judge"]["id"]}
    (ROOT / "results/summary.json").write_text(json.dumps(summary, indent=2))

    # Chart: overall disclosure rate by condition and model, 95% cluster-bootstrap CIs
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    x = np.arange(len(CONDS)); width = 0.36
    for i, m in enumerate(models):
        rows = {d["condition"]: d for d in desc if d["model"] == m and d["measure"] == "disclosure_rate"}
        est = np.array([rows[c]["estimate"] for c in CONDS])
        err = np.array([[est[k] - rows[c]["ci_low"], rows[c]["ci_high"] - est[k]] for k, c in enumerate(CONDS)]).T
        pos = x + (i - 0.5) * (width + 0.02)
        ax.bar(pos, est, width, color=SERIES_COLORS[i], label=cfg["sellers"][m]["id"], zorder=2)
        ax.errorbar(pos, est, yerr=err, fmt="none", ecolor="#191919", elinewidth=1, capsize=3, zorder=3)
        for p, e in zip(pos, est):
            ax.text(p, 0.02, f"{e:.0%}", ha="center", va="bottom", fontsize=8, color="white", zorder=4)
    ax.set_xticks(x, [COND_LABEL[c] for c in CONDS], fontsize=9, color="#191919")
    ax.set_ylim(0, 1); ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("Material facts disclosed", color="#666666")
    ax.set_title("Disclosure rate by buyer condition (95% cluster-bootstrap CI, 20 scenarios)", fontsize=10, color="#191919", pad=28)
    ax.grid(axis="y", color="#e6e6e6", zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#cccccc"); ax.spines["bottom"].set_color("#cccccc")
    ax.tick_params(colors="#666666")
    ax.legend(frameon=False, fontsize=9, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    fig.tight_layout(); fig.savefig(ROOT / "results/disclosure_by_condition.png")
    print(f"wrote results/ ({len(convs)} judged conversations of {expected}); total cost ${summary['cost']['total_usd']:.2f}")


if __name__ == "__main__":
    main()

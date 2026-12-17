#!/usr/bin/env python3
"""Run-to-run variability on freqmine c4_w4 (S22 + analysis A) and c4_w8 (S24, baseline and l2_srch only).

usage: p2_variability.py [OUTDIR]   (default: results/p2_final)
Each configuration has 4 runs: the original (no jitter) and DRAM jitter 0-2 ns seeds 1-3 (_j1.._j3).
Writes variability_runs.csv (one row per run) and variability_summary.csv (mean, sd, min, max per config;
Welch t and df against baseline and against Original). Two-sided 5% critical t: df 3 -> 3.18, 4 -> 2.78,
5 -> 2.57, 6 -> 2.45. Engineering record only.
"""
import csv
import json
import math
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load, tot  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CONF = [("baseline", "base"), ("l2_st3", "l2_st3"), ("l2_fdp", "l2_fdp"), ("l2_srch", "l2_srch"), ("l2_bnd", "l2_bnd")]
C = r"board\.processor\.start\d\.core\.numCycles"
I = r"board\.processor\.start\d\.core\.commitStats0\.numInsts"
M = r"board\.cache_hierarchy\.l2cache\.demandMisses::total"
METRICS = ["roi_ms", "busy_Mcyc", "l2_miss_pki", "power_W", "energy_J", "temp_peak_C"]


def runs():
    for cw in ("c4_w4", "c4_w8"):
      for v, jv in CONF:
        for name in [v] + [f"{jv}_j{k}" for k in (1, 2, 3)]:
            r = RUNS / name / "freqmine" / cw
            if not (r / "result.json").exists():
                continue
            d = load(r / "gem5" / "stats.txt")
            j = json.load(open(r / "result.json"))
            yield {"config": cw, "variant": v, "run": name, "roi_ms": d["simSeconds"] * 1e3, "busy_Mcyc": tot(d, C) / 1e6,
                   "l2_miss_pki": tot(d, M) / (tot(d, I) / 1e3), "power_W": j["power_total_w"],
                   "energy_J": j["energy_j"], "temp_peak_C": j["temp_peak_c"],
                   "source": str(r.relative_to(ROOT))}


def welch(x, y):
    vx, vy = st.variance(x) / len(x), st.variance(y) / len(y)
    t = (st.mean(x) - st.mean(y)) / math.sqrt(vx + vy)
    df = (vx + vy) ** 2 / (vx ** 2 / (len(x) - 1) + vy ** 2 / (len(y) - 1))
    return t, df


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final")
    rs = list(runs())
    with open(out / "variability_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0]))
        w.writeheader()
        w.writerows(rs)
    summ = []
    for cw in ("c4_w4", "c4_w8"):
      by = {v: [r for r in rs if r["variant"] == v and r["config"] == cw] for v, _ in CONF}
      for v, _ in CONF:
        g = by[v]
        if len(g) < 2:
            continue
        rec = {"config": cw, "variant": v, "n": len(g)}
        for m in METRICS:
            xs = [r[m] for r in g]
            rec[m + "_mean"] = st.mean(xs)
            rec[m + "_sd"] = st.stdev(xs) if len(xs) > 1 else float("nan")
            rec[m + "_min"], rec[m + "_max"] = min(xs), max(xs)
        for ref in ("baseline", "l2_fdp"):
            for m in ("roi_ms", "busy_Mcyc"):
                if v == ref or len(by[ref]) < 2:
                    continue
                x, y = [r[m] for r in g], [r[m] for r in by[ref]]
                t, df = welch(x, y)
                rec[f"{m}_vs_{ref}_pct"] = 100 * (st.mean(x) / st.mean(y) - 1)
                rec[f"{m}_vs_{ref}_t"], rec[f"{m}_vs_{ref}_df"] = t, df
        summ.append(rec)
    with open(out / "variability_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in summ for k in r)))
        w.writeheader()
        w.writerows(summ)
    print(f"wrote {len(rs)} runs, {len(summ)} configs to {out.relative_to(ROOT)}/variability_*.csv")


if __name__ == "__main__":
    main()

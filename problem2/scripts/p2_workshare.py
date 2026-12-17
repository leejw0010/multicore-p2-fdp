#!/usr/bin/env python3
"""Work redistribution vs ROI in the paired jitter seeds, 2026-12-12.

usage: p2_workshare.py [OUTDIR]   (default: results/p2_final) -> workshare_pairs.csv, workshare_corr.csv
For each paired comparison A vs B and seed (S36 c4_w4 seeds 1-15, S37 c4_w8 seeds 1-8) from raw stats:
  d_roi_pct     = 100 * (ROI_A / ROI_B - 1)
  d_active_pct  = 100 * (sum numCycles_A / sum numCycles_B - 1)      (total work in cycles)
  d_core1_pp    = core-1 share of committed instructions, A minus B, in percentage points (work redistribution)
workshare_corr.csv: Pearson r of d_roi_pct with d_active_pct and with d_core1_pp per comparison, and the least-squares
fit d_roi = a + b1*d_active + b2*d_core1 with its R^2. Association only: the stats cannot name the synchronization event.
Engineering record only.
"""
import csv
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load, tot  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SETS = [("S36", "c4_w4", range(1, 16)), ("S37", "c4_w8", range(1, 9))]
ARMS = {"base": "base", "st3": "l2_st3", "fdp": "l2_fdp", "srch": "l2_srch"}
COMP = [("srch", "fdp"), ("srch", "base"), ("srch", "st3"), ("fdp", "base"), ("st3", "base")]


def one(name, cw):
    run = RUNS / name / "freqmine" / cw
    if not (run / "result.json").exists():
        return None
    d = load(run / "gem5" / "stats.txt")
    ins = [d[f"board.processor.start{c}.core.commitStats0.numInsts"] for c in range(4)]
    return {"roi": d["simSeconds"], "active": tot(d, r"board\.processor\.start\d\.core\.numCycles"), "core1": ins[1] / sum(ins)}


def fit(y, x1, x2):
    n = len(y)
    m = [st.mean(v) for v in (y, x1, x2)]
    a1 = [v - m[1] for v in x1]
    a2 = [v - m[2] for v in x2]
    yy = [v - m[0] for v in y]
    s11, s22, s12 = sum(v * v for v in a1), sum(v * v for v in a2), sum(p * q for p, q in zip(a1, a2))
    s1y, s2y = sum(p * q for p, q in zip(a1, yy)), sum(p * q for p, q in zip(a2, yy))
    det = s11 * s22 - s12 * s12
    b1 = (s22 * s1y - s12 * s2y) / det
    b2 = (s11 * s2y - s12 * s1y) / det
    res = sum((yy[i] - b1 * a1[i] - b2 * a2[i]) ** 2 for i in range(n))
    return b1, b2, 1 - res / sum(v * v for v in yy)


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final")
    pairs, corr = [], []
    for sname, cw, seeds in SETS:
        runs = {(a, s): one(f"{p}_j{s}", cw) for a, p in ARMS.items() for s in seeds}
        for a, b in COMP:
            rows = []
            for s in seeds:
                x, y = runs[(a, s)], runs[(b, s)]
                if not x or not y:
                    continue
                rows.append({"set": sname, "config": cw, "comparison": f"{a} vs {b}", "seed": s,
                             "d_roi_pct": 100 * (x["roi"] / y["roi"] - 1), "d_active_pct": 100 * (x["active"] / y["active"] - 1),
                             "d_core1_pp": 100 * (x["core1"] - y["core1"])})
            pairs += rows
            if len(rows) >= 4:
                r = [v["d_roi_pct"] for v in rows]
                ac = [v["d_active_pct"] for v in rows]
                c1 = [v["d_core1_pp"] for v in rows]
                b1, b2, r2 = fit(r, ac, c1)
                corr.append({"set": sname, "config": cw, "comparison": f"{a} vs {b}", "n": len(rows),
                             "r_roi_active": st.correlation(r, ac), "r_roi_core1": st.correlation(r, c1),
                             "fit_b_active": b1, "fit_b_core1": b2, "fit_r2": r2})
    for name, rows in (("workshare_pairs.csv", pairs), ("workshare_corr.csv", corr)):
        with open(out / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"wrote {len(pairs)} pairs, {len(corr)} correlations to {out.relative_to(ROOT)}/workshare_*.csv")


if __name__ == "__main__":
    main()

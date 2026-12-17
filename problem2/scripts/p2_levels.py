#!/usr/bin/env python3
"""Fixed-level vs controller comparison on freqmine at c4_w4 and c4_w8 (follow-up 1, 2026-12-07).

usage: p2_levels.py [OUTDIR]  (default: results/p2_final) -> level_compare.csv
One row per (config, variant): ROI ms, busy core cycles (M) and L2 demand-miss PKI, each also as % vs the
baseline of the same config (single runs, no jitter). Later: _l256 rows (1 MiB shared L2) when present.
Engineering record only.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load, tot  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
C = r"board\.processor\.start\d\.core\.numCycles"
I = r"board\.processor\.start\d\.core\.commitStats0\.numInsts"
M = r"board\.cache_hierarchy\.l2cache\.demandMisses::total"
VARIANTS = ["baseline", "l2_st1", "l2_st2", "l2_st3", "l2_st4", "l2_st5", "l2_fdp", "l2_srch", "l2_bnd"]
SETUPS = [("c4_w4", "L2 512KiB/core · 4-wide", "c4_w4", ""), ("c4_w8", "L2 512KiB/core · 8-wide", "c4_w8", ""),
          ("l256_w4", "L2 256KiB/core · 4-wide", "c4_w4", "_l256")]


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final") / "level_compare.csv"
    rows = []
    for setup, label, cw, suf in SETUPS:
        base = None
        for v in VARIANTS:
            name = ("base" + suf if v == "baseline" else v + suf) if suf else v
            r = RUNS / name / "freqmine" / cw
            if not (r / "result.json").exists() and not (r / "host.json").exists():
                continue
            d = load(r / "gem5" / "stats.txt")
            ins = tot(d, I)
            rec = {"setup": setup, "setup_label": label, "variant": v, "run": name,
                   "roi_ms": d["simSeconds"] * 1e3, "busy_Mcyc": tot(d, C) / 1e6, "l2_miss_pki": tot(d, M) / (ins / 1e3)}
            if v == "baseline":
                base = rec
            for k in ("roi_ms", "busy_Mcyc"):
                rec[k + "_vs_base_pct"] = 100 * (rec[k] / base[k] - 1) if base else ""
            rec["source"] = str(r.relative_to(ROOT))
            rows.append(rec)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out.relative_to(ROOT)} ({len(rows)} rows)")


if __name__ == "__main__":
    main()

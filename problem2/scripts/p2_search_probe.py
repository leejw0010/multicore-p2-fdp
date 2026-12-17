#!/usr/bin/env python3
"""Search-controller probe exposure from saved stats, 2026-12-10.

usage: p2_search_probe.py [OUTDIR]   (default: results/p2_final) -> search_probe.csv
State machine (feedback_stream.cc searchStep, hold 8, warm-up 1): each probe measures the incumbent for 1 interval,
then each neighbour level for warm-up 1 + measure 1 interval (2 neighbours, or 1 at level 1/5), then holds 8 intervals
(+1 after a move). Per completed probe the intervals spent at a non-incumbent level are therefore 4 (2 at a boundary);
probe_lo/hi bound the share of intervals spent off the incumbent: 2*probes / intervals .. 4*probes / intervals.
Rows for every finished l2_srch run (freqmine c4_w4/c4_w8, all seeds, L1D degree-2 variants). Engineering record only.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load, tot  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
F = r"board\.cache_hierarchy\.l2cache\.prefetcher\.fdp\."


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final") / "search_probe.csv"
    rows = []
    for run in sorted(RUNS.glob("*srch*/freqmine/c4_w*")):
        if not (run / "result.json").exists():
            continue
        d = load(run / "gem5" / "stats.txt")
        n = tot(d, F + "intervals")
        p = tot(d, F + "searchProbes")
        if not n or not p:
            continue
        lv = [tot(d, F + r"levelIntervals::%d" % i) for i in range(1, 6)]
        rows.append({"run": run.parts[-3], "config": run.parts[-1], "intervals": int(n), "probes": int(p),
                     "down": int(tot(d, F + r"searchMoves::0")), "stay": int(tot(d, F + r"searchMoves::1")),
                     "up": int(tot(d, F + r"searchMoves::2")), "final_level": int(tot(d, F + "finalLevel")),
                     **{f"lv{i + 1}_pct": 100 * lv[i] / n for i in range(5)},
                     "lv34_pct": 100 * (lv[2] + lv[3]) / n,
                     "offinc_lo_pct": 100 * 2 * p / n, "offinc_hi_pct": 100 * 4 * p / n,
                     "roi_ms": d["simSeconds"] * 1e3, "source": str(run.relative_to(ROOT))})
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out.relative_to(ROOT)} ({len(rows)} rows)")


if __name__ == "__main__":
    main()

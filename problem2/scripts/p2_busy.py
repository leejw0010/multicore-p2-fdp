#!/usr/bin/env python3
"""Per-core busy / waiting breakdown of the ROI (analysis B, 2026-12-06).

usage: p2_busy.py [OUTDIR]    (default: results/p2_final) -> busy_breakdown.csv
ROI cycles = simSeconds / core clock period (board.clk_domain.clock, ps). For each core:
  busy = numCycles (cycles the O3 core was ticking), wait = ROI cycles - busy (halted / quiesced, e.g. blocked in futex).
The busiest core bounds the ROI (critical thread). Rows for every finished freqmine run at c4_w4 and c4_w8,
including the jitter repeats (_j1.._j3). Engineering record only.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
NAMES = ["baseline", "l2_st3", "l2_fdp", "l2_srch", "l2_bnd"]
JIT = {"baseline": "base"}


def rows():
    for cw in ("c4_w4", "c4_w8"):
        for v in NAMES:
            for k in ("", "_j1", "_j2", "_j3"):
                name = (JIT.get(v, v) + k) if k else v
                run = RUNS / name / "freqmine" / cw
                if not (run / "host.json").exists():  # host.json is written when gem5 finished
                    continue
                d = load(run / "gem5" / "stats.txt")
                roi = d["simSeconds"] * 1e12 / d["board.clk_domain.clock"]
                busy = [d[f"board.processor.start{c}.core.numCycles"] for c in range(4)]
                ins = [d[f"board.processor.start{c}.core.commitStats0.numInsts"] for c in range(4)]
                r = {"config": cw, "variant": v, "run": name, "roi_Mcyc": roi / 1e6,
                     "busy_sum_Mcyc": sum(busy) / 1e6, "wait_sum_Mcyc": (4 * roi - sum(busy)) / 1e6,
                     "busy_max_pct": 100 * max(busy) / roi, "critical_core": busy.index(max(busy)),
                     "insts_M": sum(ins) / 1e6}
                for c in range(4):
                    r[f"busy{c}_pct"] = 100 * busy[c] / roi
                    r[f"insts{c}_M"] = ins[c] / 1e6
                    r[f"ipc_active{c}"] = ins[c] / busy[c]
                r["source"] = str(run.relative_to(ROOT))
                yield r


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final") / "busy_breakdown.csv"
    rs = list(rows())
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0]))
        w.writeheader()
        w.writerows(rs)
    print(f"wrote {out.relative_to(ROOT)} ({len(rs)} rows)")


if __name__ == "__main__":
    main()

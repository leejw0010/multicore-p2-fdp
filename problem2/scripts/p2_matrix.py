#!/usr/bin/env python3
"""Problem 2 result matrix: one row per (workload, variant) from problem1/out/runs/<variant>/<workload>/c4_w4/result.json.

usage: p2_matrix.py [--csv] [VARIANT ...]      (default: baseline l2_fdp l2_srch; the first variant is the reference)
Columns: ROI time, committed instructions, active cycles (cycles x active fraction), average power, energy,
peak temperature, each with the relative change against the reference variant.
Read ROI time together with instructions and active cycles: streamcluster time is dominated by spin waiting
(instruction count changes by 3x between runs) and blackscholes time moves in 4 ms steps.
"""
import json
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parents[2] / "problem1" / "out" / "runs"
WORKLOADS = ["blackscholes", "canneal", "freqmine", "streamcluster"]


def load(variant, workload):
    p = RUNS / variant / workload / "c4_w4" / "result.json"
    if not p.exists():
        return None
    r = json.load(open(p))
    return {
        "roi_ms": r["sim_seconds"] * 1e3,
        "insts_M": r["instructions"] / 1e6,
        "active_Mcyc": r["cycles"] * r["cores"] * r["active_fraction"] / 1e6,
        "power_W": r["power_total_w"],
        "energy_J": r["energy_j"],
        "peak_C": r["temp_peak_c"],
    }


def main():
    args = sys.argv[1:]
    csv = "--csv" in args
    variants = [a for a in args if a != "--csv"] or ["baseline", "l2_fdp", "l2_srch"]
    keys = ["roi_ms", "insts_M", "active_Mcyc", "power_W", "energy_J", "peak_C"]
    if csv:
        print("workload,variant," + ",".join(f"{k},{k}_vs_ref_pct" for k in keys))
    else:
        print(f"{'workload':14s}{'variant':15s}" + "".join(f"{k:>12s}{'':>9s}" for k in keys))
    for w in WORKLOADS:
        ref = load(variants[0], w)
        for v in variants:
            r = load(v, w)
            if r is None:
                if not csv:
                    print(f"{w:14s}{v:15s}  (not finished)")
                continue
            cells = []
            for k in keys:
                rel = 100 * (r[k] / ref[k] - 1) if ref else float("nan")
                cells.append(f"{r[k]:.4f},{rel:.2f}" if csv else f"{r[k]:12.3f} {rel:+7.2f}%")
            print((f"{w},{v}," + ",".join(cells)) if csv else f"{w:14s}{v:15s}" + "".join(cells))


if __name__ == "__main__":
    main()

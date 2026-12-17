#!/usr/bin/env python3
"""Paired jitter-seed comparisons for S36 (freqmine c4_w4, seeds 1-15), S37 (c4_w8, seeds 1-8) and S38
(L1D stride degree 2, seeds 8-15), 2026-12-10.

usage: p2_paired.py [OUTDIR]   (default: results/p2_final) -> paired_runs.csv, paired_summary.csv
Every finished run is read from raw gem5 stats.txt and result.json (no cached tables).
paired_runs.csv: one row per run; seed 0 = the unjittered original run (shown, never pooled).
paired_summary.csv: for each comparison A vs B and metric, the per-seed difference 100*(A/B - 1) over the seeds where both
  ran (jittered seeds only), its mean, sd and two-sided 95% t interval. Exception: peak_c is the difference A - B in degC
  (column names still say _pct; the 'unit' column says which). 'interaction' rows (S38) are the difference of two
  such percentages per seed. Mode: core-1 busy share of the ROI < 93% -> 'lo', else 'hi' (cut frozen from seeds 0-4).
Metrics:
  roi_ms, active_Mcyc (sum of numCycles), l1pf_l2miss_pki (L2 demand misses from L1D prefetchers, the S34/S38 metric),
  l1pf_l2mshrmiss_pki (same, MSHR misses = new misses), core_l2miss_pki (core data requests), dram_read_pki,
  chip_w / chip_j / peak_c from result.json (McPAT + HotSpot), dram_j from gem5 rank energy, sys_j = chip_j + dram_j,
  sys_edp = sys_j * ROI seconds.
Exploratory (post hoc, added 2026-12-12, NOT pre-registered; 'status' column says so):
  load_to_use_cycles = lsq0.loadToUse::mean averaged over the 4 cores weighted by each core's sample count. gem5 samples
    committed non-prefetch loads, first issue -> dependent wakeup, in CPU cycles; cache hits and kernel / idle / spin loads
    are included, squashed loads are not. It is not critical-path stall time.
  load_to_use_rw (summary only) = weighting check: arm A's per-core means are weighted by arm B's per-core sample counts
    of the same seed, then compared with B. Removes the effect of load counts moving between cores; which loads each
    core runs can still differ.
Engineering record only.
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
L2 = r"board\.cache_hierarchy\.l2cache\."
RANK = r"board\.memory\.mem_ctrl\d*\.dram\.rank\d+\.totalEnergy"
METRICS = ["roi_ms", "active_Mcyc", "l1pf_l2miss_pki", "l1pf_l2mshrmiss_pki", "core_l2miss_pki", "dram_read_pki",
           "chip_w", "chip_j", "dram_j", "sys_j", "sys_edp", "peak_c", "load_to_use_cycles"]
EXPLORATORY = {"load_to_use_cycles", "load_to_use_rw"}
LTU = "board.processor.start%d.core.lsq0.loadToUse::%s"
# two-sided 5% critical t by df
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
       11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131}
# (set, config, seeds, {arm: (seed-0 run name or None, jittered name prefix)}[, workload])
FL = {"base": ("base_p4", "fl_base"), **{f"st{i}": (f"fl_st{i}", f"fl_st{i}") for i in range(1, 6)},
      "fdp": ("fl_fdp", "fl_fdp"), "srch": ("fl_srch", "fl_srch")}
SETS = [
    ("S36", "c4_w4", range(1, 16), {"base": ("baseline", "base"), "st3": ("l2_st3", "l2_st3"),
                                    "fdp": ("l2_fdp", "l2_fdp"), "srch": ("l2_srch", "l2_srch")}),
    ("S37", "c4_w8", range(1, 9), {"base": ("baseline", "base"), "st3": ("l2_st3", "l2_st3"),
                                   "fdp": ("l2_fdp", "l2_fdp"), "srch": ("l2_srch", "l2_srch")}),
    ("S38", "c4_w4", range(8, 16), {"st3": (None, "l2_st3"), "srch": (None, "l2_srch"),
                                    "d2st3": ("l1d_s2_st3", "l1d2_st3"), "d2srch": (None, "l1d2_srch")}),
    ("S41", "c4_w4", range(1, 9), FL, "fluidanimate"),
    ("S42", "c4_w8", range(1, 9), FL, "fluidanimate"),
]
COMP = {"S36": [("srch", "fdp"), ("srch", "st3"), ("srch", "base"), ("fdp", "base"), ("st3", "base")],
        "S37": [("srch", "fdp"), ("srch", "st3"), ("srch", "base"), ("fdp", "base"), ("st3", "base")],
        "S38": [("d2st3", "st3"), ("d2srch", "srch"), ("d2srch", "d2st3")],
        "S41": [("srch", "fdp"), ("srch", "base"), ("fdp", "base")] + [("srch", f"st{i}") for i in range(1, 6)]
               + [(f"st{i}", "base") for i in range(1, 6)]}
COMP["S42"] = COMP["S41"]
INTER = {"S38": [(("d2srch", "srch"), ("d2st3", "st3"))]}


def one(run):
    if not (run / "result.json").exists():
        return None
    d = load(run / "gem5" / "stats.txt")
    j = json.load(open(run / "result.json"))
    k = tot(d, r"board\.processor\.start\d\.core\.commitStats0\.numInsts") / 1e3
    s = d["simSeconds"]
    roi_cyc = s * 1e12 / d["board.clk_domain.clock"]
    dram_j = tot(d, RANK) / 1e12
    r = {"roi_ms": s * 1e3, "active_Mcyc": tot(d, r"board\.processor\.start\d\.core\.numCycles") / 1e6,
         "l1pf_l2miss_pki": tot(d, L2 + r"demandMisses::cache_hierarchy\.l1dcaches\d\.prefetcher") / k,
         "l1pf_l2mshrmiss_pki": tot(d, L2 + r"demandMshrMisses::cache_hierarchy\.l1dcaches\d\.prefetcher") / k,
         "core_l2miss_pki": tot(d, L2 + r"demandMisses::processor\.start\d\.core\.data") / k,
         "dram_read_pki": tot(d, r"board\.memory\.mem_ctrl\d*\.readReqs") / k,
         "chip_w": j["power_total_w"], "chip_j": j["energy_j"], "dram_j": dram_j, "sys_j": j["energy_j"] + dram_j,
         "peak_c": j["temp_peak_c"]}
    r["sys_edp"] = r["sys_j"] * s
    ltu_n = [d[LTU % (c, "samples")] for c in range(4)]
    ltu_m = [d[LTU % (c, "mean")] for c in range(4)]
    r["load_to_use_cycles"] = sum(n * m for n, m in zip(ltu_n, ltu_m)) / sum(ltu_n)
    r["_ltu"] = (ltu_n, ltu_m)  # per-core, for the weighting check; not written to the CSV
    busy1 = d["board.processor.start1.core.numCycles"] / roi_cyc
    r["core1_busy_pct"] = 100 * busy1
    r["mode"] = "lo" if busy1 < 0.93 else "hi"
    r["core1_insts_M"] = d["board.processor.start1.core.commitStats0.numInsts"] / 1e6
    r["levels"] = "/".join("%d" % tot(d, L2 + r"prefetcher\.fdp\.levelIntervals::%d" % i) for i in range(1, 6))
    r["source"] = str(run.relative_to(ROOT))
    return r


def diff(a, b, m):
    return a - b if m == "peak_c" else 100 * (a / b - 1)


def unit(m):
    return "degC" if m == "peak_c" else "%"


def status(m):
    return "exploratory" if m in EXPLORATORY else "registered"


def ltu_rw(a, b):
    """100 * (A's per-core loadToUse means weighted by B's sample counts / B's own weighted mean - 1)."""
    nb, mb = b["_ltu"]
    return 100 * (sum(n * m for n, m in zip(nb, a["_ltu"][1])) / sum(n * m for n, m in zip(nb, mb)) - 1)


def ci(xs):
    n = len(xs)
    m = st.mean(xs)
    if n < 2:
        return m, float("nan"), float("nan"), float("nan")
    sd = st.stdev(xs)
    h = T95[n - 1] * sd / math.sqrt(n)
    return m, sd, m - h, m + h


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final")
    rows, summ = [], []
    for name, cw, seeds, arms, *wl in SETS:
        wl = wl[0] if wl else "freqmine"
        data = {a: {} for a in arms}
        for a, (orig, pre) in arms.items():
            for sd in [0] + list(seeds):
                rn = orig if sd == 0 else f"{pre}_j{sd}"
                if rn is None:
                    continue
                r = one(RUNS / rn / wl / cw)
                if r is None:
                    continue
                if sd:
                    data[a][sd] = r
                rows.append({"set": name, "workload": wl, "config": cw, "arm": a, "seed": sd, "run": rn,
                             **{k: v for k, v in r.items() if not k.startswith("_")}})
        for a, b in COMP[name]:
            common = sorted(set(data[a]) & set(data[b]))
            for m in METRICS + ["load_to_use_rw"]:
                if m == "load_to_use_rw":
                    xs = [ltu_rw(data[a][s], data[b][s]) for s in common]
                else:
                    xs = [diff(data[a][s][m], data[b][s][m], m) for s in common]
                if not xs:
                    continue
                mu, sd, lo, hi = ci(xs)
                summ.append({"set": name, "config": cw, "comparison": f"{a} vs {b}", "metric": m, "unit": unit(m), "n": len(xs),
                             "seeds": " ".join(map(str, common)), "mean_pct": mu, "sd_pct": sd, "ci_lo": lo, "ci_hi": hi,
                             "per_seed": " ".join("%.2f" % x for x in xs), "status": status(m)})
        for (a1, b1), (a2, b2) in INTER.get(name, []):
            common = sorted(set(data[a1]) & set(data[b1]) & set(data[a2]) & set(data[b2]))
            for m in METRICS:
                xs = [diff(data[a1][s][m], data[b1][s][m], m) - diff(data[a2][s][m], data[b2][s][m], m) for s in common]
                if not xs:
                    continue
                mu, sd, lo, hi = ci(xs)
                summ.append({"set": name, "config": cw, "comparison": f"({a1} vs {b1}) - ({a2} vs {b2})", "metric": m, "unit": unit(m),
                             "n": len(xs), "seeds": " ".join(map(str, common)), "mean_pct": mu, "sd_pct": sd,
                             "ci_lo": lo, "ci_hi": hi, "per_seed": " ".join("%.2f" % x for x in xs), "status": status(m)})
    with open(out / "paired_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(out / "paired_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0]))
        w.writeheader()
        w.writerows(summ)
    print(f"wrote {len(rows)} runs, {len(summ)} comparison rows to {out.relative_to(ROOT)}/paired_*.csv")


if __name__ == "__main__":
    main()

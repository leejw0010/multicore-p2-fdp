#!/usr/bin/env python3
"""Export the frozen Problem 2 (FDP track) results as CSV files for tables and figures.

usage: p2_export.py [OUTDIR]        (default: results/p2_final)
Reads problem1/out/runs/<variant>/<workload>/c4_w4/{result.json,gem5/stats.txt}; writes:
  main_matrix.csv        baseline / fixed level 3 / Original (l2_fdp) / Proposed (l2_srch) / bandit (l2_bnd) x 4 workloads:
                         time, instructions, active cycles, power breakdown, energy, EDP, temperature
  freqmine_l2.csv        freqmine shared-L2 prefetcher detail for every L2 configuration incl. sensitivity runs
  per_core.csv           per-core committed instructions, active cycles (numCycles) and the raw quiesceCycles stat (spin / tick traps)
  controller_freqmine.csv  FDP / search controller internals on freqmine (level residency, decisions, probes)
Values summed over the 4 cores; *_pki = per kilo committed instruction. Every row names its source run.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load, row, tot  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WORKLOADS = ["blackscholes", "canneal", "freqmine", "streamcluster"]
MAIN = [("baseline", "Baseline (stock gem5: L1D+L2 stride)"),
        ("l2_st3", "Control: L2 stream prefetcher fixed at level 3"),
        ("l2_fdp", "Original: FDP (Srinath+ HPCA 2007) at shared L2"),
        ("l2_srch", "Proposed: miss-directed search controller"),
        ("l2_bnd", "Proposed v2: discounted-UCB bandit controller (S21)")]
L2_FREQMINE = ["baseline", "l2_none", "l2_st1", "l2_st2", "l2_st3", "l2_st4", "l2_st5", "l2_fdp",
               "l2_fdp_clr", "l2_fdp_f64k", "l2_fdp_nopoll", "l2_srch", "l2_srch_h4", "l2_srch_e0",
               "l2_srch_i8000", "l2_fdp_p3", "l2_bnd", "l2_bnd_c10", "l2_bnd_g99"]
CORE = r"board\.processor\.start{}\.core\."


def run_dir(v, w):
    return RUNS / v / w / "c4_w4"


def stats(v, w):
    p = run_dir(v, w) / "gem5" / "stats.txt"
    return load(p) if p.exists() else None


def write(path, rows):
    if not rows:
        print(f"skip {path.name}: no rows")
        return
    with open(path, "w", newline="") as f:
        fields = list(dict.fromkeys(k for r in rows for k in r))  # union; missing cells stay empty
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        wr.writerows(rows)
    print(f"wrote {path.relative_to(ROOT)} ({len(rows)} rows)")


def main_matrix():
    out = []
    for w in WORKLOADS:
        ref = None
        for v, label in MAIN:
            p = run_dir(v, w) / "result.json"
            if not p.exists():
                continue
            r = json.load(open(p))
            d = stats(v, w)
            rec = {
                "workload": w, "variant": v, "label": label,
                "roi_ms": r["sim_seconds"] * 1e3,
                "insts_M": r["instructions"] / 1e6,
                "active_Mcyc": r["cycles"] * r["cores"] * r["active_fraction"] / 1e6,
                "l2_demand_miss_pki": tot(d, r"board\.cache_hierarchy\.l2cache\.demandMisses::total") / (r["instructions"] / 1e3),
                "dram_read_pki": tot(d, r"board\.memory\.mem_ctrl\d*\.readReqs") / (r["instructions"] / 1e3),
                "power_W": r["power_total_w"], "power_dynamic_W": r["power_dynamic_w"],
                "power_leakage_W": r["power_leakage_w"], "power_core_W": r["power_core_w"],
                "power_l2_W": r["power_l2_w"], "power_mc_W": r["power_mc_w"], "power_noc_W": r["power_noc_w"],
                "energy_J": r["energy_j"], "edp_Js": r["edp_js"],
                "temp_peak_C": r["temp_peak_c"], "temp_avg_C": r["temp_avg_c"],
                "host_wall_h": r.get("host_wall_s", 0) / 3600,
            }
            ref = ref or rec
            for k in ("roi_ms", "insts_M", "active_Mcyc", "power_W", "energy_J", "edp_Js"):
                rec[k + "_vs_baseline_pct"] = 100 * (rec[k] / ref[k] - 1)
            rec["temp_peak_vs_baseline_C"] = rec["temp_peak_C"] - ref["temp_peak_C"]
            rec["source"] = str(run_dir(v, w).relative_to(ROOT))
            out.append(rec)
    return out


def freqmine_l2():
    out = []
    for v in L2_FREQMINE:
        r = row(v, "freqmine")
        if not r:
            continue
        l = r["l2"]
        out.append({
            "variant": v, "roi_ms": r["roi_ms"], "insts_M": r["insts_M"], "active_Mcyc": r["active_M"],
            "l2_demand_miss_pki": r["l2_miss"], "l2_pf_sent_pki": l["sent"], "l2_pf_useful_pki": l["useful"],
            "l2_pf_accuracy": l["acc"], "l2_late_pki": l["late"], "pollution_est": l["poll"],
            "dram_read_pki": l["dram"], "intervals_level_1_2_3_4_5": l["levels"],
            "power_W": r["res"]["power_total_w"], "energy_J": r["res"]["energy_j"],
            "source": str(run_dir(v, "freqmine").relative_to(ROOT)),
        })
    return out


def per_core():
    out = []
    for w in WORKLOADS:
        for v, _ in MAIN:
            d = stats(v, w)
            if not d:
                continue
            for c in range(4):
                p = CORE.format(c)
                out.append({
                    "workload": w, "variant": v, "core": c,
                    "insts_M": tot(d, p + r"commitStats0\.numInsts") / 1e6,
                    "active_Mcyc": tot(d, p + r"numCycles") / 1e6,
                    "quiesceCycles_raw_M": tot(d, p + r"quiesceCycles") / 1e6,  # gem5 stat as is; unit not re-verified
                })
    return out


def controller_freqmine():
    out = []
    f = r"board\.cache_hierarchy\.l2cache\.prefetcher\.fdp\."
    for v in ["l2_fdp", "l2_srch", "l2_srch_h4", "l2_srch_e0", "l2_srch_i8000", "l2_fdp_nopoll",
              "l2_bnd", "l2_bnd_c10", "l2_bnd_g99"]:
        d = stats(v, "freqmine")
        if not d:
            continue
        rec = {"variant": v, "intervals": tot(d, f + "intervals")}
        for i in range(1, 6):
            rec[f"intervals_level{i}"] = tot(d, f + rf"levelIntervals::{i}")
        for k in ("decisions", "searchMoves"):
            for key, val in sorted((k2, v2) for k2, v2 in d.items() if k2.startswith(f.replace("\\", "") + k + "::")):
                name = key.rsplit(".", 1)[-1]
                rec[{"searchMoves::0": "probe_down", "searchMoves::1": "probe_stay",
                     "searchMoves::2": "probe_up"}.get(name, name)] = val
        rec["searchProbes"] = tot(d, f + "searchProbes")
        rec["banditSwitches"] = tot(d, f + "banditSwitches")
        out.append(rec)
    return out


def main():
    outdir = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final")
    outdir.mkdir(parents=True, exist_ok=True)
    write(outdir / "main_matrix.csv", main_matrix())
    write(outdir / "freqmine_l2.csv", freqmine_l2())
    write(outdir / "per_core.csv", per_core())
    write(outdir / "controller_freqmine.csv", controller_freqmine())


if __name__ == "__main__":
    main()

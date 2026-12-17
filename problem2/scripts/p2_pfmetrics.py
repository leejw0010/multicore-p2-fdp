#!/usr/bin/env python3
"""Standard prefetcher metrics for the shared-L2 prefetcher on freqmine (c4_w4 and c4_w8), 2026-12-07.

usage: p2_pfmetrics.py [OUTDIR]   (default: results/p2_final) -> pf_metrics.csv
Per run, summed over the ROI, per kilo committed instruction (PKI):
  sent      = L2 prefetches that left the cache (pfIssued - pfHitInCache - pfHitInMSHR - pfHitInWB)
  useful    = pfUseful (prefetched blocks hit by a demand before eviction)
  accuracy  = useful / sent
  coverage  = useful / (useful + L2 demand misses)          (share of would-be misses the prefetcher removed)
  miss_reduction_vs_none = 1 - demand misses / demand misses of l2_none (same config)
  late      = fdp.late (demands that found the prefetch still in flight); timeliness = useful / (useful + late)
  dram_read_pki and extra_dram_vs_none = DRAM reads relative to l2_none (prefetch traffic overhead)
Rows only where the run exists. Engineering record only.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load, tot  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PF = r"board\.cache_hierarchy\.l2cache\.prefetcher\."
I = r"board\.processor\.start\d\.core\.commitStats0\.numInsts"
VARIANTS = ["l2_none", "baseline", "l2_st1", "l2_st2", "l2_st3", "l2_st4", "l2_st5", "l2_fdp", "l2_srch", "l2_bnd"]


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final") / "pf_metrics.csv"
    rows = []
    for cw in ("c4_w4", "c4_w8"):
        none = None
        for v in VARIANTS:
            r = RUNS / v / "freqmine" / cw
            if not (r / "host.json").exists():
                continue
            d = load(r / "gem5" / "stats.txt")
            k = tot(d, I) / 1e3
            sent = tot(d, PF + "pfIssued") - tot(d, PF + "pfHitInCache") - tot(d, PF + "pfHitInMSHR") - tot(d, PF + "pfHitInWB")
            useful = tot(d, PF + "pfUseful")
            miss = tot(d, r"board\.cache_hierarchy\.l2cache\.demandMisses::total")
            late = tot(d, PF + r"fdp\.late")
            dram = tot(d, r"board\.memory\.mem_ctrl\d*\.readReqs")
            rec = {"config": cw, "variant": v, "sent_pki": sent / k, "useful_pki": useful / k,
                   "accuracy": useful / sent if sent else "", "coverage": useful / (useful + miss) if useful + miss else "",
                   "l2_miss_pki": miss / k, "late_pki": late / k if v.startswith("l2_") and v != "l2_none" else "",
                   "timeliness": useful / (useful + late) if v.startswith("l2_") and v != "l2_none" and useful + late else "",
                   "dram_read_pki": dram / k}
            if v == "l2_none":
                none = rec
            rec["miss_reduction_vs_none"] = 1 - rec["l2_miss_pki"] / none["l2_miss_pki"] if none else ""
            rec["extra_dram_vs_none"] = rec["dram_read_pki"] / none["dram_read_pki"] - 1 if none else ""
            rec["source"] = str(r.relative_to(ROOT))
            rows.append(rec)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out.relative_to(ROOT)} ({len(rows)} rows)")
    for x in rows:
        f = lambda key, fmt: (fmt % x[key]) if x[key] != "" else "-"  # noqa: E731
        print("%s %-8s sent %.2f useful %.2f acc %s cov %s miss %.3f red %s late %s timely %s dram %.3f extra %s" % (
            x["config"], x["variant"], x["sent_pki"], x["useful_pki"], f("accuracy", "%.3f"), f("coverage", "%.3f"),
            x["l2_miss_pki"], f("miss_reduction_vs_none", "%.3f"), f("late_pki", "%.3f"), f("timeliness", "%.3f"),
            x["dram_read_pki"], f("extra_dram_vs_none", "%+.3f")))


if __name__ == "__main__":
    main()

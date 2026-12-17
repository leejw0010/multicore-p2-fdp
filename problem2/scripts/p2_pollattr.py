#!/usr/bin/env python3
"""Pollution attribution on freqmine c4_w4 (analysis C, S25, p2_fdp5.diff).

usage: p2_pollattr.py [OUTDIR]   (default: results/p2_final) -> pollution_attribution.csv
Columns (all from fdp.* stats of the l2_*_a runs, summed over the ROI):
  pollution_est   = pollutionMisses / demandMisses (the FDP estimate the controller uses)
  exact_share     = pollExact / pollutionMisses: share of counted pollution misses whose block is the block the
                    prefetch evicted. Lower bound: a later filter set at the same index overwrites the record.
  exact_per_miss  = pollExact / demandMisses
  trigger_other   = pollTrigger::1 / pollutionMisses (polluting prefetch triggered by another core)
  victim_*        = pollVictim split over the known cases (missing core was / was not the evicted block's last user)
Engineering record only.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pf_stats import RUNS, load  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
F = "board.cache_hierarchy.l2cache.prefetcher.fdp."


def main():
    out = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "results/p2_final") / "pollution_attribution.csv"
    rows = []
    for v in ["l2_st1_a", "l2_st3_a", "l2_st5_a", "l2_fdp_a"]:
        r = RUNS / v / "freqmine" / "c4_w4"
        if not (r / "result.json").exists():
            continue
        d = load(r / "gem5" / "stats.txt")
        g = lambda k: d.get(F + k, 0.0)  # noqa: E731
        pm, dm = g("pollutionMisses"), g("demandMisses")
        vk = g("pollVictim::0") + g("pollVictim::1")
        rows.append({
            "variant": v, "roi_ms": d["simSeconds"] * 1e3, "demand_misses": dm, "pollution_misses": pm,
            "filter_sets": g("filterSets"), "pollution_est": pm / dm, "poll_exact": g("pollExact"),
            "exact_share": g("pollExact") / pm, "exact_per_miss": g("pollExact") / dm,
            "trigger_same": g("pollTrigger::0") / pm, "trigger_other": g("pollTrigger::1") / pm,
            "trigger_unknown": g("pollTrigger::2") / pm,
            "victim_known_share": vk / pm, "victim_self_of_known": g("pollVictim::0") / vk if vk else float("nan"),
            "source": str(r.relative_to(ROOT)),
        })
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for x in rows:
        print("%-9s est %.3f exact_share %.3f exact/miss %.4f trig_other %.3f victim_self %.3f" % (
            x["variant"], x["pollution_est"], x["exact_share"], x["exact_per_miss"], x["trigger_other"],
            x["victim_self_of_known"]))
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

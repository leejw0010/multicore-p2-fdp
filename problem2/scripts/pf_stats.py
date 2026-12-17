#!/usr/bin/env python3
"""Summarise prefetcher behaviour of finished runs (FDP track).

usage: pf_stats.py [--l2] WORKLOAD VARIANT [VARIANT ...]   (reads problem1/out/runs/<variant>/<workload>/c4_w4)
Default table: L1D prefetcher.  --l2: shared-L2 prefetcher, FDP internals, committed instructions and
active cycles (streamcluster ROI time is dominated by spin waiting and blackscholes by a 4 ms tick, so
compare instructions / active cycles there, not ROI time alone).
All counts are summed over the 4 cores and reported per kilo committed instruction (PKI).
  sent    = prefetches the cache accepted (pfIssued minus the candidates dropped as redundant)
  dropC/M = candidates dropped because the block was already cached / already being fetched
"""
import json
import re
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parents[2] / "problem1" / "out" / "runs"


def load(path):
    d = {}
    for line in open(path):
        m = re.match(r"(\S+)\s+([-\d.e+]+)\s", line)
        if m:
            try:
                d[m.group(1)] = float(m.group(2))
            except ValueError:
                pass
    return d


def tot(d, pat):
    r = re.compile(pat)
    return sum(v for k, v in d.items() if r.fullmatch(k))


def row(variant, workload):
    base = RUNS / variant / workload / "c4_w4"
    if not (base / "result.json").exists():
        return None
    res = json.load(open(base / "result.json"))
    d = load(base / "gem5" / "stats.txt")
    insts = tot(d, r"board\.processor\.start\d\.core\.commitStats0\.numInsts")
    k = insts / 1000
    l1 = r"board\.cache_hierarchy\.l1dcaches\d\."
    pf = l1 + r"prefetcher\."
    issued = tot(d, pf + "pfIssued")
    dc, dm = tot(d, pf + "pfHitInCache"), tot(d, pf + "pfHitInMSHR")
    sent = issued - dc - dm - tot(d, pf + "pfHitInWB")
    useful = tot(d, pf + "pfUseful")
    return {
        "variant": variant,
        "roi_ms": d.get("simSeconds", 0) * 1e3,
        "l1d_miss": tot(d, l1 + r"demandMshrMisses::total") / k,
        "l1d_mshrhit": tot(d, l1 + r"demandMshrHits::total") / k,
        "l2_miss": tot(d, r"board\.cache_hierarchy\.l2cache\.demandMisses::total") / k,
        "sent": sent / k, "useful": useful / k, "unused": tot(d, pf + "pfUnused") / k,
        "dropC": dc / k, "dropM": dm / k,
        "acc": useful / sent if sent else float("nan"),
        "l2": l2row(d, k),
        "insts_M": insts / 1e6,
        "active_M": tot(d, r"board\.processor\.start\d\.core\.numCycles") / 1e6,
        "res": res,
    }


def l2row(d, k):
    pf = r"board\.cache_hierarchy\.l2cache\.prefetcher\."
    f = pf + r"fdp\."
    sent = tot(d, pf + "pfIssued") - tot(d, pf + "pfHitInCache") - tot(d, pf + "pfHitInMSHR") - tot(d, pf + "pfHitInWB")
    useful = tot(d, pf + "pfUseful")
    n = tot(d, f + "intervals")
    dm = tot(d, f + "demandMisses")
    return {
        "sent": sent / k, "useful": useful / k, "acc": useful / sent if sent else float("nan"),
        "late": tot(d, f + "late") / k,
        "dram": tot(d, r"board\.memory\.mem_ctrl\d*\.readReqs") / k,
        "poll": tot(d, f + "pollutionMisses") / dm if dm else float("nan"),
        "levels": "/".join("%d" % tot(d, f + r"levelIntervals::%d" % i) for i in range(1, 6)) if n else "-",
    }


def main_l2(workload, variants):
    rows = [r for r in (row(v, workload) for v in variants) if r]
    if not rows:
        sys.exit("no finished runs")
    ref = rows[0]
    print(f"{workload}: {'variant':14s} {'ROI ms':>9s} {'vs first':>8s} {'insts M':>9s} {'active M':>9s} {'act vs 1st':>10s} "
          f"{'l2_miss':>8s} {'l2sent':>7s} {'l2useful':>8s} {'acc':>5s} {'late':>6s} {'poll':>5s} {'dramRd':>6s}  intervals at level 1/2/3/4/5")
    for r in rows:
        l = r["l2"]
        print(f"{'':{len(workload)+2}s}{r['variant']:14s} {r['roi_ms']:9.3f} {100*(r['roi_ms']/ref['roi_ms']-1):+7.2f}% "
              f"{r['insts_M']:9.1f} {r['active_M']:9.1f} {100*(r['active_M']/ref['active_M']-1):+9.2f}% "
              f"{r['l2_miss']:8.3f} {l['sent']:7.3f} {l['useful']:8.3f} {l['acc']:5.2f} {l['late']:6.3f} {l['poll']:5.2f} {l['dram']:6.3f}  {l['levels']}")


def main():
    if sys.argv[1] == "--l2":
        return main_l2(sys.argv[2], sys.argv[3:])
    workload, variants = sys.argv[1], sys.argv[2:]
    rows = [r for r in (row(v, workload) for v in variants) if r]
    if not rows:
        sys.exit("no finished runs")
    ref = rows[0]["roi_ms"]
    cols = ["l1d_miss", "l1d_mshrhit", "l2_miss", "sent", "useful", "unused", "dropC", "dropM"]
    print(f"{workload}: {'variant':10s} {'ROI ms':>9s} {'vs first':>8s} " + " ".join(f"{c:>11s}" for c in cols) + f" {'acc':>5s}")
    for r in rows:
        print(f"{'':{len(workload)+2}s}{r['variant']:10s} {r['roi_ms']:9.3f} {100*(r['roi_ms']/ref-1):+7.2f}% "
              + " ".join(f"{r[c]:11.3f}" for c in cols) + f" {r['acc']:5.2f}")


if __name__ == "__main__":
    main()

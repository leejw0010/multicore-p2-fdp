#!/usr/bin/env python3
"""Final summary table of the pre-registered paired comparisons (reads results/p2_final/paired_summary.csv).

writes results/p2_final/final_summary.csv and final_summary.md. Verdicts apply the plan v2 §4 criteria:
  faster        : 95% t upper bound < 0 (A faster than B)
  same level    : whole 95% interval inside +-1%
  slower        : 95% t lower bound > 0 (S42 "FDP slower than stock")
  report        : no pre-registered criterion, reported only
"best fixed" = st3 for S36/S37 (the only jittered fixed level; best in single-run level sweeps),
the fixed level with the lowest mean ROI over the seeds for S41 (st1) and S42 (st4).
"""
import csv
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "results" / "p2_final"
WL = {"S36": "freqmine", "S37": "freqmine", "S41": "fluidanimate", "S42": "fluidanimate"}
BEST = {"S36": "st3", "S37": "st3", "S41": "st1", "S42": "st4"}
LV = {"st1": "level 1", "st3": "level 3", "st4": "level 4"}
METS = [("roi_ms", "roi"), ("active_Mcyc", "active"), ("sys_edp", "edp"), ("peak_c", "peak_dC")]


def rows():
    src = list(csv.DictReader(open(OUT / "paired_summary.csv")))
    get = lambda s, c, m: next((r for r in src if r["set"] == s and r["comparison"] == c and r["metric"] == m), None)
    for s in ["S36", "S37", "S41", "S42"]:
        b = BEST[s]
        comps = [("srch vs fdp", "Proposed vs Original (FDP)", "faster"),
                 (f"srch vs {b}", f"Proposed vs best fixed ({LV[b]})", "same level"),
                 ("srch vs base", "Proposed vs baseline (stock)", "report"),
                 ("fdp vs base", "Original vs baseline (stock)", "slower" if s == "S42" else "report"),
                 (f"{b} vs base", f"best fixed ({LV[b]}) vs baseline", "report")]
        for c, lab, crit in comps:
            r = get(s, c, "roi_ms")
            if r is None:
                continue
            lo, hi = float(r["ci_lo"]), float(r["ci_hi"])
            ok = {"faster": hi < 0, "same level": lo >= -1 and hi <= 1, "slower": lo > 0}.get(crit)
            out = {"set": s, "workload": WL[s], "config": r["config"], "n": r["n"], "comparison": c, "label": lab,
                   "criterion": crit, "verdict": "" if ok is None else ("met" if ok else "not met")}
            for m, k in METS:
                q = get(s, c, m)
                out[f"{k}_mean"] = f"{float(q['mean_pct']):.2f}" if q else ""
                out[f"{k}_lo"] = f"{float(q['ci_lo']):.2f}" if q else ""
                out[f"{k}_hi"] = f"{float(q['ci_hi']):.2f}" if q else ""
            yield out


def main():
    rs = list(rows())
    with open(OUT / "final_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0]))
        w.writeheader()
        w.writerows(rs)
    iv = lambda r, k: f"{float(r[k + '_mean']):+.2f} [{float(r[k + '_lo']):+.2f}, {float(r[k + '_hi']):+.2f}]" if r[k + "_mean"] else ""
    with open(OUT / "final_summary.md", "w") as f:
        f.write("| set | workload | config | seeds | comparison (A vs B) | ROI % [95% CI] | active cycles % | chip+DRAM EDP % | peak temp diff °C | criterion | verdict |\n")
        f.write("|---|---|---|---|---|---|---|---|---|---|---|\n")
        for r in rs:
            f.write(f"| {r['set']} | {r['workload']} | {r['config']} | {r['n']} | {r['label']} | {iv(r, 'roi')} | {iv(r, 'active')} | "
                    f"{iv(r, 'edp')} | {iv(r, 'peak_dC')} | {r['criterion']} | {r['verdict']} |\n")
    print(f"wrote {len(rs)} rows to results/p2_final/final_summary.csv/.md")


if __name__ == "__main__":
    main()

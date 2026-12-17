#!/usr/bin/env python3
"""Report Figure 5 (FDP section 2.4).
(a) FDP pollution estimate vs measured pollution at fixed levels 1/3/5 (freqmine c4_w4, pollution_true.csv).
(b) Paired ROI time difference of the proposed controller, mean and 95% t interval (final_summary.csv).
Run: problem2/scripts/in_container.sh 'python3 ../problem2/scripts/p2_fig5.py'
Writes results/p2_final/fig5_p2_fdp.{pdf,png}.
"""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parents[2] / "results" / "p2_final"
DARK, LIGHT, GREY = "#0f3d7a", "#86b6ef", "#666666"
plt.rcParams.update({"font.size": 8, "pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False})

pol = {r["variant"]: r for r in csv.DictReader(open(OUT / "pollution_true.csv"))}
rows = [r for r in csv.DictReader(open(OUT / "paired_summary.csv")) if r["metric"] == "roi_ms"]

def get(s, b):
    m = [r for r in rows if r["set"] == s and r["comparison"] == b]
    assert len(m) == 1, (s, b, [r["comparison"] for r in rows if r["set"] == s])
    r = m[0]
    return float(r["mean_pct"]), float(r["ci_lo"]), float(r["ci_hi"])

fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.7), gridspec_kw={"width_ratios": [1, 1.9]})
lv = ["l2_st1", "l2_st3", "l2_st5"]
for k, (col, c, lab) in enumerate([("pollution_est", LIGHT, "FDP estimate"), ("true_per_miss", DARK, "Measured")]):
    v = [100 * float(pol[x][col]) for x in lv]
    bars = a.bar([i + (k - .5) * .38 for i in range(3)], v, .36, color=c, label=lab)
    a.bar_label(bars, fmt="%.0f", fontsize=7, padding=1)
a.set_xticks(range(3), ["Level 1", "Level 3", "Level 5"])
a.set_ylabel("Pollution (% of L2 demand misses)")
a.set_ylim(0, 75)
a.legend(frameon=False, fontsize=7, loc="upper right", ncol=2, columnspacing=1, handlelength=1.2)
a.set_title("(a) Pollution, freqmine 4-wide", fontsize=8.5, loc="left")

conds = [("S36", "freqmine 4-wide", "st3"), ("S37", "freqmine 8-wide", "st3"), ("S41", "fluidanimate 4-wide", "st1"), ("S42", "fluidanimate 8-wide", "st4")]
styles = [("fdp", DARK, "o", "vs FDP"), ("base", LIGHT, "s", "vs baseline"), (None, GREY, "D", "vs best fixed level")]
for i, (s, lab, best) in enumerate(conds):
    for k, (o, c, m, l) in enumerate(styles):
        mean, lo, hi = get(s, "srch vs " + (o or best))
        y = i + (k - 1) * .25
        b.plot([lo, hi], [y, y], color=c, lw=1.8, solid_capstyle="butt")
        b.plot(mean, y, m, color=c, ms=4.5, label=l if i == 0 else None)
b.axvline(0, color="#333333", lw=.8)
b.set_yticks(range(4), [c[1] for c in conds])
b.invert_yaxis()
b.set_xlabel("Execution time difference of proposed (%), negative = faster")
b.grid(axis="x", color="#e6e6e6", lw=.6)
b.set_axisbelow(True)
b.legend(frameon=False, fontsize=7, loc="lower center", bbox_to_anchor=(.45, .98), ncol=3, columnspacing=1.2, handletextpad=.3)
b.set_title("(b)", fontsize=8.5, loc="left")
fig.tight_layout()
for ext in ("pdf", "png"):
    fig.savefig(OUT / f"fig5_p2_fdp.{ext}", dpi=200)
print("ok")

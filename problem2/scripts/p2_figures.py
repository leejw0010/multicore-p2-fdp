#!/usr/bin/env python3
"""Figures for the frozen Problem 2 (FDP track) results, drawn from the CSVs written by p2_export.py.

usage (matplotlib is only in the simulator container):
  problem2/scripts/in_container.sh 'python3 ../problem2/scripts/p2_figures.py'
writes results/p2_final/fig_freqmine_l2, fig_freqmine_levels, fig_power_temp, fig_variability and
fig_pollution, fig_paired, fig_workshare, fig_paired_fluid (.png + .svg). The last two read variability_runs.csv (p2_variability.py) and
pollution_attribution.csv (p2_pollattr.py).
Palette: reference dataviz palette (blue ramp, light surface); validator not run on this host (no node).
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "p2_final"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE = "#257de0"
ORANGE = "#f47230"  # categorical slot 2
ORDINAL = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0e3d7e"]  # levels 1..5, light -> dark
LABELS = {
    "l2_none": "no L2 prefetcher", "l2_st1": "fixed level 1", "l2_st2": "fixed level 2",
    "l2_st3": "fixed level 3", "l2_st4": "fixed level 4", "l2_st5": "fixed level 5",
    "l2_fdp": "Original: FDP", "l2_fdp_nopoll": "FDP, pollution off",
    "l2_srch": "Proposed: search", "l2_srch_h4": "search, hold 4", "l2_srch_e0": "search, eps 0",
    "l2_srch_i8000": "search, 8000 evictions",
    "l2_bnd": "Proposed v2: bandit", "l2_bnd_c10": "bandit, c 0.1", "l2_bnd_g99": "bandit, gamma 0.99",
}

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 10, "axes.titlecolor": INK, "figure.dpi": 150,
})


def read(name):
    with open(OUT / name) as f:
        return list(csv.DictReader(f))


def save(fig, stem):
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{stem}.{ext}", bbox_inches="tight", facecolor="white")
    print(f"wrote results/p2_final/{stem}.png/.svg")


def fig_l2():
    rows = {r["variant"]: r for r in read("freqmine_l2.csv")}
    base = rows["baseline"]
    order = ["l2_none", "l2_st1", "l2_st2", "l2_st3", "l2_st4", "l2_st5", "l2_fdp", "l2_srch",
             "l2_srch_h4", "l2_srch_e0", "l2_srch_i8000", "l2_bnd", "l2_bnd_c10", "l2_bnd_g99"]
    order = [v for v in order if v in rows][::-1]
    metrics = [("roi_ms", "ROI time vs baseline (%)"), ("active_Mcyc", "Active cycles vs baseline (%)"),
               ("l2_demand_miss_pki", "L2 demand misses per kilo-instruction")]
    fig, axes = plt.subplots(1, 3, figsize=(10, 5.0), sharey=True)
    for ax, (k, title) in zip(axes, metrics):
        if k == "l2_demand_miss_pki":
            vals = [float(rows[v][k]) for v in order]
            ax.axvline(float(base[k]), color=INK2, lw=1, ls="--")
            ax.text(float(base[k]), -0.75, " baseline", color=INK2, fontsize=8, va="top")
        else:
            vals = [100 * (float(rows[v][k]) / float(base[k]) - 1) for v in order]
            ax.axvline(0, color=AXIS, lw=1)
        ax.barh(range(len(order)), vals, height=0.6, color=BLUE, edgecolor="white", linewidth=2)
        for i, x in enumerate(vals):
            ax.text(x, i, f" {x:+.2f}" if k != "l2_demand_miss_pki" else f" {x:.3f}",
                    va="center", ha="left" if x >= 0 else "right", fontsize=7.5, color=INK)
        ax.set_title(title, loc="left")
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.margins(x=0.25)
    axes[0].set_yticks(range(len(order)))
    axes[0].set_yticklabels([LABELS[v] for v in order])
    for t, v in zip(axes[0].get_yticklabels(), order):
        if v in ("l2_fdp", "l2_srch"):
            t.set_fontweight("bold")
    fig.suptitle("freqmine c4_w4: shared-L2 stream prefetcher configurations (baseline = stock gem5 stride)",
                 x=0.01, ha="left", color=INK, fontsize=10)
    fig.tight_layout()
    save(fig, "fig_freqmine_l2")


def fig_levels():
    rows = read("controller_freqmine.csv")
    order = [r for r in rows if r["variant"] in LABELS][::-1]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    for i, r in enumerate(order):
        n = float(r["intervals"])
        left = 0.0
        for lv in range(1, 6):
            share = 100 * float(r[f"intervals_level{lv}"]) / n
            ax.barh(i, share, left=left, height=0.6, color=ORDINAL[lv - 1], edgecolor="white", linewidth=2,
                    label=f"level {lv}" if i == 0 else None)
            if share >= 8:
                ax.text(left + share / 2, i, f"{share:.0f}", ha="center", va="center", fontsize=7.5,
                        color="#ffffff" if lv >= 3 else INK)
            left += share
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([LABELS[r["variant"]] for r in order])
    for t, r in zip(ax.get_yticklabels(), order):
        if r["variant"] in ("l2_fdp", "l2_srch"):
            t.set_fontweight("bold")
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of 8192-eviction intervals at each aggressiveness level (%)")
    ax.legend(ncol=5, loc="lower left", bbox_to_anchor=(0, 1.0), frameon=False, fontsize=8)
    ax.set_title("freqmine: where each controller spends its time", loc="left", pad=22)
    fig.tight_layout()
    save(fig, "fig_freqmine_levels")


def fig_power_temp():
    """4 workloads x 4 configs: total power, energy and peak temperature, as change vs baseline.
    Each panel has its own x-scale; the baseline absolute value is in the panel title."""
    rows = read("main_matrix.csv")
    names = {"baseline": "Baseline", "l2_st3": "Control: fixed level 3",
             "l2_fdp": "Original: FDP", "l2_srch": "Proposed: search", "l2_bnd": "Proposed v2: bandit"}
    order = list(names)[::-1]
    wls = ["blackscholes", "canneal", "freqmine", "streamcluster"]
    metrics = [("power_W", "power_W_vs_baseline_pct", "Total power vs baseline (%)", "W", "%"),
               ("energy_J", "energy_J_vs_baseline_pct", "Energy vs baseline (%)", "J", "%"),
               ("temp_peak_C", "temp_peak_vs_baseline_C", "Peak temperature vs baseline (°C)", "°C", "")]
    fig, axes = plt.subplots(len(metrics), len(wls), figsize=(12, 7.4), sharey=True)
    for i, (absk, dk, mtitle, unit, fmt) in enumerate(metrics):
        for j, w in enumerate(wls):
            ax = axes[i][j]
            by = {r["variant"]: r for r in rows if r["workload"] == w}
            vals = [float(by[v][dk]) for v in order]
            ax.barh(range(len(order)), vals, height=0.6, color=BLUE, edgecolor="white", linewidth=2)
            ax.axvline(0, color=AXIS, lw=1)
            nd = 3 if max(abs(v) for v in vals) < 0.1 else 2  # canneal differs by ~0.01%
            for k, x in enumerate(vals):
                ax.text(x, k, f" {x:+.{nd}f}{fmt} " if abs(x) > 1e-9 else " 0", va="center",
                        ha="right" if x < 0 else "left", fontsize=7.5, color=INK)
            lim = max(abs(v) for v in vals) or 1.0
            ax.set_xlim(-lim * 1.9, lim * 1.9)
            ax.grid(axis="x", color=GRID, lw=0.6)
            ax.set_axisbelow(True)
            ax.tick_params(axis="x", labelsize=7)
            base = float(by["baseline"][absk])
            head = f"{w}\n" if i == 0 else ""
            ax.set_title(f"{head}baseline {base:.2f} {unit}", loc="left", fontsize=8.5, color=INK2)
        axes[i][0].set_ylabel(mtitle, fontsize=8.5, color=INK, labelpad=8)
    axes[0][0].set_yticks(range(len(order)))
    for i in range(len(metrics)):
        axes[i][0].set_yticklabels([names[v] for v in order])
        for t, v in zip(axes[i][0].get_yticklabels(), order):
            if v in ("l2_fdp", "l2_srch"):
                t.set_fontweight("bold")
    fig.suptitle("Power, energy and peak temperature, c4_w4 (McPAT, HotSpot). "
                 "Each panel has its own x-scale.", x=0.01, ha="left", color=INK, fontsize=10)
    fig.tight_layout()
    save(fig, "fig_power_temp")


def fig_variability():
    """Every run's ROI time and busy core cycles (no jitter + DRAM jitter seeds 1-3), freqmine c4_w4 and c4_w8."""
    rows = read("variability_runs.csv")
    names = {"baseline": "Baseline", "l2_st3": "Control: fixed level 3", "l2_fdp": "Original: FDP",
             "l2_srch": "Proposed: search", "l2_bnd": "Proposed v2: bandit"}
    fig, axes = plt.subplots(2, 2, figsize=(10, 5.6), gridspec_kw={"height_ratios": [5, 2]})
    for j, (k, title) in enumerate([("roi_ms", "ROI time (ms)"), ("busy_Mcyc", "Busy core cycles, 4 cores (M)")]):
        for i, cw in enumerate(["c4_w4", "c4_w8"]):
            ax = axes[i][j]
            order = [v for v in names if sum(r["config"] == cw and r["variant"] == v for r in rows) >= 2][::-1]
            for y, v in enumerate(order):
                xs = [float(r[k]) for r in rows if r["config"] == cw and r["variant"] == v]
                ax.scatter(xs, [y] * len(xs), s=36, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3,
                           label="one run" if y == 0 else None)
                m = sum(xs) / len(xs)
                ax.plot([m, m], [y - 0.3, y + 0.3], color=INK, lw=2, zorder=4, label="mean (n=4)" if y == 0 else None)
            ax.set_yticks(range(len(order)))
            ax.set_yticklabels([names[v] for v in order] if j == 0 else [])
            ax.set_ylim(-0.6, len(order) - 0.4)
            ax.grid(axis="x", color=GRID, lw=0.6)
            ax.set_axisbelow(True)
            ax.set_title(f"{cw}: {title}", loc="left", fontsize=9)
            if i == 0 and j == 1:
                ax.legend(loc="lower right", frameon=False, fontsize=8)
    fig.suptitle("freqmine run-to-run variation: each dot is one run (no jitter, or 0-2 ns DRAM jitter seed 1-3)",
                 x=0.01, ha="left", color=INK, fontsize=10)
    fig.tight_layout()
    save(fig, "fig_variability")


def fig_pollution():
    """FDP pollution estimate vs the exact-match lower bound, per aggressiveness level (freqmine c4_w4)."""
    rows = read("pollution_attribution.csv")
    names = {"l2_st1_a": "fixed level 1", "l2_st3_a": "fixed level 3", "l2_st5_a": "fixed level 5",
             "l2_fdp_a": "Original: FDP"}
    order = [r for r in rows if r["variant"] in names]
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    w = 0.36
    for i, r in enumerate(order):
        est = 100 * float(r["pollution_est"])
        ex = 100 * float(r["exact_per_miss"])
        ax.bar(i - w / 2 - 0.01, est, w, color=BLUE, edgecolor="white", linewidth=2,
               label="FDP pollution estimate (filter)" if i == 0 else None)
        ax.bar(i + w / 2 + 0.01, ex, w, color=ORANGE, edgecolor="white", linewidth=2,
               label="exact: missed block = block the prefetch evicted (lower bound)" if i == 0 else None)
        ax.text(i - w / 2, est, f"{est:.1f}", ha="center", va="bottom", fontsize=7.5, color=INK)
        ax.text(i + w / 2, ex, f"{ex:.2f}", ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.axhline(0.5, color=INK2, lw=1, ls="--", label="FDP threshold T_pollution (0.5%)")
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([names[r["variant"]] for r in order])
    ax.set_ylabel("pollution misses per demand miss (%)")
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), frameon=False, fontsize=8)
    ax.set_title("freqmine c4_w4: what the FDP filter counts vs what it can verify", loc="left", pad=46)
    fig.tight_layout()
    save(fig, "fig_pollution")


def fig_paired():
    """S36 (c4_w4, seeds 1-15) and S37 (c4_w8, seeds 1-8): paired per-seed differences with mean and 95% t interval."""
    rows = read("paired_summary.csv")
    comps = [("srch vs fdp", "Proposed vs Original (FDP)"), ("srch vs st3", "Proposed vs fixed level 3"),
             ("srch vs base", "Proposed vs baseline"), ("fdp vs base", "Original vs baseline"),
             ("st3 vs base", "fixed level 3 vs baseline")]
    sets = [("S36", "c4_w4 (jitter seeds 1-15)"), ("S37", "c4_w8 (jitter seeds 1-8)")]
    mets = [("roi_ms", "ROI time difference (%)"), ("sys_edp", "chip+DRAM EDP difference (%)")]
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), sharey=True)
    for i, (sname, stitle) in enumerate(sets):
        for j, (m, xl) in enumerate(mets):
            ax = axes[i][j]
            ax.axvspan(-1, 1, color=GRID, alpha=0.6, lw=0)
            ax.axvline(0, color=INK2, lw=1)
            for k, (c, lab) in enumerate(comps):
                r = next((r for r in rows if r["set"] == sname and r["comparison"] == c and r["metric"] == m), None)
                if r is None:
                    continue
                y = len(comps) - 1 - k
                xs = [float(x) for x in r["per_seed"].split()]
                ax.scatter(xs, [y] * len(xs), s=16, color=ORDINAL[0], zorder=2, linewidths=0)
                lo, hi, mu = float(r["ci_lo"]), float(r["ci_hi"]), float(r["mean_pct"])
                ax.plot([lo, hi], [y, y], color=ORDINAL[4], lw=2, zorder=3, solid_capstyle="round")
                ax.scatter([mu], [y], s=36, color=ORDINAL[4], zorder=4, marker="D")
                ax.text(mu, y + 0.26, f"{mu:+.2f} [{lo:+.2f}, {hi:+.2f}]", fontsize=7, color=INK, ha="center")
            ax.set_yticks(range(len(comps)))
            ax.set_yticklabels([lab for _, lab in reversed(comps)])
            ax.set_ylim(-0.5, len(comps) - 0.2)
            ax.set_xlabel(xl)
            ax.grid(axis="x", color=GRID, lw=0.6)
            ax.set_axisbelow(True)
            ax.set_title(f"freqmine {stitle}", loc="left")
    fig.suptitle("Paired jitter-seed comparisons: dots = seeds, diamond = mean, bar = 95% t interval, "
                 "grey band = +-1% (negative = A faster / lower)", fontsize=9, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    save(fig, "fig_paired")



def fig_workshare():
    """Per-seed ROI difference vs core-1 instruction-share difference (work redistribution), S36 and S37."""
    rows = read("workshare_pairs.csv")
    corr = read("workshare_corr.csv")
    comps = [("srch vs fdp", "Proposed vs Original", BLUE, "o"), ("srch vs base", "Proposed vs baseline", ORANGE, "s"),
             ("fdp vs base", "Original vs baseline", INK2, "^"), ("st3 vs base", "fixed level 3 vs baseline", ORDINAL[4], "D")]
    sets = [("S36", "freqmine c4_w4, seeds 1-15"), ("S37", "freqmine c4_w8, seeds 1-8")]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8))
    for ax, (sname, title) in zip(axes, sets):
        ax.axhline(0, color=AXIS, lw=1)
        ax.axvline(0, color=AXIS, lw=1)
        for c, lab, col, mk in comps:
            pts = [r for r in rows if r["set"] == sname and r["comparison"] == c]
            k = next((r for r in corr if r["set"] == sname and r["comparison"] == c), None)
            rtxt = f" (r = {float(k['r_roi_core1']):+.2f})" if k else ""
            ax.scatter([float(r["d_core1_pp"]) for r in pts], [float(r["d_roi_pct"]) for r in pts], s=26, color=col,
                       marker=mk, edgecolors="white", linewidths=0.8, label=lab + rtxt, zorder=3)
        ax.set_xlabel("core-1 share of committed instructions, A - B (percentage points)")
        ax.set_ylabel("ROI time difference, A/B - 1 (%)")
        ax.grid(color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_title(title, loc="left")
        ax.legend(frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(0, -0.16), ncol=2)
    fig.suptitle("ROI difference vs work redistribution per jitter seed (r = Pearson correlation; association only)",
                 fontsize=9, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    save(fig, "fig_workshare")


def fig_paired_fluid():
    """S41 (fluidanimate c4_w4, seeds 1-8) and, once it exists, S42 (c4_w8): paired ROI and active-cycle differences.
    The x axis is clipped at +-6%; points outside (the fl_st3_j1 scheduling outlier) are drawn at the edge with their value."""
    rows = read("paired_summary.csv")
    comps = [("srch vs fdp", "Proposed vs Original (FDP)"), ("srch vs base", "Proposed vs baseline"),
             ("srch vs st1", "Proposed vs fixed level 1"), ("srch vs st3", "Proposed vs fixed level 3"),
             ("srch vs st4", "Proposed vs fixed level 4"), ("srch vs st5", "Proposed vs fixed level 5"),
             ("fdp vs base", "Original vs baseline")]
    sets = [(s, t) for s, t in [("S41", "c4_w4 (jitter seeds 1-8)"), ("S42", "c4_w8 (jitter seeds 1-8)")]
            if any(r["set"] == s for r in rows)]
    mets = [("roi_ms", "ROI time difference (%)"), ("active_Mcyc", "active cycles difference (%)")]
    lim = 6.0
    fig, axes = plt.subplots(len(sets), 2, figsize=(10, 3.6 * len(sets) + 0.4), sharey=True, squeeze=False)
    for i, (sname, stitle) in enumerate(sets):
        for j, (m, xl) in enumerate(mets):
            ax = axes[i][j]
            ax.axvspan(-1, 1, color=GRID, alpha=0.6, lw=0)
            ax.axvline(0, color=INK2, lw=1)
            for k, (c, lab) in enumerate(comps):
                r = next((r for r in rows if r["set"] == sname and r["comparison"] == c and r["metric"] == m), None)
                if r is None:
                    continue
                y = len(comps) - 1 - k
                xs = [float(x) for x in r["per_seed"].split()]
                inside = [x for x in xs if abs(x) <= lim]
                ax.scatter(inside, [y] * len(inside), s=16, color=ORDINAL[0], zorder=2, linewidths=0)
                for sgn_ in (1, -1):
                    out = sorted(x for x in xs if sgn_ * x > lim)
                    if out:
                        e = sgn_ * lim
                        ax.scatter([e], [y], s=22, color=ORDINAL[0], marker=">" if sgn_ > 0 else "<", zorder=2)
                        ax.text(e, y - 0.34, ", ".join(f"{x:+.1f}" for x in out), fontsize=6.5, color=INK2,
                                ha="right" if sgn_ > 0 else "left")
                lo, hi, mu = float(r["ci_lo"]), float(r["ci_hi"]), float(r["mean_pct"])
                ax.plot([max(lo, -lim), min(hi, lim)], [y, y], color=ORDINAL[4], lw=2, zorder=3, solid_capstyle="round")
                if abs(mu) <= lim:
                    ax.scatter([mu], [y], s=36, color=ORDINAL[4], zorder=4, marker="D")
                ax.text(max(-lim + 1.2, min(lim - 1.2, mu)), y + 0.26, f"{mu:+.2f} [{lo:+.2f}, {hi:+.2f}]",
                        fontsize=7, color=INK, ha="center")
            ax.set_xlim(-lim, lim)
            ax.set_yticks(range(len(comps)))
            ax.set_yticklabels([lab for _, lab in reversed(comps)])
            ax.set_ylim(-0.6, len(comps) - 0.2)
            ax.set_xlabel(xl)
            ax.grid(axis="x", color=GRID, lw=0.6)
            ax.set_axisbelow(True)
            ax.set_title(f"fluidanimate {stitle}", loc="left")
    fig.suptitle("Paired jitter-seed comparisons, fluidanimate: dots = seeds, diamond = mean, bar = 95% t interval (clipped at +-6%), "
                 "grey band = +-1%", fontsize=9, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    save(fig, "fig_paired_fluid")


if __name__ == "__main__":
    fig_l2()
    fig_levels()
    fig_power_temp()
    fig_variability()
    fig_pollution()
    fig_paired()
    fig_workshare()
    fig_paired_fluid()

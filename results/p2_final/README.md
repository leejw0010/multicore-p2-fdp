# Problem 2 (FDP track): frozen results, data files and how to reproduce them

Engineering record only (data, versions, commands). Not report text.
Frozen: 2026-12-04; extended through 2026-12-11 (S22–S38: jitter repeats, c4_w8, ablations; see the table below).

## Configurations

| name in data | variant | gem5 patch | core parameter `p2L2Pf` |
|---|---|---|---|
| Baseline | `baseline` | none (stock gem5 v25.1.0.1) | stock stdlib hierarchy: StridePrefetcher degree 4 at L1D, L1I, L2 |
| Control | `l2_st3` | `problem2/pf/p2_fdp.diff` | `fdp:feedback=False,level=3` (L2 stream prefetcher fixed at level 3) |
| Original | `l2_fdp` | `problem2/pf/p2_fdp.diff` | `fdp` (Srinath+ HPCA 2007 feedback, Table 1/2 parameters) |
| Proposed | `l2_srch` | `problem2/pf/p2_fdp3.diff` | `fdp:controller=search` |
| Sensitivity | `l2_srch_h4`, `l2_srch_e0`, `l2_srch_i8000` | `p2_fdp3.diff` | `search_hold=4` / `search_eps=0.0` / `interval_evictions=8000` |
| Check | `l2_fdp_p3` | `p2_fdp3.diff` | `fdp` (Original settings on the Proposed binary) |
| Proposed v2 (S21) | `l2_bnd`, `l2_bnd_c10`, `l2_bnd_g99` | `p2_fdp4.diff` | `fdp:controller=bandit` (discounted UCB; `bandit_c=0.1` / `bandit_gamma=0.99`) |
| Variability (S22, S24) | `base_j*`, `l2_st3_j*`, `l2_fdp_j*`, `l2_srch_j*`, `l2_bnd_j*` (seeds 1-3) | `p2_fdp4.diff` | same as the parent config + `p2MemJitterPs: 2000`, `p2MemJitterSeed: k` (uniform 0-2 ns DRAM delay) |
| Attribution (S25) | `l2_st1_a`, `l2_st3_a`, `l2_st5_a`, `l2_fdp_a` | `p2_fdp5.diff` | as `l2_st1/3/5`, `l2_fdp`; adds stats `fdp.pollTrigger`, `fdp.pollExact`, `fdp.pollVictim` only |
| 8-wide (S23, S24) | baseline, l2_st3, l2_fdp, l2_srch, l2_bnd (+ `_j*` for baseline, l2_srch) | as above | `c4_w8`, freqmine and canneal (supplementary) |

Every variant except Baseline keeps the stock L1D/L1I stride prefetchers and replaces only the shared-L2 prefetcher.
Definitions: `problem1/configs/problem2.yaml` (experiment `fdp`).

Patch hashes (sha256), and the build tree `problem1/third_party/gem5-<first 12>` that `build.py` makes for each:
- `p2_fdp.diff` 75b8626f01527fb06124f871d1b33592ad39fc7493534a338a35d5de91826d7a
- `p2_fdp3.diff` d162fe87f93482ebcca1af042176a9e0ca7c57567f6a9fb9b70fe60f4fb0a0f1
Both apply cleanly to stock gem5 c8222cc6 (`git apply --check`, 2026-12-04). `p2_fdp3.diff` = `p2_fdp.diff` plus
the search controller and two pollution-filter options, all off by default.
Check (S20, 2026-12-05): `l2_fdp_p3` (Original settings on the `p2_fdp3.diff` binary) matches `l2_fdp` on canneal and
freqmine in every simulated stat; only host* lines and the fdp3-only `searchProbes`/`searchMoves` lines (all 0) differ.

Fixed setup: PARSEC 3.0 simsmall, ROI only, 4 cores, width 4 (c4_w4), private L1 + shared L2, DDR4, 3 GHz.
Atomic boot → ROI-start checkpoint → O3 restore (no KVM), same checkpoint for every variant. Re-running a run from
the same checkpoint reproduces stats.txt bit for bit. Tool versions: `results/VERSIONS.lock`.

## Files

| file | content |
|---|---|
| `main_matrix.csv` | 4 workloads × {Baseline, Control, Original, Proposed}: ROI time, instructions, active cycles, L2 miss and DRAM read PKI, power (total/dynamic/leakage/core/L2/MC/NoC), energy, EDP, peak and average temperature, % vs baseline, source run directory |
| `freqmine_l2.csv` | freqmine, every L2 configuration incl. sensitivity runs: L2 prefetches sent/useful, accuracy, late, pollution estimate, DRAM reads, interval residency per level |
| `controller_freqmine.csv` | FDP decisions (increment/decrement/noChange) and search probes (down/stay/up) per controller |
| `per_core.csv` | per-core instructions, active cycles (`numCycles`) and the raw `quiesceCycles` stat (unit/offset not re-verified; compare between configurations only) |
| `fig_freqmine_l2.png/.svg` | freqmine: ROI time and active cycles vs baseline, L2 demand-miss PKI per configuration |
| `fig_freqmine_levels.png/.svg` | freqmine: share of intervals spent at each aggressiveness level |
| `fig_power_temp.png/.svg` | 4 workloads × 5 configurations (incl. bandit): total power, energy and peak temperature vs baseline (own x-scale per panel) |
| `variability_runs.csv`, `variability_summary.csv` | freqmine c4_w4 (5 configs) and c4_w8 (baseline, l2_srch), n=4 each: per-run values; mean, sd, min, max; Welch t and df vs baseline and vs Original (`p2_variability.py`) |
| `busy_breakdown.csv` | per-core busy share of the ROI, committed instructions and IPC over busy cycles; critical core (`p2_busy.py`) |
| `pollution_attribution.csv` | FDP pollution estimate vs exact-match lower bound, trigger core and victim owner splits, levels 1/3/5 and FDP (`p2_pollattr.py`) |
| `fdp_table2_check.md` | Table 2 inputs at each fixed level on freqmine |
| `fig_variability.png/.svg` | every run's ROI time and busy core cycles, freqmine c4_w4 and c4_w8 |
| `fig_pollution.png/.svg` | FDP pollution estimate vs exact-match lower bound per level, with T_pollution |
| `paired_runs.csv`, `paired_summary.csv` | S36 (freqmine c4_w4, jitter seeds 1-15: baseline, fixed level 3, Original, Proposed), S37 (same at c4_w8, seeds 1-8), S38 (L1D stride degree 2, seeds 8-15): per-run raw values (ROI, active cycles, L1D-origin / core-data L2 misses, DRAM reads, chip power/energy, gem5 DRAM rank energy, chip+DRAM energy and EDP, peak temperature, core-1 busy share and mode) and paired per-seed differences with mean, sd and 95% t interval; `peak_c` is in degC, everything else in %. `status` column: `registered` or `exploratory`. Exploratory (post hoc, 2026-12-12, not pre-registered): `load_to_use_cycles` (O3 `lsq0.loadToUse` mean over committed loads, sample-weighted over cores; includes cache hits and kernel/spin loads) and `load_to_use_rw` (same with arm A's per-core means weighted by arm B's sample counts) (`p2_paired.py`) |
| `fig_paired.png/.svg` | S36/S37 paired ROI and chip+DRAM EDP differences: per-seed dots, mean, 95% t interval, ±1% band |
| `workshare_pairs.csv`, `workshare_corr.csv`, `fig_workshare.png/.svg` | per paired seed (S36, S37): ROI difference, total active-cycle difference, core-1 instruction-share difference; Pearson r and a two-variable least-squares fit per comparison (`p2_workshare.py`). Association only |
| `fig_paired_fluid.png/.svg` | fluidanimate paired jitter-seed comparisons, S41 c4_w4 seeds 1-8 (S42 c4_w8 panel appears once its rows are in `paired_summary.csv`): ROI and active cycles, per-seed dots, mean, 95% t interval; x clipped at ±6%, clipped seeds drawn at the edge with their value (fl_st3_j1 −43.5%, a scheduling outlier) |
| `final_summary.csv`, `final_summary.md` | one-page summary of the pre-registered paired comparisons (S36, S37 freqmine; S41, S42 fluidanimate): ROI, active cycles, chip+DRAM EDP, peak temperature difference, criterion and verdict (`p2_final_table.py`, reads `paired_summary.csv`) |
| `search_probe.csv` | every finished search run: probes, probe outcomes (down/stay/up), interval share per level, share of intervals spent off the incumbent level (bounds) (`p2_search_probe.py`) |
| `power_accounting.csv` | McPAT/HotSpot replay with L1D/L2 prefetch fills and probes added, plus gem5 DRAM energy (`p2_power_replay.py`) |
| `roi_audit.csv` | 4 workloads × {baseline, level 3, Original, Proposed} at c4_w4: ROI start/end markers, console ROI messages, instructions, active cycles, per-core busy share, controller intervals |

## Reproduce

```bash
cd ~/multicore/problem1
# one run (builds the patched gem5 tree on first use, ~1 h; creates the ROI checkpoint if missing)
HOST_UID=1001 HOST_GID=1002 COMPOSE_FILE=compose.yaml:compose.nokvm.yaml \
  docker compose run --rm -T simulator configs/problem2.yaml --no-report --only 'l2_srch/freqmine/c4_w4'
# all frozen runs: --only '<variant>/*/c4_w4' for baseline, l2_st3, l2_fdp, l2_srch; plus the three
#   l2_srch_* sensitivity variants and the other l2_* variants on freqmine
# cache state of every run:
HOST_UID=1001 HOST_GID=1002 COMPOSE_FILE=compose.yaml:compose.nokvm.yaml \
  docker compose run --rm -T simulator configs/problem2.yaml --list

cd ~/multicore
python3 problem2/scripts/p2_export.py                       # CSVs in results/p2_final
problem2/scripts/in_container.sh 'python3 ../problem2/scripts/p2_figures.py'   # figures (matplotlib in container)
python3 problem2/scripts/p2_matrix.py baseline l2_st3 l2_fdp l2_srch          # terminal table
python3 problem2/scripts/pf_stats.py --l2 freqmine baseline l2_st3 l2_fdp l2_srch
```

Host time per run (4 in parallel, 8 vCPU): blackscholes ~0.25 h, canneal ~1.2 h, freqmine ~4.5–5.5 h,
streamcluster ~4–10 h. Each command actually executed is in `logs/commands.log`, each run's output in
`problem1/out/runs/<variant>/<workload>/c4_w4/` (gem5 stats/config, McPAT, HotSpot, `host.json`, `result.json`), and
the guard ledger (pre/postflight per run) via `python3 problem1/src/gem5/guard.py problem1/out`.

## Caveats that apply to every number

- streamcluster: baseline sits in a long spin state (5.72 G instructions, one core nearly idle). Every L2 variant leaves
  it (1.68 G instructions, 289.897 ms). The −53% is therefore not a prefetcher effect.
- blackscholes: the ROI is 6.5 ms. L2 variants add ~3.8 ms of all-core idle (quiesce) time with unchanged active
  cycles (+0.01%), consistent with one 4 ms kernel tick (HZ=250 is an assumption, not checked).
- blackscholes and streamcluster never complete one 8192-eviction interval, so Control, Original and Proposed are
  identical there (stats diff 0 lines). Only freqmine (and canneal, which does not react) separates them.
- freqmine ROI time moves by about ±1% between configurations, beyond what active cycles explain. Read ROI time
  together with active cycles and L2 misses.
- McPAT counts L2 `Read*Req` accesses but not L2 prefetch fills (about 9% of L2 accesses on freqmine). L2 dynamic
  power is 0.036 W of ~24 W, so the effect on total power is below 0.02%. DRAM reads from prefetches are counted.
- Temperatures are HotSpot steady-state block peaks for the ROI-average power.
- Program output is not checked for any workload: the restore run stops at the ROI-end hook (WORKEND), so nothing the
  benchmark prints after the ROI is simulated. Every run has both ROI markers (`roi_audit.csv`). The console shows
  "[HOOKS] Entering ROI" for blackscholes, canneal and freqmine (from the checkpoint boot); streamcluster prints only
  "read 4096 points" before the ROI (buffered output).
- Paired comparisons (S36–S38) use only jittered seeds; the unjittered run (seed 0) is shown separately and can disagree
  (c4_w8 seed 0: Proposed +2.19% vs Original, opposite to the seed 1-8 mean).

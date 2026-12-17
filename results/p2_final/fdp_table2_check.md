# freqmine: FDP Table 2 inputs at each fixed level (data for the "where Original fails" example)

Engineering record, not report text. Source: `results/p2_final/freqmine_l2.csv` (whole-ROI averages, c4_w4).
Lateness = late / (useful + late), as in the patch. Thresholds from the paper (Table 2 / Sec. 4.3):
A_high 0.75, A_low 0.40, T_lateness 0.01, T_pollution 0.005.

| config | accuracy | lateness | pollution est. | Table 2 row | Table 2 decision | L2 demand miss PKI | ROI vs baseline |
|---|---|---|---|---|---|---|---|
| fixed level 2 | 0.297 | 0.702 | 0.561 | low accuracy, late, polluting | −1 | 1.424 | +1.33% |
| fixed level 3 | 0.591 | 0.399 | 0.556 | medium accuracy, polluting | −1 | 1.153 | −0.66% |
| fixed level 4 | 0.652 | 0.323 | 0.551 | medium accuracy, polluting | −1 | 1.124 | +1.26% |
| fixed level 5 | 0.543 | 0.429 | 0.522 | medium accuracy, polluting | −1 | 1.384 | +0.09% |
| Original FDP | 0.346 | 0.649 | 0.545 | (68% of intervals at level 1) | dec 302 / inc 104 / keep 0 | 1.400 | +0.70% |
| FDP, pollution off | 0.440 | 0.550 | 0.543 | (39% at level 1, 52% at level 5) | dec 180 / inc 217 / keep 12 | 1.352 | +0.39% |
| Proposed (search) | 0.591 | 0.392 | 0.551 | not used | probes 30 | 1.145 | −0.71% |

Observations, all from the table:
- The pollution estimate stays at 0.52–0.56 at every level, about 100× T_pollution, and barely changes with
  aggressiveness. It marks every level as polluting but cannot rank them.
- No level reaches A_high on average, so under Table 2 the average decision is −1 at every level. A +1 needs an
  interval with accuracy ≥ 0.75 and late prefetches. Original therefore sits at level 1 for 68% of intervals.
- The L2 demand miss PKI separates the levels (1.12–1.42) and ranks them the same way as active cycles. The search
  controller uses this signal and settles at levels 3–4 (77% of intervals).
- Turning the pollution input off (`l2_fdp_nopoll`) is not enough: accuracy below A_low and lateness above
  T_lateness still push the level down, and the controller then swings between level 1 and level 5.
- Caveat: these are whole-ROI averages. Per-interval values are not recorded (the patch has no per-interval trace).

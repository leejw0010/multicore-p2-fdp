# Controller storage estimate (engineering record, not report text, 2026-12-07)

Source: `problem1/third_party/gem5-pfdev/src/mem/cache/prefetch/feedback_stream.{hh,cc}` (p2_fdp6), defaults in Prefetcher.py
(interval 8192 evictions, filter 4096 bits, search_hold 8, search_warmup 1, search_eps 0.02, bandit gamma 0.97, c 0.05).
Counter widths are choices for the estimate: 16-bit counters for prefetch events, 20-bit counters for demand accesses and
misses within one interval, a 13-bit eviction counter for the 8192-eviction interval.
The stream table (64 entries) is common to all three controllers and is left out.

| part | Original FDP (Table 2) | Proposed: search | Proposed v2: bandit |
|---|---|---|---|
| pollution filter | 4096 bits | not needed | not needed |
| interval event counters | sent, used, late, pollution, demand: 5 x 16 | demand misses, accesses: 2 x 20 | same 2 x 20 |
| smoothed counters (Eq. 1) | 5 x 16 | none | none |
| interval length counter | 13 | 13 | 13 |
| level | 3 | 3 (current) + 3 (best) | 3 |
| controller state | none | 3 candidate costs x 16, candidate index 2, warm-up 1, hold counter 4 | 5 arms x (count 16 + reward sum 16), running mean 16, warm-up 1 |
| total (approx.) | about 4,270 bits | about 120 bits | about 230 bits |
| arithmetic per interval | 3 divisions (or ratio compares), threshold compares | 1 miss/access ratio (or cross-multiplied compare) and up to 3 compares | 5 multiplies by gamma, 1 division per arm mean, ln and sqrt (table lookup) |

Notes
- The search controller does not use accuracy, lateness or the pollution filter, so FDP's 4096-bit filter can be removed:
  about 35x less controller storage than FDP. The stats-only counters in the patch (pollTrigger, pollExact, pollTrue,
  accuracy and lateness counters) are for analysis and are not part of the proposed hardware.
- The miss-ratio comparison can avoid division: compare demand misses of equal-length intervals (fixed eviction count),
  or compare m1 * a2 against m2 * a1.
- The bandit needs real-valued discounting and a UCB term. A hardware version would use fixed point and lookup tables,
  as the MICRO 2023 Micro-Armed Bandit design does (see related-work check); our gem5 model uses double precision.

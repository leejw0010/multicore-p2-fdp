#!/bin/bash
# Runs the stream test under several L1D prefetcher specs in parallel (inside the simulator container).
# usage: run_pf.sh GEM5_BINARY OUTDIR SCALE NAME=SPEC [NAME=SPEC ...]
#   SPEC = L1DSPEC or L1DSPEC@L2SPEC (as for the p2L1DPf / p2L2Pf core params; empty = stock)
set -u
BIN=$1; OUT=$2; SCALE=$3; shift 3
T=$(cd "$(dirname "$0")" && pwd)
for spec in "$@"; do
  name=${spec%%=*}; pf=${spec#*=}; l1=${pf%%@*}; l2=; case $pf in *@*) l2=${pf#*@};; esac
  mkdir -p "$OUT/$name"
  ( "$BIN" -d "$OUT/$name" "$T/../iqtest/se_iq.py" "$T/stream" "$SCALE" "{\"p2L1DPf\": \"$l1\", \"p2L2Pf\": \"$l2\"}" \
      > "$OUT/$name/run.log" 2>&1; echo "exit=$?" >> "$OUT/$name/run.log" ) &
done
wait
for spec in "$@"; do
  name=${spec%%=*}
  printf '%-12s %s out=%s %s\n' "$name" "$(grep -E '^exit=' "$OUT/$name/run.log")" \
    "$(grep -E '^(seq_|two_|stride3|random|bursts)' "$OUT/$name/run.log" | md5sum | cut -c1-8)" "$(grep -E '^simTicks' "$OUT/$name/run.log")"
done

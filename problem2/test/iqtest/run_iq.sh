#!/bin/bash
# Runs mix under several IQ configurations in parallel (inside the simulator container).
# usage: run_iq.sh GEM5_BINARY OUTDIR SCALE NAME=JSON [NAME=JSON ...]
set -u
BIN=$1; OUT=$2; SCALE=$3; shift 3
T=$(cd "$(dirname "$0")" && pwd)
for spec in "$@"; do
  name=${spec%%=*}; json=${spec#*=}
  mkdir -p "$OUT/$name"
  ( "$BIN" -d "$OUT/$name" "$T/se_iq.py" "$T/mix" "$SCALE" "$json" \
      > "$OUT/$name/run.log" 2>&1; echo "exit=$?" >> "$OUT/$name/run.log" ) &
done
wait
for spec in "$@"; do
  name=${spec%%=*}
  echo "== $name: $(grep -E '^exit=' "$OUT/$name/run.log" | tr '\n' ' ')"
  grep -E '^(chase|multi|hist|arith) ' "$OUT/$name/run.log" | md5sum | cut -c1-12
  grep -E '^simTicks' "$OUT/$name/run.log"
done

#!/bin/bash
# Runs the SE spin unit test for several O3 settings in parallel (inside the simulator container).
# usage: run_unit.sh GEM5_BINARY OUTDIR NTHREADS
set -u
BIN=$1; OUT=$2; N=$3
T=$(dirname "$0")
declare -A CFG=(
  [none]='{}'
  [tpds06]='{"spinDetector": "tpds06"}'
  [counter]='{"spinDetector": "counter"}'
  [counter_observe]='{"spinDetector": "counter", "spinPark": false}'
)
for name in "${!CFG[@]}"; do
  mkdir -p "$OUT/$name"
  ( time "$BIN" -d "$OUT/$name" "$T/se_spin.py" "$T/spintest" "$N" "${CFG[$name]}" \
      > "$OUT/$name/run.log" 2>&1; echo "exit=$?" >> "$OUT/$name/run.log" ) &
done
wait

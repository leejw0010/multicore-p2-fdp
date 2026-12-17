#!/usr/bin/env bash
# Run the given run ids one container each, never exceeding MAX gem5 processes
# on the host (counting runs started by other pipelines, e.g. S2).
# Usage: fill_slots.sh TAG RUN_ID...   (run from anywhere)
# Per-run log: logs/runs/<TAG>_<run id with / -> _>.log ; status lines in logs/runs/<TAG>_queue.log
set -u
MAX=${MAX:-4}
TAG=$1; shift
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT/problem1"
Q="$ROOT/logs/runs/${TAG}_queue.log"
running() { pgrep -fc 'build/X86/gem5\.opt' || true; }
for id in "$@"; do
  # wait for a free slot; re-check after 60 s so a just-started run has spawned gem5
  until [ "$(running)" -lt "$MAX" ]; do sleep 60; done
  L="$ROOT/logs/runs/${TAG}_${id//\//_}.log"
  CMD="HOST_UID=1001 HOST_GID=1002 COMPOSE_FILE=compose.yaml:compose.nokvm.yaml docker compose run --rm simulator configs/problem2.yaml --no-report --only $id"
  echo "$(date -Is) [$TAG $id] (cwd problem1) $CMD" >> "$ROOT/logs/commands.log"
  echo "$(date -Is) start $id" >> "$Q"
  ( { date -Is; sg docker -c "$CMD"; rc=$?; echo "exit=$rc"; date -Is; } > "$L" 2>&1
    echo "$(date -Is) done $id exit=$(grep -o 'exit=[0-9]*' "$L" | tail -1 | cut -d= -f2)" >> "$Q" ) &
  sleep 90
done
wait
echo "$(date -Is) queue finished" >> "$Q"

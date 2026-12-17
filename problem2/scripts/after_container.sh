#!/usr/bin/env bash
# Wait until docker container $1 has exited, then run main.py with the remaining args
# in a fresh simulator container. Logs to $2. Usage: after_container.sh CID LOG MAIN_ARGS...
set -u
CID=$1; LOG=$2; shift 2
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
while sg docker -c "docker ps -q --no-trunc" | grep -q "^$CID"; do sleep 120; done
cd "$ROOT/problem1"
CMD="HOST_UID=1001 HOST_GID=1002 COMPOSE_FILE=compose.yaml:compose.nokvm.yaml docker compose run --rm simulator $*"
echo "$(date -Is) [after $CID] (cwd problem1) $CMD" >> "$ROOT/logs/commands.log"
{ date -Is; sg docker -c "$CMD"; echo "exit=$?"; date -Is; } > "$LOG" 2>&1

#!/usr/bin/env bash
# Run a shell command inside the simulator container (cwd /submission/problem1).
# Usage: problem2/scripts/in_container.sh '<command>'
cd "$(dirname "$0")/../../problem1" || exit 1
HOST_UID=$(id -u) HOST_GID=$(id -g) COMPOSE_FILE=compose.yaml:compose.nokvm.yaml \
  exec docker compose run --rm -T --entrypoint bash simulator -c "$1"

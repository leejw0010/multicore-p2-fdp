#!/usr/bin/env bash
# Prepare the gem5 worktree that problem1/src/gem5/build.py expects for a patch set,
# seeded with the object files of an already built tree so that scons only rebuilds
# what the patch touches (a full build takes over an hour on this VM).
# Run inside the simulator container, cwd /submission/problem1:
#   ../problem2/scripts/seed_variant_tree.sh SEED_TREE PATCH [PATCH ...]
# The tree name and stamp follow build.py: gem5-<sha256(patch bytes)[:12]>, .build-stamp = same key.
set -euo pipefail
seed=$1; shift
key=$(cat "$@" | sha256sum | cut -c1-12)
tree=third_party/gem5-$key
if [ ! -d "$tree" ]; then
  git -C third_party/gem5 worktree add -q --detach "../gem5-$key" HEAD
  for p in "$@"; do git -C "$tree" apply "$(realpath "$p")"; done
fi
if [ ! -d "$tree/build" ]; then cp -a "$seed/build" "$tree/build"; fi
if [ "$(cat "$tree/.build-stamp" 2>/dev/null)" != "$key" ]; then
  (cd "$tree" && scons build/X86/gem5.opt -j"$(nproc)" --ignore-style > build.log 2>&1) || { tail -30 "$tree/build.log"; exit 1; }
  printf %s "$key" > "$tree/.build-stamp"
fi
echo "$tree/build/X86/gem5.opt"

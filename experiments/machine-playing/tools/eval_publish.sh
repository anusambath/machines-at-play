#!/usr/bin/env bash
# Copy the eval results table ($MP_RUNS/eval/results.*) into reports/machine-playing/.
# Commit it yourself afterwards.
set -e
source "$(dirname "${BASH_SOURCE[0]}")/../../../lib/env.sh"
dst="$MAP_REPO/reports/machine-playing"
mkdir -p "$dst"
for f in results.md results.csv results.json; do
  cp "$MP_RUNS/eval/$f" "$dst/$f"
  cmp "$MP_RUNS/eval/$f" "$dst/$f" && echo "copied $f"
done
git -C "$MAP_REPO" status --short -- reports/machine-playing

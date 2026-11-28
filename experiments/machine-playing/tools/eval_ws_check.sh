#!/usr/bin/env bash
# Show which starting workspace each eval run used.
source "$(dirname "${BASH_SOURCE[0]}")/../../../lib/env.sh"
cd "$MP_RUNS/eval" || exit 1
for m in */task_*/meta.json; do
  printf '%s: ' "${m%/meta.json}"
  grep -o '"[a-z_]*workspace[a-z_]*": *"[^"]*"' "$m" | tr '\n' ' '; echo
done

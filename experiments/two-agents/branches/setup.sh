#!/bin/bash
# One-time setup for the branch sessions (10.2 Orin, 10.3 Sable, 10.4 Sable on GPT-5.5). Safe to re-run.
# Builds $DUO_RUNS_ROOT/worlds/world-run and world-branch (3 players, newcomer spawns at (0, -35))
# from the repo world; see world/build.sh.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$HERE/../world/build.sh" "$@"
echo "branch 10.4 also needs the LiteLLM proxy once: $HERE/proxy.sh install"

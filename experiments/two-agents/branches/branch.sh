#!/bin/bash
# Start a branch session detached (like duo.sh does), or show its status.
#   branch.sh run 10.2-orin [--test --seconds 240 --warn-before 60]
#   branch.sh status
# Runs live under $DUO_RUNS_ROOT (test-runs/, runs-branches/).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/../../lib/env.sh"
R="$DUO_RUNS_ROOT"
mkdir -p "$R"
cd "$R"
PY="$MAP_PYTHON"
case "${1:-}" in
  run)
    shift
    mkdir -p runs-branches
    log="runs-branches/branch-$1-$(date -u +%Y%m%dT%H%M%SZ).log"
    setsid nohup "$PY" -u "$ROOT/branches/branch.py" run "$@" >"$log" 2>&1 </dev/null &
    pid=$!
    disown || true
    sleep 3
    if kill -0 "$pid" 2>/dev/null; then echo "started pid $pid log $R/$log"; else echo "exited early:"; cat "$log"; exit 1; fi
    ;;
  run-both)
    # 10.2-orin, then 10.3-sable, one after the other in one detached process.
    mkdir -p runs-branches
    log="runs-branches/both-$(date -u +%Y%m%dT%H%M%SZ).log"
    setsid nohup bash -c "'$PY' -u '$ROOT/branches/branch.py' run 10.2-orin && '$PY' -u '$ROOT/branches/branch.py' run 10.3-sable" >"$log" 2>&1 </dev/null &
    pid=$!
    disown || true
    sleep 3
    if kill -0 "$pid" 2>/dev/null; then echo "started pid $pid log $R/$log"; else echo "exited early:"; cat "$log"; exit 1; fi
    ;;
  status)
    for m in test-runs/branch*/meta.json runs-branches/*/meta.json; do
      [[ -f "$m" ]] || continue
      python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); print(sys.argv[1], m.get("state"), "ends", m.get("deadline"), m.get("spectator_url") or "", m.get("error") or "")' "$m"
    done
    tail -n 5 runs-branches/*.log 2>/dev/null || true
    ;;
  *) echo "usage: $0 run BRANCH [args] | status" >&2; exit 2 ;;
esac

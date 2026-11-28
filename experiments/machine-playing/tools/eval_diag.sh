#!/usr/bin/env bash
# Read-only diagnostics for the eval schedule.
source "$(dirname "${BASH_SOURCE[0]}")/../../../lib/env.sh"
cd "$MP_RUNS/eval" || exit 1
date -u; uptime
for r in "$@"; do echo "== $r/runner.log"; tail -n 8 "$r/runner.log"; done
echo "== processes"
ps -eo pid,etimes,args --sort=etimes | grep -E 'run_session|run_schedule|clawblox run|claude ' | grep -v grep | cut -c1-170

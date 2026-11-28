#!/usr/bin/env bash
# Waits for the current schedule (sessions 1-3) to exit, then starts sessions 4-6 with the
# 5-minute warning. Sessions already done are skipped; memory carries over from session 3.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
D="$DUO_HOME"
R="$DUO_RUNS_ROOT/runs"
log=$R/continue.log
pid=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pid"])' "$R/schedule.json")
echo "$(date -u +%T) waiting for schedule pid $pid" >> "$log"
while kill -0 "$pid" 2>/dev/null; do sleep 10; done
state=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("state"))' "$R/session_03/meta.json")
echo "$(date -u +%T) schedule exited; session 3 state: $state" >> "$log"
if [[ "$state" != done ]]; then echo "session 3 is not done; not continuing" >> "$log"; exit 1; fi
sleep 5
"$D/duo.sh" run --sessions 6 --warn-from 4 >> "$log" 2>&1
echo "$(date -u +%T) started sessions 4-6" >> "$log"

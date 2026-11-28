#!/usr/bin/env bash
# Runs the test schedule in the foreground for a few seconds to show start-up errors.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
cd "$DUO_HOME"
timeout -s INT 15 "$MAP_PYTHON" -u -X faulthandler duo.py test --sessions 3 --duration 120 --thinking-from 3 --port "${1:-8081}" > /tmp/duo-fg.log 2>&1
echo "exit=$?"
tail -40 /tmp/duo-fg.log
ls "$DUO_RUNS_ROOT/test-runs/" | grep -E 'autotag|session_03' || true

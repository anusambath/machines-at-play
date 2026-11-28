#!/usr/bin/env bash
# Start a 150 s two-agent test (test-runs/session_02) on a spare world port, with the
# end-of-session warning 60 s before the end. Runs in the background; doesn't touch the real run.
set -e
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
D="$DUO_HOME"
"$MAP_PYTHON" -m py_compile "$D/duo.py" "$D/dashboard.py" "$D/autotag.py"
"$D/duo.sh" dashboard > /dev/null
"$D/duo.sh" test --sessions 2 --duration 150 --warn-from 2 --warn-before 60 --port "${1:-8081}"

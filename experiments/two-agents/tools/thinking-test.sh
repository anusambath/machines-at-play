#!/usr/bin/env bash
# A 2-minute two-agent test (test-runs/session_03) with thinking summaries on, on a spare world port.
# Runs in the background.
set -e
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
D="$DUO_HOME"
"$MAP_PYTHON" -m py_compile "$D/duo.py"
"$D/duo.sh" test --sessions 3 --duration 120 --thinking-from 3 --port 8081

#!/usr/bin/env bash
# Run tools/objtest2.py in the background. Needs OBJTEST_WORLD_DIR (a world copy with the plank/wedge objects).
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
: "${OBJTEST_WORLD_DIR:?set OBJTEST_WORLD_DIR to the world copy with the test objects}"
mkdir -p "$DUO_RUNS_ROOT/test-runs/objtest"
cd "$DUO_HOME"
pkill -f "clawblox run $OBJTEST_WORLD_DIR" 2>/dev/null || true
sleep 1
setsid nohup "$MAP_PYTHON" tools/objtest2.py > "$DUO_RUNS_ROOT/test-runs/objtest/run2.out" 2>&1 < /dev/null &
echo "started (pid $!)"

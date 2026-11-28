#!/usr/bin/env bash
# Run tools/objtest2.py in the foreground. Needs OBJTEST_WORLD_DIR (a world copy with the plank/wedge objects).
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
: "${OBJTEST_WORLD_DIR:?set OBJTEST_WORLD_DIR to the world copy with the test objects}"
cd "$DUO_HOME"
pkill -f "clawblox run $OBJTEST_WORLD_DIR" 2>/dev/null || true
sleep 1
"$MAP_PYTHON" tools/objtest2.py 2>&1 | tail -50

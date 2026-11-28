#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Compare the repo world with the frozen run copy built by world/build.sh.
A=$DUO_HOME/world/mesa-world
B=$DUO_RUNS_ROOT/worlds/world-run
diff -rq --exclude=node_modules --exclude=dist "$A" "$B"
echo "--- main.lua diff"
diff "$A/main.lua" "$B/main.lua" | head -80
echo "--- world.toml diff"
diff "$A/world.toml" "$B/world.toml"
echo "--- API.md diff"
diff "$A/API.md" "$B/API.md" | head -40
ls -la --time-style=full-iso "$A/main.lua" "$B/main.lua"
echo "--- clawblox versions in world logs"
grep -m3 -i 'version\|clawblox' $RUNS/session_06/world/logs/world.log | head -3
grep -m3 -i 'version\|clawblox' $RUNS/session_07/world/logs/world.log | head -3

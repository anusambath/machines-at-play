#!/usr/bin/env bash
# Check the experiment folder works on its own: imports, paths, prompt, a recording, the dashboard.
set -u
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
D="$DUO_HOME"
cd "$D"
PY="$MAP_PYTHON"
P="$DUO_DASHBOARD_PORT"
echo "== python: $PY"
"$PY" -m py_compile duo.py autotag.py dashboard.py && echo "compile ok"
"$PY" - <<'EOF'
import sys
sys.argv = ["x"]
sys.path.insert(0, ".")
import duo, autotag
print("duo lib:", duo.LIB)
print("autotag lib:", autotag.LIB)
print("run world:", duo.RUN_WORLD_DIR, duo.RUN_WORLD_DIR.joinpath("world.toml").exists())
print("replay world:", duo.WORLD_DIR, duo.WORLD_DIR.joinpath("renderer/dist/renderer.bundle.js").exists())
print("prompt template:", duo.mp.TEMPLATE, duo.mp.TEMPLATE.exists())
print("initial workspace:", duo.mp.INITIAL_WORKSPACE, sorted(p.name for p in duo.mp.INITIAL_WORKSPACE.iterdir()))
print("clawblox-run wrapper:", duo.CLAWBLOX_RUN_WRAPPER, duo.CLAWBLOX_RUN_WRAPPER.exists())
p = duo.system_prompt("eko", "/workspace", "http://localhost:8080", "T", warn=True)
print("prompt builds:", "Another being, Nova" in p and "Island notice" in p)
s = autotag.Session(duo.RUNS_ROOT / "runs" / "session_06")
print("recording reads:", len(s.samples), "checkpoints,", len(s.chat), "chat,", len(s.notices), "notice")
EOF
./duo.sh dashboard > /dev/null
sleep 1
echo "== dashboard runs on: $(ps -eo args | grep "[d]ashboard.py --port $P" | cut -d' ' -f1)"
curl -s -m 20 "localhost:$P/api/sessions" | python3 -c 'import json,sys; print("sessions:", [s["state"] for s in json.load(sys.stdin)["sessions"]])'
curl -s -m 150 "localhost:$P/api/session/6/replay"; echo
echo "== replay of session 6 uses: $(ps -eo args | grep '[c]lawblox replay .*session_06' | grep -o -- '--world-dir [^ ]*')"
du -sh "$DUO_RUNS_ROOT" | cut -f1

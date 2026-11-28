#!/usr/bin/env bash
# Entry point for the machine-playing replication. Run from anywhere inside WSL:
#   experiments/machine-playing/mp.sh <command> [options]
#
#   setup                     create the repo .venv (Python 3.10, requirements.txt)
#   check-bedrock [MODEL]     one tiny Claude Code call on Bedrock (or --list profiles)
#   smoke [--duration S] [--agents eko]   one agent, one short session (background)
#         smoke/play/eval also take --dry-run (no Claude Code; needs MP_RUNS=<test dir>)
#   play  [--duration S] [--sessions N] [--agents eko,nova]   2 agents x 4 x 30 min (background)
#   eval  [--duration S] [--tasks 1,2,3,4] [--conditions played,noplay] [--agents eko,nova]
#   status                    show sessions and anything still running
#   stop                      stop every schedule, agent and world started by these scripts
#   index                     regenerate the index HTML
#   score                     score eval recordings, write $MP_RUNS/eval/results.{md,csv,json}
#   check [SESSION_DIR]       smoke-test checks for a session (default: newest smoke run)
#
# Config comes from the repo .env (see config.example.env): MP_RUNS, MP_WORLD_DIR, MP_MODEL, ...
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$ROOT/../../lib/env.sh"
PY="$MAP_PYTHON"
cd "$ROOT"
RUNS="$MP_RUNS"   # set MP_RUNS in the environment for a separate --dry-run dir

running_schedules() {
  for f in "$RUNS"/*/schedule.json; do
    [[ -f "$f" ]] || continue
    pid=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pid"])' "$f")
    if kill -0 "$pid" 2>/dev/null; then echo "$f $pid"; fi
  done
}

start_bg() {
  local phase=$1; shift
  if [[ -n "$(running_schedules)" ]]; then
    echo "A schedule is already running (ports would clash):"; running_schedules; exit 1
  fi
  mkdir -p "$RUNS/$phase"
  local log="$RUNS/$phase/schedule-$(date -u +%Y%m%dT%H%M%SZ).log"
  setsid nohup "$PY" scripts/run_schedule.py "$phase" "$@" >"$log" 2>&1 </dev/null &
  local pid=$!
  sleep 3   # let the schedule write schedule.json (or fail on bad arguments)
  if ! kill -0 "$pid" 2>/dev/null; then echo "schedule exited early:"; cat "$log"; exit 1; fi
  echo "started $phase schedule (pid $pid)"
  echo "log:   $log"
  echo "index: $RUNS/index.html"
}

cmd="${1:-help}"; shift || true
case "$cmd" in
  setup)
    command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh
    [[ -x "$MAP_REPO/.venv/bin/python" ]] || uv venv --python 3.10 "$MAP_REPO/.venv"
    uv pip install --python "$MAP_REPO/.venv/bin/python" -r "$MAP_REPO/requirements.txt"
    chmod +x mp.sh bin/clawblox-run scripts/*.sh scripts/*.py
    ;;
  check-bedrock) exec bash scripts/check_bedrock.sh "$@" ;;
  smoke|play|eval) start_bg "$cmd" "$@" ;;
  status)
    echo "== schedules running"; running_schedules || true
    echo "== sessions"
    "$PY" - <<'EOF'
import json, os, pathlib
for p in sorted(pathlib.Path(os.environ["MP_RUNS"], "status").glob("*/*.json")):
    s = json.loads(p.read_text())
    print(f"{s.get('run_id',''):34} {s.get('state',''):13} port {s.get('port','')}  ends {s.get('deadline') or '-'}  {s.get('spectator_url') or ''}")
EOF
    echo "== live world/agent tmux servers"
    for d in /tmp/cbx/*/; do
      [[ -d "$d" ]] && TMUX_TMPDIR="$d" tmux ls 2>/dev/null | sed "s|^|$(basename "$d"): |" || true
    done
    ;;
  stop)
    while read -r f pid; do
      [[ -n "${pid:-}" ]] || continue
      pgid=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pgid"])' "$f")
      echo "stopping schedule $f (pgid $pgid)"; kill -TERM -- "-$pgid" 2>/dev/null || true
    done < <(running_schedules)
    for i in $(seq 1 90); do [[ -z "$(running_schedules)" ]] && break; sleep 2; done
    for d in /tmp/cbx/*/; do [[ -d "$d" ]] && TMUX_TMPDIR="$d" tmux kill-server 2>/dev/null || true; done
    pkill -TERM -f "$RUNS/.*/agent/" 2>/dev/null || true
    sleep 2; pkill -KILL -f "$RUNS/.*/agent/" 2>/dev/null || true
    [[ -n "$MP_WORLD_DIR" ]] && { pkill -TERM -f "clawblox run $MP_WORLD_DIR --port 808[01] " 2>/dev/null || true; }
    "$PY" scripts/make_index.py >/dev/null || true
    echo "stopped"; running_schedules || true
    ;;
  index) exec "$PY" scripts/make_index.py ;;
  score) exec "$PY" scripts/score_evals.py "$@" ;;
  check) exec "$PY" scripts/check_run.py "$@" ;;
  *) sed -n '2,20p' "$0" ;;
esac

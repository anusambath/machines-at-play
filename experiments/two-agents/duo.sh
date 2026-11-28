#!/usr/bin/env bash
# Two-agent experiment entry point (run inside WSL):
#   duo.sh test [--duration S]      one short test session ($DUO_RUNS_ROOT/test-runs), in the background
#   duo.sh run  [--sessions N] [--duration S]   the real schedule ($DUO_RUNS_ROOT/runs), in the background
#   duo.sh status                   schedule state and sessions
#   duo.sh stop                     stop the schedule, both agents and the world
#   duo.sh index [--test]           rebuild the index
#   duo.sh replays start|stop|status [--test]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$ROOT/../../lib/env.sh"
PY="$MAP_PYTHON"
R="$DUO_RUNS_ROOT"
mkdir -p "$R"
cd "$ROOT"

running() {
  for f in "$R"/runs/schedule.json "$R"/test-runs/schedule.json; do
    [[ -f "$f" ]] || continue
    pid=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pid"])' "$f")
    kill -0 "$pid" 2>/dev/null && echo "$f $pid"
  done
  return 0
}

cmd="${1:-help}"; shift || true
case "$cmd" in
  run|test)
    dir0=$([[ $cmd == test ]] && echo test-runs || echo runs)
    if running | grep -q "/$dir0/schedule.json"; then echo "already running:"; running; exit 1; fi
    port="$DUO_WORLD_PORT"; prev=""; for a in "$@"; do [[ "$prev" == --port ]] && port="$a"; prev="$a"; done
    if ss -ltn | grep -q ":$port "; then echo "port $port is in use; stop whatever is on it first"; exit 1; fi
    dir="$R/$dir0"; mkdir -p "$dir"
    log="$dir/schedule-$(date -u +%Y%m%dT%H%M%SZ).log"
    setsid nohup "$PY" duo.py "$cmd" "$@" >"$log" 2>&1 </dev/null &
    sleep 3
    kill -0 $! 2>/dev/null || { echo "exited early:"; cat "$log"; exit 1; }
    echo "started $cmd (pid $!), log $log"
    echo "index: $dir/site/index.html"
    ;;
  status)
    echo "== schedule"; running
    for d in runs test-runs; do
      for m in "$R/$d"/session_*/meta.json; do
        [[ -f "$m" ]] || continue
        python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); print(sys.argv[1].split("/")[-3], sys.argv[1].split("/")[-2], m.get("state"), "ends", m.get("deadline"), m.get("spectator_url") or "", m.get("error") or "")' "$m"
      done
    done
    ;;
  stop)
    while read -r f pid; do
      [[ -n "${pid:-}" ]] || continue
      pgid=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pgid"])' "$f")
      echo "stopping $f (pgid $pgid)"; kill -TERM -- "-$pgid" 2>/dev/null || true
    done < <(running)
    for _ in $(seq 1 60); do [[ -z "$(running)" ]] && break; sleep 2; done
    running
    echo "stopped"
    ;;
  dashboard)
    # duo.sh dashboard [start|stop]   live + replay dashboard on :$DUO_DASHBOARD_PORT (runs/)
    #                                 and :$DUO_DASHBOARD_TEST_PORT (test-runs/)
    pkill -f "$ROOT/dashboard.py" 2>/dev/null || true
    if [[ "${1:-start}" == stop ]]; then echo "dashboard stopped"; exit 0; fi
    mkdir -p "$R/runs" "$R/test-runs"
    setsid nohup "$PY" "$ROOT/dashboard.py" --port "$DUO_DASHBOARD_PORT" >"$R/runs/dashboard.log" 2>&1 </dev/null &
    setsid nohup "$PY" "$ROOT/dashboard.py" --port "$DUO_DASHBOARD_TEST_PORT" --test >"$R/test-runs/dashboard.log" 2>&1 </dev/null &
    sleep 2
    cat "$R/runs/dashboard.log" "$R/test-runs/dashboard.log"
    ;;
  autotag)
    # duo.sh autotag session N [--test] [--rules-only|--model-only]   |   duo.sh autotag watch [--test]
    if [[ "${1:-}" == watch ]]; then
      pkill -f "$ROOT/autotag.py watch" 2>/dev/null || true
      mkdir -p "$R/runs"
      setsid nohup "$PY" -u "$ROOT/autotag.py" "$@" >"$R/runs/autotag-watch.log" 2>&1 </dev/null &
      echo "autotag watcher started (pid $!), log $R/runs/autotag-watch.log"
    else
      exec "$PY" "$ROOT/autotag.py" "$@"
    fi
    ;;
  index) exec "$PY" duo.py index "$@" ;;
  replays) exec "$PY" duo.py replays "$@" ;;
  *) sed -n '2,9p' "$0" ;;
esac

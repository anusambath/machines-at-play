#!/usr/bin/env bash
# Serves the finished play sessions as replays (one clawblox replay server per
# session) and writes replays.html with a link to each.
#   replays.sh start [agent session]   start all (or one) replay servers
#   replays.sh stop                    stop all replay servers
#   replays.sh status                  show which replay servers respond
# Ports: eko session N -> 9100+N, nova session N -> 9200+N (8080/8081 stay free for live worlds).
set -u
source "$(dirname "${BASH_SOURCE[0]}")/../../../lib/env.sh"
RUNS="$MP_RUNS"
LOGS="$RUNS/replay-logs"
WORLD="$MP_WORLD_DIR"
WIN_COPY="${MP_WINDOWS_COPY_DIR:+$MP_WINDOWS_COPY_DIR/replays.html}"
mkdir -p "$LOGS"

port_for() { case "$1" in eko) echo $((9100 + 10#$2));; nova) echo $((9200 + 10#$2));; esac; }

start_one() {
  local agent=$1 n=$2 dir port
  dir="$RUNS/play/$agent/session_$n"
  port=$(port_for "$agent" "$n")
  [ -f "$dir/recording.clawrec" ] || { echo "missing $dir/recording.clawrec"; return 1; }
  if curl -fs "http://localhost:$port/replay/info" >/dev/null 2>&1; then echo "$agent s$n already on $port"; return 0; fi
  local args=(replay "$dir/recording.clawrec" --port "$port" --world-dir "$WORLD")
  [ -f "$dir/session.jsonl" ] && args+=(--agent "$dir/session.jsonl")
  setsid nohup clawblox "${args[@]}" >"$LOGS/$agent-s$n.log" 2>&1 < /dev/null &
  echo $! >"$LOGS/$agent-s$n.pid"
  echo "$agent s$n -> http://localhost:$port/ (pid $!)"
  # Wait until it answers before starting the next one (they share the world's renderer build).
  for _ in $(seq 1 30); do curl -fs "http://localhost:$port/replay/info" >/dev/null 2>&1 && break; sleep 1; done
}

write_index() {
  local out="$RUNS/replays.html"
  {
    echo '<!doctype html><meta charset="utf-8"><title>Machine playing - replays</title>'
    echo '<style>body{font-family:system-ui;margin:2rem}td,th{padding:.4rem .8rem;text-align:left}</style>'
    echo '<h1>Play session replays</h1><p>Each link is a replay server started by <code>replays.sh start</code>. Use the agent-messages button (bottom left) to see the transcript.</p>'
    echo '<table><tr><th>Session</th><th>Eko</th><th>Nova</th></tr>'
    for n in 01 02 03 04; do
      echo "<tr><td>session_$n</td>"
      for a in eko nova; do
        p=$(port_for "$a" "$n")
        echo "<td><a href=\"http://localhost:$p/\" target=\"_blank\">replay ($p)</a></td>"
      done
      echo '</tr>'
    done
    echo '</table>'
  } >"$out"
  [ -n "$WIN_COPY" ] && cp "$out" "$WIN_COPY" 2>/dev/null && echo "index: $WIN_COPY"
  echo "index: $out"
}

status() {
  for a in eko nova; do for n in 01 02 03 04; do
    p=$(port_for "$a" "$n")
    if curl -fs "http://localhost:$p/replay/info" >/dev/null 2>&1; then
      c=$(curl -fs "http://localhost:$p/replay/agent" | python3 -c 'import json,sys
d=json.load(sys.stdin); m=d.get("messages") if isinstance(d,dict) else d; print(len(m or []))' 2>/dev/null)
      echo "$a s$n port $p: up, agent messages=${c:-?}"
    else
      echo "$a s$n port $p: down"; tail -3 "$LOGS/$a-s$n.log" 2>/dev/null | sed 's/^/    /'
    fi
  done; done
}

case "${1:-start}" in
  start)
    if [ $# -ge 3 ]; then start_one "$2" "$3"; else
      for a in eko nova; do for n in 01 02 03 04; do start_one "$a" "$n"; done; done
    fi
    write_index ;;
  stop)
    for f in "$LOGS"/*.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; rm -f "$f"; done; echo stopped ;;
  status) status ;;
esac

#!/bin/bash
# Replay servers for branch sessions (uses $DUO_RUNS_ROOT/worlds/world-branch, so 3 players and the
# newcomer colours show).
#   replay.sh start | stop | status
# Ports come from DUO_BRANCH_REPLAY_PORTS (default 10.2-orin=9712,10.3-sable=9713,10.4-sable-gpt=9714).
# The live world keeps $DUO_WORLD_PORT.
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
R="$DUO_RUNS_ROOT"
declare -A PORTS=()
IFS=',' read -ra _pairs <<<"$DUO_BRANCH_REPLAY_PORTS"
for _kv in "${_pairs[@]}"; do [[ "$_kv" == *=* ]] && PORTS["${_kv%%=*}"]="${_kv#*=}"; done
mkdir -p "$R/runs-branches/replay-logs"
case "${1:-}" in
  start)
    for b in "${!PORTS[@]}"; do
      rec="$R/runs-branches/$b/recording.clawrec"; p=${PORTS[$b]}
      [[ -f "$rec" ]] || continue
      if curl -s -m 2 -o /dev/null "http://127.0.0.1:$p/"; then echo "$b: already up on $p"; continue; fi
      setsid nohup clawblox replay "$rec" --port "$p" --world-dir "$R/worlds/world-branch" \
        >"$R/runs-branches/replay-logs/$b.log" 2>&1 </dev/null &
      echo $! > "$R/runs-branches/replay-logs/$b.pid"
    done
    # Loading a recording takes ~25 s; wait up to 60 s for every started port.
    for _ in $(seq 1 30); do
      all=1
      for b in "${!PORTS[@]}"; do
        [[ -f "$R/runs-branches/$b/recording.clawrec" ]] || continue
        curl -s -m 2 -o /dev/null "http://127.0.0.1:${PORTS[$b]}/" || { all=0; break; }
      done
      (( all )) && break
      sleep 2
    done
    "$0" status
    ;;
  stop)
    for f in "$R"/runs-branches/replay-logs/*.pid; do [[ -f "$f" ]] && kill "$(cat "$f")" 2>/dev/null; rm -f "$f"; done
    echo stopped
    ;;
  status)
    for b in "${!PORTS[@]}"; do
      p=${PORTS[$b]}; log="$R/runs-branches/replay-logs/$b.log"
      url=$(grep -oE 'http://[^ ]+' "$log" 2>/dev/null | tail -1)
      if curl -s -m 2 -o /dev/null "http://127.0.0.1:$p/"; then echo "$b: up  ${url:-http://localhost:$p/}"; else echo "$b: down (port $p)"; fi
    done
    ;;
  *) echo "usage: $0 start|stop|status" >&2; exit 2 ;;
esac

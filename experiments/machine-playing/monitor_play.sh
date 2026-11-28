#!/usr/bin/env bash
# Per-session play-run check: agents acting, index regenerated with current tokens, spectator links answer.
# Usage: monitor_play.sh <session_number e.g. 01>
set -u
S="${1:?session number like 01}"
source "$(dirname "${BASH_SOURCE[0]}")/../../lib/env.sh"
ROOT="$MP_HOME"
RUNS="$MP_RUNS"
LOG="$RUNS/play_monitor.log"
WIN_INDEX="${MP_WINDOWS_COPY_DIR:+$MP_WINDOWS_COPY_DIR/index.html}"
WIN_CURL="/mnt/c/Windows/System32/curl.exe"
mkdir -p "$RUNS"
{
echo "=== $(date -u +%FT%TZ) check session_$S"
for a in eko nova; do
  d="$RUNS/play/$a/session_$S"
  if [ ! -f "$d/meta.json" ]; then echo "[$a] FAIL no meta.json in $d"; continue; fi
  read -r state url port < <(python3 -c 'import json,sys;m=json.load(open(sys.argv[1]));print(m.get("state"),m.get("spectator_url"),m.get("port"))' "$d/meta.json")
  echo "[$a] state=$state port=$port url=$url"
  tr=$(find "$d/agent/sandbox-home/.claude/projects" -name '*.jsonl' 2>/dev/null | head -1)
  if [ -z "$tr" ] && [ -f "$d/session.jsonl" ]; then tr="$d/session.jsonl"; fi
  if [ -n "$tr" ]; then
    asst=$(grep -c '"type":"assistant"' "$tr"); tools=$(grep -o '"type":"tool_use"' "$tr" | wc -l)
    worldcalls=$(grep -oE 'X-Session|/input|/observe|localhost:'"$port"'|http://world' "$tr" | wc -l)
    echo "[$a] transcript=$tr assistant_rows=$asst tool_uses=$tools world_api_mentions=$worldcalls"
  else echo "[$a] WARN no transcript found"; fi
  rec=$(ls "$d"/world/recordings/*.clawrec "$d"/recording.clawrec 2>/dev/null | head -1)
  [ -n "$rec" ] && echo "[$a] recording=$rec bytes(+wal)=$(cat "$rec"* 2>/dev/null | wc -c)"
  wl="$d/world/logs/world.log"; [ -f "$wl" ] || wl="$d/world.log"
  [ -f "$wl" ] && echo "[$a] world.log join/input lines: $(grep -ciE 'join|input|connect' "$wl")"
  tok="${url##*spectator_token=}"
  for f in "$RUNS/index.html" ${WIN_INDEX:+"$WIN_INDEX"}; do
    if grep -q "$tok" "$f" 2>/dev/null; then echo "[$a] index has current token: $f"; else echo "[$a] FAIL index missing token: $f"; fi
  done
  if [ "$state" = "running" ]; then
    wsl_code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$url")
    win_code=$("$WIN_CURL" -s -o NUL -w '%{http_code}' --max-time 10 "$url" 2>/dev/null)
    echo "[$a] spectator link HTTP: wsl=$wsl_code windows=$win_code"
  fi
done
} | tee -a "$LOG"

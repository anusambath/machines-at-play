#!/usr/bin/env bash
# Read-only progress check of the eval schedule.
source "$(dirname "${BASH_SOURCE[0]}")/../../../lib/env.sh"
cd "$MP_RUNS/eval" || exit 1
date -u
log=$(ls -t schedule-*.log | head -1)
echo "== $log (tail)"; tail -n 12 "$log"
echo "== running sessions"
for d in */task_*; do
  [ -d "$d/agent" ] || continue
  st=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("state","?"))' "../status/eval/eval-${d%%/*}-t${d##*_}.json" 2>/dev/null)
  t=$(find "$d" -path '*projects*' -name '*.jsonl' 2>/dev/null | head -1)
  [ -f "$d/session.jsonl" ] && t="$d/session.jsonl"
  rows=0; errs=0
  if [ -n "$t" ]; then rows=$(wc -l < "$t"); errs=$(grep -c 'isApiErrorMessage":true' "$t"); fi
  echo "$d state=$st rows=$rows api_errors=$errs"
done
echo "== tmux servers"; ls /tmp/cbx 2>/dev/null
echo "== index tokens"; grep -o 'spectator_token=[0-9a-f-]*' "$MP_RUNS/index.html" | sort -u | tail -n 4
[ -n "$MP_WINDOWS_COPY_DIR" ] && cmp -s "$MP_RUNS/index.html" "$MP_WINDOWS_COPY_DIR/index.html" && echo "windows index identical"

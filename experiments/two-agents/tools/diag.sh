#!/usr/bin/env bash
# Where is the schedule? Process list, schedule.json, session meta summaries.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
D="$DUO_RUNS_ROOT/${1:-runs}"
date -u +"now %T UTC"
cat "$D/schedule.json"; echo
ps -eo pid,etime,stat,args | grep -E 'duo.py|clawblox (run|replay)|claude ' | grep -v grep | cut -c1-170
for m in "$D"/session_*/meta.json; do
  python3 - "$m" <<'EOF'
import json, sys
m = json.load(open(sys.argv[1]))
print(sys.argv[1].split("/")[-2], {k: m.get(k) for k in ("state", "error", "agent_started", "timer_end", "ended", "events")})
EOF
done
echo "== log tail"; tail -8 "$D"/schedule-*.log

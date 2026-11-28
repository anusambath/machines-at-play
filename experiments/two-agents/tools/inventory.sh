#!/usr/bin/env bash
# What does the experiment folder hold for each session?
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
D="$DUO_RUNS_ROOT"
cd "$D/runs" || exit 1
date -u +"now %T UTC"
echo "schedule running: $(python3 -c 'import json,os; p=json.load(open("schedule.json"))["pid"]
try: os.kill(p,0); print("yes", p)
except OSError: print("no")')"
printf '%-11s %-8s %-10s %-9s %-9s %-7s %-7s %-8s %-7s %-6s %s\n' session state recording eko.jsonl nova.jsonl eko-ws nova-ws shared tags chat warning
for s in session_0[1-9]; do
  st=$(python3 -c "import json; print(json.load(open('$s/meta.json')).get('state'))" 2>/dev/null)
  rec=$([[ -f $s/recording.clawrec ]] && du -h $s/recording.clawrec | cut -f1 || echo -)
  e=$([[ -f $s/agents/eko/session.jsonl ]] && du -h $s/agents/eko/session.jsonl | cut -f1 || echo -)
  n=$([[ -f $s/agents/nova/session.jsonl ]] && du -h $s/agents/nova/session.jsonl | cut -f1 || echo -)
  ew=$(find $s/agents/eko/workspace -maxdepth 1 -type f 2>/dev/null | wc -l)
  nw=$(find $s/agents/nova/workspace -maxdepth 1 -type f 2>/dev/null | wc -l)
  sh=$(find $s/shared -type f 2>/dev/null | wc -l)
  tg=$([[ -f $s/recording.clawmeta.json ]] && python3 -c "import json; d=json.load(open('$s/recording.clawmeta.json')); print(sum(len(b['occurrences']) for b in d['behaviors']))" || echo -)
  ch=$(python3 -c "import sqlite3; print(sqlite3.connect('file:$s/recording.clawrec?mode=ro', uri=True).execute('select count(*) from chat_messages').fetchone()[0])" 2>/dev/null || echo -)
  w=$([[ -f $s/notices.jsonl ]] && echo yes || echo -)
  printf '%-11s %-8s %-10s %-9s %-9s %-7s %-7s %-8s %-7s %-6s %s\n' "$s" "$st" "$rec" "$e" "$n" "$ew" "$nw" "$sh" "$tg" "$ch" "$w"
done
echo "== incomplete attempts kept:"; ls -d session_*.incomplete-* 2>/dev/null || echo "(none)"
echo "== other files in runs/:"; ls -1 | grep -v '^session_' | tr '\n' ' '; echo
echo "== folder size: $(du -sh "$D" | cut -f1)"
echo "== mounts left: $(findmnt -l | grep -c "$D")"

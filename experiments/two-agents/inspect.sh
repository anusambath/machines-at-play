#!/usr/bin/env bash
# Summarise a finished session: duo inspect.sh [runs|test-runs] [NN]
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../lib/env.sh"
cd "$DUO_RUNS_ROOT/${1:-test-runs}" || exit 1
S=session_${2:-01}
tail -4 schedule-*.log
python3 - "$S" <<'EOF'
import json, sys
m = json.load(open(f"{sys.argv[1]}/meta.json"))
print("state:", m["state"], "| error:", m.get("error"), "| events:", m["events"])
EOF
echo "mounts left: $(findmnt -l | grep -c "$DUO_RUNS_ROOT")"
echo "agent processes left: $(ps -eo args | grep -v grep | grep -c "$S/agents")"
ls "$S" "$S/agents/eko" "$S/shared"
echo "== stats"; cat "$S/stats.json"
echo "== shared memory"; cat "$S/shared/SHARED_MEMORY.md"
if [[ -n "$DUO_WINDOWS_SITE_DIR" ]]; then
  echo "== windows site"; ls "$DUO_WINDOWS_SITE_DIR"/*site*/"$S" | head -20
fi
for a in eko nova; do
  echo "== $a: tool calls mentioning chat or shared"
  grep -o '"command":"[^"]*\(chat\|shared\)[^"]*"' "$S/agents/$a/session.jsonl" | cut -c1-200 | head -6
done

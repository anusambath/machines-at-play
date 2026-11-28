#!/usr/bin/env bash
# Did the end-of-session warning reach both agents? checkwarn.sh [runs|test-runs] [NN]
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
cd "$DUO_RUNS_ROOT/${1:-test-runs}" || exit 1
S=session_${2:-02}
tail -6 "$(ls -t schedule-*.log | head -1)"
echo "== notices.jsonl"; cat "$S/notices.jsonl" 2>/dev/null || echo "(none)"
for a in eko nova; do
  echo "== $a: prompt mentions the warning: $(grep -c 'Island notice' "$S/agents/$a/system_prompt.md")"
  echo "   warning in transcript (user message):"
  grep -o 'Island notice: 5 minutes left in this session[^"]\{0,20\}' "$S/agents/$a/session.jsonl" | sort | uniq -c
  echo "   first reply after it:"
  python3 - "$S/agents/$a/session.jsonl" <<'EOF'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
seen = False
for r in rows:
    c = (r.get("message") or {}).get("content")
    txt = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False) if c else ""
    if not seen and r.get("type") == "user" and "Island notice" in txt:
        seen = True
        print("    at", r.get("timestamp"))
        continue
    if seen and r.get("type") == "assistant":
        for part in c or []:
            if part.get("type") == "text":
                print("    ", part["text"][:300].replace("\n", " "))
                raise SystemExit
            if part.get("type") == "tool_use":
                print("     (tool)", json.dumps(part.get("input"))[:200])
                raise SystemExit
print("    (no reply found)" if seen else "    (warning not found as a user message)")
EOF
done

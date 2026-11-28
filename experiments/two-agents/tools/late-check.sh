#!/usr/bin/env bash
# Sessions 7-10: state, timing, tagging, warning, thinking text.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
cd "$DUO_RUNS_ROOT/runs" || exit 1
for s in session_07 session_08 session_09 session_10; do
  python3 - "$s" <<'EOF'
import json, sys, os
s = sys.argv[1]
m = json.load(open(f"{s}/meta.json"))
t = json.load(open(f"{s}/autotag.json")) if os.path.exists(f"{s}/autotag.json") else {}
n = sum(1 for _ in open(f"{s}/notices.jsonl")) if os.path.exists(f"{s}/notices.jsonl") else 0
print(s, m.get("state"), "agents", m.get("agent_started"), "-> timer", m.get("timer_end"),
      "| err:", m.get("error"), "| warnings:", n,
      "| rule tags:", sum((t.get("rules") or {}).values()), "model tags:", sum((t.get("model") or {}).values()),
      "| model error:" if t.get("model_error") else "", t.get("model_error") or "")
EOF
done
python3 "$DUO_HOME/tools/thinking-check.py" runs | grep -E 'session_(0[7-9]|10)'
du -sh .. | cut -f1

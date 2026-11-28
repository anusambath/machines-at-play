#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Inventory of all sessions: status, timing, warning, thinking availability.
R=$RUNS
ls $R
cat $R/schedule.json; echo
for d in $R/session_*; do
  echo "== $(basename $d)"
  python3 - "$d" <<'EOF'
import json, sys
from pathlib import Path
d = Path(sys.argv[1])
m = json.loads((d / "meta.json").read_text())
print({k: m[k] for k in m if k in ("status", "started_at", "ended_at", "finished_at", "duration_s", "warn_minutes", "warning", "prompt_warning", "errors")})
for a in ("eko", "nova"):
    p = d / "agents" / a / "session.jsonl"
    if not p.exists():
        print(a, "no transcript"); continue
    n = t = c = 0
    for line in p.read_text(errors="replace").splitlines():
        try: j = json.loads(line)
        except ValueError: continue
        cont = (j.get("message") or {}).get("content")
        if isinstance(cont, list):
            for b in cont:
                if b.get("type") == "thinking":
                    n += 1
                    if (b.get("thinking") or "").strip():
                        t += 1; c += len(b["thinking"])
    print(a, f"thinking blocks={n} with_text={t} chars={c}")
EOF
done
ls $R/session_07 2>/dev/null

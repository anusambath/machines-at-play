#!/usr/bin/env python3
"""Show the raw shape of thinking blocks in one transcript, and where non-empty thinking text lives."""
import paths  # repo paths from .env (analysis/paths.py)
import json, collections
from pathlib import Path
p = paths.RUNS / "session_01" / "agents" / "eko" / "session.jsonl"
shapes = collections.Counter(); shown = 0; nonempty = 0
for line in p.read_text(errors="replace").splitlines():
    try:
        j = json.loads(line)
    except ValueError:
        continue
    msg = j.get("message") or {}
    for b in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
        if "think" in b.get("type", ""):
            shapes[(b.get("type"), tuple(sorted(b.keys())))] += 1
            txt = b.get("thinking") or ""
            if txt.strip():
                nonempty += 1
            if shown < 2:
                print(json.dumps({k: (v[:300] if isinstance(v, str) else v) for k, v in b.items()}, ensure_ascii=False))
                shown += 1
print(shapes); print("non-empty thinking fields:", nonempty)
# any other place with long text near thinking? search raw lines for 'thinking' keys with content
raw = p.read_text(errors="replace")
i = raw.find('"thinking":"', 0)
cnt = 0
while i != -1 and cnt < 3:
    print("RAW:", raw[i:i+200].replace("\n", " "))
    i = raw.find('"thinking":"', i + 15); cnt += 1

#!/usr/bin/env python3
"""Find the thinking around the 10.4 jump-height discovery (Eko and Nova)."""
import paths  # repo paths from .env (analysis/paths.py)
import json, re
from datetime import datetime
from pathlib import Path
B = paths.BRANCHES / "10.4-sable-gpt" / "agents"
rx = re.compile(r"jump[^.]{0,80}(height|rise|peak|higher|y=\d)", re.I)
for a in ("eko", "nova"):
    t0 = None; n = 0
    for line in (B / a / "session.jsonl").read_text(errors="replace").splitlines():
        try:
            j = json.loads(line)
        except ValueError:
            continue
        ts = j.get("timestamp")
        if not ts:
            continue
        t = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp(); t0 = t0 or t
        c = (j.get("message") or {}).get("content")
        if j.get("type") != "assistant" or not isinstance(c, list):
            continue
        for b in c:
            txt = (b.get("thinking") or "") if b.get("type") == "thinking" else ""
            if txt and rx.search(txt) and (t - t0) / 60 > 40 and n < 4:
                n += 1
                print(f"{a} {(t - t0) / 60:4.1f}m: {txt.replace(chr(10), ' ')[:700]}\n")

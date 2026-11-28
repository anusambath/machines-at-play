#!/usr/bin/env python3
"""For every transcript copy (session.jsonl and session/<id>.jsonl), count thinking blocks and how many have text."""
import paths  # repo paths from .env (analysis/paths.py)
import json
from pathlib import Path
R = paths.RUNS
for s in ["01", "02", "03", "04", "05", "06"]:
    for a in ["eko", "nova"]:
        d = R / f"session_{s}/agents/{a}"
        for p in [d / "session.jsonl", *sorted((d / "session").glob("*.jsonl"))]:
            blocks = text = chars = 0
            for line in p.read_text(errors="replace").splitlines():
                try:
                    j = json.loads(line)
                except ValueError:
                    continue
                c = (j.get("message") or {}).get("content")
                if not isinstance(c, list):
                    continue
                for b in c:
                    if "think" in str(b.get("type", "")):
                        blocks += 1
                        t = b.get("thinking") or b.get("text") or ""
                        if t.strip():
                            text += 1; chars += len(t)
            print(f"{s} {a} {p.relative_to(d)}: thinking blocks={blocks} with text={text} chars={chars}")

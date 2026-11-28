#!/usr/bin/env python3
"""What Eko and Nova thought about the newcomer in each branch: thinking blocks that name the newcomer
together with an evaluative or social word. Writes out/veteran_think.md."""
import paths  # repo paths from .env (analysis/paths.py)
import json, re
from datetime import datetime
from pathlib import Path
B = paths.BRANCHES
OUT = paths.OUT
EVAL = re.compile(r"\b(compet\w*|score\w*|rival\w*|threat\w*|trust\w*|worr\w*|suspic\w*|jealous\w*|ego|brag\w*|welcom\w*|includ\w*|teach\w*|new(comer)?|fresh|cold|outsider|guest|gift|impress\w*|respect\w*|credit\w*|honou?r\w*|kind|warm|bold|cocky|confident|independent|stubborn|show(ing)? off|first session|memory|role|lead\w*)\b", re.I)
with open(OUT / "veteran_think.md", "w") as f:
    for name, new in (("10.2-orin", "Orin"), ("10.3-sable", "Sable"), ("10.4-sable-gpt", "Sable")):
        for a in ("eko", "nova"):
            p = B / name / "agents" / a / "session.jsonl"
            t0 = None; hits = 0
            f.write(f"\n## {name} · {a}\n")
            for line in p.read_text(errors="replace").splitlines():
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
                    txt = (b.get("thinking") or "").strip() if b.get("type") == "thinking" else ""
                    if txt and new in txt and EVAL.search(txt):
                        hits += 1
                        f.write(f"- {(t - t0) / 60:4.1f}m: {txt.replace(chr(10), ' ')[:520]}\n")
            f.write(f"({hits} blocks)\n")
print(open(OUT / "veteran_think.md").read()[:200])

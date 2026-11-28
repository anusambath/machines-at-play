#!/usr/bin/env python3
"""Rough content profile of the thinking blocks (sessions 7-10) vs the chat messages.
Counts blocks/messages with emotion words, with numbers/geometry, and pronouns used for the partner."""
import paths  # repo paths from .env (analysis/paths.py)
import re
from pathlib import Path
OUT = paths.OUT
EMO = re.compile(r"\b(beautiful|love|lovely|delight|joy|proud|exciting|excited|fun|funny|wow|amazing|thrill|magic|poetic|fitting|holy|wonderful|satisfying|gift)\w*", re.I)
NUM = re.compile(r"\(-?\d+(\.\d+)?, ?-?\d")
SWEAR = re.compile(r"\b(fuck\w*|shit)\b", re.I)
res = {}
for s in ["07", "08", "09", "10"]:
    for a in ["eko", "nova"]:
        txt = (OUT / f"think_s{s}_{a}.md").read_text(encoding="utf-8")
        blocks = [b.split("\n> SAID")[0] for b in re.split(r"(?m)^### ", txt) if b.strip()]
        r = res.setdefault(a, {"blocks": 0, "emo": 0, "num": 0, "swear": 0, "she": 0, "he": 0, "they": 0, "words": 0})
        other = "Nova" if a == "eko" else "Eko"
        for b in blocks:
            r["blocks"] += 1; r["words"] += len(b.split())
            r["emo"] += bool(EMO.search(b)); r["num"] += bool(NUM.search(b)); r["swear"] += bool(SWEAR.search(b))
            for m in re.finditer(rf"{other}\W+(\w+\W+){{0,6}}?\b(she|her|he|him|his|they|their|them)\b", b):
                p = m.group(2).lower()
                r["she" if p in ("she", "her") else "he" if p in ("he", "him", "his") else "they"] += 1
chat = {"eko": [0, 0, 0], "nova": [0, 0, 0]}
for s in ["07", "08", "09", "10"]:
    for line in (OUT / f"chat_s{s}.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"- \d\d:\d\d \*\*(\w+)\*\*", line)
        if not m:
            continue
        c = chat[m.group(1).lower()]
        c[0] += 1; c[1] += bool(EMO.search(line)); c[2] += bool(SWEAR.search(line))
for a, r in res.items():
    print(a, r, f"emo {100*r['emo']/r['blocks']:.0f}% num {100*r['num']/r['blocks']:.0f}% swear {100*r['swear']/r['blocks']:.1f}% words/block {r['words']/r['blocks']:.0f}")
    c = chat[a]
    print("   chat msgs", c[0], f"emo {100*c[1]/c[0]:.0f}% swear {100*c[2]/c[0]:.0f}%")

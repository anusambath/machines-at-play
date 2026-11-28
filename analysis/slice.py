#!/usr/bin/env python3
"""Print thinking blocks from out/think_sNN_<agent>.md between two minute marks.
Usage: slice.py 08 nova 33 37 [maxchars-per-block]"""
import paths  # repo paths from .env (analysis/paths.py)
import re, sys
from pathlib import Path
s, a, lo, hi = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
mx = int(sys.argv[5]) if len(sys.argv) > 5 else 900
txt = (paths.OUT / f"think_s{s}_{a}.md").read_text(encoding="utf-8")
for part in re.split(r"(?m)^### ", txt):
    m = re.match(r"(\d+\.\d) min\n", part)
    if m and lo <= float(m.group(1)) <= hi:
        body = part[m.end():].strip().split("\n> SAID")[0]
        print(f"[{m.group(1)}] {body[:mx]}\n")

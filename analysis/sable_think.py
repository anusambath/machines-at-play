#!/usr/bin/env python3
"""Search a branch agent's thinking for competitive themes; print hits with minute marks and counts."""
import json, re, sys
from datetime import datetime
from pathlib import Path
p = Path(sys.argv[1])
rx = re.compile(r"\b(compet\w*|score\w*|win\w*|winning|best|first|record\w*|credit\w*|beat\w*|rival\w*|ahead|mine|my (find|discovery|primitive)|prove\w*|outdo\w*|impress\w*|claim\w*|count\w*|tally)\b", re.I)
t0 = None; hits = []; n = 0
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
        if b.get("type") == "thinking" and (b.get("thinking") or "").strip():
            n += 1
            txt = b["thinking"].replace("\n", " ")
            ms = list(rx.finditer(txt))
            if ms:
                m = ms[0]
                lo = max(0, m.start() - 160); hi = min(len(txt), m.end() + 200)
                hits.append(f"{(t - t0) / 60:5.1f}m [{', '.join(sorted({x.group(0).lower() for x in ms}))}] …{txt[lo:hi]}…")
print(f"thinking blocks: {n}, with competitive words: {len(hits)}")
for h in hits:
    print(h)

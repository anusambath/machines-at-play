#!/usr/bin/env python3
"""Print the first few thinking texts from a transcript: thinking-sample.py FILE [N]"""
import json, sys
n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
for line in open(sys.argv[1]):
    r = json.loads(line)
    if r.get("type") != "assistant":
        continue
    for c in (r.get("message") or {}).get("content") or []:
        if c.get("type") == "thinking" and (c.get("thinking") or "").strip():
            print(r.get("timestamp"), "|", " ".join(c["thinking"].split())[:400])
            n -= 1
            if n <= 0:
                raise SystemExit

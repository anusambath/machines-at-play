#!/usr/bin/env python3
"""World actions (not observe) and chat posts per 5-minute bucket, per session, both agents summed.
Also prints minute of last Pickup/Place/Throw per agent."""
import paths  # repo paths from .env (analysis/paths.py)
import json, re
from datetime import datetime
from pathlib import Path
R = paths.RUNS
TYPE = re.compile(r'"type"\s*:\s*"(MoveTo|Jump|Stop|Pickup|Place|Throw)"')
def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
print("sess  " + " ".join(f"{m:>5}" for m in range(0, 60, 5)) + "   (world actions / chat posts per 5 min)")
for s in ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]:
    act = [0] * 13; chat = [0] * 13; last = {}
    for a in ["eko", "nova"]:
        t0 = None
        for line in (R / f"session_{s}/agents/{a}/session.jsonl").read_text(errors="replace").splitlines():
            try:
                j = json.loads(line)
            except ValueError:
                continue
            if not j.get("timestamp"):
                continue
            t = ts(j["timestamp"]); t0 = t0 or t
            if j.get("type") != "assistant":
                continue
            for b in (j.get("message") or {}).get("content") or []:
                if b.get("type") != "tool_use":
                    continue
                cmd = (b.get("input") or {}).get("command") or ""
                k = min(12, int((t - t0) // 300))
                n = TYPE.findall(cmd)
                act[k] += len(n)
                if any(x in ("Pickup", "Place", "Throw") for x in n):
                    last[a] = (t - t0) / 60
                if "/chat" in cmd and "-d" in cmd and "messages" not in cmd:
                    chat[k] += 1
    print(f"S{s}   " + " ".join(f"{x:>2}/{c:<2}" for x, c in zip(act[:12], chat[:12])),
          "  last object action (min): " + ", ".join(f"{a} {v:.0f}" for a, v in last.items()))

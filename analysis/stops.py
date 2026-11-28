#!/usr/bin/env python3
"""Per agent/session: how often the stop hook fired, the notice arrival, sleep seconds requested,
and the last minutes of activity (what agents did after the 5-minute warning)."""
import paths  # repo paths from .env (analysis/paths.py)
import json, re
from pathlib import Path
R = paths.RUNS
SLEEP = re.compile(r"\bsleep\s+(\d+(?:\.\d+)?)")
for s in ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]:
    for a in ["eko", "nova"]:
        stops = 0; notice = None; sleep_total = 0.0; first_ts = last_ts = None; notice_hits = []
        for line in (R / f"session_{s}/agents/{a}/session.jsonl").read_text(errors="replace").splitlines():
            if "don't stop" in line or "don\\u0027t stop" in line:
                stops += 1
            if "Island notice" in line and notice is None:
                try:
                    notice = json.loads(line).get("timestamp")
                except ValueError:
                    notice = "?"
            try:
                j = json.loads(line)
            except ValueError:
                continue
            ts = j.get("timestamp")
            if ts:
                first_ts = first_ts or ts; last_ts = ts
            if j.get("type") == "assistant":
                for b in (j.get("message") or {}).get("content") or []:
                    if b.get("type") == "tool_use":
                        cmd = (b.get("input") or {}).get("command") or ""
                        for m in SLEEP.findall(cmd):
                            sleep_total += float(m)
        print(f"{s} {a} stop_hook_lines={stops} notice_at={notice} sleep_total_s={sleep_total:.0f} span={first_ts[11:19]}-{last_ts[11:19]}")

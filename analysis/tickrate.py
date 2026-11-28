#!/usr/bin/env python3
"""Server simulation rate per session: ticks per second of wall time, overall and per 5-minute window
(min/max), from the recordings. Also the highest a player's centre ever got above standing height (2.55)."""
import paths  # repo paths from .env (analysis/paths.py)
import json, sqlite3, sys
from pathlib import Path
import zstandard
D = zstandard.ZstdDecompressor()
R = paths.DUO_RUNS_ROOT
recs = [(p.parent.name, p) for p in sorted((R / "runs").glob("session_*/recording.clawrec"))]
recs += [(p.parent.name, p) for p in sorted((R / "runs-branches").glob("*/recording.clawrec"))]
for name, p in recs:
    db = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    rows = db.execute("select tick, time_ms from checkpoints order by tick").fetchall()
    (t0k, t0), (t1k, t1) = rows[0], rows[-1]
    rate = (t1k - t0k) / ((t1 - t0) / 1000)
    win = []
    for i in range(0, len(rows) - 1, 300):
        a, b = rows[i], rows[min(i + 300, len(rows) - 1)]
        if b[1] > a[1]:
            win.append((b[0] - a[0]) / ((b[1] - a[1]) / 1000))
    top = 0.0
    for (blob,) in db.execute("select data from checkpoints order by tick"):
        st = json.loads(D.decompress(blob, max_output_size=1 << 30))
        for q in st.get("players") or []:
            y = (q.get("position") or [0, 0, 0])[1]
            if y > top:
                top = y
    print(f"{name:18s} ticks/s {rate:6.1f}  (windows {min(win):5.1f}-{max(win):5.1f})  highest player centre y={top:6.2f}")

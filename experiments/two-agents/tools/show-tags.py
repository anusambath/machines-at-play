#!/usr/bin/env python3
"""Print a session's tags: show-tags.py N [--test]"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402
mapenv.load()
root = Path(os.environ["DUO_RUNS_ROOT"]) / ("test-runs" if "--test" in sys.argv else "runs")
k = int(sys.argv[1])
out = root / f"session_{k:02d}"
d = json.load(open(out / "recording.clawmeta.json"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import autotag
s = autotag.Session.__new__(autotag.Session)
import sqlite3
db = sqlite3.connect(f"file:{out / 'recording.clawrec'}?mode=ro", uri=True)
first = db.execute("select min(tick) from checkpoints").fetchone()[0]
last = max(db.execute("select max(tick) from checkpoints").fetchone()[0], db.execute("select max(tick) from deltas").fetchone()[0])
dur = float(dict(db.execute("select key, value from meta"))["duration_ms"])
rate = (last - first + 1) / dur * 1000
clk = lambda t: f"{int((t - first) / rate) // 60}:{int((t - first) / rate) % 60:02d}"
for b in d["behaviors"]:
    if (b.get("attrs") or {}).get("source") == "auto-rule":
        print(f"RULE  {b['label']}: {len(b['occurrences'])}")
for b in d["behaviors"]:
    if (b.get("attrs") or {}).get("source") == "auto-model":
        tags = ", ".join(t for t in b["tags"] if t != "auto")
        for o in b["occurrences"]:
            who = "+".join(p["label"] for p in o["participants"])
            print(f"MODEL {clk(o['start_tick'])}-{clk(o['end_tick'])} {b['label']} ({who}) [{tags}]")

#!/usr/bin/env python3
"""Print the shape of entities in a recording checkpoint, and the first-state pile (pre-stacks?) for each session."""
import paths  # repo paths from .env (analysis/paths.py)
import json, sqlite3, sys
from pathlib import Path
import zstandard
D = zstandard.ZstdDecompressor()
R = paths.RUNS
db = sqlite3.connect(f"file:{R/'session_08/recording.clawrec'}?mode=ro", uri=True)
tick, t, blob = db.execute("select tick, time_ms, data from checkpoints order by tick limit 1 offset 20").fetchone()
st = json.loads(D.decompress(blob, max_output_size=1 << 30))
print("keys:", list(st.keys()))
ents = st["entities"]
for e in ents:
    if e.get("name", "").startswith(("Block_1", "Rock", "Ring", "Spire")) or e.get("name") == "Block_8":
        print(json.dumps(e)[:600])
print("players:", json.dumps(st.get("players"))[:600])
for s in sorted(R.glob("session_*")):
    db = sqlite3.connect(f"file:{s/'recording.clawrec'}?mode=ro", uri=True)
    row = db.execute("select data from checkpoints order by tick limit 1 offset 5").fetchone()
    st = json.loads(D.decompress(row[0], max_output_size=1 << 30))
    hi = [(e["name"], round(e["position"][1], 2)) for e in st["entities"] if e.get("name", "").startswith("Block_") and e["position"][1] > 0.6]
    print(s.name, "pile blocks above ground:", hi)

#!/usr/bin/env python3
"""Quick look at a branch recording: chat lines and each player's first and last position."""
import json, sqlite3, sys
import zstandard
p = sys.argv[1]
db = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
for r in db.execute("select agent_name, content from chat_messages order by tick"):
    print("CHAT", r[0], ":", (r[1] or "")[:160])
D = zstandard.ZstdDecompressor()
rows = db.execute("select time_ms, data from checkpoints order by tick").fetchall()
for label, (t, blob) in (("first", rows[min(30, len(rows) - 1)]), ("last", rows[-1])):
    st = json.loads(D.decompress(blob, max_output_size=1 << 30))
    print(label, round((t - rows[0][0]) / 1000), "s", [(q.get("name"), [round(v, 1) for v in q.get("position") or []]) for q in st.get("players", [])])

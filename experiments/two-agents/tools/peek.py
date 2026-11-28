#!/usr/bin/env python3
"""Peek at a recording: players, mesas, inputs."""
import collections, json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import score_evals as se

rec = se.Recording(Path(sys.argv[1]))
db = rec.db
print("meta:", {k: v for k, v in rec.meta.items() if k != "world"})
print("tables:", [r[0] for r in db.execute("select name from sqlite_master where type='table'")])
print("inputs cols:", [r[1] for r in db.execute("pragma table_info(inputs)")])
print("input types:", collections.Counter(r[0] for r in db.execute("select input_type from inputs")))
for r in db.execute("select tick, time_ms, agent_id, input_type, data from inputs limit 3"):
    print("  input:", r)
tick, t, st = next(rec.checkpoints())
print("checkpoint keys:", list(st.keys()))
for p in st.get("players", []):
    print("  player:", {k: p[k] for k in p if k != "attributes"})
for e in se.mesas(st):
    print("  mesa:", e.get("name"), e["position"], e["size"])
roles = collections.Counter(se.role(e) for e in st.get("entities", []))
print("roles:", roles)
ex = next(e for e in st["entities"] if se.role(e) == "PickupObject")
print("block example:", {k: ex[k] for k in ex if k in ("id", "name", "position", "size", "attributes")})

#!/usr/bin/env python3
"""Dump the resting loose objects at chosen moments, for drawing structures that were later taken down.
Writes out/snapshots.json: {"SS@MM.M": {"all": [[kind, aabb, level], ...]}}"""
import json, sqlite3
import zstandard
from structures import analyse_state, kind, R, OUT

D = zstandard.ZstdDecompressor()
MOMENTS = [("01", 40.0), ("04", 13.6), ("05", 8.0), ("07", 41.5), ("08", 37.5), ("09", 35.0), ("09", 37.0), ("10", 13.5), ("07", 15.0)]


def main():
    out = {}
    for s, m in MOMENTS:
        db = sqlite3.connect(f"file:{R / f'session_{s}' / 'recording.clawrec'}?mode=ro", uri=True)
        t0 = db.execute("select min(time_ms) from checkpoints").fetchone()[0]
        row = db.execute("select data from checkpoints where time_ms <= ? order by tick desc limit 1", (t0 + m * 60000,)).fetchone()
        st = json.loads(D.decompress(row[0], max_output_size=1 << 30))
        loose, boxes, support, level, base = analyse_state(st)
        out[f"{s}@{m}"] = {"all": [[kind(e), [round(v, 2) for v in boxes[e["id"]]], level[e["id"]]]
                                  for e in loose if support[e["id"]][0] != "air"]}
        print(s, m, len(out[f"{s}@{m}"]["all"]), "objects; stacked:", sum(1 for e in loose if support[e["id"]][0] == "obj"))
    (OUT / "snapshots.json").write_text(json.dumps(out))


if __name__ == "__main__":
    main()

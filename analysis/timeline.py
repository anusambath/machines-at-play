#!/usr/bin/env python3
"""Find structures that existed during a session, including ones gone by the end.

Every 15 s: cluster the moved, resting objects (as in structures.py). A structure "episode" is a cluster
that persists across samples (Jaccard overlap of object ids >= 0.5). For each episode keep its lifetime, its
peak (most pieces x levels), the boxes at the peak, and whether it survived to the end of the session.
Only notable episodes are kept: >= 3 pieces with something resting on something, or >= 5 pieces,
or anything on a mesa top other than the Rock's own spawn spot, alive for >= 45 s.
Writes out/episodes.json and prints a summary.
"""
import json, math, sqlite3
from pathlib import Path
import zstandard
from structures import analyse_state, clusters, kind, tilt, R, OUT

D = zstandard.ZstdDecompressor()
STEP_MS = 15000


def main():
    allep = {}
    for sess in sorted(R.glob("session_*")):
        k = sess.name[-2:]
        db = sqlite3.connect(f"file:{sess / 'recording.clawrec'}?mode=ro", uri=True)
        rows = db.execute("select time_ms, data from checkpoints order by tick").fetchall()
        t0 = rows[0][0]
        spawn_state = json.loads(D.decompress(rows[min(60, len(rows) - 1)][1], max_output_size=1 << 30))
        spawn = {e["id"]: e["position"] for e in spawn_state["entities"] if (e.get("attributes") or {}).get("CarryKind")}
        live = []   # open episodes
        done = []
        last = -1
        for t, blob in rows:
            b = int((t - t0) // STEP_MS)
            if b == last:
                continue
            last = b
            mins = (t - t0) / 60000
            if mins < 0.5:
                continue
            st = json.loads(D.decompress(blob, max_output_size=1 << 30))
            loose, boxes, support, level, base = analyse_state(st)
            rest = [e for e in loose if support[e["id"]][0] != "air"]
            moved = [e for e in rest if math.dist(spawn.get(e["id"], (1e9, 0, 0)), e["position"]) > 1.0]
            groups = clusters(moved, boxes)
            seen = set()
            for g in groups:
                ids = set(g)
                es = [e for e in moved if e["id"] in ids]
                stacked = sum(1 for i in g if support[i][0] == "obj")
                onmesa = sum(1 for i in g if base(i)[0] == "mesa")
                lv = max(level[i] for i in g)
                score = len(g) * lv
                snap = {"t": round(mins, 2), "n": len(g), "levels": lv, "stacked": stacked, "onmesa": onmesa,
                        "top_y": round(max(boxes[i][4] for i in g), 2),
                        "center": [round(sum(e["position"][0] for e in es) / len(es), 1),
                                   round(sum(e["position"][2] for e in es) / len(es), 1)],
                        "bases": sorted({base(i)[0] if base(i)[0] != "mesa" else "mesa:" + base(i)[1] for i in g}),
                        "kinds": {kk: sum(1 for e in es if kind(e) == kk) for kk in ("Block", "Rock", "Ring")},
                        "rot": {r: sum(1 for e in es if kind(e) == "Block" and tilt(e) == r) for r in ("flat", "diamond", "tilted")},
                        "boxes": [[kind(e), [round(v, 2) for v in boxes[e["id"]]], level[e["id"]]] for e in es]}
                best, bj = None, 0
                for ep in live:
                    j = len(ids & ep["ids"]) / len(ids | ep["ids"])
                    if j > bj:
                        best, bj = ep, j
                if best is not None and bj >= 0.5 and id(best) not in seen:
                    seen.add(id(best))
                    best["ids"] = ids; best["end"] = mins; best["last"] = snap
                    best["max_n"] = max(best["max_n"], len(g))
                    if score > best["peak"]["n"] * best["peak"]["levels"] or (score == best["peak"]["n"] * best["peak"]["levels"] and snap["top_y"] > best["peak"]["top_y"]):
                        best["peak"] = snap
                else:
                    ep = {"ids": ids, "start": mins, "end": mins, "peak": snap, "last": snap, "max_n": len(g)}
                    live.append(ep); seen.add(id(ep))
            still = []
            for ep in live:
                if id(ep) in seen:
                    still.append(ep)
                else:
                    done.append(ep)
            live = still
        end_t = (rows[-1][0] - t0) / 60000
        for ep in live:
            ep["survived"] = True
        for ep in done:
            ep["survived"] = False
        eps = []
        for ep in done + live:
            p = ep["peak"]
            life = ep["end"] - ep["start"]
            mesa_only_rock = p["onmesa"] and p["n"] == 1 and p["kinds"]["Rock"] == 1
            notable = (life >= 0.75) and ((p["n"] >= 3 and p["stacked"] >= 1) or p["n"] >= 5 or p["levels"] >= 2
                                         or (p["onmesa"] and not mesa_only_rock))
            if notable:
                eps.append({"start": round(ep["start"], 1), "end": round(ep["end"], 1), "life_min": round(life, 1),
                            "survived": ep["survived"], "peak": p, "max_n": ep["max_n"]})
        eps.sort(key=lambda e: e["start"])
        allep[k] = eps
        print(f"== S{k}  (session length {end_t:.0f} min)")
        for e in eps:
            p = e["peak"]
            flag = "  survived" if e["survived"] else "  GONE"
            print(f"  {e['start']:5.1f}-{e['end']:5.1f} ({e['life_min']:4.1f}m){flag:10s} peak@{p['t']:5.1f} n={p['n']:2d} lv={p['levels']} "
                  f"stacked={p['stacked']} top={p['top_y']:5.2f} at {p['center']} {p['bases']} {p['kinds']} rot={p['rot']}")
    (OUT / "episodes.json").write_text(json.dumps(allep))


if __name__ == "__main__":
    main()

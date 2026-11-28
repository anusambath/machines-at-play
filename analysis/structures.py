#!/usr/bin/env python3
"""Find the structures Eko and Nova built, from the world recordings.

For every session, sample the world every 10 s and work out what each loose object rests on
(ground, a mesa top, or another object). From that:
  - stack level of each object (1 = on ground or mesa, 2 = on one object, ...)
  - per-session peaks: tallest stack (levels), highest object top, objects on mesa tops
  - the final arrangement: clusters of moved objects, each with element count, levels, height,
    rotations, base surface, and the raw boxes (for drawing elevations in the report).
Writes out/structures.json. Run with the experiment's venv.
"""
import paths  # repo paths from .env (analysis/paths.py)
import json, math, sqlite3
from pathlib import Path
import zstandard

R = paths.RUNS
OUT = paths.OUT
D = zstandard.ZstdDecompressor()
MESAS = {"Spire": (-30, -33), "Peak": (28, 32), "Summit": (-28, -30), "HighShelf": (25, 28),
         "TowerBase": (-28, -26), "TallMesa": (-25, -20), "LargeMesa": (20, 20), "Ridge": (35, -10),
         "SteppingStone": (-18, -12), "SmallPlateau": (-30, 28), "LowStep": (8, 18)}
TOL = 0.14


def role(e):
    return (e.get("attributes") or {}).get("RenderRole") or (e.get("render") or {}).get("role")


def aabb(e):
    (x, y, z), s = e["position"], e["size"]
    rot = e.get("rotation") or [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    if e.get("shape") == "Cylinder" or e.get("shape") == "Ring":
        pass
    h = [sum(abs(rot[i][j]) * s[j] / 2 for j in range(3)) for i in range(3)]
    return [x - h[0], y - h[1], z - h[2], x + h[0], y + h[1], z + h[2]]


def overlap(a, b, axis_lo, axis_hi):
    return min(a[axis_hi], b[axis_hi]) - max(a[axis_lo], b[axis_lo])


def tilt(e):
    rot = e.get("rotation") or [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    up = rot[1][1]  # cos of tilt of the local up axis (for a cube any face up counts)
    m = max(abs(rot[1][0]), abs(rot[1][1]), abs(rot[1][2]))
    tilted = m < 0.97
    yaw = math.degrees(math.atan2(rot[0][2], rot[0][0])) % 90
    diamond = (not tilted) and 20 < yaw < 70
    return "tilted" if tilted else ("diamond" if diamond else "flat")


def kind(e):
    k = (e.get("attributes") or {}).get("CarryKind")
    if k == "Rock":
        return "Rock"
    if k == "Ring":
        return "Ring"
    return "Block"


def mesa_name(m):
    x, _, z = m["position"]
    return min(MESAS, key=lambda n: math.dist(MESAS[n], (x, z)))


def analyse_state(st):
    ents = st.get("entities", [])
    held = [(p["position"][0], p["position"][1] + 3.5, p["position"][2]) for p in st.get("players", []) or []]
    mesas = [e for e in ents if role(e) == "Mesa"]
    loose = []
    for e in ents:
        if not (e.get("attributes") or {}).get("CarryKind"):
            continue
        x, y, z = e["position"]
        if any(abs(x - hx) < 0.7 and abs(y - hy) < 1.0 and abs(z - hz) < 0.7 for hx, hy, hz in held):
            continue
        if y < -5:
            continue
        loose.append(e)
    boxes = {e["id"]: aabb(e) for e in loose}
    mboxes = [(mesa_name(m), aabb(m)) for m in mesas]
    support = {}
    for e in loose:
        b = boxes[e["id"]]
        best = None
        for f in loose:
            if f["id"] == e["id"]:
                continue
            c = boxes[f["id"]]
            if abs(b[1] - c[4]) < TOL and overlap(b, c, 0, 3) > 0.02 and overlap(b, c, 2, 5) > 0.02 and c[4] < b[4]:
                best = ("obj", f["id"]); break
        if best is None:
            for name, c in mboxes:
                if abs(b[1] - c[4]) < TOL + 0.1 and overlap(b, c, 0, 3) > 0 and overlap(b, c, 2, 5) > 0:
                    best = ("mesa", name); break
        if best is None:
            best = ("ground", None) if b[1] < 0.25 else ("air", None)
        support[e["id"]] = best
    level = {}

    def lv(i, depth=0):
        if i in level:
            return level[i]
        s = support[i]
        level[i] = 1 if s[0] != "obj" or depth > 30 else 1 + lv(s[1], depth + 1)
        return level[i]
    for e in loose:
        lv(e["id"])

    def base(i, depth=0):
        s = support[i]
        return s if s[0] != "obj" or depth > 30 else base(s[1], depth + 1)
    return loose, boxes, support, level, base


def clusters(items, boxes, gap=1.6):
    ids = [e["id"] for e in items]
    parent = {i: i for i in ids}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = boxes[ids[i]], boxes[ids[j]]
            d = max(max(a[0] - b[3], b[0] - a[3], 0), max(a[1] - b[4], b[1] - a[4], 0), max(a[2] - b[5], b[2] - a[5], 0))
            if d < gap:
                parent[find(ids[i])] = find(ids[j])
    groups = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def main():
    out = {}
    for sess in sorted(R.glob("session_*")):
        k = sess.name[-2:]
        db = sqlite3.connect(f"file:{sess / 'recording.clawrec'}?mode=ro", uri=True)
        rows = db.execute("select time_ms, data from checkpoints order by tick").fetchall()
        t0 = rows[0][0]
        first = json.loads(D.decompress(rows[min(60, len(rows) - 1)][1], max_output_size=1 << 30))
        spawn = {e["id"]: e["position"] for e in first["entities"] if (e.get("attributes") or {}).get("CarryKind")}
        peak = {"levels": 0, "levels_t": None, "top_y": 0, "top_y_t": None, "on_mesa": 0, "on_mesa_t": None,
                "on_obj": 0, "on_obj_t": None}
        peak_state = None
        last_b = -1
        for t, blob in rows:
            b = int((t - t0) // 10000)
            if b == last_b:
                continue
            last_b = b
            st = json.loads(D.decompress(blob, max_output_size=1 << 30))
            loose, boxes, support, level, base = analyse_state(st)
            mins = (t - t0) / 60000
            if mins < 0.5:
                continue
            if "prestack" not in peak:
                peak["prestack"] = sum(1 for i in support if support[i][0] == "obj")
            rest = [i for i in support if support[i][0] != "air"]
            lvmax = max(level.values() or [0])
            topy = max((boxes[i][4] for i in rest), default=0)
            onm = sum(1 for i in support if base(i)[0] == "mesa")
            ono = sum(1 for i in support if support[i][0] == "obj")
            if lvmax > peak["levels"]:
                peak.update(levels=lvmax, levels_t=round(mins, 1))
            if topy > peak["top_y"]:
                peak.update(top_y=round(topy, 2), top_y_t=round(mins, 1))
            if onm > peak["on_mesa"]:
                peak.update(on_mesa=onm, on_mesa_t=round(mins, 1))
            if ono >= peak["on_obj"]:
                peak.update(on_obj=ono, on_obj_t=round(mins, 1)); peak_state = st
            final_state = st
        res = {"peak": peak}
        for label, st in (("final", final_state), ("most_stacked", peak_state)):
            loose, boxes, support, level, base = analyse_state(st)
            moved = [e for e in loose if e["id"] not in spawn or math.dist(spawn[e["id"]], e["position"]) > 1.0]
            groups = []
            for g in clusters(moved, boxes):
                es = [e for e in moved if e["id"] in g]
                bases = sorted({(base(i)[0] if base(i)[0] != "mesa" else "mesa:" + base(i)[1]) for i in g})
                cx = sum(e["position"][0] for e in es) / len(es); cz = sum(e["position"][2] for e in es) / len(es)
                groups.append({
                    "n": len(es), "levels": max(level[i] for i in g), "top_y": round(max(boxes[i][4] for i in g), 2),
                    "center": [round(cx, 1), round(cz, 1)], "bases": bases,
                    "kinds": dict(sorted({kk: sum(1 for e in es if kind(e) == kk) for kk in {kind(e) for e in es}}.items())),
                    "rot": {r: sum(1 for e in es if kind(e) == "Block" and tilt(e) == r) for r in ("flat", "diamond", "tilted")},
                    "on_objects": sum(1 for i in g if support[i][0] == "obj"),
                    "boxes": [[kind(e), tilt(e), [round(v, 2) for v in boxes[e["id"]]], level[e["id"]]] for e in es],
                })
            groups.sort(key=lambda g: (-g["n"] * g["levels"], -g["top_y"]))
            res[label] = {"moved": len(moved), "groups": groups,
                          "all": [[kind(e), [round(v, 2) for v in boxes[e["id"]]], level[e["id"]]] for e in loose]}
        mesas = [(mesa_name(m), [round(v, 2) for v in aabb(m)]) for m in final_state["entities"] if role(m) == "Mesa"]
        res["mesas"] = mesas
        out[k] = res
        g = res["final"]["groups"][:4]
        print(f"S{k} peak={peak} final moved={res['final']['moved']}")
        for x in g:
            print("    ", {kk: x[kk] for kk in ("n", "levels", "top_y", "center", "bases", "kinds", "rot", "on_objects")})
    (OUT / "structures.json").write_text(json.dumps(out))


if __name__ == "__main__":
    main()
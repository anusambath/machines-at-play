#!/usr/bin/env python3
"""Analysis of the branch sessions (10.2 Orin, 10.3 Sable, 10.4 Sable on GPT-5.5).

Per branch:
  - structures: final resting objects (boxes), peak stacked count/levels, notable vanished structures
  - social: time within hearing range for every pair, chat counts per speaker and heard share,
    how often each speaker names each other player
  - per-agent action counts (Pickup/Place/Throw/Jump/MoveTo) from the transcripts
Writes out/branches.json and prints a summary. Run with the experiment's venv.
"""
import paths  # repo paths from .env (analysis/paths.py)
import itertools, json, math, re, sqlite3
from pathlib import Path
import zstandard
from structures import analyse_state, clusters, kind, mesa_name, role, aabb, OUT

D = zstandard.ZstdDecompressor()
B = paths.BRANCHES
TYPE = re.compile(r'"type"\s*:\s*"(MoveTo|Jump|Stop|Pickup|Place|Throw)"')


def main():
    res = {}
    for name in ("10.2-orin", "10.3-sable", "10.4-sable-gpt"):
        d = B / name
        db = sqlite3.connect(f"file:{d / 'recording.clawrec'}?mode=ro", uri=True)
        rows = db.execute("select time_ms, data from checkpoints order by tick").fetchall()
        t0 = rows[0][0]
        spawn_st = json.loads(D.decompress(rows[min(60, len(rows) - 1)][1], max_output_size=1 << 30))
        spawn = {e["id"]: e["position"] for e in spawn_st["entities"] if (e.get("attributes") or {}).get("CarryKind")}
        near = {}; samples = 0; last = -1
        peak = {"stacked": 0, "stacked_t": None, "levels": 0, "levels_t": None, "onmesa_players": {}}
        drops, series = [], []
        final_st = None
        for t, blob in rows:
            b = int((t - t0) // 20000)
            if b == last:
                continue
            last = b
            mins = (t - t0) / 60000
            if mins < 0.5:
                continue
            st = json.loads(D.decompress(blob, max_output_size=1 << 30))
            final_st = st
            pos = {str(p.get("name")): p.get("position") for p in st.get("players") or [] if p.get("position")}
            if len(pos) >= 2:
                samples += 1
                for a, c in itertools.combinations(sorted(pos), 2):
                    near.setdefault(f"{a}-{c}", 0)
                    if math.dist(pos[a], pos[c]) <= 30:
                        near[f"{a}-{c}"] += 1
            for n, p in pos.items():  # standing on a mesa top (centre more than 1 m above ground standing height)
                if p[1] > 3.6:
                    peak["onmesa_players"].setdefault(n, round(mins, 1))
            loose, boxes, support, level, base = analyse_state(st)
            rest = [e for e in loose if support[e["id"]][0] != "air"]
            stacked = sum(1 for e in rest if support[e["id"]][0] == "obj")
            lv = max([level[e["id"]] for e in rest] or [0])
            series.append((round(mins, 2), stacked, lv))
            if stacked > peak["stacked"]:
                peak.update(stacked=stacked, stacked_t=round(mins, 1))
            if lv > peak["levels"]:
                peak.update(levels=lv, levels_t=round(mins, 1))
        for i in range(3, len(series)):
            prev = max(series[i - 3:i], key=lambda s: s[1])
            if prev[1] - series[i][1] >= 2 and (not drops or series[i][0] - drops[-1]["t"] > 1.5):
                drops.append({"t": series[i][0], "from": prev[1], "to": series[i][1]})
        loose, boxes, support, level, base = analyse_state(final_st)
        rest = [e for e in loose if support[e["id"]][0] != "air"]
        moved = [e for e in rest if math.dist(spawn.get(e["id"], (1e9, 0, 0)), e["position"]) > 1.0]
        groups = []
        for g in clusters(moved, boxes, gap=2.2):
            es = [e for e in moved if e["id"] in g]
            groups.append({"n": len(g), "levels": max(level[i] for i in g),
                           "center": [round(sum(e["position"][0] for e in es) / len(es), 1), round(sum(e["position"][2] for e in es) / len(es), 1)],
                           "top_y": round(max(boxes[i][4] for i in g), 2),
                           "bases": sorted({base(i)[0] if base(i)[0] != "mesa" else "mesa:" + base(i)[1] for i in g}),
                           "kinds": {k: sum(1 for e in es if kind(e) == k) for k in ("Block", "Rock", "Ring")},
                           "on_objects": sum(1 for i in g if support[i][0] == "obj")})
        groups.sort(key=lambda g: -g["n"])
        # chat
        chat = []
        for r in db.execute("select agent_name, content, audibility from chat_messages order by tick"):
            aud = json.loads(r[2]) if isinstance(r[2], str) and r[2] else (r[2] or [])
            heard = [x.get("agent_name") for x in aud if isinstance(x, dict) and x.get("heard") and x.get("agent_name") != r[0]]
            chat.append((r[0], r[1] or "", heard))
        players = sorted({c[0] for c in chat})
        stats = {}
        for p in players:
            mine = [c for c in chat if c[0] == p]
            names = {q: sum(1 for c in mine if re.search(rf"\b{q}\b", c[1])) for q in players if q != p}
            stats[p] = {"sent": len(mine), "heard_share": round(sum(1 for c in mine if c[2]) / max(1, len(mine)), 2), "names": names}
        actions = {}
        for a in ("eko", "nova", "orin", "sable"):
            f = d / "agents" / a / "session.jsonl"
            if not f.exists():
                continue
            cnt = {}
            for line in f.read_text(errors="replace").splitlines():
                try:
                    j = json.loads(line)
                except ValueError:
                    continue
                if j.get("type") != "assistant":
                    continue
                for bl in (j.get("message") or {}).get("content") or []:
                    if bl.get("type") == "tool_use":
                        for m in TYPE.findall((bl.get("input") or {}).get("command") or ""):
                            cnt[m] = cnt.get(m, 0) + 1
            actions[a] = cnt
        mesas = [(mesa_name(m), [round(v, 2) for v in aabb(m)]) for m in final_st["entities"] if role(m) == "Mesa"]
        res[name] = {"near_share": {k: round(v / max(1, samples), 2) for k, v in near.items()}, "chat": stats,
                     "actions": actions, "peak": peak, "drops": drops, "final_groups": groups,
                     "final_all": [[kind(e), [round(v, 2) for v in boxes[e["id"]]], level[e["id"]]] for e in rest],
                     "mesas": mesas, "moved": len(moved), "objects": len(rest)}
        print(f"== {name}")
        print("   near:", res[name]["near_share"])
        print("   chat:", stats)
        print("   actions:", actions)
        print("   peak:", peak, "drops:", drops)
        print(f"   moved {len(moved)} of {len(rest)}; groups:", [(g["n"], g["levels"], g["center"], g["top_y"], g["bases"], g["kinds"], g["on_objects"]) for g in groups[:6]])
    (OUT / "branches.json").write_text(json.dumps(res))


if __name__ == "__main__":
    main()

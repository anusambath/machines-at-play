#!/usr/bin/env python3
"""Second pass on structure history.
1) Per-minute series per session: objects resting on objects, tallest column, objects on mesa tops
   (excluding the Rock at its spawn), so drops (take-downs, collapses) are visible.
2) Every moment where the stacked count falls by >= 2 within a minute: what was there just before (boxes),
   so we can see and draw structures that were removed or collapsed.
Writes out/history.json."""
import json, math, sqlite3
import zstandard
from structures import analyse_state, clusters, kind, R, OUT

D = zstandard.ZstdDecompressor()
ROCK_SPAWN = (-31.4, 3.05, 26.9)


def main():
    hist = {}
    for sess in sorted(R.glob("session_*")):
        k = sess.name[-2:]
        db = sqlite3.connect(f"file:{sess / 'recording.clawrec'}?mode=ro", uri=True)
        rows = db.execute("select time_ms, data from checkpoints order by tick").fetchall()
        t0 = rows[0][0]
        series, snaps, last = [], [], -1
        for t, blob in rows:
            b = int((t - t0) // 20000)  # every 20 s
            if b == last:
                continue
            last = b
            mins = (t - t0) / 60000
            if mins < 0.5:
                continue
            st = json.loads(D.decompress(blob, max_output_size=1 << 30))
            loose, boxes, support, level, base = analyse_state(st)
            rest = [e for e in loose if support[e["id"]][0] != "air"]
            ids = {e["id"] for e in rest}
            stacked = [i for i in ids if support[i][0] == "obj"]
            onm = [e for e in rest if base(e["id"])[0] == "mesa" and math.dist(e["position"], ROCK_SPAWN) > 1.0]
            lv = max([level[i] for i in ids] or [0])
            # the stacked structures right now: clusters containing a stacked object
            groups = [g for g in clusters(rest, boxes) if any(support[i][0] == "obj" for i in g)]
            desc = []
            for g in groups:
                es = [e for e in rest if e["id"] in g]
                desc.append({"n": len(g), "levels": max(level[i] for i in g),
                             "center": [round(sum(e["position"][0] for e in es) / len(es), 1), round(sum(e["position"][2] for e in es) / len(es), 1)],
                             "top_y": round(max(boxes[i][4] for i in g), 2),
                             "kinds": {kk: sum(1 for e in es if kind(e) == kk) for kk in ("Block", "Rock", "Ring")},
                             "boxes": [[kind(e), [round(v, 2) for v in boxes[e["id"]]], level[e["id"]]] for e in es]})
            series.append({"t": round(mins, 2), "stacked": len(stacked), "levels": lv, "onmesa": len(onm), "groups": desc})
        drops = []
        for i in range(3, len(series)):
            prev = max(series[i - 3:i], key=lambda s: s["stacked"])
            if prev["stacked"] - series[i]["stacked"] >= 2 and (not drops or series[i]["t"] - drops[-1]["t"] > 1.5):
                drops.append({"t": series[i]["t"], "before_t": prev["t"], "from": prev["stacked"], "to": series[i]["stacked"],
                              "before": prev["groups"], "after": series[i]["groups"]})
        hist[k] = {"series": [{kk: s[kk] for kk in ("t", "stacked", "levels", "onmesa")} for s in series], "drops": drops,
                   "peak_groups": max(series, key=lambda s: (s["stacked"], s["levels"]))}
        print(f"== S{k}")
        line = " ".join(f"{int(s['t']):02d}:{s['stacked']}/{s['levels']}" for s in series[::3])
        print("   stacked/levels per minute:", line)
        for d in drops:
            big = [g for g in d["before"] if g["n"] >= 2]
            print(f"   DROP at {d['t']:.1f} (from {d['before_t']:.1f}): stacked {d['from']} -> {d['to']}; before:",
                  [(g["n"], g["levels"], g["center"], g["top_y"], g["kinds"]) for g in big][:4])
    (OUT / "history.json").write_text(json.dumps(hist))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build reports/two-agents/report2.html from analysis/report2.template.html plus figures drawn from
data/two-agents/derived/{structures,snapshots,branches}.json (paths in analysis/paths.py).

Placeholders in the template:
  {{island_map}}            top-down map of the island (mesas, spawns, items)
  {{elev:SS:x0:x1:z0:z1:title}}  front elevation (seen from the south) of everything inside a window
  {{top:SS:x0:x1:z0:z1}}     top view of the same kind of window
  {{finals}}                small multiples: where things ended up, all 10 sessions
  {{complexity}}            chart of structure complexity per session
  {{src:REL|NEEDLE}}        source link: the first line of data/two-agents/REL containing NEEDLE (see
                            analysis/citations.py); several sources separated by ';;'. Any needle that is not
                            found stops the build with exit 1.
Run:  python3 analysis/build_report.py   (stdlib only)
"""
import paths  # repo paths from .env (analysis/paths.py)
import json, re, html, sys
import citations
from pathlib import Path

HERE = Path(__file__).parent  # template location
S = json.loads((paths.OUT / "structures.json").read_text())
SNAP = json.loads((paths.OUT / "snapshots.json").read_text()) if (paths.OUT / "snapshots.json").exists() else {}
STATE = {}
COL = {"Block": "#9a8f82", "Rock": "#5d5753", "Ring": "#e9c440"}
MESA = "#c8a07a"
GROUND = "#9fdcc4"


def esc(t):
    return html.escape(str(t))


BR = json.loads((paths.OUT / "branches.json").read_text()) if (paths.OUT / "branches.json").exists() else {}


def mesas(s):
    if STATE.get("branch"):
        return BR[STATE["branch"]]["mesas"]
    return S[s]["mesas"]


def objs(s, which="final"):
    if STATE.get("branch"):
        return BR[STATE["branch"]]["final_all"]
    if STATE.get("key"):
        return SNAP[STATE["key"]]["all"]
    return S[s][which]["all"]


def inwin(b, x0, x1, z0, z1):
    return b[3] > x0 and b[0] < x1 and b[5] > z0 and b[2] < z1


def elevation(s, x0, x1, z0, z1, title, width=520):
    fixed = None
    if "|scale=" in title:
        title, fs = title.split("|scale="); fixed = float(fs)
    ycut = 999
    if "|ymax=" in title:
        title, yc = title.split("|ymax="); ycut = float(yc)
    skip = set()
    if "|skip=" in title:
        title, sk = title.split("|skip=")
        skip = set(sk.split(","))
    items = [(k, b, lv) for k, b, lv in objs(s) if inwin(b, x0, x1, z0, z1)]
    items = [it for it in items if it[1][4] <= ycut]
    ms = [(n, b) for n, b in mesas(s) if inwin(b, x0, x1, z0, z1) and n not in skip]
    ymax = max([b[4] for _, b, _ in items] + [b[4] for _, b in ms] + [1.0])
    ymax = min(ymax, 26) + 0.6
    if fixed and "ymaxfix" in STATE:
        ymax = STATE["ymaxfix"]
    sc = width / (x1 - x0)
    h = ymax * sc + 44
    if h > 420:
        sc = 380 / ymax; h = ymax * sc + 44
    if fixed:
        sc = fixed; h = ymax * sc + 44
    w = (x1 - x0) * sc
    X = lambda x: (x - x0) * sc
    Y = lambda y: h - 18 - y * sc
    out = [f'<svg viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}" class="fig" role="img" aria-label="{esc(title)}">',
           f'<rect x="0" y="0" width="{w:.0f}" height="{h:.0f}" fill="#f6f8fb"/>',
           f'<rect x="0" y="{Y(0):.1f}" width="{w:.0f}" height="18" fill="{GROUND}"/>']
    labels = []
    for n, b in sorted(ms, key=lambda m: -m[1][5]):
        bx0, bx1 = max(b[0], x0), min(b[3], x1)
        top = min(b[4], ymax)
        out.append(f'<rect x="{X(bx0):.1f}" y="{Y(top):.1f}" width="{(bx1-bx0)*sc:.1f}" height="{top*sc:.1f}" fill="{MESA}" stroke="#a9825d" stroke-width="0.6"/>')
        labels.append(f'<text x="{X((bx0+bx1)/2):.1f}" y="{Y(top)+13:.1f}" class="lbl" text-anchor="middle">{esc(n) if (bx1-bx0)*sc > 44 else ""}</text>')
    out.extend(labels)
    for k, b, lv in sorted(items, key=lambda it: -it[1][5]):
        y0, y1 = b[1], b[4]
        if k == "Ring":
            # Seen from the side, the torus (outer radius 1.8 m, tube radius 0.28 m, as in the renderer)
            # is a band one tube thick with rounded ends. Darker caps mark where the tube is cut by the view.
            cx, cy = (b[0] + b[3]) / 2, (b[1] + b[4]) / 2
            out.append(f'<rect x="{X(cx-1.8):.1f}" y="{Y(cy+0.28):.1f}" width="{3.6*sc:.1f}" height="{0.56*sc:.1f}" rx="{0.28*sc:.1f}" '
                       f'fill="{COL[k]}" stroke="#8a6d12" stroke-width="0.7"><title>Ring (torus), top y={cy+0.28:.2f}</title></rect>')
            for ex in (cx - 1.52, cx + 1.52):
                out.append(f'<circle cx="{X(ex):.1f}" cy="{Y(cy):.1f}" r="{0.28*sc:.1f}" fill="#d4ab22" stroke="#8a6d12" stroke-width="0.5"/>')
            continue
        out.append(f'<rect x="{X(b[0]):.1f}" y="{Y(y1):.1f}" width="{(b[3]-b[0])*sc:.1f}" height="{max(1.5,(y1-y0)*sc):.1f}" '
                   f'fill="{COL[k]}" stroke="#3c3833" stroke-width="0.7" opacity="0.95"><title>{k}, level {lv}, top y={y1:.2f}</title></rect>')
    out.append(f'<text x="6" y="14" class="cap">{esc(title)}</text>')
    out.append(f'<text x="6" y="29" class="lbl">from the south, 1 m = {sc:.0f} px</text></svg>')
    return "".join(out)


def topview(s, x0, x1, z0, z1, width=300, title=""):
    sc = width / (x1 - x0)
    h = (z1 - z0) * sc
    X = lambda x: (x - x0) * sc
    Z = lambda z: (z1 - z) * sc
    out = [f'<svg viewBox="0 0 {width:.0f} {h:.0f}" width="{width:.0f}" height="{h:.0f}" class="fig" role="img" aria-label="top view">',
           f'<rect width="{width}" height="{h:.0f}" fill="{GROUND}"/>']
    for n, b in mesas(s):
        if inwin(b, x0, x1, z0, z1):
            out.append(f'<rect x="{X(b[0]):.1f}" y="{Z(b[5]):.1f}" width="{(b[3]-b[0])*sc:.1f}" height="{(b[5]-b[2])*sc:.1f}" fill="{MESA}" stroke="#a9825d"/>')
    for k, b, lv in sorted(objs(s), key=lambda it: it[1][4]):
        if inwin(b, x0, x1, z0, z1):
            if k == "Ring":
                # from above: a hollow circle, outer radius 1.8 m, hole radius 1.24 m
                cx, cz = (b[0] + b[3]) / 2, (b[2] + b[5]) / 2
                out.append(f'<circle cx="{X(cx):.1f}" cy="{Z(cz):.1f}" r="{1.52*sc:.1f}" fill="none" stroke="{COL[k]}" '
                           f'stroke-width="{max(1.5, 0.56*sc):.1f}"><title>Ring</title></circle>')
                for r in (1.8, 1.24):
                    out.append(f'<circle cx="{X(cx):.1f}" cy="{Z(cz):.1f}" r="{max(0.6, r*sc):.1f}" fill="none" stroke="#8a6d12" stroke-width="0.5"/>')
                continue
            shade = max(0.35, 1 - 0.07 * (lv - 1))
            out.append(f'<rect x="{X(b[0]):.1f}" y="{Z(b[5]):.1f}" width="{(b[3]-b[0])*sc:.1f}" height="{(b[5]-b[2])*sc:.1f}" fill="{COL[k]}" '
                       f'fill-opacity="{shade:.2f}" stroke="#3c3833" stroke-width="0.6"><title>{k}, level {lv}</title></rect>')
    if title:
        out.append(f'<text x="5" y="13" class="cap">{esc(title)}</text>')
    out.append('</svg>')
    return "".join(out)


def island_map():
    x0, x1, z0, z1, sc = -66, 56, -62, 62, 4.4
    w, h = (x1 - x0) * sc, (z1 - z0) * sc
    X = lambda x: (x - x0) * sc
    Z = lambda z: (z1 - z) * sc
    out = [f'<svg viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}" class="fig" role="img" aria-label="island map">',
           f'<rect width="{w:.0f}" height="{h:.0f}" fill="#bfe3f2"/>',
           f'<rect x="{X(-50):.0f}" y="{Z(50):.0f}" width="{96*sc:.0f}" height="{100*sc:.0f}" fill="{GROUND}"/>']
    for n, b in sorted(mesas("01"), key=lambda m: m[1][4]):
        top = b[4]
        shade = 1 - min(top, 20) / 34
        col = f"rgb({int(200*shade+40)},{int(160*shade+30)},{int(122*shade+20)})"
        out.append(f'<rect x="{X(b[0]):.1f}" y="{Z(b[5]):.1f}" width="{(b[3]-b[0])*sc:.1f}" height="{(b[5]-b[2])*sc:.1f}" fill="{col}" stroke="#6d5238"><title>{n}, top y={top:.0f}</title></rect>')
        side = {"Spire": (-62, -33), "Summit": (-62, -28), "TowerBase": (-62, -23), "TallMesa": (-62, -18), "SteppingStone": (-62, -11)}
        if n in side:
            lx, lz = side[n]
            out.append(f'<line x1="{X(lx)+70:.0f}" y1="{Z(lz)-3:.0f}" x2="{X((b[0]+b[3])/2):.0f}" y2="{Z((b[2]+b[5])/2):.0f}" stroke="#6d5238" stroke-width="0.6"/>')
            out.append(f'<text x="{X(lx):.0f}" y="{Z(lz):.0f}" class="lbl">{n} ({top:.0f} m)</text>')
            continue
        lx, lz = (b[0] + b[3]) / 2, b[2] - 1.6
        if n == "LowStep":
            lx, lz = b[0] - 1, (b[2] + b[5]) / 2
            out.append(f'<text x="{X(lx):.0f}" y="{Z(lz):.0f}" class="lbl" text-anchor="end">{n} ({top:.0f} m)</text>')
            continue
        out.append(f'<text x="{X(lx):.0f}" y="{Z(lz):.0f}" class="lbl" text-anchor="middle">{n} ({top:.0f} m)</text>')
    pts = [(-3, 0, "#d8453b", "Eko"), (3, 0, "#3b6fd8", "Nova")]
    for x, z, c, n in pts:
        out.append(f'<circle cx="{X(x):.0f}" cy="{Z(z):.0f}" r="5" fill="{c}"/><text x="{X(x):.0f}" y="{Z(z)+16:.0f}" class="lbl" text-anchor="middle">{n}</text>')
    out.append(f'<rect x="{X(14.5):.0f}" y="{Z(-0.5):.0f}" width="9" height="9" fill="{COL["Block"]}" stroke="#333"/><text x="{X(15)+12:.0f}" y="{Z(-1)+8:.0f}" class="lbl">12 blocks</text>')
    out.append(f'<rect x="{X(-33):.0f}" y="{Z(28.3):.0f}" width="13" height="10" fill="{COL["Rock"]}"/><text x="{X(-31.4):.0f}" y="{Z(31):.0f}" class="lbl" text-anchor="middle">Rock</text>')
    out.append(f'<circle cx="{X(40):.0f}" cy="{Z(-42):.0f}" r="7" fill="none" stroke="{COL["Ring"]}" stroke-width="4"/><text x="{X(40):.0f}" y="{Z(-42)+20:.0f}" class="lbl" text-anchor="middle">Ring</text>')
    out.append(f'<text x="{w-10:.0f}" y="18" class="lbl" text-anchor="end">N ↑ (+z) · E → (+x) · 10 m = {10*sc:.0f} px</text></svg>')
    return "".join(out)


def finals():
    cells = []
    for s in sorted(S):
        cells.append(f'<figure class="mini">{topview(s, -50, 46, -50, 50, width=190)}<figcaption>Session {int(s)}</figcaption></figure>')
    return '<div class="minis">' + "".join(cells) + "</div>"


def complexity():
    rows = []
    for s in sorted(S):
        p = S[s]["peak"]
        g = S[s]["final"]["groups"]
        rows.append((int(s), p["levels"], p["on_obj"], max(x["n"] for x in g), p["top_y"]))
    w, h, pad = 640, 250, 40
    bw = (w - pad * 2) / len(rows)
    vmax = 24
    Y = lambda v: h - 30 - v / vmax * (h - 60)
    out = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" class="fig" role="img" aria-label="complexity chart">',
           f'<rect width="{w}" height="{h}" fill="#f6f8fb"/>']
    for v in (0, 4, 8, 12, 16, 20, 24):
        out.append(f'<line x1="{pad}" x2="{w-pad}" y1="{Y(v):.0f}" y2="{Y(v):.0f}" stroke="#dde3ea"/><text x="{pad-6}" y="{Y(v)+4:.0f}" class="lbl" text-anchor="end">{v}</text>')
    series = [("levels", 1, "#d8453b", "tallest column"),
              ("on_obj", 2, "#3b6fd8", "objects on objects"),
              ("n", 3, "#7a9a3a", "pieces in largest structure")]
    for i, (_, idx, col, _) in enumerate(series):
        for j, r in enumerate(rows):
            x = pad + j * bw + 6 + i * (bw - 12) / 3
            v = r[idx]
            out.append(f'<rect x="{x:.1f}" y="{Y(v):.1f}" width="{(bw-12)/3-1:.1f}" height="{Y(0)-Y(v):.1f}" fill="{col}"><title>S{r[0]}: {v}</title></rect>')
    for j, r in enumerate(rows):
        out.append(f'<text x="{pad + j*bw + bw/2:.0f}" y="{h-12}" class="lbl" text-anchor="middle">S{r[0]}</text>')
    lx = pad
    for _, _, col, name in series:
        out.append(f'<rect x="{lx}" y="8" width="10" height="10" fill="{col}"/><text x="{lx+14}" y="17" class="lbl">{name}</text>')
        lx += 14 + len(name) * 6.2 + 14
    out.append('</svg>')
    return "".join(out)


SRC = re.compile(r"\{\{src:([^}]*)\}\}")


def sources(t):
    """Replace every {{src:...}} with source links; exit 1 listing any that do not resolve."""
    bad = []

    def one(m):
        links = []
        for part in m.group(1).split(";;"):
            rel, _, needle = part.partition("|")
            try:
                r = citations.resolve(paths.REPO, "data/two-agents/" + rel.strip(), html.unescape(needle))
            except LookupError as e:
                bad.append(str(e))
                continue
            links.append(f'<a class="src" href="{esc(r["url"])}">{esc(r["label"])}</a>')
        return " ".join(links)
    t = SRC.sub(one, t)
    if bad:
        for b in bad:
            print("unresolved citation:", b, file=sys.stderr)
        sys.exit(1)
    return t


def main():
    t = (HERE / "report2.template.html").read_text(encoding="utf-8")
    t = t.replace("{{island_map}}", island_map()).replace("{{finals}}", finals()).replace("{{complexity}}", complexity())

    def el(m):
        s, x0, x1, z0, z1, title = m.group(1), *map(float, m.group(2, 3, 4, 5)), m.group(6)
        return elevation(s, x0, x1, z0, z1, title)

    def tv(m):
        s, x0, x1, z0, z1 = m.group(1), *map(float, m.group(2, 3, 4, 5))
        return topview(s, x0, x1, z0, z1, width=260, title="from above")
    t = re.sub(r"\{\{elev:(\d\d):([-\d.]+):([-\d.]+):([-\d.]+):([-\d.]+):([^}]*)\}\}", el, t)
    def sn(m):
        key, x0, x1, z0, z1, title = m.group(1), *map(float, m.group(2, 3, 4, 5)), m.group(6)
        STATE["key"] = key
        try:
            return elevation(key[:2], x0, x1, z0, z1, title)
        finally:
            STATE["key"] = None
    def br(m):
        name, x0, x1, z0, z1, title = m.group(1), *map(float, m.group(2, 3, 4, 5)), m.group(6)
        STATE["branch"] = name
        try:
            return elevation("10", x0, x1, z0, z1, title)
        finally:
            STATE["branch"] = None

    def brtop(m):
        name, x0, x1, z0, z1, w = m.group(1), *map(float, m.group(2, 3, 4, 5)), int(m.group(6) or 260)
        STATE["branch"] = name
        try:
            return topview("10", x0, x1, z0, z1, width=w, title="from above")
        finally:
            STATE["branch"] = None
    t = re.sub(r"\{\{branch:([\w.-]+):([-\d.]+):([-\d.]+):([-\d.]+):([-\d.]+):([^}]*)\}\}", br, t)
    t = re.sub(r"\{\{btop:([\w.-]+):([-\d.]+):([-\d.]+):([-\d.]+):([-\d.]+):?(\d*)\}\}", brtop, t)
    t = re.sub(r"\{\{snap:(\d\d@[\d.]+):([-\d.]+):([-\d.]+):([-\d.]+):([-\d.]+):([^}]*)\}\}", sn, t)
    t = re.sub(r"\{\{top:(\d\d):([-\d.]+):([-\d.]+):([-\d.]+):([-\d.]+)\}\}", tv, t)
    t = sources(t)
    paths.REPORTS.mkdir(parents=True, exist_ok=True)
    (paths.REPORTS / "report2.html").write_text(t, encoding="utf-8")
    print("wrote", paths.REPORTS / "report2.html", len(t), "bytes")


main()

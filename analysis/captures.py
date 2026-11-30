"""Still images of report highlights, taken from the session recordings.

Reads analysis/captures.json (a list of shots) and writes reports/two-agents/img/<id>.jpg (960x540).
For each recording it starts one `clawblox replay` server, seeks to the shot time, plays at 0.1x and
takes a screenshot with headless Windows Edge (WSL interop), then converts it with Pillow.

    $MAP_PYTHON analysis/captures.py                 all shots
    $MAP_PYTHON analysis/captures.py --only s10_gate one shot (repeatable)
    $MAP_PYTHON analysis/captures.py --port 9760     replay port (the next port serves the page wrapper)

Shot fields:
    id       output name (img/<id>.jpg)
    session  "01".."10" (runs/session_NN, world-run) or a branch name (runs-branches/<b>, world-branch)
    t        mm:ss from recording start (the clock of chat_*.md), turned into a tick with the
             recording's checkpoints table
    view     "follow:<player>" or "cam:x,y,z[,zoom[,yaw[,pitch]]]": the renderer's ?follow= or
             ?cam=&zoom=&yaw=&pitch= (zoom scales the 25 m orbit; yaw is the camera's bearing from
             the point, 0 = north, 180 = south; pitch is its elevation in degrees, default 45)
    caption  what the image shows

Edge takes its screenshot at the page's load event, which comes before the renderer has drawn the
world. So Edge opens a small wrapper page (served here on port+1) that holds the replay view in a
full-window iframe and delays its own load event with a slow image request.
"""
import argparse
import http.server
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import paths
from PIL import Image, ImageStat

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "captures.json"
IMG = paths.REPORTS / "img"
EDGE = "/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
W, H = 960, 540
MAX_BYTES = 130 * 1024
RESERVED = [(8080, 8080), (4000, 4000), (9600, 9621), (9700, 9724)]  # live world, LiteLLM, dashboards, replays


def port_ok(p):
    return 1024 < p < 65535 and not any(a <= p <= b for a, b in RESERVED)


def secs(mmss):
    m, s = mmss.split(":")
    return int(m) * 60 + int(s)


def view_query(view):
    kind, _, arg = view.partition(":")
    if kind == "follow" and arg:
        return {"follow": arg.lower()}
    if kind == "cam":
        v = [float(x) for x in arg.split(",")]
        if 3 <= len(v) <= 6:
            q = {"cam": ",".join(f"{x:g}" for x in v[:3])}
            for key, x in zip(("zoom", "yaw", "pitch"), v[3:]):
                q[key] = f"{x:g}"
            return q
    raise ValueError(f"bad view {view!r}: use follow:<name> or cam:x,y,z[,zoom[,yaw[,pitch]]]")


def recording(session):
    if session.isdigit():
        return paths.RUNS / f"session_{int(session):02d}" / "recording.clawrec", paths.DUO_RUNS_ROOT / "worlds" / "world-run"
    return paths.BRANCHES / session / "recording.clawrec", paths.DUO_RUNS_ROOT / "worlds" / "world-branch"


def tick_at(rec, secs_from_start):
    """The tick at a recording time (ms from start, the chat clock). Uses the recording's
    checkpoints(tick, time_ms): the server ran a little faster than the nominal 60 ticks/s."""
    db = sqlite3.connect(f"file:{rec}?mode=ro", uri=True)
    try:
        rows = db.execute("SELECT tick, time_ms FROM checkpoints ORDER BY tick").fetchall()
    finally:
        db.close()
    ms = secs_from_start * 1000
    for (t0, m0), (t1, m1) in zip(rows, rows[1:]):
        if m0 <= ms <= m1:
            return round(t0 + (t1 - t0) * (ms - m0) / max(1, m1 - m0))
    raise SystemExit(f"{secs_from_start} s is outside {rec}")


def clawblox():
    exe = shutil.which("clawblox") or str(Path.home() / ".local" / "bin" / "clawblox")
    if not Path(exe).exists():
        sys.exit("clawblox not found")
    return exe


def api(port, path, method="GET"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=b"" if method == "POST" else None)
    with urllib.request.urlopen(req, timeout=5) as r:
        body = r.read()
    try:
        return json.loads(body)
    except ValueError:
        return body


def wait_info(port, proc, limit=120):
    end = time.time() + limit
    while time.time() < end:
        if proc.poll() is not None:
            raise RuntimeError(f"replay exited with {proc.returncode}")
        try:
            return api(port, "/replay/info")
        except OSError:
            time.sleep(1)
    raise RuntimeError(f"replay on {port} not ready after {limit} s")


class Wrapper(http.server.BaseHTTPRequestHandler):
    """GET /?src=<url>&ms=<n>: the url in a full-window iframe; load waits for GET /slow?ms=<n>."""

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == "/slow":
            time.sleep(min(int(q.get("ms", ["0"])[0]), 60000) / 1000)
            self.send(b"GIF89a\x01\x00\x01\x00\x00\x00\x00;", "image/gif")
        elif u.path == "/":
            src = q.get("src", [""])[0]
            if not src.startswith("http://localhost:"):
                return self.send_error(400)
            ms = int(q.get("ms", ["0"])[0])
            html = ('<!doctype html><style>html,body{margin:0;height:100%;overflow:hidden;background:#000}'
                    'iframe{border:0;width:100%;height:100%;display:block}img{position:absolute;width:1px;height:1px}</style>'
                    f'<iframe src="{src.replace(chr(34), "%22")}"></iframe><img src="/slow?ms={ms}" alt="">')
            self.send(html.encode(), "text/html; charset=utf-8")
        else:
            self.send_error(404)

    def send(self, body, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def win_temp():
    out = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    return Path(subprocess.run(["wslpath", "-u", out], capture_output=True, text=True, check=True).stdout.strip())


def winpath(p):
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()


def edge_shot(url, png, tmp, settle_ms):
    profile = Path(tempfile.mkdtemp(prefix="edge-", dir=tmp))
    try:
        subprocess.run([EDGE, "--headless=new", f"--user-data-dir={winpath(profile)}", "--use-angle=swiftshader",
                        "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", f"--window-size={W},{H}",
                        "--hide-scrollbars", f"--timeout={settle_ms + 25000}", f"--screenshot={winpath(png)}", url],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=settle_ms / 1000 + 90)
    except subprocess.TimeoutExpired:
        print("  Edge did not exit in time", flush=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def blank(png):
    # No file, or the empty viewer (a dark gradient); a drawn world has far more contrast.
    return not png.exists() or max(ImageStat.Stat(Image.open(png).convert("L")).stddev) < 20


def to_jpeg(png, out):
    im = Image.open(png).convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    for q in (82, 76, 70, 64, 58, 52):
        im.save(out, "JPEG", quality=q, progressive=True, optimize=True)
        if out.stat().st_size <= MAX_BYTES:
            return q
    return q


def shoot_session(session, shots, port, tmp, settle_ms):
    rec, world = recording(session)
    if not rec.exists():
        raise SystemExit(f"missing recording {rec}")
    log = open(tmp / f"replay-{session}.log", "w")
    proc = subprocess.Popen([clawblox(), "replay", str(rec), "--port", str(port), "--world-dir", str(world)],
                            stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    try:
        wait_info(port, proc)
        for s in shots:
            tick = tick_at(rec, secs(s["t"]))
            # A paused replay sends nothing to a newly connected viewer, so play at the slowest
            # speed (0.1x): the picture is taken about 2 s of recording time after t.
            api(port, "/replay/pause", "POST")
            api(port, f"/replay/seek?tick={tick}", "POST")
            api(port, "/replay/speed?value=0.1", "POST")
            api(port, "/replay/play", "POST")
            time.sleep(1)
            q = urllib.parse.urlencode({"viewport": "1", "labels": "1", **view_query(s["view"])})
            src = f"http://localhost:{port}/?{q}"
            png = tmp / f"{s['id']}.png"
            for attempt, ms in enumerate((settle_ms, settle_ms * 2)):
                png.unlink(missing_ok=True)
                wrap = f"http://localhost:{port + 1}/?" + urllib.parse.urlencode({"src": src, "ms": ms})
                edge_shot(wrap, png, tmp, ms)
                if not blank(png):
                    break
                print(f"  {s['id']}: no usable screenshot (attempt {attempt + 1})", flush=True)
            else:
                raise RuntimeError(f"{s['id']}: no usable screenshot")
            out = IMG / f"{s['id']}.jpg"
            q = to_jpeg(png, out)
            print(f"{out.relative_to(paths.REPO)}  {session} {s['t']} tick {tick} {s['view']}  q{q} {out.stat().st_size // 1024} KB", flush=True)
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=15)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        log.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=9760)
    ap.add_argument("--only", action="append", default=[], metavar="ID")
    ap.add_argument("--settle", type=float, default=15, help="seconds the page gets to draw (default 15)")
    a = ap.parse_args()
    if not (port_ok(a.port) and port_ok(a.port + 1)):
        sys.exit(f"port {a.port}/{a.port + 1} is reserved (8080, 4000, 9600-9621, 9700-9724)")
    shots = json.loads(SHOTS.read_text())
    if a.only:
        unknown = set(a.only) - {s["id"] for s in shots}
        if unknown:
            sys.exit(f"unknown shot id(s): {', '.join(sorted(unknown))}")
        shots = [s for s in shots if s["id"] in a.only]
    for s in shots:
        view_query(s["view"])
    IMG.mkdir(parents=True, exist_ok=True)
    by_session = {}
    for s in shots:
        by_session.setdefault(s["session"], []).append(s)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", a.port + 1), Wrapper)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    tmp = Path(tempfile.mkdtemp(prefix="map-captures-", dir=win_temp()))
    try:
        for session, group in by_session.items():
            shoot_session(session, group, a.port, tmp, int(a.settle * 1000))
    finally:
        server.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

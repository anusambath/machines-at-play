#!/usr/bin/env python3
"""Focused physics test: place the wedge and the plank on OPEN FLAT GROUND next to the
character (no mesa navigation), then walk up each to see whether a character climbs the slope.
A plank used as a ramp obeys the same slope rule as the wedge, so this answers both.

    objtest2.py [--port 8082]
"""
import json, math, os, signal, subprocess, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402

mapenv.load()
WORLD = os.environ.get("OBJTEST_WORLD_DIR") or sys.exit("set OBJTEST_WORLD_DIR to the world copy with the test objects")
CLAWBLOX = str(Path(os.environ["DUO_HOME"]) / "bin" / "clawblox-run")
PORT = 8082
FEET = 2.55
OUT = Path(os.environ["DUO_RUNS_ROOT"]) / "test-runs" / "objtest"
OUT.mkdir(parents=True, exist_ok=True)
BASE = f"http://127.0.0.1:{PORT}"
LOG = open(OUT / "objtest2.log", "w", buffering=1)
R = {}


def log(*a):
    m = " ".join(str(x) for x in a); print(m, flush=True); LOG.write(m + "\n")


def http(method, path, body=None, session=None, timeout=10):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if session:
        req.add_header("X-Session", session)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


env = dict(os.environ); env["PATH"] = str(Path.home() / ".local/bin") + ":" + env.get("PATH", "")
world = subprocess.Popen([CLAWBLOX, "run", WORLD, "--port", str(PORT)], stdout=open(OUT / "world2.log", "wb"),
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env=env)


def stop():
    try:
        os.killpg(world.pid, signal.SIGINT); world.wait(timeout=20)
    except Exception:
        try: os.killpg(world.pid, signal.SIGKILL)
        except Exception: pass


def r3(v): return [round(x, 2) for x in v] if v else v

try:
    for _ in range(120):
        try: http("GET", "/api.md", timeout=2); break
        except Exception: time.sleep(1)
    S = http("POST", "/join?name=Tester")["session"]
    time.sleep(2)

    def obs(): return http("GET", "/observe", session=S)
    def meattr(o): return (o["player"].get("attributes") or {})
    def pos(o=None): return (o or obs())["player"]["position"]
    def result(o=None): return meattr(o or obs()).get("LastActionResult")
    def ent(name, o=None):
        for e in ((o or obs())["world"].get("entities") or []):
            if e.get("name") == name: return e
        return None
    def act(kind, data=None):
        http("POST", "/input", {"type": kind, "data": data or {}}, session=S); time.sleep(0.4); return result()
    def move(t, timeout=14, settle=1.0):
        act("MoveTo", {"position": list(t)}); end = time.time() + timeout; prev = None; still = 0
        peak = pos()[1]
        while time.time() < end:
            time.sleep(0.2); p = pos(); peak = max(peak, p[1])
            if math.hypot(p[0]-t[0], p[2]-t[2]) < 0.5: break
            if prev and math.dist(p, prev) < 0.02:
                still += 0.2
                if still >= settle: break
            else: still = 0
            prev = p
        return pos(), peak

    # Ground top near the open test area (z = -20, well away from mesas).
    gt = 0.0
    for e in obs()["world"]["entities"]:
        if (e.get("attributes") or {}).get("RenderRole") == "Ground":
            top = e["position"][1] + e["size"][1] / 2
            if abs(e["position"][0]) < 40 and abs(e["position"][2] + 20) < 40:
                gt = max(gt, top)
    log("ground top near test area:", gt)
    R["ground_top"] = gt

    def run_climb(name, pick_at, size, rot, place_xyz, approach, over, label, place_from=None):
        # pick up
        px, pz = pick_at[0], pick_at[2]
        move((px, FEET, pz - 4)); move((px, FEET, pz - 2.2))
        res = act("Pickup", {"position": [px, pick_at[1], pz]})
        log(name, "pickup:", res)
        R[name + "_pickup"] = res
        if res == "PickupFailed:AlreadyHolding":
            # drop whatever is held far away, then retry
            act("Place", {"position": [px, pick_at[1] + 0.4, pz], "rotation": {"yaw": 0, "pitch": 0, "roll": 0}})
            time.sleep(1); res = act("Pickup", {"position": [px, pick_at[1], pz]})
            log(name, "pickup retry:", res); R[name + "_pickup"] = res
        if res != "PickupSuccess":
            return
        # carry to the place spot (standing clear of where the object will land), then place
        pf = place_from or [place_xyz[0], 0, place_xyz[2] - 4.5]
        move((pf[0], FEET, pf[2]))
        res = act("Place", {"position": place_xyz, "rotation": rot})
        log(name, "place on open ground:", res, "target", r3(place_xyz))
        R[name + "_place"] = {"result": res, "target": r3(place_xyz)}
        time.sleep(3)
        e = ent(name)
        log(name, "settled at", r3(e["position"]), "anchored", e.get("anchored"))
        R[name + "_settled"] = {"pos": r3(e["position"]), "anchored": e.get("anchored")}
        if res != "PlaceSuccess":
            return
        before = e["position"]
        # walk from the low side up and over
        move((approach[0], FEET, approach[2]), timeout=8)
        (p, peak) = move((over[0], FEET, over[2]), timeout=16)
        moved = round(math.dist(before, ent(name)["position"]), 3)
        top_y = before[1] + size[1] / 2 + FEET
        log(name, label, "-> final", r3(p), "peak y", round(peak, 2), "(slope top ~", round(top_y, 2), "); object moved", moved)
        R[name + "_climb"] = {"final": r3(p), "peak_y": round(peak, 2), "slope_top_feet_y": round(top_y, 2),
                              "climbed": peak > before[1] + size[1] / 2 + FEET - 0.8, "object_moved": moved}
        # step off and drop it back out of the way
        move((over[0], FEET, over[2] + 6), timeout=8)

    # Wedge 7x3.5x3, slope rises +x(low) -> -x(high). Place centre at (0, gt+1.75, -20).
    run_climb("Wedge_1", [7, 1.75, 6], [7, 3.5, 3], {"yaw": 0, "pitch": 0, "roll": 0},
              [0, gt + 3.5/2 + 0.4, -20], approach=[5.5, 0, -20], over=[-5.5, 0, -20],
              label="walk up the 27deg wedge (+x low to -x high)")

    # Plank 1.2 wide x 0.4 thick x 8 long, pitched into a ~14deg ramp along z.
    pitch = -math.degrees(math.asin(2.0 / 8.0))
    run_climb("Plank_1", [-7, 0.2, 6], [1.2, 0.4, 8], {"yaw": 0, "pitch": round(pitch, 2), "roll": 0},
              [12, gt + 1.6, -20], approach=[12, 0, -25], over=[12, 0, -15.5],
              label=f"walk up the plank ramp (pitch {pitch:.1f})", place_from=[15.5, 0, -20])

    (OUT / "results2.json").write_text(json.dumps(R, indent=2))
    log("done; results2.json written")
finally:
    stop()

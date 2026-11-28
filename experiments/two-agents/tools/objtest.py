#!/usr/bin/env python3
"""Scripted test of the plank and wedge in world-objects (no agents, no Bedrock).

Starts the world on a spare port, joins as "Tester" and uses the same HTTP actions the agents
have (MoveTo, Pickup, Place, Jump). Writes a log and results.json next to this script's output dir.

    objtest.py [--port 8082] [--out DIR] [--probe]
"""
import argparse, json, math, os, signal, subprocess, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402

mapenv.load()
WORLD = os.environ.get("OBJTEST_WORLD_DIR") or sys.exit("set OBJTEST_WORLD_DIR to the world copy with the test objects")
CLAWBLOX = str(Path(os.environ["DUO_HOME"]) / "bin" / "clawblox-run")
FEET = 2.55

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8082)
ap.add_argument("--out", default=str(Path(os.environ["DUO_RUNS_ROOT"]) / "test-runs" / "objtest"))
ap.add_argument("--probe", action="store_true", help="print the observation format and stop")
args = ap.parse_args()
OUT = Path(args.out); OUT.mkdir(parents=True, exist_ok=True)
BASE = f"http://127.0.0.1:{args.port}"
LOG = open(OUT / "objtest.log", "w", buffering=1)
results = {}


def log(*a):
    msg = " ".join(str(x) for x in a)
    print(msg, flush=True); LOG.write(msg + "\n")


def http(method, path, body=None, session=None, timeout=10):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if session:
        req.add_header("X-Session", session)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode(errors="replace")


env = dict(os.environ)
env["PATH"] = str(Path.home() / ".local/bin") + ":" + env.get("PATH", "")
world = subprocess.Popen([CLAWBLOX, "run", WORLD, "--port", str(args.port)], stdout=open(OUT / "world.log", "wb"),
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env=env)


def stop_world():
    try:
        os.killpg(world.pid, signal.SIGINT)
        world.wait(timeout=20)
    except Exception:
        try:
            os.killpg(world.pid, signal.SIGKILL)
        except Exception:
            pass


try:
    for _ in range(120):
        try:
            http("GET", "/api.md", timeout=2); break
        except Exception:
            time.sleep(1)
    else:
        raise SystemExit("world did not start; see world.log")
    S = http("POST", "/join?name=Tester")
    S = S.get("session") if isinstance(S, dict) else S
    log("joined, session ok:", bool(S))
    time.sleep(2)

    def obs():
        return http("GET", "/observe", session=S)

    if args.probe:
        o = obs()
        log("observe keys:", list(o.keys()) if isinstance(o, dict) else type(o))
        log(json.dumps(o, indent=1)[:3000])
        raise SystemExit(0)

    def me(o=None):
        o = o or obs()
        p = o.get("player") or o.get("self") or {}
        return p

    def my_pos(o=None):
        return me(o).get("position")

    def last_result(o=None):
        p = me(o)
        return (p.get("attributes") or {}).get("LastActionResult") or p.get("LastActionResult")

    def entity(name, o=None):
        o = o or obs()
        for e in (o.get("world") or {}).get("entities", []) or []:
            if e.get("name") == name:
                return e
        return None

    def act(kind, data=None):
        http("POST", "/input", {"type": kind, "data": data or {}}, session=S)
        time.sleep(0.4)
        return last_result()

    def move_to(target, timeout=12.0, settle=1.0):
        act("MoveTo", {"position": list(target)})
        end = time.time() + timeout
        prev, still = None, 0.0
        while time.time() < end:
            time.sleep(0.25)
            p = my_pos()
            if prev and math.dist(p, prev) < 0.02:
                still += 0.25
                if still >= settle:
                    break
            else:
                still = 0.0
            prev = p
            if math.hypot(p[0] - target[0], p[2] - target[2]) < 0.6:
                time.sleep(0.5)
                break
        return my_pos()

    def r3(v):
        return [round(x, 2) for x in v] if v else v

    o = obs()
    plank0, wedge0 = entity("Plank_1", o), entity("Wedge_1", o)
    log("start player", r3(my_pos(o)), "| plank", r3(plank0 and plank0["position"]), "| wedge", r3(wedge0 and wedge0["position"]))
    if not plank0 or not wedge0:
        log("entity names seen:", [e.get("name") for e in ((o.get("world") or {}).get("entities") or [])][:60])
        raise SystemExit("plank or wedge not in the observation")
    keep = ("name", "position", "size", "shape", "material", "anchored", "attributes")
    results["observation_entries"] = {"plank": {k: plank0.get(k) for k in keep},
                                      "wedge": {k: wedge0.get(k) for k in keep}}

    # --- Baselines: can the character get onto the two test mesas without help?
    move_to((8, FEET, 6))
    p = move_to((8, 2 + FEET, 18), timeout=10)
    results["baseline_low_mesa_top2"] = {"final": r3(p), "on_top": p[1] > 2 + FEET - 0.4}
    log("baseline: walk onto low mesa (top 2) ->", r3(p))
    act("Jump"); time.sleep(0.1)
    p = move_to((8, 2 + FEET, 18), timeout=6)
    results["baseline_low_mesa_jump"] = {"final": r3(p), "on_top": p[1] > 2 + FEET - 0.4}
    log("baseline: jump + walk onto low mesa ->", r3(p))
    move_to((20, FEET, 4))
    p = move_to((20, 4 + FEET, 16), timeout=10)
    results["baseline_mesa_top4"] = {"final": r3(p), "on_top": p[1] > 4 + FEET - 0.4}
    log("baseline: walk onto mesa (top 4) ->", r3(p))

    # --- Wedge: pick up, carry, place against the top-4 mesa's south face, walk up.
    w = entity("Wedge_1")["position"]
    move_to((w[0], FEET, w[2] - 3))
    res = act("Pickup", {"position": w})
    results["wedge_pickup"] = res
    log("wedge pickup at its centre:", res)
    move_to((20, FEET, 2))
    held = entity("Wedge_1")["position"]
    results["wedge_carried_at"] = r3(held)
    log("wedge while carried:", r3(held), "player", r3(my_pos()))
    target = [20, 1.75 + 0.1, 12 - 3.5 - 0.15]
    res = act("Place", {"position": target, "rotation": {"yaw": 90, "pitch": 0, "roll": 0}})
    results["wedge_place"] = {"target": target, "result": res}
    log("wedge place (slope rising north, toward the mesa):", res)
    time.sleep(2.5)
    we = entity("Wedge_1")
    results["wedge_after_place"] = {"position": r3(we["position"]), "rotation": we.get("rotation")}
    log("wedge settled at", r3(we["position"]))
    move_to((20, FEET, 1))
    p = move_to((20, 4 + FEET, 16), timeout=14)
    results["wedge_climb_mesa_top4"] = {"final": r3(p), "on_top": p[1] > 4 + FEET - 0.4}
    log("walk up the wedge onto the top-4 mesa ->", r3(p))
    we2 = entity("Wedge_1")
    results["wedge_moved_while_used"] = round(math.dist(we["position"], we2["position"]), 3)
    log("wedge moved while walked on by", results["wedge_moved_while_used"])
    move_to((20, 4 + FEET, 22))          # walk off the far side of the mesa
    p = move_to((20, FEET, 31), timeout=10)
    log("back on the ground ->", r3(p))

    # --- Plank: aim at the end (should fail), then at the centre, carry, place as a ramp, walk up.
    pk = entity("Plank_1")["position"]
    move_to((pk[0] + 2, FEET, pk[2]))
    end_point = [pk[0], pk[1], pk[2] + 3.5]
    res = act("Pickup", {"position": end_point})
    results["plank_pickup_at_end"] = res
    log("plank pickup aimed at its end:", res)
    res = act("Pickup", {"position": pk})
    results["plank_pickup_at_centre"] = res
    log("plank pickup aimed at its centre:", res)
    move_to((8, FEET, 3))
    held = entity("Plank_1")["position"]
    results["plank_carried_at"] = r3(held)
    log("plank while carried:", r3(held), "player", r3(my_pos()))
    pitch = -math.degrees(math.asin(2.0 / 8.0))
    target = [8, 1.3 + 0.15, 13.3 - 4 * math.cos(math.radians(pitch))]
    res = act("Place", {"position": target, "rotation": {"yaw": 0, "pitch": round(pitch, 2), "roll": 0}})
    results["plank_place_ramp"] = {"target": [round(x, 2) for x in target], "pitch": round(pitch, 2), "result": res}
    log(f"plank place as a ramp onto the low mesa (pitch {pitch:.1f}):", res)
    time.sleep(3)
    pe = entity("Plank_1")
    results["plank_after_place"] = {"position": r3(pe["position"]), "rotation": pe.get("rotation")}
    log("plank settled at", r3(pe["position"]))
    move_to((8, FEET, 2))
    p = move_to((8, 2 + FEET, 18), timeout=14)
    results["plank_climb_low_mesa"] = {"final": r3(p), "on_top": p[1] > 2 + FEET - 0.4}
    log("walk up the plank onto the low mesa ->", r3(p))
    pe2 = entity("Plank_1")
    results["plank_moved_while_used"] = round(math.dist(pe["position"], pe2["position"]), 3)
    log("plank moved while walked on by", results["plank_moved_while_used"])

    # --- Plank as a level bridge: from the top-4 mesa's west part... use the wedge top as one support.
    # (Tested only if the ramp worked: pick the plank back up from the mesa and lay it flat.)
    (OUT / "results.json").write_text(json.dumps(results, indent=2))
    log("done; results in", OUT / "results.json")
finally:
    stop_world()

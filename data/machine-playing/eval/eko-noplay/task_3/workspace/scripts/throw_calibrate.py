#!/usr/bin/env python3
"""Calibrate the Throw action's direction convention.

Pick up Rock_1, walk to open ground, make the player face a known direction,
then issue a sequence of Throw calls with simple unit directions and record
where the rock lands. Afterwards, pick it back up and repeat.

Never throws anywhere near the map edge (safe zone: |x| < 30, |z| < 30).
"""
import json
import math
import time
import urllib.request

BASE = "http://world"
SESSION = "97603c27-ee6a-4b94-b7b8-ce5bbb386340"


def req(m, p, body=None):
    headers = {"X-Session": SESSION}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + p, data=data, method=m, headers=headers)
    with urllib.request.urlopen(r, timeout=15) as resp:
        return json.loads(resp.read().decode())


def obs():
    return req("GET", "/observe")


def act(t, d=None):
    return req("POST", "/input", {"type": t, "data": d or {}})


def find(name):
    for e in obs()["world"]["entities"]:
        if e["name"] == name:
            return e
    return None


def wait_until(predicate, max_wait=15.0, step=0.15):
    t0 = time.time()
    while time.time() - t0 < max_wait:
        if predicate():
            return True
        time.sleep(step)
    return False


def moveto_sync(x, z, tol=1.5):
    act("MoveTo", {"position": [x, 0, z]})
    def arrived():
        p = obs()["player"]["position"]
        return math.hypot(p[0] - x, p[2] - z) <= tol
    wait_until(arrived)


def face(dx, dz):
    """Set player heading by moving a tiny step in (dx,dz)."""
    p = obs()["player"]["position"]
    nx = p[0] + 0.5 * dx / math.hypot(dx, dz)
    nz = p[2] + 0.5 * dz / math.hypot(dx, dz)
    moveto_sync(nx, nz, tol=0.3)


def throw_and_measure(direction, speed, origin):
    """Throw with the given direction+speed, wait for rest, return end pos."""
    r = act("Throw", {"direction": direction, "speed": speed})
    res = r["player"]["attributes"].get("LastActionResult")
    time.sleep(2.5)  # wait for physics
    rock = find("Rock_1")
    if rock is None:
        return None, res
    rp = rock["position"]
    return (rp[0] - origin[0], rp[1] - origin[1], rp[2] - origin[2]), res


def pickup_rock():
    rock = find("Rock_1")
    if rock is None:
        return False
    rp = rock["position"]
    moveto_sync(rp[0], rp[2], tol=2.5)
    r = act("Pickup", {"position": rp})
    return r["player"]["attributes"].get("LastActionResult") == "PickupSuccess"


def main():
    # Fetch rock
    rock = find("Rock_1")
    print(f"Rock_1 start: {rock['position']}")
    moveto_sync(rock["position"][0], rock["position"][2], tol=2.5)
    ok = pickup_rock()
    print(f"picked up: {ok}")

    # Go to open ground, face +x (east) by walking east briefly
    moveto_sync(-5, -5, tol=1.0)
    face(1, 0)  # try to face +x
    p = obs()["player"]
    print(f"origin: {p['position']}  view: ({p['attributes']['ViewForwardX']:.2f},{p['attributes']['ViewForwardY']:.2f},{p['attributes']['ViewForwardZ']:.2f})")

    origin = p["position"]
    # Place rock back where we want, then pick up and throw with +x, +y, +z
    # Use small speeds so it lands nearby and never near an edge.
    tests = [
        ("direction=[1,0,0]  (east)", [1, 0, 0], 5),
        ("direction=[0,0,1]  (north)", [0, 0, 1], 5),
        ("direction=[-1,0,0] (west)",  [-1, 0, 0], 5),
        ("direction=[0,0,-1] (south)", [0, 0, -1], 5),
        ("direction=[0,1,0]  (up)",    [0, 1, 0], 5),
    ]
    for label, d, s in tests:
        if not find("Rock_1"):
            print("rock missing, stop")
            return
        rock = find("Rock_1")
        if rock["position"][1] < 10:  # on ground
            moveto_sync(rock["position"][0], rock["position"][2], tol=2.5)
            pickup_rock()
            moveto_sync(-5, -5, tol=1.0)
            face(1, 0)
        p = obs()["player"]["position"]
        delta, res = throw_and_measure(d, s, p)
        print(f"{label}: result={res}  delta_from_me=({delta[0]:+.2f},{delta[1]:+.2f},{delta[2]:+.2f})")


if __name__ == "__main__":
    main()

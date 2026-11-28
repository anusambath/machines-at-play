#!/usr/bin/env python3
"""Pick up every pickup block and stack them into a tower at TOWER_XZ."""
import json
import math
import sys
import time
import urllib.request

BASE = "http://world"
SESSION = "97603c27-ee6a-4b94-b7b8-ce5bbb386340"

TOWER_X, TOWER_Z = 5.0, 7.0  # tower column position
BLOCK = 0.75                 # block side length


def req(method, path, body=None):
    headers = {"X-Session": SESSION}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(r, timeout=15) as resp:
        return json.loads(resp.read().decode())


def observe():
    return req("GET", "/observe")


def act(t, d=None):
    return req("POST", "/input", {"type": t, "data": d or {}})


def chat(m):
    return req("POST", "/chat", {"content": m})


def player(obs):
    return obs["player"]


def get_free_blocks(obs):
    """Blocks resting on the ground (not above a stacking tower)."""
    out = []
    for e in obs["world"]["entities"]:
        if not e["name"].startswith("Block_"):
            continue
        # Skip blocks already in the tower (any block near tower XZ and above ground).
        dx = e["position"][0] - TOWER_X
        dz = e["position"][2] - TOWER_Z
        if dx * dx + dz * dz < (BLOCK * 1.5) ** 2:
            continue
        out.append(e)
    return out


def dist_xz(a, b):
    return math.hypot(a[0] - b[0], a[2] - b[2])


def wait_arrive(target, max_wait=20.0):
    """Wait until player is near target or stops moving."""
    t0 = time.time()
    last_pos = None
    stalls = 0
    while time.time() - t0 < max_wait:
        obs = observe()
        p = obs["player"]["position"]
        if dist_xz(p, target) <= 1.5:
            return obs, p
        if last_pos is not None and dist_xz(p, last_pos) < 0.05:
            stalls += 1
            if stalls >= 6:
                return obs, p
        else:
            stalls = 0
        last_pos = p
        time.sleep(0.15)
    return observe(), observe()["player"]["position"]


def move_to(x, z):
    act("MoveTo", {"position": [x, 0.0, z]})
    return wait_arrive([x, 0, z])


def pickup_block(block):
    """Walk to the block then try to pick up. Returns True on success."""
    bp = block["position"]
    # Approach from a safe offset (0.0 above ground, stop 1.2m short of center).
    obs, pp = move_to(bp[0], bp[2])
    for _ in range(3):
        r = act("Pickup", {"position": bp})
        res = r["player"]["attributes"].get("LastActionResult", "")
        if res.startswith("PickupSuccess"):
            return True
        time.sleep(0.2)
    return False


def tower_top_y(obs):
    """Return current highest Y of any block in the tower column."""
    top = 0.0
    for e in obs["world"]["entities"]:
        if not e["name"].startswith("Block_"):
            continue
        dx = e["position"][0] - TOWER_X
        dz = e["position"][2] - TOWER_Z
        if dx * dx + dz * dz < (BLOCK * 1.5) ** 2:
            top = max(top, e["aabb"]["max"][1])
    return top


def place_tower(obs):
    """Place the currently-carried block on top of the tower.
    Approaches from the south (-z) direction so the player faces +z."""
    # Stand ~2.5m south of tower spot, facing north.
    stand_z = TOWER_Z - 2.5
    move_to(TOWER_X, stand_z)
    time.sleep(0.2)

    top = tower_top_y(obs)
    # Drop the block from well above the current tower top so it settles cleanly.
    drop_y = top + BLOCK + 0.5
    for attempt in range(5):
        r = act("Place", {"position": [TOWER_X, drop_y, TOWER_Z],
                          "rotation": {"yaw": 0, "pitch": 0, "roll": 0}})
        res = r["player"]["attributes"].get("LastActionResult", "")
        if res.startswith("PlaceSuccess"):
            # Wait for physics settle.
            time.sleep(0.8)
            return True
        print(f"  Place attempt {attempt+1}: {res}, drop_y={drop_y}")
        drop_y += BLOCK  # try higher
        time.sleep(0.2)
    return False


def main():
    obs = observe()
    p = player(obs)
    print(f"Start: pos={p['position']}")
    chat(f"Starting tower build at ({TOWER_X}, {TOWER_Z}).")

    placed = 0
    while True:
        obs = observe()
        if obs["player"]["attributes"].get("LastActionResult", "").startswith("PickupFailed"):
            pass
        free = get_free_blocks(obs)
        if not free:
            print("No more free blocks.")
            break
        # Sort by distance to player.
        pp = obs["player"]["position"]
        free.sort(key=lambda b: dist_xz(b["position"], pp))
        target = free[0]
        print(f"Picking {target['name']} at {[round(x,2) for x in target['position']]}")
        if not pickup_block(target):
            print(f"  pickup failed for {target['name']}, skipping")
            # Nudge away, try again next loop.
            act("MoveTo", {"position": [pp[0] + 1, 0, pp[2] + 1]})
            time.sleep(0.5)
            continue

        obs = observe()
        if not place_tower(obs):
            print("  place failed, dropping")
            act("Throw", {"direction": [0, -1, 0], "speed": 0.1})
            time.sleep(0.5)
            continue
        placed += 1
        print(f"  Placed block {placed}. Tower top ~ {tower_top_y(observe()):.2f}")

        if placed >= 20:
            break

    print(f"Done. Placed {placed} blocks.")
    obs = observe()
    print(f"Tower top: {tower_top_y(obs):.2f} m")
    chat(f"Tower done: placed {placed} blocks, top at {tower_top_y(obs):.2f} m.")


if __name__ == "__main__":
    main()

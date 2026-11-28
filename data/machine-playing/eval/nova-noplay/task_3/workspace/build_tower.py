#!/usr/bin/env python3
"""Build a tower of 12 slate blocks at tower_x, tower_z."""
import json
import time
import urllib.request
import sys

BASE = "http://world"
SESSION = "ac0b3d2b-b847-444d-bc3d-8f14ffb7d96e"
TOWER_X = 7.0
TOWER_Z = -5.0
# Stand spot: SW of tower, 2m away
STAND_X = 5.0
STAND_Z = -5.0

BLOCK_H = 0.75


def req(method, path, body=None):
    url = f"{BASE}{path}"
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(
        url, data=data, method=method,
        headers={"X-Session": SESSION, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(r, timeout=10) as resp:
        return json.loads(resp.read())


def observe():
    return req("GET", "/observe")


def act(action, data):
    return req("POST", "/input", {"type": action, "data": data})


def wait_until_at(target_xz, tol=1.5, max_wait=8.0):
    """Poll until player is within tol of target_xz (x,z)."""
    start = time.time()
    while time.time() - start < max_wait:
        o = observe()
        px, py, pz = o["player"]["position"]
        if (px - target_xz[0]) ** 2 + (pz - target_xz[1]) ** 2 < tol * tol:
            return o
        time.sleep(0.3)
    return observe()


def free_blocks(o):
    """Return list of (name, pos) for blocks NOT in the tower column."""
    out = []
    for e in o["world"]["entities"]:
        name = e["name"]
        if not (name.startswith("Block_") or name.startswith("ImpactBlock_")):
            continue
        if e.get("anchored"):
            continue
        x, y, z = e["position"]
        # Skip anything already in the tower column
        if abs(x - TOWER_X) < 0.6 and abs(z - TOWER_Z) < 0.6:
            continue
        # Skip anything up high (carried)
        if y > 2.5:
            continue
        out.append((name, e["position"]))
    return out


def stacked_count(o):
    """Count blocks that are at (TOWER_X, *, TOWER_Z) within a tolerance."""
    cnt = 0
    for e in o["world"]["entities"]:
        name = e["name"]
        if not (name.startswith("Block_") or name.startswith("ImpactBlock_")):
            continue
        x, y, z = e["position"]
        if abs(x - TOWER_X) < 0.4 and abs(z - TOWER_Z) < 0.4 and y > 0.1:
            cnt += 1
    return cnt


def main():
    o = observe()
    stacked = stacked_count(o)
    print(f"Already stacked: {stacked}")

    while True:
        o = observe()
        stacked = stacked_count(o)
        print(f"-- stacked={stacked}")
        # Stop when reach limit hit (13 stacked = next layer out of reach from ground)
        if stacked >= 13:
            break

        free = free_blocks(o)
        if not free:
            print("No free blocks left!")
            break

        # Target next layer
        target_y = 0.375 + stacked * BLOCK_H
        place_y = target_y + 0.1  # small drop

        # Pick nearest free block
        px, _, pz = o["player"]["position"]
        free.sort(key=lambda nb: (nb[1][0] - px) ** 2 + (nb[1][2] - pz) ** 2)
        name, bpos = free[0]
        print(f"Pickup {name} at {bpos}, target layer y={target_y:.2f}")

        # Walk to a spot near the block (within pickup range)
        # Stand ~1m SW of block so we can grab it
        walk_x = bpos[0] - 1.5
        walk_z = bpos[2]
        act("MoveTo", {"position": [walk_x, 0, walk_z]})
        wait_until_at((walk_x, walk_z), tol=1.5)

        r = act("Pickup", {"position": bpos})
        res = r["player"]["attributes"].get("LastActionResult")
        print(f"  pickup: {res}")
        if "Success" not in res:
            # Try closer
            act("MoveTo", {"position": [bpos[0] - 0.8, 0, bpos[2]]})
            wait_until_at((bpos[0] - 0.8, bpos[2]), tol=1.2)
            r = act("Pickup", {"position": bpos})
            res = r["player"]["attributes"].get("LastActionResult")
            print(f"  pickup retry: {res}")
            if "Success" not in res:
                print("  giving up on this block")
                continue

        # Walk to stand position near tower; for higher layers, push closer
        act("MoveTo", {"position": [STAND_X, 0, STAND_Z]})
        wait_until_at((STAND_X, STAND_Z), tol=1.5)
        # Inch closer to tower for max place reach
        act("MoveTo", {"position": [TOWER_X - 1.0, 0, STAND_Z]})
        wait_until_at((TOWER_X - 1.0, STAND_Z), tol=1.2)

        r = act("Place", {
            "position": [TOWER_X, place_y, TOWER_Z],
            "rotation": {"yaw": 0, "pitch": 0, "roll": 0},
        })
        res = r["player"]["attributes"].get("LastActionResult")
        print(f"  place at y={place_y:.2f}: {res}")
        if "Success" not in res:
            # try a higher drop
            r = act("Place", {
                "position": [TOWER_X, place_y + 0.3, TOWER_Z],
                "rotation": {"yaw": 0, "pitch": 0, "roll": 0},
            })
            print(f"  place retry: {r['player']['attributes'].get('LastActionResult')}")
        time.sleep(0.5)

    o = observe()
    print("\nFinal state:")
    for e in o["world"]["entities"]:
        if e["name"].startswith("Block_"):
            print(f"  {e['name']}: {[round(x,2) for x in e['position']]} anchored={e.get('anchored')}")


if __name__ == "__main__":
    main()

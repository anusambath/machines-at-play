#!/usr/bin/env python3
"""Helper for interacting with the Mesa World API."""
import json
import os
import sys
import time
import urllib.request

BASE = os.environ.get("WORLD_BASE", "http://world")
SESSION = os.environ.get("WORLD_SESSION", "97603c27-ee6a-4b94-b7b8-ce5bbb386340")


def _req(method, path, body=None):
    url = BASE + path
    data = None
    headers = {"X-Session": SESSION}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())


def observe():
    return _req("GET", "/observe")


def act(action_type, data=None):
    return _req("POST", "/input", {"type": action_type, "data": data or {}})


def chat(msg):
    return _req("POST", "/chat", {"content": msg})


def player(obs=None):
    obs = obs or observe()
    return obs["player"]


def entities(obs=None):
    obs = obs or observe()
    return obs["world"]["entities"]


def blocks(obs=None):
    """Return pickup blocks (name starts with Block_)."""
    return [e for e in entities(obs) if e["name"].startswith("Block_")]


def wait_until_near(target, max_ticks=200, eps=2.0):
    """Wait until the player is within `eps` horizontal distance of target, or we stop moving."""
    last_pos = None
    stalls = 0
    for _ in range(max_ticks):
        obs = observe()
        p = obs["player"]["position"]
        dx = p[0] - target[0]
        dz = p[2] - target[2]
        d = (dx * dx + dz * dz) ** 0.5
        if d <= eps:
            return True, p, d
        if last_pos is not None:
            mv = ((p[0] - last_pos[0]) ** 2 + (p[2] - last_pos[2]) ** 2) ** 0.5
            if mv < 0.05:
                stalls += 1
                if stalls >= 5:
                    return False, p, d
            else:
                stalls = 0
        last_pos = p
        time.sleep(0.1)
    return False, last_pos, d


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "observe"
    if cmd == "observe":
        obs = observe()
        p = obs["player"]
        print(f"tick={obs['tick']}  pos={p['position']}  action={p['attributes'].get('LastActionResult')}")
        bs = blocks(obs)
        print(f"blocks: {len(bs)}")
        for b in bs:
            print(f"  {b['name']}: pos={[round(x,2) for x in b['position']]}")
    elif cmd == "moveto":
        pos = [float(x) for x in sys.argv[2:5]]
        r = act("MoveTo", {"position": pos})
        print(f"tick={r['tick']} moving toward {pos}")
    elif cmd == "waitmove":
        target = [float(x) for x in sys.argv[2:5]]
        ok, p, d = wait_until_near(target)
        print(f"ok={ok} pos={p} dist={d:.2f}")
    elif cmd == "pickup":
        pos = [float(x) for x in sys.argv[2:5]]
        r = act("Pickup", {"position": pos})
        pa = r["player"]["attributes"]
        print(f"tick={r['tick']} action={pa.get('LastActionResult')}")
    elif cmd == "place":
        pos = [float(x) for x in sys.argv[2:5]]
        body = {"position": pos, "rotation": {"yaw": 0, "pitch": 0, "roll": 0}}
        r = act("Place", body)
        pa = r["player"]["attributes"]
        print(f"tick={r['tick']} action={pa.get('LastActionResult')}")
    elif cmd == "stop":
        r = act("Stop")
        print(f"tick={r['tick']}")
    elif cmd == "chat":
        chat(" ".join(sys.argv[2:]))
    elif cmd == "player":
        p = player()
        print(json.dumps(p, indent=2))

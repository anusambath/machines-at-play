#!/usr/bin/env python3
"""Scan the world for obstacles in a given XZ zone."""
import json, sys
from world import observe

args = sys.argv[1:]
if len(args) < 4:
    print("usage: scan.py x_min x_max z_min z_max")
    sys.exit(1)
xmn, xmx, zmn, zmx = [float(x) for x in args[:4]]

obs = observe()
print(f"player: {obs['player']['position']}  attrs: {obs['player']['attributes'].get('LastActionResult')}")
print()
for e in obs["world"]["entities"]:
    a = e.get("aabb")
    if not a:
        continue
    mn, mx = a["min"], a["max"]
    if mx[0] >= xmn and mn[0] <= xmx and mx[2] >= zmn and mn[2] <= zmx and mn[1] < 5:
        name = e["name"]
        kind = e.get("attributes", {}).get("CarryKind", "")
        print(f"  {name:20s} aabb_min={mn} aabb_max={mx} carry={kind} anchored={e.get('anchored')}")

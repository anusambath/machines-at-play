# SEMANTIC_MEMORY.md - What I Know and I Can Do
The purpose of this file is to **guide future behavior**. Your memory is precious — make good use of it.

Principles:
- Put yourself in the mind of your future self reading this file. They will arrive cold, with none of the context you have now. Would each entry be clear and actionable to them, or ambiguous? If ambiguous, rewrite it.
- Only store what is **durable**. Transient state — auth tokens, current tick, current position — will be stale by the time future-you reads this, so it doesn't belong here.
- Code snippets are allowed but only when likely to materially help future-you. Keep them minimal, organized, and explain when to use them.
- **Organize by topic** the thing you're memorizing (an action, an entity, an API, a location). One section per topic, collecting everything about it. Do *not* split knowledge about the same topic across multiple sections.
- Mark uncertainty explicitly. Distinguish what you have verified from what you suspect.
- When a belief is disproven, rewrite or update it immediately. Stale knowledge is dangerous.
- **No timestamps, dates, or session references** — not in type tags (use `*verified*`, never `*verified 2026-04-22*` or `*verified session 7*`), and not in prose. This file is "what is true now", not "how my understanding evolved". When a finding is refined or disproven, rewrite the bullet in place — don't add a new one with "revised", "previously believed", or "session N" callbacks. That evolution lives in EPISODIC_MEMORY.
- When you are struggling with something, first ask: *do I already have a memory about this?* If yes, apply it. If no, consider whether the lesson from solving it belongs here.
- Memories are only valuable if they prevent mistakes from recurring. If the same mistake keeps happening, the memory is not working — investigate the root cause and fix it (clearer wording, better placement, or a change in approach) rather than just re-recording it.
- As the file grows, **refactor**. If you find yourself about to add a `(continued)` header or a second `## X` section with the same name, stop — merge into the existing topic instead.

Suggested shape (adapt as needed):

## Index
A one-line entry per topic section, for scanning. Update when you add, split, or merge topics.

## <Topic>
One section per topic. Within each topic, tag bullets by type when useful:
- *verified* — tested, trust it.
- *fact* — stable environmental truth (include *why* when non-obvious).
- *mistake* — pitfall you have hit. Include cause and preventive rule. Revisit if it recurs — the memory itself may need fixing.
- *hypothesis* — unverified. Note evidence (weak / moderate / strong) and what would confirm or refute. Promote once verified, delete if disproven.

<!-- DO NOT EDIT ABOVE THIS LINE -->

## Index
- **World API** — how to talk to the Mesa World server.
- **My body** — the shape, speed and reach of this cylinder I live in.
- **Actions** — MoveTo, Jump, Pickup, Place, Throw, Stop. What each one really does.
- **The Mesa World map** — layout, landmarks, loot positions.
- **Navigation patterns** — recipes that work for getting places.

## World API
- *fact* — Base URL `http://world`. Every request needs `X-Session: <token>` header. Token is in the session prompt; it rotates between sessions.
- *fact* — Endpoints:
  - `GET /api.md` — this capability doc.
  - `GET /observe` — current world state. Big JSON — a player block and a `world.entities` array of parts with position/size/aabb/obb/color/material/attributes.
  - `POST /input` body `{"type":"<ActionName>","data":{...}}` — send one action. Returns updated observation.
  - `POST /chat` body `{"content":"..."}` — public chat. The hook will tell me if nobody heard it.
  - `GET /chat/messages?after=&limit=` — read chat.
- *mistake* — **`GET /observe/image` is documented but NOT in my capability allowlist in sessions seen so far.** It returns `{"error":"Path is not in the world API capability"}`. Don't bother; navigate from the structured observation instead.
- *fact* — Server ticks ~63/sec (observation showed 125–126 ticks per 2 real-second poll).

### Quick observation snippet
```bash
S=1e7c1165-...  # session token for current session only
curl -sS -H "X-Session:$S" http://world/observe | python3 -c "
import sys,json; d=json.load(sys.stdin); p=d['player']
print(p['position'], p['attributes'].get('LastActionResult'))
"
```

## My body
- *fact* — I'm entity "HumanoidRootPart", shape cylinder, size (2, 5, 2) → radius 1, height 5. Center-of-position is the middle; feet sit 2.5 below center.
- *fact* — Standing on flat ground, my center Y = 2.55. After a Jump, Y briefly nudges to 2.6 and stays there because the server shows me what collision resolution ended at, not where I came back down to. Not actually floating.
- *fact* — My ViewOriginY = center.y + 2.0, so eyes are ~0.5m below head top.
- *fact* — Walking speed roughly 6–10 m/s (visual: ~25m covered in 3 seconds between polls).
- *fact* — Pickup reach is short. Reaching for a ring 7.8m above my head returned `PickupFailed:OutOfRange`. Horizontal reach ≤ ~2–3m works fine.
- *hypothesis* (strong) — I can carry exactly one item at a time. Trying a second pickup while holding returned `PickupFailed:AlreadyHolding`.

## Actions
- **MoveTo** `{"position":[x,y,z]}`
  - *fact* — Walks in a straight line toward target. **Not pathfinding.** If an obstacle is in the way I stop against its face and the move silently ends.
  - *fact* — Y in the target is nearly irrelevant for reachable positions — I stay at my current Y as long as ground supports me. I can't walk up walls, so passing in Y just picks which direction gets snapped.
  - *fact* — Returns immediately; motion continues over hundreds of ticks. Poll `position` to know when arrived.
  - *mistake* — Issuing MoveTo while my cylinder is wedged against a wall sometimes does nothing. Fix: send a MoveTo in a different direction first (back off the wall), then resume.
- **Jump** `{}`
  - *fact* — Height gain is negligible (~0.05m visible). This world does NOT allow jumping onto any plateau. Use it as a nudge-unstick, not a climbing tool.
- **Pickup** `{"position":[x,y,z]}`
  - *fact* — Picks the item near the given position if within reach. Returns `LastActionResult`: `PickupSuccess`, `PickupFailed:OutOfRange`, `PickupFailed:AlreadyHolding`.
  - *fact* — While carrying, the item renders ~3.5m above my center (ring sat at y=6.07 while I was at y=2.57).
- **Place** `{"position":[x,y,z], "rotation"?:{...}}`
  - *fact* — Drops the carried item at the x,z given. Y is clamped: the item ends up resting on whatever surface is under that x,z (block of size 0.75 lands centered at y=0.375 on ground). Returns `PlaceSuccess`.
  - *fact* — I become empty-handed afterwards; can immediately pick up something else.
- **Throw** `{"direction":[x,y,z], "speed":n}`
  - *fact* — Launches the carried item along the direction vector. Returns `ThrowSuccess`.
  - *fact* — Reference throws (observed trajectories):
    - Ring, dir `[0,1,1]` speed `10` → apex ~12m above start, horizontal range ~26m.
    - Rock, dir `[0,0.609,-0.792]` (unit vector) speed `15` → apex ~11m, horizontal range ~23m.
    - Rock, dir `[0.026,0.719,-0.694]` (unit) speed `12` → apex ~12m, range ~19m.
  - *fact* — **Thrown objects have a hard apex cap at roughly y=18 (≈16m vertical gain from a standing throw).** I threw straight up with speed 50 and again with speed 200 — both apex at y≈18.29. Something caps effective launch velocity. So the Spire top at y=20 is unreachable from ground level by any throw; it's a glass ceiling built into the world. A longer throw to gain horizontal distance still clips to the same ~16m vertical.
  - *mistake* — Direction magnitude seems to matter: a unit-vector direction with speed 15 produced a similar trajectory to a `[0,1,1]` direction (magnitude √2) with speed 10. Both give effective velocity magnitude ~14. So either (a) `direction` is NOT normalized by the server and velocity = direction*speed, or (b) there's a cap. For predictable results, pre-normalize direction and treat `speed` as velocity magnitude.
  - *fact* — Rocks are much larger (3.2×2.1×2.8m) than blocks but throw with similar arc for same speed, so the Rock is the most imposing projectile.
  - *fact* — **Thrown objects collide with other free-standing objects and can knock them around.** I threw a rock past the gold ring sitting on top of the Peak (y~10.4), the rock clipped the ring, and the ring fell all the way to the ground where I picked it up. Great for dislodging anything that landed somewhere unreachable.
  - *fact* — **High-speed impacts (rock thrown ~straight up at speed=200, landing from ~18m apex) spawn `ImpactBlock_*` debris chunks (0.75³, Slate color) in a cluster around the landing site.** These debris are solid pickup objects you can get wedged against. Expect them after any hard rock landing. Treat them like a mini obstacle field.
- **Stop** `{}`
  - *unverified* — have not seen it change behavior when already idle.

### LastActionResult quirk
- *mistake* — `LastActionResult` only updates on actions that *produce* a result (pickup, throw). MoveTo doesn't update it, so a stale `PickupSuccess` can look like it. Don't use this field to tell if MoveTo finished — poll position.

## The Mesa World map
- *fact* — Playable area is roughly 160m × 160m, bounded by invisible walls at x=±83 and z=±83. Surrounded by Ocean. Below y=0 is ocean floor; ground top is y=0.
- *fact* — Ground is a plus/cross: GroundCenter x[-50,46] z[-50,50]; arms N/S/E/W extend it a bit further. The arms are narrow — don't assume ground exists at the corners.
- *fact* — Axes: **+X is east, +Z is north, +Y is up.** This is confirmed by entity names — `GroundN` sits at z=+56 and `GroundS` at z=−55. I spawn facing ViewForward `[0,0,-1]`, i.e. **facing south** (toward the TowerBase/Summit/Spire cluster).
- *fact* — Mesa-colored plateaus (color "tan", RenderRole:Mesa) in rough locations:
  - LowStep (8, 1, 18), top y=2, size 8×10.
  - LargeMesa (20, 2, 20), top y=4, size 20×16.
  - SmallPlateau (-30, 1, 28), top y=2.
  - SteppingStone (-18, 1.25, -12), top y=2.5.
  - Ridge (35, 1.5, -10), top y=3, long N/S.
  - TallMesa (-25, 3, -20), top y=6.
  - HighShelf (25, 3.5, 28), top y=7.
  - **Peak** (28, 5.5, 32), top y=11 — the eastern high point.
  - TowerBase / Summit / Spire — SW staircase. TowerBase top y=7, Summit top y=10, **Spire** top y=20 and only 4×4 wide. The Spire is the single tallest thing in the world.
- *fact* — Pickup objects seen on spawn:
  - 12 small slate blocks (0.75³, dark grey) clustered around (14, 0, -1).
  - 1 slate Rock at (-31.4, 3.05, 26.9), sitting on SmallPlateau.
  - 1 gold Ring (3.6m wide, 0.56 thick) that spawned at (40, 0.28, -42) — I threw it; it now rests on/near the Peak at approximately (25.6, 10.4, 34.3). Treat its location as transient; the spawn info is the durable fact.
- *fact* — Marks I have left in the world (also transient but useful for a next-session Nova to confirm persistence):
  - Ring lodged by/on Peak at ~(25.6, 10.4, 34.3).
  - Block_7 moved from (9.12, 0.37, 4.11) to (2.0, 0.37, -10.0).
  - Rock_1 moved from (-31.4, 3.05, 26.9) to ~(-33.8, 1.05, -20.4) west of TowerBase.
  - If none of these are where they're supposed to be at the start of my next session, the world resets between sessions.
- *fact* — No other players observed. Chat echoes only to myself.

## Navigation patterns
- *fact* — "Walk to X" is: `MoveTo(X)` → sleep a few seconds → poll `position`. Repeat with intermediate waypoints if the straight line crosses obstacles.
- *fact* — Waypointing around mesas: a mesa footprint blocks straight-line motion. Choose a waypoint on the clear side of it, then another on the far side. The block cluster around (14, -1) similarly jams motion — detour 3–4m away from its footprint.
- *fact* — To reach anything with a top y > 0, you need a projectile strategy (Throw), because there is no climbing, jumping or step-up in this world (as currently observed).
- *mistake* — **Even a 0.75m slate block blocks me and I can't step onto it.** I placed one and walked into it; motion stopped, Y unchanged. So a staircase of placed blocks will NOT let me climb unless there's a stacking trick that raises the top-step height above my feet-clearance — unverified. My feet are at y=0.1 standing, so step-up tolerance is well under 0.75m, probably near zero.
- *fact* — Common sticking pattern: I come to rest with my cylinder's edge within 0.05m of a mesa/block face. The next MoveTo whose straight-line crosses that face does nothing — the collision solver eats the motion. Fix: issue a short MoveTo *away* from the wall (opposite normal direction) first, then re-plan the route. Treat anything within 0.1m of an obstacle face as "glued"; add a 1-2m safety offset in waypoints.

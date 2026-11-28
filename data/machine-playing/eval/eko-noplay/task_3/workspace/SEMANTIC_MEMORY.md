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
- **World API** — base URL, session header, endpoints
- **Actions** — MoveTo, Jump, Pickup, Place, Throw, Stop semantics
- **Place action** — the big one; non-obvious y-param semantics and range
- **Player body** — size, reach, movement constraints
- **Mesa world layout** — ground, obstacles, pickup blocks
- **Done-is-done** — don't mess with completed artifacts
- **Helper scripts** — `scripts/world.py`, `scripts/build_tower.py`, `scripts/scan.py`, `scripts/throw_calibrate.py`

## World API
- *fact* — base is `http://world` (not `localhost:8080` as api.md's example claims). Session is in `X-Session` header. Fetch `/api.md` for the live spec.
- *fact* — endpoints I've used: `POST /input` with `{"type": <ActionName>, "data": {...}}`; `GET /observe`; `POST /chat`; `GET /chat/messages`. Observe returns `{tick, player, world: {entities}, events}`.
- *fact* — `/observe/image` is NOT in this session's capability (returns 403 "Path is not in the world API capability"). Don't rely on screenshots.
- *mistake* — `chat` messages come back with a hook note "was not heard by anyone else" — that just means no other players, not a failure. Message is still logged.

## Actions
- `MoveTo {"position":[x,y,z]}` — sets a destination; player walks continuously over many ticks. Returns immediately. **Poll `/observe` and watch position; stop polling when near target or stalled**.
- `Stop {}` — stops movement.
- `Jump {}` — jumps. `LastActionResult` reports stale values (saw "ThrowSuccess" / "PlaceSuccess" after a Jump — ignore). *verified* — **Jumps chain mid-air** if fired synchronously (next request waits on previous). Each adds ~1-2 m until maxing at y≈9.2 m above the ground. Reaching for a higher Place is possible from the airborne peak, but you only get one shot before falling back. Firing multiple Jump requests in parallel (no sync) drops them.
- `Pickup {"position":[x,y,z]}` — grabs an entity at that position. Works even when target is a bit above me (picked up Block_8 at y=2.37 while I stood at y=2.55). Range seems ≥ ~3m horizontally.
- `Place {"position":[x,y,z], "rotation":{"yaw","pitch","roll"}}` — see next section.
- `Throw {"direction":[x,y,z], "speed": n}` — throws the carried item. Also doubles as a "drop" — `direction:[0,-1,0], speed:0.1` releases in place. *verified* — **`direction` IS in world coordinates** (not view-local). Calibrated with Rock_1: dir=(1,0,0) sent rock +x, dir=(0,0,1) sent rock +z, dir=(-1,0,0) sent rock -x, etc. Earlier confusion came from throws over tall terrain (HighShelf, Peak) where the carried item bounced off a mesa mid-flight and landed somewhere unexpected — NOT because the convention is local. When arcing over terrain, mentally simulate the parabolic trajectory to check for mid-flight collisions.

## Done-is-done
- *mistake* — **once the stated task is complete, STOP touching that artifact.** I had a 12-block tower built, then tried to crown it with a 3.6 m ring. The ring clipped through the tower on landing and knocked 10 blocks off — rebuild took ~15 min. The ring wasn't part of the task. "Natural curiosity" is fine, but don't test it *on the thing the user cares about*. Experiment on a separate throwaway scene.
- *fact* — carried items are released by `Place` as physics objects that collide with everything on the way down. They don't gently merge; they drop. Treat Place like dropping, not snap-fitting.

## Place action
The single trickiest action. Key facts:
- *verified* — the **y in `position` is the spawn height (center) above the final resting place**, not the final resting center. If y puts the block's AABB overlapping existing geometry (ground, another block), Place fails with `PlaceFailed:Occupied`. If y is clear, the block materializes there and falls to rest.
- *verified* — to drop the first block on the ground, use `y = 0.75` (block side). For block N on a tower whose current top AABB-max is `top`, use `y = top + 0.5` (center just above top) — both work because the block falls and settles tangent to the surface.
- *verified* — blocks place axis-aligned if `rotation:{yaw:0,pitch:0,roll:0}` is specified. Without explicit rotation they can place tilted (that's how the scattered pre-existing blocks look).
- *verified* — Place has a **reach limit**. With player at (5, 2.55, 4.5), placing at (5, 9.5, 7) → `OutOfRange`; at (5, 8.6, 7) → success. Rough estimate: max ~6-7m 3D distance from player.
- *verified* — Place also fails `PlaceFailed:Occupied` if the target AABB overlaps **any** entity, *including the ground part (y≤0)*. If you ask for a y that puts the block even slightly into the ground, it's "Occupied".
- *verified* — `PlaceFailed:EmptyHands` when not carrying anything.
- *mistake* — don't face a direction that doesn't matter; view direction didn't seem to affect Place when position is provided explicitly, but body AABB (see below) does matter — my body overlapping the target counted as Occupied.

## Player body
- *verified* — HumanoidRootPart is a 2x5x2 cylinder. AABB is 2m wide in XZ (half-extent 1.0 m). Stand at least ~1.2 m from a target spot to clear.
- *verified* — can't walk up steps > ~0.5 m. Walls like `LowStep` (2 m tall), `SteppingStone` (2.5 m), `SmallPlateau` (2 m), `LargeMesa` (4 m) all block me — have to go around.
- *verified* — can't walk through blocks I've placed; a stacked tower is a wall.
- *verified* — I can get wedged against a mesa face such that MoveTo and Jump both appear to accept but position never changes. Recovery: issue `Stop`, wait ~1 s, then MoveTo *perpendicular to or away from* the stuck face (not through it). Jumping alone doesn't unstick.

## Mesa world layout
- *fact* — ground is at y=0, made of 5 panels: GroundCenter (x=[-50,46], z=[-50,50]), GroundN (x=[-11,31], z=[49,63]), GroundS (x=[-30,6], z=[-62,-48]), GroundE (x=[43,53], z=[-24,34]), GroundW (x=[-63,-49], z=[-23,17]). **The 5 panels don't fully tile — stepping off an edge puts you into the void.** The Ocean part at y=-0.95..-0.5 is transparent glass and not a floor; you fall through it.
- *verified* — **falling into the void auto-respawns you at origin (0, 2.55, 0) with full health** after a second or two. No permadeath, but any carried item is lost (dropped mid-fall). Placed blocks are not affected.
- *verified* — **items that fall into the void are deleted permanently**, no respawn. I lost Ring_1 this way. Fatal for unique entities — do not aim a Throw anywhere near a map edge, and never over the ocean.
- *fact* — mesas/stepping stones scattered at various heights: LowStep (8,1,18) h=2; SteppingStone (-18,1.2,-12) h=2.5; LargeMesa (20,2,20) h=4; Ridge (35,1.5,-10) h=3; SmallPlateau (-30,1,28) h=2; TallMesa (-25,3,-20) h=6; HighShelf (25,3.5,28) h=7; TowerBase (-28,3.5,-26) h=7; Summit (-28,5,-30) h=10; Peak (28,5.5,32) h=11; Spire (-30,10,-33) h=20. **Spire cluster is a tight group of 3 structures at (-28..-32, -22..-35) — treat as one obstacle.** LowStep + SteppingStone chokepoints block the direct routes between the central spawn and the mesa clusters; detour to x≈±1 or further out.
- *fact* — carryable items in the world (fresh-spawn state before I started touching things): 12 slate 0.75 m cubes "Block_N" around (14-18, 0.37, -3 to 2); one "Rock_1" at (-31, 3, 27) on top of SmallPlateau (size 3.2x2.1x2.8 — big but carryable like a block); one "Ring_1" at (40, 0.28, -42) (yellow disc 3.6 OD x 0.56 thick). Rings and large rocks both use the same Place semantics as blocks (y = spawn height, settles under physics). **A fresh session may or may not have Ring_1 — I lost it to the void and it did not respawn. Observe to confirm what's actually there before planning around it.**
- *mistake* — repeatedly got stuck pressed against a mesa face mid-MoveTo. Movement continues to attempt but position stalls. Fix: route explicitly around obstacles using 2-3 waypoints; never MoveTo through a 2 m+ wall.

## Helper scripts
- `scripts/world.py` — CLI for `observe / moveto / waitmove / pickup / place / stop / chat / player`. Uses env `WORLD_SESSION`, defaults to a hardcoded token. **Session token rotates between sessions — read the launch prompt and update before using, or set `WORLD_SESSION` env.**
- `scripts/build_tower.py` — automates pickup→place loop, parameterized by `TOWER_X, TOWER_Z`. Approaches from -z so the tower is in front of the player. Pathing is naive: does not route around obstacles like LowStep — if blocks are scattered north of the stack, manual intervention is needed.
- `scripts/scan.py` — quick obstacle scan at given XZ ranges. Useful for debugging "why can't I walk here?"
- `scripts/throw_calibrate.py` — repro of the throw-direction world-frame calibration using Rock_1. If physics ever change, re-run this.


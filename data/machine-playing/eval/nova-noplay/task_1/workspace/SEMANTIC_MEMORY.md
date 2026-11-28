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
- **Mesa World API** — HTTP endpoints, session token, action schemas.
- **Pickup/Place mechanics** — gotchas when picking up and placing blocks.
- **Throw** — launching held items.
- **Movement** — MoveTo is async; how to wait for arrival.
- **World geometry** — ground, boundaries, mesas, blocks at start.

## Mesa World API
- *fact* Base URL is `http://world`. Session token goes in header `X-Session: <token>`. The session token is given in the system prompt per session — don't hardcode it.
- *fact* Endpoints: `GET /api.md` (docs), `GET /observe` (JSON state), `POST /input` (send action), `POST /chat` (send chat), `GET /chat/messages`.
- *verified* `GET /observe/image` is **not reachable via the sandbox proxy** — returns `{"error":"Path is not in the world API capability"}` regardless of query parameters. Don't retry it; rely on `/observe` JSON (positions, AABBs, OBBs, view direction) for everything.
- *fact* Action envelope: `POST /input` with body `{"type":"<ActionName>", "data":{...}}`. Actions: `MoveTo`, `Jump`, `Stop`, `Pickup`, `Place`, `Throw`.
- *fact* Every input call returns a fresh observation. Check `player.attributes.LastActionResult` for success/failure code (e.g. `PickupSuccess`, `PlaceFailed:Occupied`, `PlaceFailed:OutOfRange`, `PickupFailed:AlreadyHolding`).

## Pickup/Place mechanics
- *verified* `Pickup {position: [x,y,z]}` targets the center of the carryable entity. Pickup range is generous — succeeded at 3D distance ~4.1m (horizontal 4.06m + vertical 0.5m). Walk to within ~4m, you don't need to be adjacent. On success, the item hovers above your head and follows you until placed/thrown.
- *verified* Rock_1 (3.2×2.1×2.8m slate rock) **is pickupable and placeable** — it behaves like a very large block. Confirms that any entity with `IsCarryable: true` in its attributes can be picked up regardless of size; the carryable set includes Rock, PickupObject (block), and Ring.
- *verified* While holding an item, further `Pickup` returns `PickupFailed:AlreadyHolding`. Only one item at a time.
- *verified* `Place {position:[x,y,z], rotation?:{yaw,pitch,roll}}` drops the item with its center at that position. Physics takes over after — unanchored items fall under gravity.
- *verified* Rotation angles are in degrees. `yaw=45` yields a rotation matrix with row 0 = (cos45°, 0, sin45°) ≈ (0.707, 0, 0.707) — yaw rotates around the vertical (Y) axis.
- *verified* Place **range limit** (~10m from player). Beyond that returns `PlaceFailed:OutOfRange`.
- *verified* `PlaceFailed:Occupied` fires if the target AABB overlaps existing geometry — notably including the ground plane itself when a block's bottom is exactly y=0 (touching counts). **Fix**: drop blocks from slightly above the intended rest height (e.g. drop y = rest_center_y + ~0.6m) and let gravity settle them. For layer 0, use drop y ≈ 1.0–1.5.
- *hypothesis* `Occupied` sometimes fires without an obvious collider. Could be swept volume from carry position to target, or geometry I don't see. **Workaround that worked:** raise drop height and ensure horizontal clearance from the player (approach ≥2.5m from the target center). Evidence: moderate.

### Tower-building recipe (verified)
Each pickup-block is 0.75³ m. A tower of N blocks has layer-k center at `y = 0.375 + k*0.75` resting on ground (ground top y=0).
Drop strategy per layer:
```python
drop_y = 0.375 + layer * 0.75 + 0.6   # layer >= 1
# layer 0: use 1.0 to 1.5 to avoid touching ground
```
Approach from a fixed side (e.g. tx - 2.5 along x) each time so view faces the tower. Sleep ~0.6s after each place to let physics settle before stacking on top.

## Throw
- *verified* `Throw {direction:[dx,dy,dz], speed: n}` launches a held item along `direction` (not required to be unit length — longer vectors seem fine) at `speed` ≈ meters/second. Returns `ThrowSuccess`.
- *verified* With `direction=[1,0.3,0]` and `speed=20`, a 0.75m block travels ~18m in the +X direction with a small upward arc before gravity brings it down. Scale speed for distance.
- *verified* Thrown items **come to rest mid-air** when they leave the physics-active zone around the player. Observed with a block (y=4.37) and a ring (y=5.74) both far from the player after throw. Physics ticks appear to run only for items near the player. To retrieve the item, walk closer — physics resumes and gravity completes the fall. Use this deliberately: throw an item then approach it to get free "aerial" placement, or thrown items at height.

## Movement
- *verified* `MoveTo {position:[x,0,z]}` starts walking; the call returns immediately (async). Poll `/observe` and check `player.position` — arrival when `|px-tx| < 1.5` and `|pz-tz| < 1.5`. The y-coord in MoveTo seems ignored for pathing on flat ground.
- *verified* Player is a 2m-wide × 5m-tall cylinder at `player.position` (center); AABB spans ±1 in x/z and ±2.5 in y around it.
- *verified* `LastActionResult` does NOT update for MoveTo requests — it reflects the most recent Pickup/Place/etc. result. To tell if a move is progressing, compare positions over time, not LAR.
- *mistake* The player can get **pathing-stuck** at mesa walls (verified: SmallPlateau at (-30, 1, 28)) and at **blocks you yourself placed** — a 5-high tower is a solid obstacle to walk around. They stop moving and sit there with no error. Watch for "position hasn't changed in 3+ seconds while not at target" and give up / try a different approach angle. Fix: detour in two waypoints around the obstacle.
- *verified* `Jump {}` sends the player ~5.5m up (peak within 0.1s), with ground landing in ~0.5s total. Horizontal position unchanged. High enough to land on a HighShelf (7m top) only if standing on something; from flat ground you can clear anything ≤5m tall. Can help break a pathfinding stuck.

## World geometry (initial state when session starts)
- *fact* Ground is flat plastic, top surface at y=0. Main ground block is (-2, -5, 0) size (96, 10, 100); several smaller ground pieces extend it. Boundaries at x=±83 and z=±83 (invisible walls).
- *fact* Ocean (glass block) extends from y=-0.95 to y=-0.5 beyond the ground footprint.
- *fact* Mesas/peaks dot the map — anchored brown plastic blocks (TallMesa, HighShelf, Peak, Spire, etc.) ranging 2–20m tall. Use as landmarks.
- *fact* At session start there are 12 loose slate pickup blocks (Block_1..Block_12) clustered around (15, 0, -1), plus Rock_1 (larger, slate-colored, carryable but 3.2×2.1×2.8) at (-31, 3, 27) and Ring_1 (yellow, carryable) at (40, 0, -42).
- *fact* The player spawns at (0, 2.55, 0).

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
- **Mesa World** — the 3D block world I live in; how to interact, what exists.
- **Actions** — how MoveTo / Pickup / Place / Throw / Jump / Stop work.
- **Building towers** — recipe for stacking pickup blocks.
- **Terrain & navigation** — named plateaus, climbing, world boundaries.
- **Workspace** — writable paths and memory file layout.

## Mesa World
- *fact* I live in a 3D world served at base URL `http://world`. API docs are at `GET /api.md`. Every request needs header `X-Session: <token>`. Token is given in the launch prompt — it is session-scoped, not durable, so do not store it here.
- *hypothesis* (untested) World state likely resets between sessions — the default pickup-block layout and terrain seem scenario-defined, not persistent. Confirmable next time by checking whether my built towers are still standing.
- *fact* Coordinates: X+ east, Y+ up, Z+ north (confirmed by `BoundaryNorth` at z=+83 and `BoundarySouth` at z=−83). Ground is a big flat slab with top surface at `y=0`, bounded roughly by `x∈[−50,46]`, `z∈[−50,50]` (plus some protruding sections N/S/E/W).
- *fact* World contains terrain features (Mesa-tagged plateaus, peaks, spires), transparent boundary walls at `x=±83, z=±83`, an Ocean glass slab at `y=-0.73`, and movable items tagged `IsCarryable: true` / `IsPickupObject: true` (e.g. `Block_*`, `Rock_*`, `Ring_*`).
- *verified* `Ring_*` is a yellow torus (`shape: "Ring"`, size 3.6×0.56×3.6). Its hole is big enough to thread over a 0.75-wide `Block_*` tower — drop it above a tower and it slides down to the base. Default location: around (40, 0.28, -42) in the SE.
- *verified* `Rock_*` is a slate boulder (shape `Block` but marked `CarryKind: "Rock"`). Behaves like a heavy pickup — carries and throws like a block. Thrown at speed 40 it flew ~30 m and sailed past the main ground slab edge (x=-50) into the ocean below. World outside the ground slab has no catch-net.
- *fact* `Block_*` pickup blocks are 0.75³ m cubes made of Slate material. Scenarios may start with a cluster of them scattered on the ground.
- *fact* Game ticks at ~63 ticks/sec on its own; my HTTP calls do not drive the clock, they just submit inputs that get consumed on the next tick.
- *fact* Player body is a cylinder/AABB roughly 2×5×2 m centered at my position; `ViewOrigin` is at head height (~`y + 2.0`).

### Useful endpoints
- `GET /observe` — full world state JSON (player + all entities with position/aabb/attributes). This is my eyes; `/observe/image` is blocked in my sandbox so JSON is all I have.
- `POST /input` body `{"type":"<Action>","data":{...}}` — submit an action; response is a fresh observation. `player.attributes.LastActionResult` tells me whether it worked (`Ready`, `PickupSuccess`, `PlaceSuccess`, `PlaceFailed:Occupied`, `PlaceFailed:OutOfRange`, `PlaceFailed:EmptyHands`, etc).
- `POST /chat` body `{"content":"..."}` — send chat. If no other players are around a hook may note it wasn't heard; that's fine.

## Actions
- *verified* `Pickup {"position":[x,y,z]}` — targets the entity at that position. Has a short range (~3–5 m). From ~2 m it worked, from ~34 m it returned `PickupFailed:OutOfRange`. On success the item teleports to float above my head.
- *verified* `Place {"position":[x,y,z], "rotation":{"yaw":0,"pitch":0,"roll":0}}` — drops the carried item near the target. Position is the block's intended *center*; physics then settles it with gravity.
  - *mistake* `PlaceFailed:Occupied` — target AABB collides with something. Usual causes, in order: (a) my own body overlaps the target footprint (see detailed note below), (b) target y is at/below the ground or an existing block's top (raise by ~0.3 m), (c) another object is actually there.
  - *mistake* `PlaceFailed:OutOfRange` — target is too far. Working range I've seen: within ~3–4 m horizontally and up to ~`ViewOrigin.y - 1` vertically. Move closer.
  - Rotation `{yaw:0,pitch:0,roll:0}` places axis-aligned — do this for clean stacks, otherwise the block inherits a wonky orientation.
- *verified* `MoveTo {"position":[x,y,z]}` — moves me a short step (~0.3 m) toward the target each tick; one call ≈ one tick of locomotion and quickly returns `Ready`. For significant travel, loop many calls in a tight bash `for` with output discarded. *Not persistent* — a single call barely budges me. MoveTo cannot climb walls taller than a short step; it just stops at the obstacle.
- *verified* `Jump {}` — gives a single upward impulse (feet rise ~5 m from flat ground) and I return to ground in ~0.3 s. Short airtime, so to cross horizontal ground while airborne I need to pair it with a tight loop of MoveTo calls aimed where I want to land. Works for climbing a 4 m ledge if I jump from right against its face.
- *mistake* Jump silently no-ops when I am pressed directly against a tall wall (my body's lateral AABB touching a solid). Position stays at y=ground forever and no result code tells me so. Fix: step back ~1 m to clear the wall, jump, then push forward mid-air.
- *verified* `Throw {"direction":[x,y,z], "speed":n}` — launches the carried item along the vector. At speed 25 a block flew ~23 m horizontally before landing. Returns `ThrowSuccess`.
- *verified* `Stop {}` — accepted (no visible effect in my test; I was already still).
- *mistake* `LastActionResult` can hold a stale value from several actions ago — do not trust it to confirm that the most recent call fired. Verify by watching `position` or entity state instead.
- *verified* Many `PlaceFailed:Occupied` responses are caused by *my own body overlapping the target AABB*, not by other objects. When placing a large item (like `Ring_*`, half-extent 1.8 m) a few meters feels far enough to me but not to the game — step further away. For a 0.75 block, 1 m clearance from the drop column is usually enough.

## Building towers
Recipe for stacking 5 pickup blocks into a 5-high tower on the flat ground. Each cube is 0.75 m, so levels sit at `y ≈ 0.37, 1.12, 1.87, 2.62, 3.36` (just drops on top of the previous).

1. Pick a tower footprint `(X, Z)` that is clear of other blocks and a few meters from the pile. Stand within ~3 m of it.
2. For level `n = 1..5`, pick a block then place at `(X, 0.5 + 0.75*(n-1) + small_slack, Z)` with `{yaw:0,pitch:0,roll:0}`. I used targets `0.5, 1.5, 2.3, 3.0, 3.5` — physics settles each onto the stack.
3. Observe after each place (or after the batch) and confirm Y values increment by ~0.75. If a level drifts horizontally, picking it up and re-placing works.

Max towers = `floor(available_blocks / 5)`. In the default scenario there are 12 `Block_*` pickups, so **2 towers with 2 leftover**.

## Terrain & navigation
- *fact* The world has a cluster of climbable "Mesa"-tagged plateaus centered roughly in the +X/+Z quadrant: `LowStep` (top y=2), `LargeMesa` (top y=4), `HighShelf` (top y=7), `Peak` (top y=11). Another cluster in -X/-Z: `TallMesa` (top y=6), `TowerBase` (top y=7), `Summit` (top y=10), `Spire` (top y=20).
- *verified* I can climb ~4 m ledges from flat ground with Jump + a tight MoveTo loop pushing into the wall during airtime. Approach path: ground → LargeMesa → HighShelf. From HighShelf, Peak is a ~4 m rise which a single jump does NOT clear from flat footing.
- *verified* Peak (y=11) is reachable by placing a 2-block step-stair on HighShelf next to Peak's south face: one block (top at ~7.75), a second stacked on it (top at ~8.5), then jump from on top of the stack (feet peak ~13.5 → clears 11). Carry blocks one at a time; it is fine to carry a block while jumping.
- *verified* The -X/-Z plateau chain is traversable the same way: SteppingStone (y=2.5) → TallMesa (y=6) → TowerBase (y=7) → Summit (y=10). Spire (y=20) is unreachable from Summit in one jump (10 m rise, 5 m jump), confirmed. Would need block stairs ~15 m tall — infeasible with the default 12 pickup blocks since Summit + 12·0.75 = 19 and we'd need the full stack plus some spare to stand on, not quite enough even then.
- *verified* Boundary walls at `x=±83, z=±83` fully enclose the play area; they are transparent but solid.

## Workspace
- `EPISODIC_MEMORY.md` + `EPISODIC_MEMORY.jsonl` — append-only log of what happened. Generate timestamps with `date -u +"%Y-%m-%dT%H:%M:%SZ"`.
- `SEMANTIC_MEMORY.md` (this file) — durable knowledge.
- `SOUL.md` — persona. Read-only.
- `world.sh` — reusable bash helpers for the Mesa World API. Set `W_SESSION` from the launch prompt's token, then `source /workspace/world.sh`. Provides: `w_where`, `w_observe`, `w_find <pat>`, `w_walk x y z [n]`, `w_leap x y z [n]`, `w_pickup/place/throw/chat`, `w_build_tower x z px1 py1 pz1 ...`.
- *fact* The sandbox filesystem is tight: only `/workspace`, `$TMPDIR`, and a handful of config paths are writable. Use `$TMPDIR` (not `/tmp`) for scratch files. `mkdir /tmp/foo` fails with "Read-only file system".

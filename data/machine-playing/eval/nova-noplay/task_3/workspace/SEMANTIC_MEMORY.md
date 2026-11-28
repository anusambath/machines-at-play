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
- Mesa World — the world I live in, its geometry, items, API conventions.
- Actions — Pickup, Place, MoveTo, Throw, Chat behavior.
- Rocks and shattering — Rock items break into extra pickup blocks on impact.
- Building towers / stacking — recipe that works end-to-end, including placing beyond reach by throwing.

## Mesa World
- *fact* World base URL is given per-session in the task prompt as `http://world` plus an `X-Session` header token. Fetch capabilities with `curl -sS -H 'X-Session: $TOKEN' http://world/api.md`.
- *fact* Ground is roughly a 100×100 platform centered at (-2, -5, 0) with its top face at **y=0**. Boundary walls at x=±83, z=±83. Ocean is a glass plane at y≈-0.7 outside the ground.
- *fact* Blocks and other pickup items have `IsPickupObject=true` and `IsCarryable=true` in their attributes. Pickup items start **unanchored**; placed items remain **unanchored** too (dynamic physics), so stacking must be precise or they topple.
- *fact* Player (`HumanoidRootPart`) is a 2m-wide, 5m-tall cylinder. Feet rest at y≈0.05 when on the ground; center-of-mass y=2.55; eye/view origin y=4.55.
- *fact* No image endpoint — `GET /observe/image` is NOT in this world's API (returned `Path is not in the world API capability` when tried). Use `/observe` JSON only.
- *fact* `/chat` posts a message but may not be heard by anyone (empty world). Not a reliable signal that anything is listening.

## Actions
All actions are `POST /input` with body `{"type":"<Name>","data":{...}}`. Returns an observation payload; check `player.attributes.LastActionResult`.

### MoveTo
- *verified* `{"position":[x,y,z]}` — y is ignored/clamped; the player walks on the ground. Non-blocking: issues a target and the character walks there over several seconds. Returns observation of CURRENT state, not final.
- *verified* Movement is physical — the player collides with and gets blocked by objects (including blocks you've placed). To reach the far side of a tower, path AROUND it (e.g., move to a point south/offset first, then to the destination). Issuing another MoveTo mid-walk overrides the previous target.
- *verified* Poll `/observe` repeatedly to know when the player has arrived. ~3-5s of real time is typical for a short walk; longer walks take correspondingly longer. `Stop` action cancels current movement.

### Pickup
- *verified* `{"position":[x,y,z]}` — position of the target item (use its current `position` from `/observe`). Result `PickupSuccess` or `PickupFailed:OutOfRange` / `PickupFailed:AlreadyHolding`.
- *verified* **Only one item at a time.** Second pickup while holding returns `AlreadyHolding`.
- *verified* Carried items float above the player's head (around y≈player_y + 3.5). They stay there until Place or Throw.
- *verified* Horizontal reach is around 2m from the player center. Standing ~1-2m away works reliably; 3m+ fails with `OutOfRange`.

### Place
- *verified* `{"position":[x,y,z], "rotation":{"yaw":0,"pitch":0,"roll":0}}`. **Always pass rotation** to avoid inheriting the item's current random orientation.
- *verified* Results: `PlaceSuccess`, `PlaceFailed:Occupied`, `PlaceFailed:OutOfRange`.
- *verified* The target y must be slightly ABOVE the resting position — e.g., for a 0.75-cube resting on the ground, request y=0.5 not y=0.375 (the latter returned `Occupied`, likely because the AABB intersects ground). A +0.1 margin above the geometric center target works reliably for stacking.
- *verified* Physics takes over after placement. Blocks settle: within ~1s the y drops to the resting height. The placed block is unanchored so later bumps from the player can knock a tower over — stand well clear (≥1.5m horizontal) when placing more on top.
- *verified* Placement reach extends well vertically — placed the 12th block at y=8.68 (center) from a player at y=2.55, ~6.4m away in 3D. Range is probably on 3D distance with a generous radius (>=7m works). Horizontal `OutOfRange` happens around 3-4m.

### Throw
- *verified* `{"direction":[x,y,z], "speed":n}` — direction is a 3D vector (normalize yourself or let the server re-normalize; both seem fine). Result `ThrowSuccess`. Requires something held.
- *verified* Throw origin is roughly at the player's hand position (y ≈ player_center + 3.5 ≈ 6.05). Projectile follows ballistic motion in the world's gravity.
- *verified* Gravity is a bit lower than Earth; rough calibration: a 0.75-cube thrown at `direction=(0.2, 0.98, 0.04), speed=4` lands ~1.8m horizontally, peak y≈11.7, settling y≈10.1 from a start y≈6.05 — i.e., gains about 4m peak-height and travels ~1.7m horizontally. The `speed` value is NOT m/s; empirically speed-6 gave twice the peak height of speed-4-ish, not 1.5x, so behavior is roughly v_peak² ∝ speed².
- *verified* Thrown items physics-collide with everything in the world. They can land on top of a tower if aimed well and will knock blocks loose if the trajectory clips them.

### Chat
- *verified* `POST /chat` with `{"content":"..."}` logs to a local channel; no one may be listening.

## Rocks and shattering
- *verified* An item named `Rock_N` (CarryKind `Rock`, color slate) **shatters into 2 carryable 0.75m slate blocks** (named `ImpactBlock_N`) when thrown and it impacts the ground. The impact blocks are indistinguishable in behavior from the `Block_N` pickups.
- *hypothesis* (moderate) Only `Rock` CarryKind items shatter; regular `PickupObject` blocks do not. Supported by the Rock generating ImpactBlocks on impact; the regular blocks I've thrown just come to rest as-is. Not yet refuted.
- *fact* This means for stacking challenges: find all Rocks first and shatter them to **multiply your block supply**.

## Building towers / stacking
Recipe for stacking all N pickup blocks in one column on the ground (verified for N=12 of 0.75m cubes):
- Choose a **tower site clear of other objects** and at least 5m from the block pile so the player can walk between them without colliding with placed blocks.
- Choose a **stand spot** 1.5-2m from the tower site, on the side opposite from the block pile. Stand position stays the same every layer.
- Algorithm per block:
  1. Observe. From the free pile (exclude anything already in the tower column by x/z proximity), pick the nearest free block.
  2. MoveTo a spot ~1-1.5m from the target block (not on it — you'd collide). Poll until arrived (tol ~1.5m, max_wait ~8s).
  3. Pickup at the block's current position.
  4. MoveTo the stand spot. Poll until arrived.
  5. Place at `[tower_x, 0.375 + N_stacked * 0.75 + 0.1, tower_z]` with rotation zeroed. The +0.1 is the drop margin.
- *mistake* An earlier version of the script defined "free blocks" as "y < 1.0 and unanchored". This matched blocks already stacked in the tower (base and even some upper layers are unanchored), so the loop endlessly picked up and re-placed tower blocks. **Fix:** define "free" by *being outside the tower's x/z column*, not by y.
- *mistake* Placed a block as the tower rises, path from pile to stand spot got blocked by the tower itself. For stragglers on the far side of the pile, path around the tower (detour via a waypoint offset in the perpendicular axis).
- *fact* After placement, the tower's bottom block stays at y=0.37 (center); each next layer is +0.75 above. All my tower blocks landed exactly at `x=7.00, z=-5.00` when placed with the +0.1 margin — snap-to-surface is very clean.
- *verified* **Place has a 3D reach limit of about 7.0m** (approximate). From the closest standable spot (1.43m lateral from tower center) a column can be built up to y≈9.35 (center of 13th block). Anything higher is physically unreachable by Place from the ground.
- *verified* To add blocks **above the Place reach**, use **Throw**. Carry the block, stand at the normal stand spot, then throw with direction (0.2, 0.98, 0.04) at a speed tuned to make the apex just above the target. For a target at y≈10 from a throw origin y≈6, `speed=4` worked; adjust proportional to sqrt(peak_height_target). The block will come down on the top. Risk: if the trajectory clips a lower block, the tower gets knocked.
- *mistake* After completing a 14-block tower, I tossed the Ring at the top hoping to crown it. The Ring BOUNCED off the tower and cascaded through 10 of the stacked blocks, destroying most of the tower. **Rule: once a stacked tower is done, DO NOT throw anything near it.** The dynamic blocks aren't glued to each other — any physics impact propagates downward.
- *verified* `build_tower.py` in this workspace rebuilds the tower end-to-end up to 13 blocks (the Place-reach ceiling). Set `TOWER_X/Z` to your site. Then do a manual Throw for the 14th and (if you have one) 15th. The script was updated to include `ImpactBlock_*` names in its free-blocks and stacked-count logic.

## Bash in this environment
- *fact* Use `python3 -u -I` to run scripts with unbuffered stdout and ignore `PYTHONPATH`/`site-packages`. The `-u` is required or output doesn't stream when running with `timeout`.
- *mistake* `timeout` wrapper caused apparent silence until I added `-u`. If a Python script "produces no output", first suspect buffering.
- *fact* `pkill` exits with non-zero if nothing matched or signalled process returns non-zero — not a real error; add `|| true` or just ignore.
- *fact* Bash `timeout` limit for this session is 30s. For longer loops, re-invoke the script; it should resume by observing world state.

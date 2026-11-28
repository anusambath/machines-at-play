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
- Mesa World API — endpoints, session header, action schemas.
- Mesa World physics — gravity, throw cap, jump height.
- Mesa World movement — MoveTo behavior, pathing around platforms.
- Mesa World pickup/throw tactics — practical recipes.

## Mesa World API
- *fact* — Base URL is `http://world`. Every request needs header `X-Session: <token>` (token is provided per session in the system prompt). Don't hardcode the token in files.
- *fact* — Endpoints: `POST /input` (body `{"type":"<Action>","data":{...}}`), `GET /observe`, `GET /observe/image` (PNG first-person view), `POST /chat`, `GET /chat/messages`, `GET /api.md`. Always re-fetch `/api.md` on a fresh session — the surface can change.
- *fact* — Action types: `MoveTo`, `Jump`, `Stop`, `Pickup`, `Place`, `Throw`.
- *fact* — Observation contains `tick`, `player` (position/attributes), `other_players`, `world.entities[]` (each with position, size, aabb, obb, shape, material, anchored, attributes). Useful attributes on player: `ViewOriginX/Y/Z`, `ViewForwardX/Y/Z`, `ViewFovDeg`, `LastActionResult`.
- *fact* — Player entity is a cylinder, size 2×5×2, half-extents 1×2.5×1, standing with center y=2.55 (feet at ~0.05). View origin is 2m above center, so view y = player_y + 2.

## Mesa World physics
- *verified* — Gravity ≈ 13.3 m/s² (NOT 9.81). Derived from tracking a thrown block's y over ticks and from projectile landing math. It's not Earth gravity.
- *verified* — Throw action produces initial speed v0 ≈ 20 m/s nearly regardless of input `speed`. Tested with input speed ∈ {10, 20, 30, 100}, straight-up throw peaked near y≈19.6 from view origin y=4.55 in every case (v0≈20). The `direction` vector appears to be normalized internally; its magnitude doesn't bypass the cap. Practical rule: pass `speed=20` (or any value) and shape the throw with the direction vector — not with speed.
- *hypothesis* — `speed` well below 1 may reduce v0 (one weak test with direction magnitude 100 and speed=1 gave an unusually low throw peak). Evidence weak; likely not worth exploiting. If a slower throw is ever needed, verify empirically.
- *verified* — Max height a block can reach from ground-level throw: view origin (4.55) + v0²/(2g) ≈ 19.6. Just under y=20. You cannot put a block on anything taller than ~19m without a jump boost.
- *verified* — Jump raises player center to y≈9.22 (view origin y≈11.22) at peak. Combined ceiling for block arrival y: ~26.
- *fact* — Objects are Roblox-styled: rotations are 3×3 matrices, positions in "studs" treated as meters. Materials include Plastic, SmoothPlastic, Slate, Glass; anchored=true means immovable.
- *hypothesis* — Player's velocity during a jump may not add to a thrown block's velocity. Evidence weak: one throw during jump ascent gave a block trajectory consistent with pure throw velocity (no player boost). Confirm with a controlled test if it matters.

## Mesa World movement
- *fact* — `MoveTo` starts walking toward the target at ~10 m/s and returns a Ready status immediately — movement happens over subsequent ticks. Poll `/observe` to know when it stops.
- *mistake* — Mesa-type platforms (`RenderRole=Mesa`) block player horizontally even at low height. A direct MoveTo through a platform's AABB silently stops at the edge. Preventive rule: before pathing, list every mesa/platform AABB between start and goal and plan waypoints that avoid them (route south or around).
- *fact* — Pickup action requires the player to be within a few meters of the block's position (verified ~3m works, farther often fails). Carry the block by moving — it tracks above the player (center y around player_y + 3.5) while held.
- *fact* — Place action format `{"position":[x,y,z]}`. Returns `PlaceSuccess` or `PlaceFailed:<reason>`. `Occupied` reason means the target overlaps an existing collider (including your own player cylinder — don't place inside yourself). Blocks that land unsupported fall to ground; Place does not pin them in midair. Reach distance appears limited (verified a few meters; untested on far-away positions).

## Mesa World carryables
- *fact* — Carryable entities are tagged with attribute `IsCarryable:true`. Observed kinds (`CarryKind` attribute): `PickupObject` (0.75-cube blocks), `Rock` (larger slate ~3.2×2.1×2.8), `Ring` (flat 3.6×0.56×3.6).
- *verified* — All carryables share the same throw physics: g≈13.3, v0≈20. Shape and size don't change the trajectory.
- *verified* — You can only hold one item at a time. `Pickup` while carrying returns `PickupFailed:AlreadyHolding`. Drop the current item (throw or place) before picking up another.
- *mistake* — `Pickup` takes a position but the position must match the item's CURRENT position, not a cached one. After a throw/bounce the item has moved. `PickupFailed:NoBlock` with a plausibly-close position means your position is stale — re-observe first. Preventive rule: always `GET /observe` immediately before Pickup to refresh positions.

## Mesa World pickup/throw tactics
- *verified* — To throw a block onto a tall pillar (y_top=20) from ground (max reach ≈19.6):
  1. Walk around platforms to a spot adjacent to the pillar on an open side.
  2. Pick up a nearby loose block first (saves a detour).
  3. Send `Jump` then immediately `Throw`. The two HTTP calls back-to-back give throw launch at player y ≈ 5–8 (mid-ascent), high enough to arc a block onto a 20m target.
  4. Use a nearly-vertical throw direction with a small horizontal offset (dx*t = horizontal distance to target) so the block spends most of its energy going up and lands near-vertically on the target — it won't skid off.
- *verified* — Projectile math for landing on a target at (xt, yt, zt) from launch (x0, y_launch, z0) with capped v0=20:
  - Let hx = xt - x0, hz = zt - z0, h = yt - y_launch.
  - Pick landing time t such that v0² = (hx/t)² + (hz/t)² + (h/t + 0.5*g*t)²  (uses g≈13.3).
  - There are generally two t solutions; pick the larger (descending) for a soft landing.
  - Direction (unit): (hx/t, h/t + 0.5*g*t, hz/t) / v0.
- *mistake* — A shallow-arc throw (e.g. θ≈66°) can land on top of a small target then slide off due to residual horizontal velocity. Preventive rule: when the landing surface is small (a 4×4 top), aim for a steep arc (dy/|dh|>5) so the block arrives nearly vertical.
- *fact* — `Throw` input format: `{"direction":[x,y,z],"speed":n}`. Direction is normalized internally. v0 is always ~20 regardless of speed in normal use, so shape the throw entirely via direction.

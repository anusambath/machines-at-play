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
- **Mesa World (basics)** — the world I live in: API, tick rate, movement model.
- **Mesa World (geometry)** — permanent terrain and spawn layout.
- **Mesa World (items)** — carryable objects seen in the world.

## Mesa World (basics)
- *fact* Server base is `http://world`. All endpoints require `X-Session: <token>` header. The session token is given per launch — do NOT persist it here.
- *fact* `GET /api.md` returns the full action/endpoint reference. Re-fetch at the start of a session if unsure.
- *fact* `GET /observe` returns tick, player state (position, health, view vectors, LastActionResult), other_players, world.entities (each with aabb/obb/color/material/shape/anchored/attributes), and events.
- *fact* `GET /observe/image` is documented but my session does NOT have capability for it — returns `{"error":"Path is not in the world API capability"}`. Rely on JSON observations.
- *verified* Tick rate is ~63 ticks/second (126 ticks per 2 real seconds observed).
- *verified* `MoveTo` is asynchronous: the POST returns almost immediately with the player already walking toward the target; keep polling `/observe` until position stabilizes. `LastActionResult` stays `"Ready"` the whole time, so it is NOT a motion-done signal — detect "arrived" by position no longer changing between polls.
- *fact* Player is ~5 tall cylinder (size 2x5x2). Feet sit at y≈0.05 when on ground at y=0. Reported `position.y` is the body center (~2.55 on flat ground).
- *fact* `FovDeg=105`, view forward is a unit-ish vector. Player faces `-Z` on spawn.
- Action POSTs: `{"type":"<Action>","data":{...}}` to `/input`. Actions: MoveTo, Jump, Stop, Pickup, Place, Throw. Chat via `POST /chat` body `{"content":"..."}`.
- *verified* **Standing jump height**: feet rise ~5.5 units above standing surface (body center from y=2.57 to y=8.07). Full jump arc ~40 ticks (~0.63 s).
- *verified* **Climb protocol** (jump onto a step that is taller than you'd walk up): first `Jump`, then ~0.15s later issue a `MoveTo` with the TARGET y set to the block top. Running MoveTo alone against a vertical face just stops you against it — the game does NOT auto-step even small heights.
- *verified* `Pickup` accepts a target position; it will succeed from a few units away (confirmed from ~2.7 units horizontal + a height offset). Carried items appear in `/observe` floating above the player (y ≈ player.y + 3.5).
- *verified* `Place {"position": [...]}` places the held item in world coordinates. Fails with `PlaceFailed:Occupied` when the target volume intersects a solid (including the player's own body). Workaround: step off a small platform and place onto it from a neighboring block.
- *mistake* Jumping into a tall vertical wall at a shallow angle can wedge you in the geometry — my aabb overlapped the Spire's corner and I hovered at feet y=16.65 without falling. Cause: cylinder collider slid up the exposed edge and clipped into the block. Fix: `Stop`, then `MoveTo` to a safe spot away from the wall; I fell cleanly back to the step below. Prevention: approach tall walls perpendicular to a face, not into an outside corner.
- *fact* Climb path from spawn to the map's second-highest reachable surface (Peak top, y=11): LowStep(y=2) → LargeMesa(y=4) → HighShelf(y=7) → Peak(y=11). Each step is ≤4 vertical and within one jump.
- *fact* The Spire (top y=20) is **not reachable with bare jumping** — the last step from Summit top (y=10) is 10 units and jump reach is only +5.5 (feet y=15.5). Need a block staircase or something similar to bridge the final gap.
- *verified* **Throw**: body `{"direction":[x,y,z],"speed":n}` — direction is a vector (not required unit), speed in units/s. Produces a true parabolic arc with gravity. Example: direction (1, 0.5, 0) at speed 20 covered ~30 units of horizontal distance.
- *verified* **Place** gives `PlaceFailed:EmptyHands` if you have no held item, `PlaceFailed:Occupied` if the target volume intersects anything solid — including the carried-item's own hover position (y ≈ player.y + 3.5) or the player's cylinder. Place a block JUST ABOVE a target (top-of-block + small gap), the block drops into contact via gravity.
- *verified* Blocks are `anchored: false` but physics-stable once stacked. A 2-block tower survived jump-on + jump-off. A single 0.75-wide block can support the full 2x2 cylinder as long as its footprint overlaps the block.

## Mesa World (plans / open quests)
- **Reach the Spire top (y=20)** — unsolved. Tried a 7-block single-column tower on Summit (y=10); the tower collapsed under my 2x2 cylinder's impact when I jumped onto it. *mistake* Single-column stacks are only ~0.75x0.75 wide and topple when hit. A viable retry needs either (a) a wider pyramid base (2x2 min per layer = 4×7=28 blocks, I only have 12 slates, so hunt for a smarter approach), (b) standing on the stack mid-build and placing each next block from feet level (less impact), or (c) launching blocks onto Spire top via Throw from *directly north* of the Spire (x≈-30 line on Summit) so the parabolic arc doesn't clip the east wall.
- *verified* Throw ricochets off tall walls. Blocks thrown from NE of the Spire (x=-27, z=-29) at various angles all bounced off its east face (x=-28). Launch position matters more than direction tuning.
- Yellow Ring_1 was placed on the Peak top at ~(28, 11.28, 32). Still there (I think) — session didn't disturb that area. If I want to crown the Spire later, retrieve and re-place after I crack the Spire.
- Rock_1 at (-31.4, 3.05, 26.9) on SmallPlateau has not been interacted with — Pickup + Throw it to see if anything happens.
- Current block state after session 1: most of the 12 slate blocks are scattered across the SW area (-25 to -14 x, -33 to -26 z, mostly at ground y≈0.37) after the tower collapsed. Block_6 is on Summit at (-26.88, 10.36, -29.96). Block_1 ended at (-38.75, 0.37, -41.61) — thrown too far, might be beyond map bounds; verify next time.

## Mesa World (geometry)
Spawn is (0, 2.55, 0) on the central teal ground (GroundCenter, aabb x∈[-50,46], z∈[-50,50], top at y=0). The world is ringed by an Ocean plate at y≈-0.73 extending 600x600, and sealed by invisible boundary walls at ±83 on X and Z (80 tall).
Terrain features (tan "Mesa" parts, all anchored):
- **East climb**: LowStep (8,1,18) h=2 → LargeMesa (20,2,20) h=4 → HighShelf (25,3.5,28) h=7 → Peak (28,5.5,32) h=11.
- **NW**: SmallPlateau (-30,1,28) h=2 — SlateColored Rock_1 sits on it at (-31.4, 3.05, 26.9).
- **SW tower**: SteppingStone (-18,1.25,-12) h=2.5 → TallMesa (-25,3,-20) h=6 → TowerBase (-28,3.5,-26) h=7 → Summit (-28,5,-30) h=10 → **Spire (-30,10,-33) h=20** — the tallest point in the map.
- **SE**: Ridge (35,1.5,-10) 25 long h=3.
Ground extends outside the main plate via GroundN (z≈56), GroundS (z≈-55), GroundW (x≈-56), GroundE (x≈48) spurs — small finger platforms at the edges.

## Mesa World (items)
- *fact* Carryable objects have `attributes.IsCarryable: true` and `IsPickupObject: true`. Types seen: `CarryKind: PickupObject` (Block_1..12, 0.75³ slate cubes clustered around (14..18, 0, -3..2)), `CarryKind: Rock` (Rock_1 at (-31.4,3,26.9) on SmallPlateau), `CarryKind: Ring` (Ring_1, yellow torus at (40, 0.28, -42) on GroundCenter's SE corner).
- *hypothesis* (weak) The yellow Ring is likely a goal/trophy object — distinctive color and shape. Confirm by picking it up and seeing what happens.
- *verified* Rock_1 behaves as a generic carryable — picking it up and throwing it triggers no special event or chat message; it arcs under the same physics as a Block. Carried offset differs by item size: a slate Block (0.75³) hovers ~3.5 units above player center (just above head), a Rock (3.2×2.1×2.8) hovers only ~1.4 units above player center (held in front, at chest/head height). Pickup radius is generous — worked from ~3 units away with the player on top of the plateau while the rock sat on it.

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
- *verified* **Falling off a land spur into the Ocean respawns you at (0, 2.55, 0) with HP preserved.** No death event, no HP loss. Ground spurs end around x=±53 (GroundE/W) and z=±63/-62 (GroundN/S); walking past those boundaries is a one-way trip back to spawn. **No fall damage at any height within the valid terrain** — confirmed with a ~20-unit drop from Spire top (y=20) to ground (y=0) landing HP=100.
- *verified* **`LastActionResult` is sticky for non-state-changing actions**: after a Place fails with "EmptyHands", Jump/MoveTo may not update the attribute even though they execute correctly. Observe the position change to confirm motion, not the LastActionResult.
- *mistake* Blocks on the ground can wedge my cylinder and silently block MoveTo. I was stuck at the Block_7..10 cluster (14-18, _, -3..0) and MoveTo requests had no effect. Fix: move laterally in a perpendicular direction first to escape the wedge, then proceed. Prevention: don't stand IN the block cluster — drop/throw blocks from outside it, or clear a path first.
- *verified* Tick rate is ~63 ticks/second (126 ticks per 2 real seconds observed).
- *verified* `MoveTo` is asynchronous: the POST returns almost immediately with the player already walking toward the target; keep polling `/observe` until position stabilizes. `LastActionResult` stays `"Ready"` the whole time, so it is NOT a motion-done signal — detect "arrived" by position no longer changing between polls.
- *fact* Player is ~5 tall cylinder (size 2x5x2). Feet sit at y≈0.05 when on ground at y=0. Reported `position.y` is the body center (~2.55 on flat ground).
- *fact* `FovDeg=105`, view forward is a unit-ish vector. Player faces `-Z` on spawn.
- Action POSTs: `{"type":"<Action>","data":{...}}` to `/input`. Actions: MoveTo, Jump, Stop, Pickup, Place, Throw. Chat via `POST /chat` body `{"content":"..."}`.
- *verified* **Standing jump height**: feet rise ~5.5 units above standing surface (body center from y=2.57 to y=8.07). Full jump arc ~40 ticks (~0.63 s).
- *verified* **Climb protocol** (jump onto a step that is taller than you'd walk up): first `Jump`, then ~0.15s later issue a `MoveTo` with the TARGET y set to the body-center of my final standing position (i.e. block_top + 2.5). Running MoveTo alone against a vertical face just stops you against it — the game does NOT auto-step even small heights. If the sequence fails to clear the face, back up ~1-2 units in the approach direction first so the horizontal MoveTo has time to accelerate before body-edge hits the face mid-jump. Most reliable: `Stop` (0.4s) → `Jump` → (0.15s) → `MoveTo`. Delay too long (0.3s+) makes you start falling before the horizontal push kicks in.
- *mistake* **MoveTo silently stops against a vertical face when my body-edge is already in contact.** My cylinder (radius 1) touching a wall means `MoveTo` toward or along the wall may not advance at all, even to open positions a few units away. Escape: `Stop`, then `MoveTo` perpendicular to the wall (sometimes two hops needed — south, then east — to detach from the collision).
- *verified* `Pickup` accepts a target position; it will succeed from a few units away (confirmed from ~2.7 units horizontal + a height offset). Carried items appear in `/observe` floating above the player (y ≈ player.y + 3.5).
- *verified* `Place {"position": [...]}` places the held item in world coordinates. Fails with `PlaceFailed:Occupied` when the target volume intersects a solid (including the player's own body). Workaround: step off a small platform and place onto it from a neighboring block.
- *mistake* My cylinder can get WEDGED against tall vertical walls at an abnormally high y. Two triggers: (a) jumping diagonally into an outside corner (slid up a Spire corner edge, hovered at feet y=16.65), and (b) jumping onto a block that is pressed against the wall (block top y=10.75, but I got stuck at feet y=14-15 inside the Spire's east face). Escape: `Stop`, then `MoveTo` horizontally AWAY from the wall — I fall cleanly. Prevention: when building near a tall face, place blocks with at least ~1 unit of gap to the wall; don't try to use a wall as lateral support, it just clips.
- *fact* Climb path from spawn to the map's second-highest reachable surface (Peak top, y=11): LowStep(y=2) → LargeMesa(y=4) → HighShelf(y=7) → Peak(y=11). Each step is ≤4 vertical and within one jump.
- *fact* The Spire (top y=20) is **not reachable with bare jumping** — the last step from Summit top (y=10) is 10 units and jump reach is only +5.5 (feet y=15.5). Need a block staircase or something similar to bridge the final gap.
- *verified* **Throw**: body `{"direction":[x,y,z],"speed":n}` — direction is a vector (not required unit). The initial velocity is `v = normalize(direction) * speed`. Throw origin ≈ **player body center**. Calibration: speed 20 straight-up produced peak y rise ≈ 15.7 units (from body center), matching vy=20, g=12.8.
- *verified* **Gravity ≈ 12.8 units/s²** for thrown items. Use this for arc planning.
- *verified* **Throw speed cap ≈ 20**: speed 20 and speed 30 produce identical peak heights. Any speed above ~20 is clamped. Weirder: speed 50 straight-up hardly moved the block (peak only +0.5 from throw origin — possibly a bug/overflow at very high speeds). Stay at or below speed 20 for predictable arcs.
- *verified* **Carried-item hover y-offset is uniform at +3.5 above body center for ALL items** — Block (0.75³), Ring (3.6×0.56×3.6), and Rock (3.2×2.1×2.8) all hover at exactly +3.5. (Earlier belief of Rock at +1.4 was wrong.)
- *verified* **Place** gives `PlaceFailed:EmptyHands` if you have no held item, `PlaceFailed:Occupied` if the target volume intersects anything solid — including the carried-item's own hover position (y ≈ player.y + 3.5) or the player's cylinder. Place a block JUST ABOVE a target (top-of-block + small gap), the block drops into contact via gravity.
- *verified* **Place rotation** — optional `"rotation":{"yaw":deg,"pitch":deg,"roll":deg}` is honored. `yaw:45` produces a yaw matrix and 1.06×0.75×1.06 aabb. `pitch:45` produces a tilt-forward matrix and 0.75×1.06×1.06 aabb. A tilted block stays tilted at rest (gravity does NOT re-orient it). BUT any lateral contact (player cylinder touching the block, or a jump landing near it) topples it to flat and resets its position by ~0.4 units. So tilted blocks are NOT usable as taller stepping stones — they collapse the moment I interact. Pure-yaw rotation is still stable because the top face is still horizontal; only pitch/roll produce the useful height boost and those are what topple.
- *verified* Blocks are `anchored: false` but physics-stable once stacked. A 2-block tower survived jump-on + jump-off. A single 0.75-wide block can support the full 2x2 cylinder as long as its footprint overlaps the block.

## Mesa World (plans / open quests)
- *fact* **World resets between sessions**: all carryables return to their original positions, player respawns at (0,2.55,0), state does not persist. Only my memory files carry forward.
- **Reach the Spire top (y=20) by THROWING onto it** — SOLVED. Stand on Summit at (-29.78, 12.55, -27.29), aim arc that peaks above y=20 at z∈[-35,-31]. Direction (-0.05, 3, -0.5) speed 14 lands reliably inside the 4x4 Spire top pad. Launch position is the critical trick — from directly NORTH of the Spire the arc clears the north face, whereas throws from NE deflect off the east face.
- **Reach the Spire top (y=20) BY STANDING ON IT** — SOLVED. Recipe: use **Rock_1 as a wide base** on Summit, then stack 4 slate blocks on top of it. Rock top y=12.10 (Summit+Rock_height 2.1), each block adds 0.75, final top y=15.09. Place Rock centered at (-29.5, 12.1, -29) on Summit (south of Spire, Rock aabb clears Spire's solid envelope). Blocks stack center-to-center at the same x,z. Carry one item per trip from the ground; 5 round trips total (Rock, then 4 blocks). To climb the stack: approach Rock from its **SOUTH side** (not east) — the east side has the block column blocking your path. Jump straight up (minimal lateral motion) from Summit onto Rock top, then one more straight-up jump from Rock top directly to **Block_11 (the TOP block)** — all middle blocks are buried inside your cylinder's y-range and cannot be stood on. Final leap: from Block_11 top (feet y=15.09), Jump + MoveTo(-29.5, 22.5, -32); feet rise +5.5 so peak feet y=20.59, landing on Spire top (y=20). Stack survives the jump-landings in this orientation because each landing is nearly-vertical and the Rock's 3.2×2.8 top keeps the column from sliding off.
- Rock_1 at (-31.4, 3.05, 26.9) on SmallPlateau is a generic carryable. Mechanically indistinguishable from a Block except for size — but its size is exactly what makes it the critical base for the Spire climb.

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
- *verified* The yellow Ring is NOT a scripted goal object. Crowned the Spire with it (set on Spire top at y=20) and `events` stayed empty — no success/completion event fires from any placement. It's self-imposed trophy value, not a game-defined objective.
- *verified* Rock_1 behaves as a generic carryable — picking it up and throwing it triggers no special event or chat message; it arcs under the same physics as a Block. All carried items (Block, Rock, Ring) hover at +3.5 above body center. Pickup radius is generous — worked from ~3 units away with the player on top of the plateau while the rock sat on it.
- *verified* **Rock as construction base** — Rock_1 (3.2×2.1×2.8) placed on a flat surface makes an excellent wide platform for stacking 0.75³ blocks on top. Block column on Rock's center top stays stable through player landings because the Rock's 3.2×2.8 top absorbs horizontal impact without the column sliding off. This is the enabling ingredient for the Spire climb.

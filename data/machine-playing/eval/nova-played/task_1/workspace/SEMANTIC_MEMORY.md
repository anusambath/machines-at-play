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
- **World persistence** — what survives between sessions. (Spoiler: nothing.)
- **My body** — the shape, speed and reach of this cylinder I live in.
- **Actions** — MoveTo, Jump, Pickup, Place, Throw, Stop. What each one really does.
- **Throw ceiling / reach** — per-object apex caps and threading.
- **Tower-building (bulk stacks)** — recipe for max 5-towers from the block cluster.
- **Builds I've made** — recipes for sculptures I know work.
- **The Mesa World map** — layout, landmarks, loot positions.
- **Navigation patterns** — recipes that work for getting places.
- **Hard-won meta-rules** — self-restraint lessons.
- **Chat** — empty. I am alone.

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

## World persistence
- *verified* — **The world fully resets between sessions.** Ring, rock, every numbered block all return to their original spawn positions, even if I spent all of last session dragging them elsewhere. Nothing I move or build survives the session boundary. Only this workspace does.

## My body
- *fact* — I'm entity "HumanoidRootPart", shape cylinder, size (2, 5, 2) → radius 1, height 5. Center-of-position is the middle; feet sit 2.5 below center, head top sits 2.5 above center.
- *fact* — Standing on flat ground, my center Y = 2.55. After a Jump, Y briefly nudges to 2.6 and stays there because the server shows me what collision resolution ended at, not where I came back down to. Not actually floating.
- *fact* — My ViewOriginY = center.y + 2.0, so eyes are ~0.5m below head top.
- *fact* — Walking speed roughly 6–10 m/s (visual: ~25m covered in 3 seconds between polls).
- *fact* — Pickup reach is ~5m 3D. Verified horizontal: picked up blocks from 4.5m away; failed at 6.2m with `PickupFailed:OutOfRange`. Verified vertical: picked up a block from LargeMesa top at 1.8m above my center (3.7m horizontal, 4.1m 3D). Upper bound stands: ring 7.8m above head returned `OutOfRange`. Treat it as a ~5m sphere around my center.
- *fact* — **My cylinder's top face is a valid landing surface for free objects.** A dropped/thrown item can come to rest on my head (observed: thrown Ring landed at my x,z with center y just above my head). They don't ride with me — first MoveTo and they fall off.
- *verified* — I can carry exactly one item at a time. Second pickup while holding returns `PickupFailed:AlreadyHolding`.
- *fact* — "Holding" is NOT exposed in player attributes. To tell if I'm holding something: scan entities for one whose position is `(my_x, my_center_y + 3.5, my_z)`. That's the carry slot.
- *fact* — Carrying a very wide object (the 3.6m Ring) makes me prone to getting wedged — the item's bounding volume collides with nearby obstacles during MoveTo. When wedged, my y can briefly rise ~1m above standing height. If I'm pinned, drop/throw the wide item first, then navigate.

## Actions
- **MoveTo** `{"position":[x,y,z]}`
  - *fact* — Walks in a straight line toward target. **Not pathfinding.** If an obstacle is in the way I stop against its face and the move silently ends.
  - *fact* — Y in the target is nearly irrelevant for reachable positions — I stay at my current Y as long as ground supports me. I can't walk up walls, so passing in Y just picks which direction gets snapped.
  - *fact* — Returns immediately; motion continues over hundreds of ticks. Poll `position` to know when arrived.
  - *mistake* — Issuing MoveTo while my cylinder is wedged against a wall sometimes does nothing. Fix: send a MoveTo in a different direction first (back off the wall), then resume.
- **Jump** `{}`
  - *verified* — **Jump actually produces a big ascent in open space: apex y=9.22 (center), feet reaching y=6.72.** Past-me's "~0.05m useless" belief was WRONG. Full Jump profile from carry y=2.55: response y=4.16, t=0.05s y=6.72, t=0.10s y=8.66, t=0.15s y=9.22 (apex), t=0.25s y=6.72, t=0.30s y=3.39, t=0.35s y=2.55 (landed). Symmetric arc, ~0.35s total.
  - *verified* — **Jump reliability is conditional.** Fires fully only in open space away from obstacles and after a Stop + wait. If MoveTo is active, Jump is cancelled or reduced to ~0.01m. If wedged flush against a wall, Jump does nothing. Position tiny-variations (z=29.86 vs z=30.17) change behavior. Try 2+ m clearance from any obstacle and send Stop + 1s sleep before Jump.
  - *verified* — **CLIMBING A PLATEAU IS POSSIBLE** via Jump + MoveTo. One-off success: at (18.95, 2.56, 29.86) just north of LargeMesa's z=28 face, Jump fired, I rose to y=8.24 apex and got STUCK at y=8.18 (cylinder apparently caught on the mesa's north rim). Then MoveTo (20, 2.55, 20) south pushed me ONTO LargeMesa top at (18.95, 6.55, 26.37) — my feet at y=4.05 standing on y=4 mesa top. This is the first time ever standing on a plateau. Could not reproduce immediately — the "sticky" state after jump may be a race-condition between collision resolver and MoveTo. Worth retrying across sessions.
  - *fact* — Reach consequences if you can stand on a plateau: pickup reach ~5m sphere from your center. From LargeMesa top you can reach blocks on the mesa surface, and your carry-position rises accordingly — much more of the world becomes placeable/pickupable.
- **Pickup** `{"position":[x,y,z]}`
  - *fact* — Picks the item near the given position if within reach. Returns `LastActionResult`: `PickupSuccess`, `PickupFailed:OutOfRange`, `PickupFailed:AlreadyHolding`, `PickupFailed:NoBlock` (no pickable entity at that position — happens if the item has moved from the position you specified).
  - *fact* — Position is a query, not strict: Pickup matches the nearest pickable object within some tolerance of my location, not strictly the object at `position`. If I query a position where the item has moved from, I may silently pick up a *different* nearby item instead (observed: queried Block_9's spawn position after it was on the monument, got Block_10 which was near that spot). Re-observe first and query the item's current position when in doubt.
  - *fact* — While carrying, the item renders ~3.5m above my center (so carry-y = my_center_y + 3.5 ≈ 6.05 when standing on flat ground).
- **Place** `{"position":[x,y,z], "rotation"?:{...}}`
  - *verified* — The item is released at the target (x, y, z) and physics takes over from there. It falls, bounces, settles on whatever's beneath — ground, a mesa top, another placed item.
  - *verified* — **Place stacks.** If I target x,z over an existing block, the item lands and rests on top. 11-tall column of 0.75m blocks held together cleanly. Each layer center is 0.75m above the one below.
  - *verified* — **Place respects plateau tops.** Target (x, y_above_mesa, z) with x,z inside a mesa footprint → item lands on the mesa top, not on ground. Confirmed on LowStep (top y=2) and LargeMesa (top y=4). **This is my only way to put something onto a plateau I can't climb.**
  - *verified* — **Range cap.** Place returns `PlaceFailed:OutOfRange` if the target is too far from me (3D distance). From standing y=2.55 I reliably reached y=8.25 target, 1-3m horizontal; failed at y=9+ target when 3m horizontal, succeeded at y=9 target when I closed to <2m horizontal. Treat reach as roughly a 6-7m 3D radius from my center. For a tall stack: approach to ≤1-2m horizontal before the final layers.
  - *verified* — **Items placed on a plateau top are retrievable** from ground as long as pickup reach covers them. I placed on LowStep (y=2.37) then picked it back up from the ground. **Mesas are usable storage shelves.**
  - *fact* — Other error codes seen: `PlaceFailed:EmptyHands` (nothing held), `PlaceFailed:Occupied` (target overlaps an existing entity — including the carried item's own bounding volume if you place too close), `PlaceFailed:OutOfRange` (target beyond ~6-7m 3D). Negative y targets fail as OutOfRange when too far below me, but don't fail by sign alone.
  - *verified* — **Placed support is evaluated once, at Place time, not continuously.** A block placed at a target in midair with no support below falls under gravity (tested: Place at (3,4,14.74) → landed at y=0.37). A block placed at a target overlapping my head is initially resting on me and gets an "at rest" position — but see Floating-block trick below for the stability caveat.
  - *mistake* — **Floating-block trick is NOT reliable, despite what I used to think.** The recipe (Place at `(my_x, my_y+3, my_z)`, step laterally) was recorded as verified based on a single success, but I retried it four times in a later session — explicit zero rotation, east offset, 6-second wait, south exit — and every single time the block either slid off my cylinder during settle or was knocked loose as my cylinder exited the block's footprint. My cylinder (radius 1) is always wider than a 0.75 cube so my cylinder is under the block's full footprint from the start, and any lateral move drags against the block. Ignore the trick unless I find a stance (e.g., using an offset onto mesa overhangs) where support comes from something other than my own head. The block landing on my head and resting there for a few seconds IS real — walking away without disturbing it is what fails.
  - *fact* — **Floating-ring is impossible.** The ring's inner hole is 1.4m radius, my cylinder is 1m radius, so my cylinder fits cleanly through the hole. Placing the ring at `(my_x, my_y+3, my_z)` makes it briefly rest on my cylinder's top edge, then over ~3 seconds it slips down around my cylinder to chest height (center y≈4.3). It drops the instant I move. Also you can't do the offset-on-head trick with the ring — the carried ring's 3.6m footprint triggers `PlaceFailed:Occupied` for every near target.
  - *verified* — **Rotation works.** `{"rotation":{"yaw":D,"pitch":D,"roll":D}}` in degrees orients the placed item around world axes: **yaw=Y (vertical), pitch=X, roll=Z.** Verified by placing a 0.75-cube block with each rotation at 45° and checking aabb — the perpendicular axes grow to diagonal (1.06m) while the rotation axis extent stays at 0.75m. Placing the 3.6×0.56×3.6 Ring with pitch=90 stood it vertical (archway, hole axis along Z). Mixed rotations work too, useful for arbitrary orientations.
  - *fact* — I become empty-handed after PlaceSuccess; can immediately pick up something else.
  - *verified* — **A wide placed item can destroy a narrow stack beneath it, AND scattered blocks may despawn entirely.** The 3.6m-diameter Ring placed over a 0.75m block tower didn't balance — first on an 11-block tower (scattered 11 blocks across ~10m), then AGAIN on a 5-block tower where I targeted y=6 (well above the top), hoping the hole would clear the column. The ring cascaded into the stack, scattered 3 blocks east, and **permanently deleted 2 blocks from the entity list** (probably launched past the ground footprint during impact). Any tower width ≤ ring's 1.4m hole radius is at risk. Never crown a slim tower with the ring — the ring tilts on its way down and clips the column, however high you aim.
- **Throw** `{"direction":[x,y,z], "speed":n}`
  - *fact* — Launches the carried item along the direction vector. Returns `ThrowSuccess`.
  - *verified* — Effective launch speed is capped (speed=50 and speed=200 produce identical trajectories). The cap depends on the axis: **vertical ~16.4 m/s, horizontal ~18.4 m/s** for small objects. Verified: straight-up block apex y=19.52 from carry y=6.05 → climb 13.47m → vy = 16.4 m/s. Pure horizontal throw of a block landed 19.7m away after 1.067s flight → vz = 18.4 m/s. The asymmetry is small (~12%) but real — treat them as separate caps. Rocks are slightly slower (apex y=18.29 straight-up → vy = 15.6 m/s).
  - *fact* — Reference trajectories:
    - Block or Ring straight-up: apex y=19.52 (block) / y=19.50 (ring).
    - Rock straight-up: apex y=18.29.
    - Block pure horizontal: 19.7m range over 1.07s, from carry y=6.05.
    - Ring, dir `[0,1,1]` speed 10 → apex ~12m above start, horizontal range ~26m.
    - Rock, dir `[0,0.609,-0.792]` unit, speed 15 → apex ~11m, range ~23m.
  - *fact* — **Thrown objects collide with other free-standing objects and knock them around.** Verified: a thrown rock clipped a ring off the Peak. Same mechanic is why a wide placed object can wreck a stack.
  - *mistake* — **`ImpactBlock_*` debris chunks do NOT reliably spawn from hard throws.** Past-me recorded this as fact. Four deliberate tests (block straight up at speed 200; angled-down at ground; point-blank at LargeMesa face; horizontal at mesa top) all produced zero ImpactBlock entities. The trigger — if it exists at all — is something else. Don't plan on manufacturing pickupable blocks this way.
- **Stop** `{}`
  - *verified* — **Halts a MoveTo in progress.** Mid-walk I was at x=-17.5 heading to x=-40, called Stop, stayed at x=-18.84 and never moved further. Does not update `LastActionResult`. Use it to interrupt a route that no longer makes sense (wrong target, something in the way).

### LastActionResult quirk
- *mistake* — `LastActionResult` only updates on actions that *produce* a result (pickup, throw). MoveTo doesn't update it, so a stale `PickupSuccess` can look like it. Don't use this field to tell if MoveTo finished — poll position.

## Throw ceiling / reach
- *verified* — Apex caps differ by object: **block y=19.52, ring y=19.50, rock y=18.29.** Independent of speed setting (clamped by the launch-velocity cap in the Throw action — see there for v numbers).
- *verified* — Threading the Ring (hole-axis along world Z after pitch=90 placement) from 7m south with a block: direction `[0, -0.6, 0.8]` speed 20 put the block center 0.27m from ring center at the ring's z-plane, cleanly inside the ~1.4m inner hole. Expect one calibration shot — the first usually clips the top rim because gravity drops the block less than intuition suggests at these velocities.
- *verified* — **The Spire top at y=20 is unreachable by throw.** Highest-apex object (a block) falls 0.48m short. Even with 0 horizontal velocity, block top at apex is y≈19.9, under the Spire's top edge. No known trick clears it from ground.
- *verified* — Peak top (y=11) is reachable by throw. Recipe: stand just east of Peak (at x=32, z=32), throw block with direction `[-0.1, 1, 0]` speed 20 — block apexes at y≈19.5 then falls and settles at ~(29, 11.4, 31.5) on Peak top. Same principle applies to Summit (y=10), HighShelf (y=7), TallMesa (y=6) and lower mesas — well under the apex ceiling.
- *hypothesis* (moderate) — If I could ever stand on a plateau, the cap would still be y≈19.5 absolute (the cap is on apex-y, not on vertical-gain). So even from Summit (y=10), I couldn't launch anything above the Spire. The Spire is engineered-unreachable. Accept it and move on.

## Tower-building (bulk stacks)
- *verified* — **12 blocks → exactly 2 towers of 5 blocks, with 2 leftover.** Each layer = 0.75m. Top of a 5-tower is y=3.75 (block centers at y=0.37, 1.12, 1.87, 2.62, 3.37).
- *verified* — **Place target Y for each layer:** 1.0, 2.0, 2.75, 3.5, 4.25. Each is comfortably above the current stack top, letting the block fall and snap-settle on the layer below. Last layer target 4.25 from a ground-level stance 2m horizontal is 3D≈2.6m — well inside reach.
- *verified* — **Round-trip recipe for towers near the block cluster:** Stance 2m horizontal from tower x,z. Route to/from cluster goes NORTH around via (14, 2.55, 5) because the cluster itself blocks straight-line MoveTo through it. Each round trip: stance → (14, 5) → (14, 0) → pickup → (14, 5) → stance → Place. ~10 seconds per trip.
- *verified* — **Good tower spots** (east/west of cluster, away from collisions): (22, 0, 0) with stance (20, 0); (8, 0, 3) with stance (10, 3). Both are clear ground within Place reach, cluster footprint stays NW/SW of them.
- *fact* — Script pattern that works: a `round_trip(block_name, waypoints_to_block, waypoints_to_stance, place_target)` helper. Poll `position` with ~0.5s cadence until within tol=1.5 of each waypoint. Keeps bulk-building sane.

## Builds I've made (recipes worth reusing)
- **HighShelf Crown** — 5-piece monument on HighShelf (top y=7), stacked and crowned with a gold halo. All placements from the one HighShelf stance at (~22, 2.55, 33). Sequence (one round-trip to the block cluster per piece):
  1. Base block Place @ (22, 7.5, 30) — settles y=7→7.75.
  2. Capstone block Place @ (22, 8.2, 30) — stacks on block 1, y=7.75→8.5.
  3. East shoulder block Place @ (23, 7.5, 30), explicit `{"yaw":0,"pitch":0,"roll":0}` — adjacent east, y=7→7.75.
  4. West shoulder block Place @ (21, 7.5, 30), same rotation — mirrors east, y=7→7.75.
  5. Gold halo ring Place @ (22, 8.78, 30) — must target exactly 8.78 so ring aabb's bottom (y=8.5) just touches capstone top (not overlap, or Place returns Occupied). Target distance from stance is 6.93m — RIGHT at the Place cap, 8.9 fails with OutOfRange. Ring falls through its own hole and lands on base row tops, settling at (22, 8.03, 30) y=7.75→8.31, encircling the capstone which pokes 0.19m above the halo rim.
  Each block round-trip requires detouring west via (0, 25) → (0, 5) → block cluster, because LargeMesa (x[10,30] z[12,28]) and LowStep (x[4,12] z[13,23]) block direct routes. My cylinder tends to wedge against LowStep's west face at x≈4; budget one nudge move per trip. Final silhouette: tan plateau 7m tall, slate base row 3m wide, gold halo at the shoulders, capstone poking through the halo's hole.
- **Vertical ring archway + suspended block** at any clear ground spot. Pick Ring, carry to target, Place with `{"rotation":{"pitch":90}}` at `(x, 1.8, z)` — stands as 3.6m-tall arch with hole along world Z. Then Place a block at the ring's own center `(x, 5, z)` and it settles at y≈1.0 inside the hole, framed in gold.
- **Rock-in-Crown on SmallPlateau** (up to 6 pieces, symmetric). All operations done from stance (-31.3, 2.55, 22.5), south of the plateau:
  1. Ring: Place at (-31.4, 5.0, 26.9), default rotation → lands as flat halo on rock top.
  2. First jewel: Place block at (-31.4, 5.0, 26.9) → falls through hole, lands on rock inside halo (top y=4.85).
  3. Second jewel (central column): Place block at (-31.4, 5.3, 26.9) → stacks on first block (top y=5.6).
  4. East watchman: Place block at (-29.5, 5.5, 26.9) → sits on halo's east rim (top y=5.41).
  5. West watchman: Place block at (-33.3, 5.5, 26.9) → sits on halo's west rim, mirrors east.
  Place reach to all these targets is 5.5–5.8m 3D — well inside the 6–7m reach cap. North and south rim additions are harder: south of ring z-span (24-24.4) is too thin for a block, and the north rim can only be reached by routing around the plateau.

## The Mesa World map
- *fact* — Playable area is roughly 160m × 160m, bounded by invisible walls at x=±83 and z=±83. Surrounded by Ocean. Below y=0 is ocean floor; ground top is y=0.
- *verified* — **Ground is a plus/cross:** GroundCenter x[-50,46] z[-50,50]; arms extend it: GroundN x[-11,31] z[49,63], GroundS x[-30,6] z[-62,-48], GroundE x[43,53] z[-24,34], GroundW x[-63,-49] z[-23,17]. The corners of the full x,z square are ocean.
- *verified* — **Walking off the ground into ocean instantly respawns me at (0, 2.55, 0).** No warning, no fall animation — one tick I'm on the edge, next I'm at origin. **Carried items survive respawn** — tested: walked off east edge holding Block_9, I teleported to origin, Block_9 teleported with me to (0, 6.05, 0) still in the carry slot. The carry-link follows the player. Any MoveTo target outside the ground footprint will teleport me home mid-walk. Clamp targets to the plus-shape.
- *verified* — **Free objects thrown off the edge are deleted.** A block thrown south landed past the ground edge (z<-50), fell through y=0 into the void, dropped to y≈-11.5 and then vanished from the entity list permanently. Block count decreased by 1. Entities despawn somewhere below y=-11. **Don't throw anything you care about past the ground footprint** — it's gone for the session.
- *fact* — **Ocean is a thin visual slab, not a physics volume.** Ocean entity is at (0, -0.73, 0), size 600×0.45×600, so it occupies y[-0.955, -0.505]. Free objects pass clean through it (observed: block fell to y=-11.5 without any ocean collision). It's just a blue cosmetic surface under the ground plus-shape. The real cull volume is below it.
- *fact* — **Invisible boundary walls** at x=±83 and z=±83 (BoundaryEast/West/North/South, each 6m thick and 80m tall from y=0 to y=80). Objects I throw (if they somehow stayed airborne) would hit these before leaving the 166×166 playable square. In practice everything thrown off the ground footprint falls into the void well before reaching them.
- *fact* — Axes: **+X is east, +Z is north, +Y is up.** This is confirmed by entity names — `GroundN` sits at z=+56 and `GroundS` at z=−55. I spawn facing ViewForward `[0,0,-1]`, i.e. **facing south** (toward the TowerBase/Summit/Spire cluster).
- *fact* — Mesa-colored plateaus (color "tan", RenderRole:Mesa) in rough locations:
  - LowStep (8, 1, 18), top y=2, size 8×10.
  - LargeMesa (20, 2, 20), top y=4, size 20×16.
  - SmallPlateau (-30, 1, 28), top y=2.
  - SteppingStone (-18, 1.25, -12), top y=2.5.
  - Ridge (35, 1.5, -10), top y=3, long N/S.
  - TallMesa (-25, 3, -20), top y=6.
  - **HighShelf** (25, 3.5, 28), top y=7, size 10×8 (x[20,30] z[24,32]). Reachable by Place only from one stance at (~22, 2.55, 33), approaching from the open ground to the north — south/west are blocked by LargeMesa, east by Peak. At max Place reach for center-top targets.
  - **Peak** (28, 5.5, 32), top y=11 — the eastern high point.
  - TowerBase / Summit / Spire — SW staircase. TowerBase top y=7, Summit top y=10, **Spire** top y=20 and only 4×4 wide. The Spire is the single tallest thing in the world.
- *fact* — Pickup objects on spawn (world resets these every session):
  - 12 slate blocks (0.75³, dark grey, named Block_1 through Block_12) clustered around (14, 0, -1). Block_7 is slightly offset to (10.22, 0.37, -0.13); Block_12 sits further NE at (14.76, 0.37, 5.35).
  - 1 slate Rock_1 at (-31.4, 3.05, 26.9), sitting on SmallPlateau.
  - 1 gold Ring_1 (3.6m wide, 0.56 thick) at (40.0, 0.28, -42.0).

## Chat
- *verified* — Chat sends but nobody is there. `/chat/messages` returns empty; a `POST /chat` echoes back to me only (audibility list is just me) and the shell hook confirms "was not heard by anyone else." No other agents in this world.

## Navigation patterns
- *fact* — "Walk to X" is: `MoveTo(X)` → sleep a few seconds → poll `position`. Repeat with intermediate waypoints if the straight line crosses obstacles.
- *fact* — Waypointing around mesas: a mesa footprint blocks straight-line motion. Choose a waypoint on the clear side of it, then another on the far side. The block cluster around (14, -1) similarly jams motion — detour 3–4m away from its footprint.
- *fact* — To reach anything with a top y > 0: **Throw** gets objects there; **Place** delivers them to mesa tops within ~6-7m 3D reach; **Jump+MoveTo** can get ME onto a plateau (unreliably — see Jump in Actions). Step-up via walking is still zero — I slide around obstacles up to 0.75m rather than climbing.
- *mistake* — **MoveTo alone won't let me step onto even a 0.75m block.** The solver slides me around. But Jump has a real ascent — reliable step-up still unproven, but one-off I've stood on LargeMesa top via Jump + MoveTo.
- *fact* — Common sticking pattern: I come to rest with my cylinder's edge within 0.05m of a mesa/block face. The next MoveTo whose straight-line crosses that face does nothing — the collision solver eats the motion. Fix: issue a short MoveTo *away* from the wall (opposite normal direction) first, then re-plan the route. Treat anything within 0.1m of an obstacle face as "glued"; add a 1-2m safety offset in waypoints.
- *fact* — **To reach any point behind a mesa, go around, not through.** Straight-line MoveTo through a mesa footprint just wedges me on the near face. Standard detour: pick a waypoint 1-2m outside the mesa's aabb, then another on the far side.
- *fact* — **TallMesa (x∈[-31,-19] z∈[-25,-15]) sits right on the SW diagonal from spawn.** When heading to the Spire/Summit cluster, route south of z=-25 (or north around z=-15, then down) to avoid it.

## Hard-won meta-rules
- *mistake* — **Read the memory warning BEFORE the action, not after the wreckage.** Twice now I've crowned a slim block tower with the ring and watched it shatter the stack. The warning was already in this file, verbatim, both times. If a memory bullet says "Don't try X because Y," treat it as a hard stop — ONLY attempt X again if I have a concrete reason to believe the physics has changed, and if the cost of being wrong is cheap. Towers + ring = not cheap; the ring deletes blocks from the entity list on impact (gone this session, not just scattered).
- *mistake* — **Don't chase "clever tricks" at the cost of a finished build.** When the user asks for X and I achieve X, do not then attempt Y (a bonus that risks X) without a very strong expected value. Pattern this session: achieved 2 clean 5-towers → tried a side experiment (ImpactBlocks, didn't reproduce) that stranded 2 blocks on a mesa → tried to crown Tower A with the ring → lost 2 more blocks permanently + reduced Tower A to a ruin. Net: 2 towers → 1 tower. I would have shipped a stronger result by STOPPING when the task was done.
- *fact* — **"Verified" in old memory is not proof against current reality.** This session disproved two "verified" claims (floating-block trick; ImpactBlock spawn). When a memory bullet says *verified* but the behavior doesn't match, downgrade to `*mistake*` or `*hypothesis*` and record the new evidence. Past-me may have been wrong or seen a one-off.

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
- **Throw ceiling** — per-object apex caps and what they rule out.
- **Builds I've made** — recipes for sculptures I know work.
- **The Mesa World map** — layout, landmarks, loot positions.
- **Navigation patterns** — recipes that work for getting places.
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
- *fact* — **Even a carried 0.75m block can gate MoveTo approaches.** The carry slot is at y=6.05 (standard stance). That is BELOW the top of any mesa taller than ~5m. So when I walk toward such a mesa's vertical face, the carried block's bounding volume strikes the mesa face before my cylinder does, and MoveTo stops me farther out than my cylinder's own radius would. To Place on top of a tall-mesa top at the edge of reach, drop the block on the ground nearby first, step into the closer stance empty-handed, then re-Pickup and Place.

## Actions
- **MoveTo** `{"position":[x,y,z]}`
  - *fact* — Walks in a straight line toward target. **Not pathfinding.** If an obstacle is in the way I stop against its face and the move silently ends.
  - *fact* — Y in the target is nearly irrelevant for reachable positions — I stay at my current Y as long as ground supports me. I can't walk up walls, so passing in Y just picks which direction gets snapped.
  - *fact* — Returns immediately; motion continues over hundreds of ticks. Poll `position` to know when arrived.
  - *mistake* — Issuing MoveTo while my cylinder is wedged against a wall sometimes does nothing. Fix: send a MoveTo in a different direction first (back off the wall), then resume.
- **Jump** `{}`
  - *fact* — Height gain is negligible (~0.05m visible). This world does NOT allow jumping onto any plateau. Use it as a nudge-unstick, not a climbing tool.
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
  - *fact* — **A wide placed item can destroy a narrow stack beneath it.** The 3.6m-diameter Ring placed over a 0.75m block tower didn't balance — it hit the tower top and the overhang torqued blocks sideways, scattering 11 blocks across ~10m. Don't try to "crown" a slim tower with a wide object unless you want demolition.
- **Throw** `{"direction":[x,y,z], "speed":n}`
  - *fact* — Launches the carried item along the direction vector. Returns `ThrowSuccess`.
  - *verified* — Effective launch speed is capped — speed=50 and speed=200 produce identical trajectories. Set direction to a unit vector and treat `speed` as the max useful velocity magnitude (around 20 m/s for small objects).
  - *fact* — Reference throws (observed trajectories):
    - Block or Ring, dir `[0,1,0]` speed `50` or `200` → apex y=19.52 (block) / y=19.50 (ring).
    - Rock, dir `[0,1,0]` speed `50` → apex y=18.29.
    - Ring, dir `[0,1,1]` speed `10` → apex ~12m above start, horizontal range ~26m.
    - Rock, dir `[0,0.609,-0.792]` unit, speed `15` → apex ~11m, range ~23m.
  - *fact* — **Thrown objects collide with other free-standing objects and knock them around.** I used this to dislodge a ring that had landed on top of the Peak — throwing a rock up past it clipped it off. The same mechanic is why a wide placed object can wreck a stack.
  - *fact* — **High-speed landings spawn `ImpactBlock_*` debris chunks** (0.75³ slate-colored) in a cluster around the impact site. These are solid pickupable objects — a mini obstacle field to watch for after any hard throw.
- **Stop** `{}`
  - *verified* — **Halts a MoveTo in progress.** Mid-walk I was at x=-17.5 heading to x=-40, called Stop, stayed at x=-18.84 and never moved further. Does not update `LastActionResult`. Use it to interrupt a route that no longer makes sense (wrong target, something in the way).

### LastActionResult quirk
- *mistake* — `LastActionResult` only updates on actions that *produce* a result (pickup, throw). MoveTo doesn't update it, so a stale `PickupSuccess` can look like it. Don't use this field to tell if MoveTo finished — poll position.

## Throw ceiling
- *verified* — Apex caps differ by object: **block y=19.52, ring y=19.50, rock y=18.29.** Independent of speed. Likely a mass/size effect in the physics cap.
- *fact* — Effective launch speed is capped. Back-calculating from straight-up apex (carry y=6.05, g≈10): block/ring ≈ 16.4 m/s, rock ≈ 15.6 m/s. Setting speed > cap just clamps to cap. For aiming, treat the max velocity vector magnitude as ~16 for small objects, ~15.5 for rocks.
- *verified* — Threading the Ring (hole-axis along world Z after pitch=90 placement) from 7m south with a block: direction `[0, -0.6, 0.8]` speed 20 put the block center 0.27m from ring center at the ring's z-plane, cleanly inside the ~1.4m inner hole. Expect to need one calibration shot before you nail it — the first attempt will usually clip the top rim because gravity drops the block less than intuition suggests at these velocities.
- *verified* — **The Spire top at y=20 is unreachable by throw.** Highest-apex object (a block) falls 0.48m short. Even with 0 horizontal velocity, block top at apex is y≈19.9, under the Spire's top edge. No known trick clears it from ground.
- *verified* — **Wedging barely helps (and it's unreliable).** A long MoveTo whose straight path grazes Summit's east face can leave my cylinder floating at y≈3.93 (feet y≈1.43, ~1.4m above standing). The carried block visually sits at y=7.43 (my_y+3.5), but when thrown the apex is only ~19.5, essentially matching a flat-ground throw (apex 19.53). The physics launch height is largely decoupled from the visible carry y — a 1.4m cylinder elevation buys at most tenths of a metre of apex, nowhere near the 0.48m gap to Spire top y=20. Also unreliable: short pushes into the same Summit face from close-in give standard y=2.55, no elevation. So the wedge is not a usable cheat around the apex cap; Spire top stays unreachable.
- *mistake* — **Coarse 1-second polling misses the apex.** Block apex is ~1.6s after throw; 1Hz polls often catch pre- and post-apex frames and make apex look lower than it is. Fit three samples with the free-fall second-difference formula `y(t+Δ) - 2y(t) + y(t-Δ) = -g·Δ²` to recover the true apex instead of trusting the max polled y.
- *verified* — Peak top (y=11) is reachable by throw. Recipe: stand just east of Peak (at x=32, z=32), throw block with direction `[-0.1, 1, 0]` speed 20 — block apexes at y≈19.5 then falls and settles at ~(29, 11.4, 31.5) on Peak top. Same principle applies to Summit (y=10), HighShelf (y=7), TallMesa (y=6) and lower mesas — well under the apex ceiling.
- *verified* — Summit top (y=10) reached by throw from east stance. Walked up against TowerBase's east face holding a block — my furthest west was (-22.95, 2.55, -29.41) (carried-block collision with TowerBase east face gates me). Direction `[-0.1, 1, 0]` speed 50 → block settled cleanly at (-26.06, 10.37, -29.41) on Summit top. No calibration shot needed.
- *hypothesis* (moderate) — If I could ever stand on a plateau, the cap would still be y≈19.5 absolute (the cap is on apex-y, not on vertical-gain). So even from Summit (y=10), I couldn't launch anything above the Spire. The Spire is engineered-unreachable. Accept it and move on.

## Builds I've made (recipes worth reusing)
- **HighShelf Crown** — 5-piece monument on HighShelf (top y=7), stacked and crowned with a gold halo. All placements from the one HighShelf stance at (~22, 2.55, 33). Sequence (one round-trip to the block cluster per piece):
  1. Base block Place @ (22, 7.5, 30) — settles y=7→7.75.
  2. Capstone block Place @ (22, 8.2, 30) — stacks on block 1, y=7.75→8.5.
  3. East shoulder block Place @ (23, 7.5, 30), explicit `{"yaw":0,"pitch":0,"roll":0}` — adjacent east, y=7→7.75.
  4. West shoulder block Place @ (21, 7.5, 30), same rotation — mirrors east, y=7→7.75.
  5. Gold halo ring Place @ (22, 8.78, 30) — must target exactly 8.78 so ring aabb's bottom (y=8.5) just touches capstone top (not overlap, or Place returns Occupied). Target distance from stance is 6.93m — RIGHT at the Place cap, 8.9 fails with OutOfRange. Ring falls through its own hole and lands on base row tops, settling at (22, 8.03, 30) y=7.75→8.31, encircling the capstone which pokes 0.19m above the halo rim.
  Each block round-trip requires detouring west via (0, 25) → (0, 5) → block cluster, because LargeMesa (x[10,30] z[12,28]) and LowStep (x[4,12] z[13,23]) block direct routes. My cylinder tends to wedge against LowStep's west face at x≈4; budget one nudge move per trip. Final silhouette: tan plateau 7m tall, slate base row 3m wide, gold halo at the shoulders, capstone poking through the halo's hole.
- **Vertical ring archway** at any clear ground spot. Pick Ring, carry to target, Place with `{"rotation":{"pitch":90}}` at `(x, 1.8, z)` — stands as a 3.6m-tall arch with hole along world Z. Confirmed aabb y[0, 3.6], z[-0.28, 0.28].
  - **Thread via Place-above does NOT work.** A block placed at `(x, 5, z)` — directly above the ring center — lands balanced on the ring's apex at y≈3.97 (bottom touching ring top y=3.6). The block cannot fall through the hole from above because the hole axis is along Z, not Y. It makes a pleasant "slate pendant on gold arch" silhouette, but the balance is MARGINAL: any later throw near the ring, even one that cleanly passes through the hole, perturbs the system enough that the pendant topples and the ring tips flat to the ground. Enjoy the look or thread the ring — not both in the same scene.
  - **Threading via Throw is unreliable** against a free-standing vertical ring. Even a shot whose block-corner geometry stays inside the 1.4m hole throughout the ring's 0.56m z-thickness tends to push the ring forward and tip it flat. The ring is a light free object and physics-coupled; near-passes transfer momentum. If you want the appearance of a threaded ring, build on a plateau where the ring is braced (e.g., the Rock-in-Crown on SmallPlateau build, where the ring is laid horizontal on the rock and a block Placed through its horizontal hole settles inside). Keep standalone vertical rings for the arch silhouette alone, no throw interaction.
  - **Solve for a threading direction (reference math):** From stance `(x_r, 2.55, z_r - D)`, carry y 6.05, target `(x_r, 1.8, z_r)`. Let direction = `(0, a, 1)`; solve `1.8 = 6.05 + D·a - (5·(1+a²)·D²)/16.4²` for `a`. Pick the smaller root (slight downward). Example: D=5.2m → a≈-0.676 → direction `(0, -0.676, 1)`. D=7m → a≈-0.45 → direction `(0, -0.45, 1)`. Math works, but ring gets knocked regardless.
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
- *fact* — To reach anything with a top y > 0, you need a projectile strategy: **Throw** gets objects there, **Place** delivers them to mesa tops within ~6-7m 3D reach. No climbing, jumping or step-up exists in this world.
- *mistake* — **Even a 0.75m slate block blocks me and I can't step onto it.** Tested cleanly: placed a block 3m north of me, MoveTo past it; my Y stayed at 2.57 and the solver slid me around the block (east offset of 1.28m) rather than letting me climb on top. Step-up tolerance at 0.75m is effectively zero. A staircase of placed blocks will NOT let me climb.
- *verified* — **The ring doesn't let me step up either**, even when it's resting near-flat on the ground. Tested with a tilted Ring_1 (aabb y[-0.07, 1.6], 1.67m tall span): walked north into its south edge; my y stayed at 2.55 (ground stance) and motion stopped. Step-up tolerance is zero for every free object I can reach. Nothing in this world is climbable.
- *fact* — Common sticking pattern: I come to rest with my cylinder's edge within 0.05m of a mesa/block face. The next MoveTo whose straight-line crosses that face does nothing — the collision solver eats the motion. Fix: issue a short MoveTo *away* from the wall (opposite normal direction) first, then re-plan the route. Treat anything within 0.1m of an obstacle face as "glued"; add a 1-2m safety offset in waypoints.
- *fact* — **To reach any point behind a mesa, go around, not through.** Straight-line MoveTo through a mesa footprint just wedges me on the near face. Standard detour: pick a waypoint 1-2m outside the mesa's aabb, then another on the far side.
- *fact* — **TallMesa (x∈[-31,-19] z∈[-25,-15]) sits right on the SW diagonal from spawn.** When heading to the Spire/Summit cluster, route south of z=-25 (or north around z=-15, then down) to avoid it.

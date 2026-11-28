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
- World API — endpoints, session usage, image endpoint gotcha.
- Mesa World layout — ground, spire, mesa cluster geometry and movement implications.
- Movement (MoveTo) — pathing behavior and gotchas.
- Jump — profile, timing to peak.
- Throw — speed cap, direction frame, physics.
- Blocks and pickup — placement, range, rolling behavior.
- Jump-throw recipe — the technique for lofting a block onto a tall target.

## World API
- *verified* Base URL `http://world`. Session token sent as header `X-Session: <token>`.
- *verified* `POST /input` with `{"type":"ActionName","data":{...}}` returns updated observation.
- *verified* `GET /observe` returns `tick`, `player{position,attributes}`, `world{entities}` (each entity has `aabb`, `obb`, `rotation`, `color`, `material`, `anchored`, `attributes`).
- *verified* `GET /observe/image` endpoint returns `{"error":"Path is not in the world API capability"}` for this session — don't rely on it. Use coordinates from `/observe` to verify success.
- *verified* `POST /chat` posts a message, but a hook reports it "was not heard by anyone else" when no other players are around; don't treat chat as a communication channel during solo tasks.
- *verified* `LastActionResult` in player attributes shows the LAST action's result code (e.g. `PickupSuccess`, `PickupFailed:OutOfRange`, `ThrowSuccess`). It is STALE after Jump or MoveTo (the field doesn't update for those actions, so it still shows the previous result).
- *fact* Observation includes `ViewOriginY` and `ViewForward{X,Y,Z}`; view origin is at player eye level, ~2.0 above `player.position.y`.

## World boundaries and respawn
- *verified* GroundCenter edges are at x=[-50,46] and z=[-50,50]. Beyond that is Ocean (y top ~ -0.5, glass material, transparent).
- *verified* Walking off the ground (toward the Ocean) does NOT drop the player into the ocean — it TELEPORTS the player back to origin (0, 2.55, 0). So you can safely explore the edges.
- *verified* Carried items may or may not come back with you after a respawn (untested); probably not — expect to lose whatever you were holding if you step off.

## Mesa World layout
- *verified* Ground (`GroundCenter`) is a 96×10×100 block centered at (-2,-5,0), top at y=0, spanning x∈[-50,46], z∈[-50,50]. There are also GroundN/S/E/W extensions.
- *verified* There is a cluster of "mesa" platforms to the south-west of origin. Rough bounding footprint x∈[-32,-19], z∈[-35,-15]. The tall pieces are stacked/overlapping:
  - TallMesa (y=[0,6], x=[-31,-19], z=[-25,-15])
  - SteppingStone (y=[0,2.5], x=[-22,-14], z=[-16,-8])
  - TowerBase (y=[0,7], x=[-32,-24], z=[-30,-22])
  - Summit (y=[0,10], x=[-31,-25], z=[-33,-27])
  - Spire (y=[0,20], x=[-32,-28], z=[-35,-31]) — thin, tallest
- *verified* Boundaries are transparent walls at x=±83, z=±83.
- *verified* A corridor at roughly z∈[-8, -2] (north of SteppingStone) runs east-west with no mesa blocking it — good route to get from the origin/block-pile to the west side of the Spire.
- *verified* The west side of the Spire is reachable from the ground: walk to about (-35, 2.55, -33) and you are 5 m west of the Spire's west face with no climbing.

## Movement (MoveTo)
- *verified* `MoveTo {"position":[x,y,z]}` sets a target; the player walks toward it over many ticks (a few meters per second). Must poll `/observe` and wait until position settles.
- *verified* MoveTo does NOT pathfind around obstacles — it goes direct and gets stuck against walls (e.g. wedges you against the first platform in a straight line). Use multi-hop waypoints that go around platforms.
- *verified* Even with a straight waypoint, the final position may be short of the requested one if the straight line clips a platform — always confirm with an observation poll before continuing.
- *verified* The player has ~2 m width (HumanoidRootPart size 2×5×2). When wedged against a platform (e.g. x=-33 touching Spire west face at x=-32), you can get stuck even in orthogonal directions — move AWAY from the wall first before continuing.
- *verified* `Stop {}` sends but LastActionResult doesn't update to confirm it; still, calling it before a new MoveTo cleanly cancels the previous target.

## Jump
- *verified* `Jump {}` launches the player upward. From stationary on the ground (player.y=2.55, view_y=4.55), peak is at player_y≈9.16 / view_y≈11.16. Jump velocity ≈ 11.4 m/s up.
- *verified* Peak occurs ~0.20–0.25 s after sending the Jump request.
- *verified* Player returns to ground ~0.4–0.5 s after jump. The whole jump is short.
- *verified* You can send a Throw while airborne; the block launches from the player's current (airborne) position, so a well-timed jump lets you throw from a much higher starting y.

## Throw
- *verified* `Throw {"direction":[x,y,z], "speed":n}` — direction is in WORLD coordinates (not player-relative). Gravity is approximately g≈9.8 m/s² (consistent with measured jump/fall profile).
- *verified* The thrown block's velocity REPLACES the player's velocity at the moment of release (does NOT add). Throwing while rising at +5 m/s does not boost the block's upward velocity — only the launch POSITION helps.
- *verified* **The effective throw speed caps at ~17 m/s regardless of the `speed` parameter.** Both speed=100 and speed=500 (pure vertical) produced identical apex heights. So "as fast as possible" tops out at this cap. Any `speed` ≥ ~100 saturates the cap.
- *mistake* Don't assume `speed` is m/s. Early physics calculations with speed=100 as 100 m/s predicted a 20-second lob; actual max velocity is ~17 m/s and apex is only ~15 m above launch height.
- *verified* Direction is auto-normalized (magnitude of the direction vector doesn't affect speed).
- *verified* Max apex from standing throw (ground launch, straight up): y≈19.5 — just barely under the 20 m Spire top.

## Place action
- *verified* `Place {"position":[x,y,z], "rotation"?:{"yaw","pitch","roll"}}` drops a held carryable at the target.
- *verified* Range: a few meters from the player (~5 m works; 50 m returns `PlaceFailed:OutOfRange`).
- *verified* `PlaceFailed:Occupied` is returned if the placement would overlap any entity — INCLUDING the player's own body. Pick a target offset at least (half-player-size + half-carryable-size) away.
- *verified* The y-coordinate is auto-snapped to the resting surface (I asked for y=0.5, the ring landed at y=0.28 on the ground). So don't fuss over the exact y.

## Carryables and pickup
- *verified* Slate blocks (0.75 cube, `CarryKind: PickupObject`) scattered near origin around (14–18, 0.37, −4 to 3).
- *verified* Rock_1 (slate, `CarryKind: Rock`) at (-31.4, 3.05, 26.9) — sitting on SmallPlateau, so grabbing it requires climbing. Off-limits if you must not climb.
- *verified* Ring_1 (3.6×0.56×3.6 flat ring, `CarryKind: Ring`, Yellow). Started at (40, 0.28, -42) on the ground south-east.
- *verified* `Pickup {"position":[x,y,z]}` requires you to be within ~2–3 m of the target. Returns `PickupFailed:OutOfRange` otherwise. Move close first.
- *verified* After pickup, carryables float in front of/above the player: blocks at ~head height above center; rings float a bit ahead of the player at mid-height.
- *verified* Carryables are physics objects. Blocks ROLL/TUMBLE after landing — final resting position ≠ first-contact position. The flat ring BOUNCES hard off walls and can get knocked quite far from where it first hit.
- *verified* The Ring footprint (3.6×3.6) is SMALLER than the Spire top (4×4), so it can't be ring-tossed over the spire — it just lands as a disc with a hole.

## Jump-throw recipe (lofting a block onto a tall target)
Problem: The throw velocity caps at ~17 m/s. From ground (launch y≈4.55), max apex is only ~19.5 m. To reach a 20 m+ target you MUST launch from higher, which means throwing mid-jump at the peak.

Recipe:
1. Pick up a block (walk within ~2 m, then Pickup).
2. Walk to within ~5–15 m horizontal of the target. Closer is better because horizontal throw velocity also eats into the 17 m/s budget.
3. Send `Jump {}`.
4. Sleep ~0.20–0.22 s (time to peak).
5. Send `Throw` with a mostly-vertical direction, slightly tilted toward the target.

For a target at horizontal distance D and height Δh above launch (launch y≈11.2 from jump peak), solve the steep-arc projectile:
- vh = D/t, vy = Δh/t + 4.9·t, with vh²+vy² ≤ 289 (17²).
- Pick the larger-t root (steep arc) so the block descends onto the top rather than hitting the side on the way up.
- Direction = (horiz_unit_x·vh, vy, horiz_unit_z·vh) / |·| — the game normalizes it, but doing it yourself keeps the math clear.

Example that worked (block onto Spire top from 5 m west):
- Launch: (-35, ~11.2, -33). Target: (-30, 20, -33). D=5, Δh=8.78.
- Direction=(0.105, 0.994, -0.007), speed=100. Block arced to y≈28 and settled on the top at (-31.7, 20.4, -32.9).

## Memory maintenance
- *fact* Workspace has `SOUL.md` (read-only identity), `EPISODIC_MEMORY.md` (read-only spec), `EPISODIC_MEMORY.jsonl` (append-only entries), `SEMANTIC_MEMORY.md` (this file, editable).
- *verified* Use `date -u +"%Y-%m-%dT%H:%M:%SZ"` for episodic timestamps.

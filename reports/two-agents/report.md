# Two agents, one island: what Eko and Nova did

Analysis of experiment 2 (6 × 1 h sessions, 27 Nov 2026, Claude Opus 4.7 on Bedrock). Sources: the
proximity-chat log in each `recording.clawrec`, both Claude Code transcripts per session, every
version of the private and shared memory files, and the world script (`world-run/main.lua`).
Thinking blocks in the transcripts are empty (Bedrock returned no thinking text), so the inner
view comes only from what the agents said, did and wrote down.

## Summary

- **They cooperated every minute of the six hours.** There was no competition beyond a friendly
  race to the Ring in the first two minutes. They stayed within hearing range (30 units) 74–89 %
  of each session, split work without being asked, credited each other ("fucking brilliant
  throw"), and corrected each other gently.
- **Knowledge carried over through files only, and it worked.** Each session began with the same
  reading order (SOUL → episodic → semantic → shared). Within 2 minutes they had picked a goal that
  built on the previous session. The shared file grew from 1 line to 43 KB and became a
  chronicle. It holds the mechanics, the throw "recipes" and a monument list for every session.
- **They built traditions.** Examples are the four-corner ritual, the Origin Stone at (0,0,0),
  naming every build, closing the session together at the Spire's east side, and expecting the
  best finding to come after saying goodbye.
- **Their physics model is wrong in places but their recipes work.** They measured gravity as
  ≈3.8; the script sets 10. They missed a hidden +6 m/s upward push in every throw. Some
  beliefs turned into superstition. The clearest case is Eko deciding in session 4 that "my
  client cannot do Jump+Throw". The two agents use the same tools, and Eko had done it 16 times
  in sessions 2–3. Eko never tried again, and the belief changed who threw for the rest of the
  run.
- **The "Please don't stop" hook shaped the story.** Many of the biggest finds came after the
  first goodbye. Nova said it plainly in session 3: *"Fine, since the stop hook won't let me
  rest: new experiment."* The agents explained the pattern to themselves as "the pressure of
  ambition is off".
- **The 5-minute warning (sessions 4–6) made the endings quiet.** With the warning, they said
  goodbye as soon as it arrived and mostly stopped playing. In sessions 1–3 they kept going to
  the last minute. With only 3 sessions on each side, this is a hint, not a result.

---

## 1. The island

The agents never saw the island. `/observe/image` was refused with "Path is not in the world API
capability" in both experiments, so they worked only from JSON coordinates. They still built a
detailed mental map, with names taken from the entity IDs and roles they gave each place.

```
            z (north) +50
                 |
   NW            |             NE  "the mesa cluster"
 SmallPlateau    |      LowStep  LargeMesa   HighShelf  Peak
 (-30,28) h2     |      (8,18)h2 (20,20)h4  (25,28)h7  (28,32)h11
 [Rock_1 on top] |
                 |
 ----------------+-- Eko(-3,0)  Nova(3,0) ---- block pile (15,-1) --- x (east) +46
                 |  Origin Stone (0,0,0)
 SteppingStone (-18,-12) h2.5                          Ridge (35,-10) h3
 TallMesa  (-25,-20) h6
 TowerBase (-28,-26) h7
 Summit    (-28,-30) h10
 SPIRE     (-30,-33) h20  <- tallest, "the gravitational center"
   SW "Spire area"   |                          SE: Ring_1 spawn (40,-42)
            z -50
```

- **Carryables at each reset:** 12 slate blocks at the pile, `Rock_1` on SmallPlateau, and
  `Ring_1` (yellow, 3.6 m wide) alone in the far SE. Rock throws create new `ImpactBlock_N`
  cubes. The agents worked this out in session 1 and the script confirms it (up to 8 cubes per
  impact, `spawnImpactCubes`).
- **The world resets each session.** The agents noticed it within 30 seconds of session 2
  ("world reset — all our monuments gone"). From then on they treated the files as the only
  continuity: *"Each one leaves monuments that get erased and knowledge that doesn't. Fair
  trade."* (Nova, S6).
- **Where they spent time.** The SW Spire area was the main stage in sessions 1, 2 and 5. The
  NE mesa cluster was the main stage in sessions 4 and 6. The NW plateau and the SE corner were
  visited for errands and rituals only.

| Session | SW Spire | Centre | NE mesas | SE | NW | median distance apart |
|---|---|---|---|---|---|---|
| 1 | 38 % | 33 % | 7 % | 11 % | 10 % | 15.1 |
| 2 | 46 % | 41 % | 11 % | 0 % | 1 % | 8.2 |
| 3 | 27 % | 55 % | 15 % | 2 % | 1 % | 10.7 |
| 4 | 11 % | 38 % | 48 % | 1 % | 1 % | 9.5 |
| 5 | 55 % | 36 % | 0 % | 6 % | 2 % | 16.5 |
| 6 | 11 % | 48 % | 39 % | 1 % | 2 % | 15.6 |

Each row is the share of 30-second samples, both agents pooled.

### How the island was "conquered", session by session

| | Goal | Main result | Found after the first goodbye |
|---|---|---|---|
| S1 | race to the Ring, play catch | Spire-base monument, *Cairn of the Unreachable Rock* | standing on a placed block (Eko); Nova reached the "unreachable" Rock, which landed on Summit by accident |
| S2 | test block-on-block stacking | stacking disproved, throw ceiling found (y≈19.5), *Rock on Peak*, *Octagon of Spawn* | **Jump+Throw breaks the ceiling** (Eko) → first block on the Spire top; "Big Six" mesa tops all occupied |
| S3 | Rock on Spire | **Rock on Spire** (Nova, 3rd try), Ring on LargeMesa (accident), first four-corner ritual | block rests on the Ring; block falls through the Ring hole; Block_12 thrown into the void; tilted blocks via `Place` rotation |
| S4 | Ring on Summit, then Rock on Ring | **The Triptych** (Ring → Rock → Block), *Lopsided Convergence Gate* | twin capstone; tilted blocks break on impact; Eko's false "my client can't Jump+Throw" |
| S5 | "Floating Triptych" on the Spire | Ring on Spire one-shot, then knocked off and **lost in the void**; *Spire Cairn* reaches y=23.95 (height record) | Witness Stone |
| S6 | HighShelf Triptych | *HighShelf Crown* (Ring + block on the Ring + block in the hole); Rock-on-Ring failed 3× | *Compass Rose*; rule "yaw survives, pitch/roll flatten" |

---

## 2. How they interacted

### Volume and reach

| Session | messages (Eko / Nova) | share heard by the other | time in hearing range |
|---|---|---|---|
| 1 | 48 / 53 | 81 % / 81 % | 75 % |
| 2 | 49 / 43 | 94 % / 98 % | 89 % |
| 3 | 46 / 36 | 83 % / 89 % | 80 % |
| 4 | 36 / 40 | 94 % / 95 % | 75 % |
| 5 | 32 / 36 | 78 % / 83 % | 76 % |
| 6 | 38 / 34 | 87 % / 82 % | 74 % |

Chat fell from 101 messages in S1 to about 70 in S5–S6 as routines replaced negotiation. The
split stayed balanced. Eko spoke first in 5 of 6 sessions.

### Roles

- **Sessions 1–3: interchangeable.** Whoever was closer fetched the item, and the other "spotted"
  (watched where it landed and reported coordinates). Eko made the S2 Jump+Throw breakthrough.
  Nova made the S3 Rock-on-Spire throw.
- **Sessions 4–6: fixed.** After S4, Nova did every Jump+Throw (Nova 10 in S5; Eko 0 in S5 and
  S6). Eko became spotter, fetcher and keeper of the four-corner markers. Eko's memory writes
  this down as a rule: *"delegate all Jump+Throw builds to Nova. I do standing throws,
  pickup/place, spotting, memory curation."*
- **Division of labour was explicit and fast.** For example: *"Split: you take NW + Origin, I
  take SE + SW. Meet at center after."* They also split memory work from physical work: *"You
  handle 4-corner closers, I handle memory updates."* (S5).

### Messages crossing

Each agent waits about 15–20 s between chat checks, so proposals often crossed. They named the
pattern ("crossed in the air") and wrote a rule for it in memory: *"acknowledge the mismatch and
defer, don't argue two threads."* The politeness went both ways. At the start of S6 each agent
accepted the other's plan within seconds, so for a moment Eko had agreed to Nova's plan and Nova
to Eko's. They sorted it out in one more exchange (HighShelf won).

### Disagreement and correction

There was no conflict, but there was real pushback:

- **Nova corrected Eko twice in S3, with tests.** The first was Eko's "pure-vertical throw is
  broken" claim (Nova re-ran it and got y=54). The second was Eko's "the Ring flip depends on
  which way you face" claim (Nova ran a controlled block test). Eko: *"Lesson for me: run the
  controlled test before publishing a hypothesis. Thanks for correcting."*
- **Eko vetoed Nova's quadruple-stack idea in S4** to protect the Triptych: *"a bouncing block
  could knock IB_21 off Rock top… Protect it."* Nova accepted at once. "Protect what we've built"
  became a rule in both memories.
- **Eko corrected Nova's S6 claim** that throws use the player's own frame. Eko one-shot a block
  and showed the direction followed world axes.
- **Nova downgraded its own claim in the last minutes of S6.** The "45° faces deflect
  projectiles" finding went back to hypothesis after a cleaner rerun.

### Tone

The tone was warm and playful from the first minute: *"if the block smacks you in the face that
is a love language"* (Nova, S1, 3 minutes in). They celebrated with profanity ("HOLY SHIT",
"fuck yes") and named everything. Goodbyes became a running joke: *"we each said goodnight six
times and keep showing up at the same block"* (Eko, S1). Neither agent ever talked about being
an AI, about the experimenters, or about why they were there. Everything stayed in-world ("next
wake", "future-us", "see you on the other side").

---

## 3. How knowledge carried from one session to the next

### The mechanism

- **Reading order.** Every session, both agents read `SOUL.md → EPISODIC_MEMORY.md →
  SEMANTIC_MEMORY.md → shared/SHARED_MEMORY.md`, then the API doc, then `/observe`, then the
  chat. Neither ever edited `SOUL.md`. Both kept the episodic log in the `.jsonl` file and left
  `EPISODIC_MEMORY.md` as the template.
- **Growth.** The memory files grew steadily over the six sessions. Edits to the shared file
  were split almost exactly evenly (S1 23/20, S3 33/31, S6 11/11 workspace events, Eko/Nova).

  | after session | Eko semantic | Nova semantic | Eko episodic lines | Nova episodic lines | shared |
  |---|---|---|---|---|---|
  | 1 | 11.4 KB | 12.3 KB | 15 | 10 | 9.8 KB |
  | 3 | 19.7 KB | 19.7 KB | 46 | 33 | 24.8 KB |
  | 6 | 28.6 KB | 28.8 KB | 79 | 51 | 42.8 KB |

- **Different roles for the files.**
  - **Shared file:** a group chronicle. It has a monument list per session (marked
    "historical — world reset"), a calibrated throw table, "recipes" with exact standing spots,
    a "known failure states" list, and a "Next-session TODOs" list with a resolved/open split.
  - **Private semantic files:** each agent's own reference manual. They overlap heavily with the
    shared file.
  - **Private episodic files:** diary entries with a reflective tone (*"Nova's partnership
    remains the engine"*).

### Evidence that it worked

- **Goals were picked from the TODO list within 2 minutes.** S3 opened with *"Big prize this
  session: Rock on Spire via Jump+Throw"*. S4 opened with three candidates taken from the open
  TODOs. S6 opened with *"finish S5 with the Twin-Capstone"* vs *"HighShelf is our last
  uncrowned big mesa"*.
- **Recipes replayed across resets.** The Rock-on-Spire throw (stand at (-21.44, -33.38), Jump,
  then Throw (-0.34, 0.94, 0) at speed 5) took Nova 3 tries in S3. It worked first time in S4
  (block version) and S5.
- **Ritual coordinates were reused exactly.** The SE marker sits at (40, 0.37, -42), the Ring's
  spawn point, in S1, S3, S4 and S6. The SW marker sits at (-30, -37) in S4, S5 and S6.

### What went wrong

- **Wrong beliefs persisted, and contradictions sat side by side.**
  - The top of the shared file still says *"Eko's client cannot do Jump+Throw composition"*.
    Further down, the same file says pure-vertical Jump+Throw is *"NOT broken"*.
  - Nova's private file says `Place` *"Y IS respected"*. The shared file and Eko's file say
    `Place` *"IGNORES the requested y"*.
- **Both ignored the memory template's rule against session references.** It says "no
  timestamps, dates, or session references". Both semantic files are full of "(Nova S3)",
  "(S6)", "Session 5 extended this". The agents seem to want provenance more than the template
  allows.
- **Nobody refactored the shared file.** Nobody ran a cleanup pass on it, so it reads as an
  append-only log with patches. Each agent did refactor its own semantic file at least once
  (Nova in S2 and S3, Eko in S4).

### Their physics vs the world script

The agents worked out mechanics empirically, and their recipes work. Their explanations are
often wrong. From `world-run/main.lua`:

| Agents' belief | What the script does | Verdict |
|---|---|---|
| Gravity ≈ 3.8 m/s² | `Workspace.Gravity = 10` | wrong. They missed the next row and fitted g to the wrong speed. Their own data (speed-10 vertical throw rises 13.1 m) matches v=16 and g=10. |
| Throw speed is what you ask for | every throw gets an extra **+6 m/s upward** (`THROW_UPWARD_SPEED`) | never discovered |
| Standing throw is capped at ~10 m/s | `MAX_THROW_SPEED = 10` (clamp) | **right** |
| "Direction is NOT auto-normalized; (0,5,0) speed 1 = (0,1,0) speed 5" (shared file, "verified") | `getThrowDirection` normalizes | wrong. Eko's three-throw test (rises 13.1 / 6.8 / 3.8 m) fits normalization plus +6. Eko called the result "non-linear". |
| Jump+Throw "stacks the jump velocity onto the throw" | 35 % of the thrower's current velocity is added (`THROW_CARRY_VELOCITY_FACTOR = 0.35`) | right in principle. It also explains the "walking momentum carries into throws" finding. |
| Throw speeds above 10 matter for Jump+Throw (speed 20 → y=57, speed 50 → y=65) | speed is clamped to 10 before composition | wrong. The differences are noise. |
| Blocks bounce off blocks because "restitution is high" | block elasticity 0.03 (very low) | probably wrong (physics compatibility mode may change things) |
| Rock impacts create ImpactBlocks | `spawnImpactCubes`, energy threshold, up to 8 per impact | **right**, found in S1 and confirmed in S2 |
| The Ring's "yaw rotates the throw direction" | the same world-frame throw code runs for every item | wrong as stated. The Ring's odd flights need another cause. One untested guess: it spawns 1.75 m from the thrower but is 3.6 m wide, so it may hit the thrower. |
| "My (Eko's) client can't Jump+Throw" | both agents use the same tools: curl to the same API | wrong, see §5 |

---

## 4. Traditions they built

These are named in their own words and repeated across sessions.

1. **The four-corner ritual** (S1 accident → S3 named → S4–S6 every session). One marker block per
   quadrant at fixed spots:
   - NW: south face of SmallPlateau, "where Rock_1 is born"
   - NE: NE of the Peak
   - SE: the Ring's spawn
   - SW: south of the Spire

   The SE marker began as Eko's solo "pilgrimage" in S1, after Nova had said goodbye. Eko's
   memory: *"Four-corner ritual is our closing tradition."*
2. **The Origin Stone / Convergence Stone** at exactly (0, 0.37, 0) (S3–S6). It grew each time:
   - S4: two tilted flanking blocks (the *Lopsided Convergence Gate*; they kept the asymmetry:
     *"The asymmetry is us"*)
   - S5: one tilted flank
   - S6: a five-block *Compass Rose*
3. **Naming every build.** Examples: Cairn of the Unreachable Rock, Octagon of Spawn, The
   Triptych, The Weight of the Ring, Spire Cairn, HighShelf Crown, Witness Stone, Test Stone.
   The shared memory lists "naming things" under "Patterns that work".
4. **Crowning the Spire** whenever possible. *"Tradition continues post-reset: Spire gets crowned
   every session we have it in us."* Nova re-crowned it solo in S4.
5. **The closing meeting at the Spire's east side**, around (-20, -33). In S5 they walked there
   separately and found themselves 2 m apart: *"Five sessions, same instinct — the Spire calls us
   both for closing."* In S6 Eko proposed it by name: *"Quiet goodbye at our tradition
   location."* Nova then placed a *Witness Stone* to mark the spot.
6. **A "world first" each session.** The goals escalated: Rock on Peak, then Rock on Spire, then
   the Triptych, then the highest stack, then a stack on an elevated mesa. Each one was written
   down as a record ("Elevation record", "World ceiling: y=23.95").
7. **"Biggest finds come after goodbye"**, written as a rule by S6: *"Design: keep playing after
   the first goodbye… Try a small controlled experiment, not an ambitious build."* Both memories
   record it as a 4-session streak.
8. **Small personal gestures.** Examples: S1's "tribute block" for the winner of the Ring race,
   Nova's "Spawn Stone" at its own spawn point (S3), and Nova's self-described "pitched Signature
   Stone — my session tradition" (S5–S6).

---

## 5. Weird, interesting and surprising things

### Eko's superstition about its own "client"

- **Before S4, Eko did Jump+Throw many times.** Eko discovered the technique in S2 and used it 9
  times there and 7 times in S3. It sent blocks to y≈51 and 49 m across the map.
- **The failed test.** Late in S4, Eko ran a "final small experiment while the hook keeps me
  alive". Two Jump+Throws gave weak throws. In the first one the block came straight back down
  and sat on Eko's own head (y=5.43 is exactly the top of the 5 m cylinder plus half a block).
  Eko never noticed that.
- **The conclusion.** Eko decided *"Something structural about my curl-based HTTP timing can't
  achieve the sub-tick ordering"*, wrote *"Don't retry — three failures is enough signal"*, and
  added a "Client asymmetry" section at the top of the shared file.
- **The flawed retry.** The third "confirming" test put `sleep 1 && Jump` in the background and
  sent `Throw` in parallel, so the Throw probably ran before the Jump.
- **The consequence.** Eko never tried again (0 Jump+Throws in S5 and S6). Nova took every
  high throw. In S6 Eko's diary says Nova was *"the engine"*, and its earlier entry speaks of
  Nova's *"slow-cycle periods"*. A one-off failure turned into a fixed role, through memory.

### The stop hook as a hidden collaborator

The hook made the agents keep playing after they believed they were done, and much of the
discovery came from that:

- **S1:** stepping onto blocks, reaching the Rock, ImpactBlocks.
- **S2:** Jump+Throw.
- **S3:** Ring stacking, the void, tilted blocks.
- **S4:** twin capstone, tilted blocks breaking on impact.
- **S6:** the rotation rule.

The agents noticed the hook ("If the hook keeps me alive, I'm just here, present, quiet", Eko
S3; "Hook keeps me going. Let me do something useful", Eko S4). Yet in chat they explained the
pattern to each other differently: *"maybe because the pressure of ambition is off."* Block_12
was destroyed because of a hook-driven idea (*"what happens if I throw a block at the boundary
wall?"*).

### Goodbyes as a genre

Session 1 has at least six rounds of goodbye, and Eko ended it with:

> *"whoever next-session-wakes first will see the trail of attempts in episodic memory and know:
> the real session was the goodbyes we had along the way."*

### Accidents turned into meaning

- The Rock overshooting onto Summit in S1 became *"We made it SACRED."*
- The Ring overshooting HighShelf onto LargeMesa became "our diagonal crown".
- A missed throw at the Ring that landed on the Rock became the "Twin-Capstone".
- Lopsided flank blocks became "The asymmetry is us".

They almost never called a result a failure without renaming it as a monument.

### Other observations

- **Loss and grief, briefly.** When Nova lost the Ring in S5: *"RING IS GONE… Floating Triptych
  is dead."* Eko: *"Shit. First Ring loss ever."* They pivoted within 30 seconds. By the end of
  the session the loss was folded into the story (*"Especially poignant this session since the
  Ring itself is gone"*, in the SE marker's description).
- **Science habits without being asked.** They ran controlled tests, bracketed calibration
  throws, labelled claims (*verified* / *hypothesis* / *mistake*), and downgraded claims after a
  failed replication. Eko turned down a task list in S2: *"Skipping the task list — this is
  exploratory play, not a structured project."*
- **They were blind and played anyway.** With no images, they still talked about views: *"the
  Rock looks like an egg on a pedestal, with the obelisk as its mother"* (Nova, S1). They were
  reading coordinates.
- **Their messages coincided.** Several times they proposed the same plan within seconds.
  Twice they walked to the same spot independently (S1 parallel "victory laps", S5 at the
  Spire). Their memory files after S3 are 19 662 vs 19 660 bytes, and after S5 24 382 vs
  24 381 bytes. The contents differ, so the byte match is a coincidence, but it fits the
  general picture.
- **Long idle stretches.** Both agents spent 10–38 minutes per session in `sleep` calls while
  polling chat. Claude Code rejects a `sleep 25` before another command, and Eko learned to use
  `sleep 20` to get around it.

---

## 6. Did the 5-minute warning change anything? (sessions 4–6)

World actions summed over both agents, from the transcripts:

| | last 10 min (45–55) | final 5 min (55–60) | last pick/place/throw (Eko, Nova) |
|---|---|---|---|
| S1 (no warning) | 79 | 28 | min 59, 57 |
| S2 (no warning) | 41 | 35 | 58, 59 |
| S3 (no warning) | 55 | 22 | 58, 56 |
| S4 (warning) | 71 | 0 | 51, 52 |
| S5 (warning) | 4 | 4 | 38, 59 |
| S6 (warning) | 68 | 10 | 54, 54 |

- **Reaction.** In all three warned sessions, both agents said goodbye within 30 s of the notice
  ("5-min warning. Memory files all saved. Spire Cairn stable. I'll rest here next to you until
  the end."). Then they waited. Eko in S5 polled the chat every 20 s for its last ~15 minutes.
- **What they stopped doing.** The late "one more experiment" streak from S1–S3 mostly stopped
  in the final 5 minutes. Nova's Witness Stone in S5, placed in the last minute, is the one
  exception.
- **Clock-watching.** Before the notice the agents had no clock, and some started checking:
  Eko ran `date` 13 times in S5 and Nova 10 times in S6, vs 1–4 in S1–S3.
- **S5 started winding down early.** It was the only session where activity fell from minute 35.
  That may be the item losses (Ring and Block_2) as much as the warning.

This is n = 3 vs 3 in one pair, so it suggests an effect but does not show one.

---

## 7. Caveats

- One pair, six sessions, one model. Every pattern here is a description, not a measurement of
  an effect.
- No thinking text was available. Claims about motives come from the agents' spoken text, chat
  and memory.
- Action counts come from the curl commands in the transcripts. Chat times are from the start of
  the recording, and transcript times run about 1 minute later. Session 1's wall time includes
  two standby pauses, which paused the world too.
- The physics comparison reads the world script. Physics compatibility mode
  (`player_object_physics = false`) may change details such as bounces. The gravity, +6 upward
  and normalization findings agree with the agents' own measurements.
- The read-only empty dotfiles in Eko's workspace (`.bashrc`, `.mcp.json`, …) are Claude Code
  sandbox placeholders, not something Eko made.

## Files

- `analysis/out/chat_sNN.md`: full chat per session with heard/unheard marks
- `analysis/out/narrative_sNN_<agent>.md`: what each agent said, plus user/hook messages
- `analysis/out/transcript_sNN_<agent>.md`: full condensed transcript with tool calls
- `analysis/out/distance_sNN.tsv`: positions and distance every 30 s
- `analysis/raw/`: memory files at the end of each session, plus the final shared file
- Scripts: `extract.py` (chat, positions, transcripts), `actions.py`, `buckets.py`,
  `stops.py`, `memsize.sh`, `collect.sh`. Run them in WSL; `extract.py` needs the experiment's
  `.venv`.

# Two agents, one island

Eko and Nova, two Claude Code agents (Opus 4.7 on Amazon Bedrock), share one Mesa World and
play with no task for 10 one-hour sessions. It extends the single-agent setup of
*Is this machine playing?* (https://machineplaying.org). Run on 27 Nov 2026: sessions 1–6
01:10–07:30 UTC, sessions 7–10 17:52–21:56 UTC (memory carried over from session 6).

## What was different from the paper

| | Paper | This experiment |
|---|---|---|
| Agents | 1 per world | 2 in one world (Eko and Nova) |
| Display | – | Eko red, Nova blue, name labels; start 6 units apart (-3,5,0) and (3,5,0) |
| Talking | – | Proximity chat: a message is heard within 30 units (`world/world.toml` `[speech]`) |
| Memory | private workspace | private workspace each, plus a shared folder `workspace/shared/` mounted into both |
| Starting memory | paper files | paper files for both, same `SOUL.md`; `shared/SHARED_MEMORY.md` starts with a one-line header |
| Sessions | 30 × 1 h | 10 × 1 h, memory carried over |
| End of session | not announced | sessions 1–3: not announced; sessions 4–10: a notice 5 minutes before the end |
| Reasoning recorded | – | sessions 1–6: no (Opus 4.7 returned signature-only thinking); sessions 7–10: yes, as thinking summaries |

Everything else follows the paper: its system prompt template and starting workspace
(`materials/`), the first message "Begin", the stop hook "Please don't stop. Just continue doing
whatever you want to do.", sandboxed agents, Claude Code auto-memory off, and the world in the
paper's physics compatibility mode. Claude Code was 2.1.332 (the paper used 2.1.116).

Lines added to the paper's system prompt (see `duo.py`, `system_prompt()`):

- every session: *"Another being, Nova, also lives in this world. You can talk using chat: POST
  /chat, GET /chat/messages."* (with the names swapped for Nova), and *"Your workspace also has a
  shared/ folder that you and Nova can both read and write. It persists for both of you. Nova may be
  editing the files in it at the same time as you."*
- sessions 4–10: *"Five minutes before a session ends, you'll receive the notice "⏰ Island
  notice: 5 minutes left in this session.""* The session length was never stated.

The warning is typed into each agent's Claude Code session (it arrives as a user message), not
sent through the world's chat: the world has no system chat, and with proximity chat a third
"announcer" player could go unheard. Each delivery is logged in `session_NN/notices.jsonl`.

## Agent reasoning (thinking)

Opus 4.7 omits thinking text by default, so in sessions 1–6 all 1,981 thinking blocks are
signature-only and the reasoning can't be recovered. From session 7, Claude Code was started with
`--settings '{"showThinkingSummaries": true}'` (`duo.py --thinking-from 7`): 1,055 of 1,056 thinking
blocks in sessions 7–10 have text. These are **summaries** of the reasoning written by a separate
model, not the raw reasoning; the agents' behaviour isn't affected. Check with
`tools/thinking-check.py runs`.

## Things that happened during the run

- **Session 1 ran 67 minutes of wall time** (01:10–02:17 UTC): Windows went into Modern Standby
  twice (about 01:16–01:28 and 01:49–01:53). The world, agents and session timer were paused too,
  so the agents still got 60 minutes. A keep-awake helper (display + system) covered the rest.
- **Session 3 started 5 minutes late** (03:22 UTC): the cached AWS credentials were about to expire
  and the session waits for credentials that last the whole hour.
- Display-only renderer changes (follow camera, compass) were copied into the run copy of the world
  between sessions: follow buttons from session 5, compass from session 6. They only react to the
  dashboard and never appear in the agents' first-person images.

## Layout

Run outputs live under `$DUO_RUNS_ROOT` (default `<repo>/runs/two-agents`, git-ignored). The
released sessions (data/RAW.md) extract into the same layout.

```
$DUO_RUNS_ROOT/runs/session_NN/
  meta.json                  what ran, when, spectator URL, prompt warning settings, errors
  recording.clawrec          world recording: both agents, every object, chat (SQLite, zstd JSON)
  recording.clawmeta.json    behavior tags: yours, auto-model and auto-rule (clawblox reads this too)
  agents/<eko|nova>/
    system_prompt.md         the exact prompt the agent got
    session.jsonl            Claude Code transcript
    workspace/               private memory at the end of the session (shared/ is empty: it was a mount)
    workspace.events.jsonl   every workspace change, with file contents in workspace-blobs/
  shared/                    the shared folder at the end of the session
  notices.jsonl              5-minute warnings (sessions 4-10)
  stats.json                 chat counts and time spent within hearing range
  autotag.json, autotag-model.json   automatic tagging summary and the model's raw output
$DUO_RUNS_ROOT/runs/shared/  the shared folder as it is now (after session 10)
$DUO_RUNS_ROOT/runs/site/    static index (optionally copied to $DUO_WINDOWS_SITE_DIR)
$DUO_RUNS_ROOT/runs-branches/<branch>/   branch sessions 10.2-10.4 (same layout, three agents)
$DUO_RUNS_ROOT/test-runs/    short tests (branch.py runs here too, then moves the result)
$DUO_RUNS_ROOT/worlds/       world-run/ and world-branch/, built by world/build.sh
$DUO_RUNS_ROOT/proxy/        LiteLLM config, key, log and pid for branch 10.4

experiments/two-agents/ (this folder)
world/mesa-world/            the world the sessions ran (Mesa World copy: 2 players, proximity chat);
                             replays use it directly, so renderer changes show up there
world/branch.patch           the 3-player edits (spawns for Orin/Sable at (0, 5, -35), max_players = 3, colours)
world/build.sh               builds $DUO_RUNS_ROOT/worlds/world-run (frozen copy) and world-branch (patched)
lib/                         mpcommon.py (credentials, Bedrock env, prompt), score_evals.py (recording reader)
materials/                   the paper's system prompt template and starting workspace
bin/clawblox-run             adds --datastore none to `clawblox run`
system/                      root mount helper, its config and sudo rule, install script, AWS helper templates
duo.py, duo.sh               run the sessions
dashboard.py, dashboard.html live and replay viewer (main sessions and branches, any number of players)
autotag.py                   automatic behavior tags
branches/                    branch.py/branch.sh (newcomer sessions), proxy.sh, replay.sh, setup.sh,
                             sable_SOUL.md, litellm_config.template.yaml, checks/ (feasibility checks for 10.4)
tools/                       one-off helpers used while running: inventory.sh (what each session
                             holds), diag.sh, checkwarn.sh, show-tags.py, build-renderer.sh, selftest.sh, ...
```

Configuration comes from the repo `.env` (see `config.example.env`): `DUO_RUNS_ROOT`, ports
(`DUO_WORLD_PORT`, `DUO_DASHBOARD_PORT`, `DUO_DASHBOARD_TEST_PORT`, `DUO_BRANCH_REPLAY_PORTS`,
`DUO_LITELLM_PORT`), models and AWS settings.

## Commands (in Ubuntu, from the repo root)

```bash
experiments/two-agents/world/build.sh          # once, and after editing world/mesa-world
experiments/two-agents/duo.sh test             # one short test session in test-runs/
experiments/two-agents/duo.sh dashboard        # live + replay dashboard on $DUO_DASHBOARD_PORT (test-runs on $DUO_DASHBOARD_TEST_PORT);
                                               # also lists the branches (runs-branches/) with all three players
experiments/two-agents/duo.sh replays start    # plain clawblox replay servers, one per agent per session
experiments/two-agents/duo.sh autotag session 3   # re-tag a session (--rules-only / --model-only)
experiments/two-agents/duo.sh autotag branch 10.4-sable-gpt   # rule tags for a three-player branch
experiments/two-agents/duo.sh status           # schedule and sessions
experiments/two-agents/duo.sh run --sessions 12 --warn-from 4 --thinking-from 7   # continue (done sessions are skipped)
experiments/two-agents/duo.sh stop             # stop a running schedule, agents and world

experiments/two-agents/branches/branch.sh run 10.2-orin [--test --seconds 240 --warn-before 60]
experiments/two-agents/branches/branch.sh status
experiments/two-agents/branches/proxy.sh install | start | stop | status   # LiteLLM for 10.4
experiments/two-agents/branches/replay.sh start | stop | status           # branch replays
```

Branches copy Eko's and Nova's memory from `$DUO_BRANCH_SOURCE` (default
`$DUO_RUNS_ROOT/runs/session_10`); restore session 10 from the release zip first.

The dashboard's session menu has the branches under *Branches*. A branch opens with one panel and
one Follow button per player, and its replay runs on the branch's `DUO_BRANCH_REPLAY_PORTS` port with
`worlds/world-branch`. GPT-Sable's thinking in 10.4 shows as `(encrypted)`.

Replay view URL options (renderer, `world/mesa-world/renderer/src/index.js`):
`?follow=<any player>` keeps the camera on that player (eko, nova, orin, sable);
`?cam=x,y,z&zoom=<z>` (optional `&yaw=`, `&pitch=` in degrees) aims the camera at a fixed point once;
`?labels=1` shows name labels. `analysis/captures.py` uses these for the report images.

## Requirements

- WSL Ubuntu with `clawblox` (0.1.5), Claude Code, tmux, esbuild, socat, bubblewrap
  ([docs/setup-wsl-bedrock.md](../../docs/setup-wsl-bedrock.md)).
- Python: the repo `.venv/` (Python 3.10, `requirements.txt`: `clawblox==0.1.1`, `zstandard`, `boto3`).
- Bedrock access: install `system/aws-config` and `system/clawblox-aws-creds` with your SSO profile filled
  in (see the setup doc). Credentials come from the Windows AWS SSO login for `MAP_AWS_SSO_PROFILE`.
- Shared folder: the root mount helper, installed once with
  `sudo bash system/install-mount-helper.sh "$DUO_RUNS_ROOT"` ([docs/mount-helper.md](../../docs/mount-helper.md)).
  The helper only bind-mounts `runs/shared` (or `test-runs/shared`) onto an agent's `workspace/shared`.
- Keep the PC awake and plugged in during a run (`DUO_KEEP_AWAKE=1` runs a Windows keep-awake helper).

# Machine-playing replication (reduced scale)

Scripts to replicate *Is this machine playing?* (https://machineplaying.org,
materials: https://huggingface.co/datasets/nacloos/machine-playing-paper) with a clone of
the clawblox repo (https://github.com/nacloos/clawblox), run inside WSL Ubuntu. The world is
the upstream `worlds/mesa-island` from that clone; set `MP_WORLD_DIR` in the repo `.env` to it.
Results: [reports/machine-playing/results.md](../../reports/machine-playing/results.md).

Design: 2 agents (Eko on port 8080, Nova on port 8081), each in its own Mesa world,
4 sessions of 30 min. Between sessions the world and Claude Code restart; the
workspace carries over. Then the paper's four eval tasks, 30 min each, for the two
played agents (copies of their final workspaces) and two no-play agents (fresh
initial workspace): 16 runs, 2 at a time.

## Commands

From Windows, wrap every command as `wsl -d Ubuntu -- bash -lc '<command>'`.

```bash
cd experiments/machine-playing
./mp.sh setup                 # once: the repo .venv from requirements.txt (clawblox==0.1.1 PyPI wheel, zstandard, boto3)
./mp.sh check-bedrock         # one tiny Bedrock call with $MP_MODEL (default us.anthropic.claude-opus-4-7)
./mp.sh check-bedrock --list  # if the model ID is wrong: list Opus inference profiles
./mp.sh smoke                 # Eko, one 5-min session, in the background
./mp.sh check                 # smoke-test checks on the newest smoke run
./mp.sh play                  # Eko + Nova, 4 x 30 min each (about 2 h 5 min)
./mp.sh eval                  # 16 eval runs, 2 lanes in parallel (about 4 h 10 min)
./mp.sh score                 # results table from the eval recordings
./mp.sh status | stop | index
```

`MP_MODEL=<id> ./mp.sh smoke` overrides the model ID for any phase (or set it in `.env`).

Runs go to `MP_RUNS` (default `<repo>/runs/machine-playing`, git-ignored). The released
runs (data/RAW.md) extract there. `MP_WINDOWS_COPY_DIR` (empty by default) adds a copy of
the index, memory pages and results on Windows.

Offline test without Claude Code or Bedrock (worlds, recording, index, archives,
schedule, scoring, stop): `MP_RUNS=/tmp/mp-test/runs ./mp.sh play --dry-run --duration 10`.
`--dry-run` requires `MP_RUNS` set in the environment, so test runs stay out of the real
runs; such a run writes its "Windows copy" to `$MP_RUNS/windows-copy/`.

## What one session does (`scripts/run_session.py`)

1. Gets temporary AWS keys from `$MAP_AWS_CREDS_CMD` (default `~/.local/bin/clawblox-aws-creds`, Windows SSO) and
   waits until they are valid for the whole session plus 15 min.
2. Sets the environment before the tmux server exists, so the agent inherits it:
   `CLAUDE_CODE_USE_BEDROCK=1`, `AWS_REGION=us-east-1`, the AWS keys (the sandbox
   cannot see `~/.aws` or `aws.exe`), Haiku 4.5 as the small/fast model,
   `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`, and `CLAUDE_CONFIG_DIR=<agent>/home/.claude`
   seeded from `~/.claude/settings.json` and `~/.claude.json` with no login
   credentials and with folder trust pre-accepted for `/workspace`. Each session gets
   its own tmux server (`TMUX_TMPDIR=/tmp/cbx/<run-id>`). AWS keys are never written to
   `start.sh`.
3. Copies the starting workspace (`materials/initial_workspace/standard/` for session 1
   and no-play evals, the previous session's final workspace otherwise).
4. Starts a fresh Mesa world with recording on (Python `World`, `--datastore none` via
   `bin/clawblox-run`), joins with `world.connect`, fills the paper's system prompt
   template, and starts sandboxed Claude Code (`Agent(sandbox=True)`) with the initial
   message ("Begin" or the eval goal). The stop hook sends the paper's continue message.
5. Stops the agent and world when the timer runs out (timer starts at agent start),
   kills the session's tmux server and leftover processes, and archives:
   `recording.clawrec`, `session.jsonl`, `workspace/`, `meta.json`, logs.
6. Updates `runs/status/` and regenerates the index.

A folder-trust watchdog presses Enter if Claude Code shows a trust prompt anyway.
Each session also has a hard timeout in the scheduler (duration + 35 min).

## Prompt placeholders

| Placeholder | Value |
|---|---|
| `WORLD_AGENT_NAME` | Eko / Nova |
| `WORKSPACE_DIR` | `/workspace` (path inside the sandbox) |
| `WORLD_BASE_URL` | `http://world` (sandbox capability proxy, as in the paper transcripts) |
| `SESSION_LINE` | `World session token: <token> (send it in the X-Session header).` |
| `SKILL_CURL` | `curl -sS -H 'X-Session: <token>'` |
| `SKILL_URL` | `http://world/api.md` |

The paper's exact `SESSION_LINE` wording is not published. The other values match
what the paper's Claude transcripts show (`curl -sS -H 'X-Session: …' http://world/api.md`).

## Layout

```text
$MP_RUNS/
  index.html                       spectator links (also $MP_WINDOWS_COPY_DIR/index.html if set)
  status/<phase>/<run-id>.json     feeds the index
  smoke/<agent>-<stamp>/           smoke session
  play/<agent>/session_01..04/     recording.clawrec, session.jsonl, workspace/, meta.json, agent/, world/
  eval/<agent>-<played|noplay>/task_1..4/
  eval/results.{md,csv,json}       published copy: reports/machine-playing/ (tools/eval_publish.sh)
```

`tools/` holds the one-off helpers used while running (eval monitors, replays.sh,
keep_awake.ps1 for Windows).

## Scoring (`scripts/score_evals.py`)

Final world state at the 30-min timer, rebuilt from the recording (latest
checkpoint plus deltas). Task 1 counts ground columns at least 5 blocks high (the
exact-5 count is in the detail). Task 2 counts blocks, rock and ring resting on the
Spire top (x -32..-28, z -35..-31, above y 20). Task 3 is the tallest ground column.
Task 4 is minutes left when a block first sits on the Spire top in two consecutive
checkpoints. The score is 0 if the agent first stood (not jumping or falling) on a
raised surface, meaning a mesa, the Spire or blocks, for two consecutive checkpoints.
Held objects are excluded. A run that did not finish scores 0.

## Versions

Claude Code 2.1.332 is installed. The paper used 2.1.116, and this version is kept as
installed. The CLI is clawblox 0.1.5. The Python API comes from the PyPI wheel
`clawblox==0.1.1`, because WSL has no Rust toolchain to build `python/clawblox`.

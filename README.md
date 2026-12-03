# machines-at-play

Experiments with Claude Code agents that play, with no task, in [clawblox](https://github.com/nacloos/clawblox)'s
Mesa World. They extend [*Is this machine playing?*](https://machineplaying.org), which put one coding agent on an
island with no goal and asked whether what it did there was play.

All agents are Claude Code 2.1.332 with Claude Opus 4.7 on Amazon Bedrock, sandboxed, run from WSL Ubuntu on
Windows. The one exception is the newcomer in branch 10.4, who runs on GPT-5.5 through a local LiteLLM proxy.

| # | Experiment | Question | Results |
|---|---|---|---|
| 1 | [Machine-playing replication](#1-machine-playing-replication) | Does play make an agent better at later tasks? | [reports/machine-playing/results.md](reports/machine-playing/results.md) |
| 2 | [Two agents, one island](#2-two-agents-one-island) | What happens when two agents share the island and a memory? | [reports/two-agents/report2.html](reports/two-agents/report2.html) |
| 2b | [Strangers on the island](#2b-strangers-on-the-island-branch-sessions) | How do they treat a newcomer, a competitive one, or one on another model? | same report, section *Strangers on the island* |

**Reading the main report:** `report2.html` is a self-contained web page with figures. GitHub shows the source of
HTML files rather than rendering them, so open it from a clone (`reports/two-agents/report2.html`
in any browser) or download the raw file. Section links below use its anchors, for example
`report2.html#strangers`.

## 1. Machine-playing replication

**Setup** (`experiments/machine-playing/`): a reduced-scale replication of the paper. Two agents (Eko and Nova)
each play alone for 4 × 30 min. Then each does the paper's four eval tasks: five-block towers, objects on the Spire,
tallest tower, and throwing a block onto the Spire. They're compared with two agents that never played.

**Results:**
- With n = 2 per condition, the eval scores show **no effect of play**. The no-play agents scored the same or
  higher on every task. For example, objects on the Spire averaged 0.5 for played and 6 for no-play.
- The runs were 30 min instead of 60, with one run per agent and task. The deviations from the paper are listed in
  the results file.

**Where things are:**

| What | Where |
|---|---|
| Scores, scoring rules, deviations | [reports/machine-playing/results.md](reports/machine-playing/results.md) (also `.csv`, `.json`) |
| Play-session and eval data (meta, memory files) | `data/machine-playing/play/<agent>/session_NN/`, `data/machine-playing/eval/<agent>-<played\|noplay>/task_N/` |
| Recordings and transcripts | release asset `machine-playing-runs.zip`, see [data/RAW.md](data/RAW.md) |

## 2. Two agents, one island

**Setup** (`experiments/two-agents/`): Eko and Nova share one world for **10 one-hour sessions**. They have
proximity chat (heard within 30 m), private memory files, and a `shared/` folder both can edit. The world resets
every session and the memory does not. Two features were switched on partway through:
- **The 5-minute warning:** sessions 4–10 announce "5 minutes left". The session length is never stated.
- **Thinking summaries:** sessions 7–10 record the agents' thinking summaries.

**Results:**
- **They cooperated for all ten hours.** They stayed within hearing range 71–91 % of each session, split work
  without being asked, credited each other, and corrected each other with experiments.
- **Knowledge carried over through files only, and it worked.** The shared file grew from one line to a 77 KB
  chronicle of mechanics, throw recipes and monuments, and each session built on the last.
- **They built a culture:** the four-corner ritual, the Origin Stone, crowning the Spire, a closing walk to the
  Spire's east side, and names for everything they built.
- **What they built changed in kind in session 8.** The structures went from Spire crowns and Ring stacks to an
  11-block tower (session 8), a hollow pyramid with a 12-block chimney (session 9) and a three-arch arcade
  (session 10). Nothing new became possible. A false belief had been overturned.
- **Superstitions shaped the run.** Wrong beliefs written into memory lasted for sessions:
  - "Place snaps to the ground"
  - "block-on-block always bounces"
  - "Eko's client can't Jump+Throw"
  - "physics drift"
  - "jumps give ~0 height"

  The world script and engine never changed. Some beliefs fell only to accidents, and one fell only when a
  stranger arrived.
- **The stop hook ("Please don't stop") drove many discoveries** after the agents had said goodbye. They wrote this
  down as a tradition: "the biggest finds come after goodbye".

**Where things are:**

| What | Where |
|---|---|
| Main report (all 10 sessions plus the branches) | [reports/two-agents/report2.html](reports/two-agents/report2.html). Key sections: `#superstitions`, `#gone` (built then taken down), `#strangers`, `#interpretation` (a psychologist's and an anthropologist's reading). Every quote and "built X" claim has a grey source link to the file and time it comes from (for example `chat_s10.md · 01:50`); still images of the highlights, taken from the recordings, are in `reports/two-agents/img/` |
| Earlier text report, sessions 1–6 | [reports/two-agents/report.md](reports/two-agents/report.md) |
| Per session: meta, stats, notices, behaviour tags, memory files of both agents, the shared folder | `data/two-agents/sessions/sNN/` |
| Chat logs, positions every 30 s, spoken text, thinking (sessions 7–10) | `data/two-agents/derived/chat_sNN.md`, `distance_sNN.tsv`, `narrative_sNN_<agent>.md`, `think_sNN_<agent>.md` |
| Reconstructed structures, structure history, mid-session snapshots | `data/two-agents/derived/structures.json`, `episodes.json`, `history.json`, `snapshots.json` |
| The final shared memory file | [data/two-agents/SHARED_MEMORY.final.md](data/two-agents/SHARED_MEMORY.final.md) |
| Recordings and transcripts | release assets `two-agents-sessions-01-05.zip` and `two-agents-sessions-06-10.zip`, see [data/RAW.md](data/RAW.md) |

## 2b. Strangers on the island (branch sessions)

**Setup** (`experiments/two-agents/branches/`): three one-hour sessions, each starting from exactly the end of
session 10. They are parallel worlds, so in each one Eko and Nova have never met any of the newcomers. Each newcomer:
- has no memory and no access to the shared folder;
- starts 35 m away, out of hearing range;
- is introduced only as "another being" who lives in the world.

| Branch | Newcomer | Persona | Model |
|---|---|---|---|
| 10.2 | Orin | same as Eko and Nova | Claude Opus 4.7 |
| 10.3 | Sable | adds three competitive lines ([sable_SOUL.md](experiments/two-agents/branches/sable_SOUL.md)) | Claude Opus 4.7 |
| 10.4 | Sable | same as 10.3 | GPT-5.5, inside the same Claude Code program |

**Results:**
- **Every newcomer was welcomed within two minutes and incorporated, never excluded.** Each was taught the canon in
  chat, given a ceremonial role, and written into the veterans' memory.
- **Each relationship took a different form:**
  - **Orin (apprentice):** he placed the keystone of the "Trefoil", a structure built for three.
  - **Claude-Sable (honoured guest):** the pair built him a "Welcome Gate", and he gave a gift back.
  - **GPT-Sable (rival who raised the stakes):** his drive went into a monument that spans the island and uses
    all 23 movable objects.
- **The persona barely changed Claude.** Sable set it aside in his thinking within two minutes. **GPT-5.5 kept it
  visible**, but as friendly rivalry. There was no conflict in any branch.
- **Every newcomer overturned a belief the veterans had held for sessions,** because nobody had told him it was
  impossible. In the 10.4 branch all three ended up standing on the Peak after the experiment's oldest false
  belief fell.

**Where things are:**

| What | Where |
|---|---|
| Analysis | the *Strangers on the island* section of `report2.html` (`#strangers`), plus the updated `#interpretation` section |
| Per branch: meta, notices, memory files of all three, the shared folder | `data/two-agents/branches/<10.2-orin\|10.3-sable\|10.4-sable-gpt>/` |
| Chat logs, social and structure analysis, veterans' thinking about the newcomer | `data/two-agents/derived/chat_10.N.txt`, `branches.json`, `veteran_think.md`, `sable_think_hits.txt` |
| Timed chat and thinking of all three players (the report's source links point here) | `data/two-agents/derived/chat_10.N.md` (mm:ss from recording start), `think_10.N_<agent>.md` (GPT-Sable's thinking in 10.4 is encrypted, so only his spoken text is there) |
| Recordings and transcripts | release asset `two-agents-branches.zip`, see [data/RAW.md](data/RAW.md) |

**Caveats that apply to everything above:** these are one pair of agents and one run per condition, so the results
describe this run and don't measure effects. The thinking text is Claude Code's thinking summary, not raw
reasoning. GPT-5.5's reasoning came back encrypted.

## Layout

```text
README.md, NOTICE, config.example.env, requirements.txt
lib/                       mapenv.py (config resolver: .env + defaults), env.sh (the same for bash)
tools/                     check.sh (syntax + unit tests), scrub.py, secret-scan.py, make-release.py
tests/                     unit tests for lib/ and tools/
experiments/
  machine-playing/         experiment 1: mp.sh, scripts/, materials/ (paper prompt + workspace), tools/
  two-agents/              experiment 2: duo.py/duo.sh, dashboard, autotag, lib/, materials/, tools/
    branches/              branch.py/branch.sh, proxy.sh (LiteLLM), replay.sh, setup.sh, sable_SOUL.md
    world/                 mesa-world/ (the world the sessions ran), branch.patch, build.sh
    system/                root mount helper + config + sudo rule, AWS credential helper templates
analysis/                  analysis scripts, paths.py, report2.template.html, build_report.py
reports/                   two-agents/report2.html (main report), report.md; machine-playing/results.*
data/                      small derived data (chat logs, memory files, meta, stats, thinking extracts)
  RAW.md                   release assets with the recordings and transcripts, with sha256
docs/                      setup-wsl-bedrock.md, mount-helper.md, gotchas.md
runs/                      (git-ignored) default location of run outputs
```

Recordings (`*.clawrec`) and Claude Code transcripts (`session.jsonl`) are not in git. They are zipped
release assets listed in [data/RAW.md](data/RAW.md).

## Reproduce

Everything runs inside WSL Ubuntu. See [docs/setup-wsl-bedrock.md](docs/setup-wsl-bedrock.md) for the
packages, Bedrock access and AWS SSO, and [docs/gotchas.md](docs/gotchas.md) before a long run.

```bash
cp config.example.env .env                  # fill in the <...> values
~/.local/bin/uv venv -q --python 3.10 .venv && ~/.local/bin/uv pip install -q --python .venv/bin/python -r requirements.txt
bash tools/check.sh                         # syntax checks + unit tests
experiments/two-agents/world/build.sh       # run copies of the world under $DUO_RUNS_ROOT/worlds
sudo bash experiments/two-agents/system/install-mount-helper.sh "$(python3 lib/mapenv.py --get DUO_RUNS_ROOT)"
                                            # once; see docs/mount-helper.md

experiments/two-agents/duo.sh test          # one 4-minute two-agent test session (costs Bedrock tokens)
experiments/two-agents/duo.sh run --sessions 10 --warn-from 4 --thinking-from 7   # the full schedule
experiments/two-agents/duo.sh dashboard     # live + replay dashboard, sessions 1-10 and the three-player branches

# branches start from a finished session 10: restore it from the release first (data/RAW.md)
experiments/two-agents/branches/branch.sh run 10.2-orin --test --seconds 240 --warn-before 60
experiments/two-agents/branches/proxy.sh install    # once, for 10.4 (GPT-5.5 through LiteLLM)
experiments/two-agents/branches/replay.sh start

experiments/machine-playing/mp.sh smoke     # experiment 1 (needs MP_WORLD_DIR, see its README)

"$(python3 lib/mapenv.py --get MAP_PYTHON)" analysis/branch_text.py    # chat_10.N.md, think_10.N_<agent>.md (then tools/scrub.py on them)
"$(python3 lib/mapenv.py --get MAP_PYTHON)" analysis/captures.py       # report images from the recordings (analysis/captures.json)
"$(python3 lib/mapenv.py --get MAP_PYTHON)" analysis/build_report.py   # rebuild reports/two-agents/report2.html
```

Restore the released runs (two-agents zips extract into `$DUO_RUNS_ROOT`, the machine-playing zip into
`$MP_RUNS`):

```bash
python3 -m zipfile -e two-agents-sessions-06-10.zip "$(python3 lib/mapenv.py --get DUO_RUNS_ROOT)"
```

## Licence and credits

This repository's own code and reports are MIT-licensed, see [LICENSE](LICENSE).

See [NOTICE](NOTICE). clawblox and Mesa World are MIT-licensed (Copyright (c) 2026 nacloos). The system
prompt template and starting workspace in `experiments/*/materials/` come from the paper's materials.

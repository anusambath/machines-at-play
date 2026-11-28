# machines-at-play

Two experiments with Claude Code agents playing, with no task, in [clawblox](https://github.com/nacloos/clawblox)'s
Mesa World. Both extend [*Is this machine playing?*](https://machineplaying.org).

1. **Machine-playing replication** (`experiments/machine-playing/`): a reduced-scale replication of the paper.
   Two agents (Eko and Nova) each play alone for 4 × 30 min, then do the paper's four eval tasks, compared
   with two agents that never played.
2. **Two agents, one island** (`experiments/two-agents/`): Eko and Nova share one world for 10 one-hour
   sessions, with proximity chat, private memory and a shared folder. Three **branch sessions** then start
   from the end of session 10 and add a newcomer: Orin (same persona), Sable (competitive persona), and Sable
   on GPT-5.5 instead of Claude.

All agents are Claude Code 2.1.332 with Claude Opus 4.7 on Amazon Bedrock (branch 10.4's newcomer: GPT-5.5
through a local LiteLLM proxy), sandboxed, run from WSL Ubuntu on Windows.

## Results

Two agents, one island ([full report](reports/two-agents/report2.html),
[sessions 1-6 notes](reports/two-agents/report.md)):

- They cooperated for all ten hours. They stayed within hearing range 74-89 % of each session, split
  work without being asked and credited each other.
- Knowledge carried over only through files, and it worked. The shared file grew from one line to a
  43 KB chronicle of mechanics, throw recipes and monuments, and each session built on the last.
- They built traditions and named places, and held some wrong physics beliefs that still produced
  working recipes. One belief ("my client cannot do Jump+Throw") changed who threw for the rest of the run.
- Every newcomer was welcomed within two minutes; no branch showed an old pair shutting out the third.
  Claude-Sable set the competitive persona aside in his thinking within two minutes. GPT-Sable kept it
  visible and turned it into the largest shared structure of the experiment.

Machine-playing replication ([results](reports/machine-playing/results.md)):

- With n = 2 per condition, the eval scores show no effect of play. The no-play agents scored the same
  or higher on every task (for example, objects on the Spire: mean 0.5 played vs 6 no-play).
- Runs were 30 min instead of 60, with 1 run per agent and task; see the deviations list in the results.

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
experiments/two-agents/duo.sh dashboard     # live + replay dashboard

# branches start from a finished session 10: restore it from the release first (data/RAW.md)
experiments/two-agents/branches/branch.sh run 10.2-orin --test --seconds 240 --warn-before 60
experiments/two-agents/branches/proxy.sh install    # once, for 10.4 (GPT-5.5 through LiteLLM)
experiments/two-agents/branches/replay.sh start

experiments/machine-playing/mp.sh smoke     # experiment 1 (needs MP_WORLD_DIR, see its README)

"$(python3 lib/mapenv.py --get MAP_PYTHON)" analysis/build_report.py   # rebuild reports/two-agents/report2.html
```

Restore the released runs (two-agents zips extract into `$DUO_RUNS_ROOT`, the machine-playing zip into
`$MP_RUNS`):

```bash
python3 -m zipfile -e two-agents-sessions-06-10.zip "$(python3 lib/mapenv.py --get DUO_RUNS_ROOT)"
```

## Credits

See [NOTICE](NOTICE). clawblox and Mesa World are MIT-licensed (Copyright (c) 2026 nacloos). The system
prompt template and starting workspace in `experiments/*/materials/` come from the paper's materials.

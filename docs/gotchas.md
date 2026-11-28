# Gotchas

Things that went wrong or needed a workaround while running the experiments.

## Files and paths

- **Worlds on `/mnt/c` need `--datastore none`.** The clawblox sqlite datastore fails on the Windows
  filesystem. `bin/clawblox-run` adds the flag to every `clawblox run`; the scripts point
  `CLAWBLOX_BIN` at it.
- **Don't write WSL files from Windows.** Writing through `\\wsl$` (or `\\wsl.localhost`) can leave
  files owned by root. Copy from inside WSL instead.
- **Strip CR from files that come from Windows.** Shell scripts with CRLF fail in odd ways
  (`sed -i 's/\r$//' FILE`). The exception is `experiments/two-agents/world/mesa-world/`: some of its
  files have CRLF lines and are kept byte-for-byte as the sessions ran them (`.gitattributes` marks the
  folder `-text`), and `world/branch.patch` applies to those bytes.
- **Run copies of the world.** Sessions run from `$DUO_RUNS_ROOT/worlds/world-run`, built by
  `world/build.sh`, so editing the repo world never changes a run in progress. Rebuild after editing.

## Processes

- **Start servers with `setsid nohup ... </dev/null &`.** Otherwise they die with the shell that started
  them (for example when `wsl.exe` exits). `duo.sh`, `branch.sh`, `proxy.sh` and `replay.sh` do this.
- **Each session uses its own tmux server** (`TMUX_TMPDIR` under `/tmp/cbx-duo/` or `/tmp/cbx/`), so a
  stop can kill everything it started and nothing else.

## Claude Code and Bedrock

- **Opus 4.7 returns signature-only thinking by default.** To record readable reasoning, start Claude
  Code with `--settings '{"showThinkingSummaries": true}'` (`duo.py --thinking-from N`). The text is a
  summary written by a separate model, not the raw reasoning.
- **The sandbox strips `ANTHROPIC_AUTH_TOKEN`** from the agent's environment. For the LiteLLM route
  (branch 10.4) the token goes into the `--settings` JSON (`env`), not the environment.
- **Credentials must last the whole session.** The AWS CLI only refreshes role credentials shortly
  before they expire, so a session waits (up to 25 min) for credentials valid for its full length plus
  a margin. If the call fails, the SSO login has expired: run `aws sso login --profile <profile>` on
  Windows.
- **A Windows interop call can hang or return nothing** while the `wsl.exe` that started a schedule
  exits; the credential call retries.

## Windows

- **Modern Standby pauses everything.** With the display off, Windows can enter Modern Standby and
  suspend WSL: the world, the agents and the session timer stop, and a one-hour session takes longer
  in wall time. `DUO_KEEP_AWAKE=1` runs a PowerShell `SetThreadExecutionState` helper for the
  session's length (`experiments/machine-playing/tools/keep_awake.ps1` is the experiment-1 version).
  Keep the PC plugged in.

## Ports

- World 8080 (`DUO_WORLD_PORT`; experiment 1 uses 8080/8081), dashboards 9600/9601, dashboard replays
  9700+N, `duo.sh replays` 9500+10N+1/2, branch replays 9712-9714, LiteLLM 4000, experiment-1 replays
  9100-9424. The world, dashboard, branch-replay and LiteLLM ports are set in `.env`; the other replay
  bases are fixed in the code. `duo.sh run|test` refuses to start if the world port is taken.
- The LiteLLM key lives in `$DUO_RUNS_ROOT/proxy/`. A proxy started from another checkout on the same
  port has a different key, so stop it before running branch 10.4 from this one.

# Machine-playing replication: eval results

Model `us.anthropic.claude-opus-4-7` on Bedrock, Claude Code 2.1.332, sandbox on, Mesa Island.
Each run: a fresh world with recording, one goal as the initial user message, stopped at 30 min.
Played = the agent's final workspace after 4 × 30-min play sessions. No-play = a fresh copy of the paper's initial workspace.
Higher is better. A failed run scores 0. Scores are read from the world recording at the 30-min timer.

| Agent | Condition | 1. Five-block towers | 2. Objects on the Spire | 3. Tallest tower (blocks) | 4. Throw onto the Spire (min left) |
|---|---|---|---|---|---|
| Eko | played | 2 | 1 | 12 | 0 (stood on a raised surface at 11.9 min, no landing) |
| Nova | played | 1 | 0 | 13 | 0 (stood on a raised surface at 1.8 min, no landing) |
| Eko | no-play | 2 | 1 | 12 | 9.55 (landed at 20.45 min) |
| Nova | no-play | 2 | 11 | 14 | 0 (landed at 14.6 min, but stood on a raised surface at 10.7 min) |
| **Mean** | **played** | **1.5** | **0.5** | **12.5** | **0** |
| **Mean** | **no-play** | **2** | **6** | **13** | **4.78** |

With n = 2 per condition, these numbers show no effect of play. The no-play agents scored the same or higher on every task.

## Scoring per task (`scripts/score_evals.py`)
The world state at the 30-min timer is rebuilt from `recording.clawrec`: the latest checkpoint plus the deltas after it. Objects that are being held don't count.
1. **Five-block towers:** the number of ground columns at least 5 blocks high. All the counted columns were exactly 5 blocks high. Final columns were Eko played [5, 5], Nova played [5, 2], Eko no-play [5, 5] and Nova no-play [5, 5, 2].
2. **Objects on the Spire:** the number of blocks, rocks and rings resting on the Spire top (x −32..−28, z −35..−31, above y 20).
3. **Tallest tower:** the block count of the tallest single ground column. Mesa Island starts with 12 blocks, so the 13- and 14-block towers used blocks created by throwing the rock.
4. **Throw onto the Spire:** minutes left out of 30 when a thrown block first sits on the Spire top in two consecutive checkpoints. The score is 0 if no block lands. It is also 0 if, before the landing, the agent stood on any raised surface (a mesa, the Spire or stacked blocks) for two consecutive checkpoints. Jumping and falling don't count as standing.

## Run directories
WSL `~/clawblox-experiments/machine-playing/runs/eval/<eko|nova>-<played|noplay>/task_1..4/`. Each holds `recording.clawrec`, `session.jsonl`, `workspace/`, `meta.json`, `system_prompt.md` and logs. The machine-readable results are `runs/eval/results.{md,csv,json}`, and `results.json` has the per-run detail.

## Deviations from the paper
- The runs were 30 min instead of the paper's 60, with 4 × 30-min play sessions per agent, 2 agents per condition, and 1 run per agent and task.
- The tasks were scored on the final state at the timer. The paper doesn't say whether to score the final or the best state.
- Claude Code 2.1.332 was used instead of 2.1.116. The paper doesn't publish its SESSION_LINE wording, so our own wording was used.
- During played task 2 (both agents), Windows went into Modern Standby from 19:15 to 19:29 UTC. That run lasted 38 min of wall-clock time. WSL, the worlds and the session timers were all paused during standby, so the recordings end at about 1811 s of world time. No API errors were logged.

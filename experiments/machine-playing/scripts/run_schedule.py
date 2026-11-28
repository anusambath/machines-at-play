#!/usr/bin/env python3
"""Run the smoke test, the play schedule, or the evals as parallel lanes of sessions.

  smoke: one agent, one short session (default 5 min).
  play:  Eko (port 8080) and Nova (port 8081) in parallel, 4 x 30-min sessions each;
         workspace carries over between sessions.
  eval:  two lanes in parallel (Eko lane on 8080, Nova lane on 8081). Each lane runs
         played (copy of the final play workspace) and no-play (fresh workspace) on
         the four tasks, 30 min each.

Every session is a separate run_session.py process with its own hard timeout.
Completed sessions are skipped when the schedule is restarted.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mpcommon as mp  # noqa: E402

PY = sys.executable
RUN_SESSION = Path(__file__).resolve().parent / "run_session.py"
stop_event = threading.Event()
children: set[subprocess.Popen] = set()
children_lock = threading.Lock()
DRY_RUN = False


def on_signal(signum, _frame):
    mp.log(f"schedule got signal {signum}; stopping running sessions")
    stop_event.set()
    with children_lock:
        for proc in list(children):
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)


def session_done(out: Path) -> bool:
    return (mp.read_json(out / "meta.json", {}) or {}).get("state") == "done"


def run_one(run_id: str, phase: str, label: str, out: Path, duration: int,
            workspace_from: Path, initial_prompt: str, title: str, port: int | None = None) -> bool:
    if session_done(out):
        mp.log(f"{run_id}: already done, skipping")
        return True
    if out.exists():
        moved = out.with_name(f"{out.name}.incomplete-{mp.utcnow().strftime('%Y%m%dT%H%M%S')}")
        out.rename(moved)
        mp.log(f"{run_id}: moved incomplete attempt to {moved}")
    cmd = [
        PY, str(RUN_SESSION),
        "--phase", phase, "--run-id", run_id, "--label", label, "--out", str(out),
        "--duration", str(duration), "--workspace-from", str(workspace_from),
        "--initial-prompt", initial_prompt, "--title", title,
    ]
    if port:
        cmd += ["--port", str(port)]
    if DRY_RUN:
        cmd.append("--dry-run")
    if stop_event.is_set():
        return False
    mp.log(f"{run_id}: starting")
    proc = subprocess.Popen(cmd)
    with children_lock:
        children.add(proc)
    # Hard limit: credentials wait (<=25 min) + session + cleanup margin.
    limit = duration + 35 * 60
    try:
        proc.wait(timeout=limit)
    except subprocess.TimeoutExpired:
        mp.log(f"{run_id}: exceeded {limit}s; terminating")
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=180)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        env = dict(os.environ, TMUX_TMPDIR=f"/tmp/cbx/{run_id}")
        subprocess.run(["tmux", "kill-server"], env=env, capture_output=True)
        subprocess.run(["pkill", "-KILL", "-f", str(out / "agent") + "/"], capture_output=True)
    finally:
        with children_lock:
            children.discard(proc)
    ok = proc.returncode == 0 and session_done(out)
    mp.log(f"{run_id}: exit {proc.returncode}, {'done' if ok else 'NOT done'}")
    return ok


def play_lane(label: str, sessions: int, duration: int) -> None:
    name, _ = mp.AGENTS[label]
    base = mp.RUNS / "play" / label
    for k in range(1, sessions + 1):
        if stop_event.is_set():
            return
        src = mp.INITIAL_WORKSPACE if k == 1 else base / f"session_{k - 1:02d}" / "agent" / "workspace"
        if k > 1 and not session_done(base / f"session_{k - 1:02d}"):
            mp.log(f"play-{label}: session_{k - 1:02d} is not done; stopping this lane")
            return
        ok = run_one(f"play-{label}-s{k:02d}", "play", label, base / f"session_{k:02d}", duration,
                     src, "Begin", f"{name} play session {k}/{sessions}")
        if not ok:
            mp.log(f"play-{label}: session {k} failed; stopping this lane")
            return


def played_workspace(label: str) -> Path:
    final = mp.RUNS / "play" / label / f"session_{mp.PLAY_SESSIONS:02d}"
    if not session_done(final):
        raise SystemExit(f"{final} is not a completed play session; run the play schedule first")
    return final / "agent" / "workspace"


def eval_lane(label: str, duration: int, tasks: list[int], conditions: list[str]) -> None:
    name, _ = mp.AGENTS[label]
    for cond in conditions:
        src = played_workspace(label) if cond == "played" else mp.INITIAL_WORKSPACE
        for task in tasks:
            if stop_event.is_set():
                return
            out = mp.RUNS / "eval" / f"{label}-{cond}" / f"task_{task}"
            run_one(f"eval-{label}-{cond}-t{task}", "eval", label, out, duration, src,
                    mp.EVAL_TASKS[task], f"{name} ({cond}) task {task}: {mp.EVAL_TASK_NAMES[task]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["smoke", "play", "eval"])
    ap.add_argument("--agents", default="eko,nova", help="comma list (smoke uses the first)")
    ap.add_argument("--duration", type=int, help="seconds per session")
    ap.add_argument("--sessions", type=int, default=mp.PLAY_SESSIONS)
    ap.add_argument("--tasks", default="1,2,3,4")
    ap.add_argument("--conditions", default="played,noplay")
    ap.add_argument("--dry-run", action="store_true",
                    help="no Claude Code (no Bedrock); requires MP_RUNS so real runs are untouched")
    args = ap.parse_args()
    global DRY_RUN
    DRY_RUN = args.dry_run
    if DRY_RUN and not mp.mapenv.explicit("MP_RUNS"):
        raise SystemExit("--dry-run needs MP_RUNS=<test dir> so it cannot mark real sessions done")

    labels = [a.strip() for a in args.agents.split(",") if a.strip()]
    for label in labels:
        if label not in mp.AGENTS:
            raise SystemExit(f"unknown agent {label}; choose from {sorted(mp.AGENTS)}")
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, on_signal)

    phase_dir = mp.RUNS / args.phase
    phase_dir.mkdir(parents=True, exist_ok=True)
    mp.write_json(phase_dir / "schedule.json", {
        "pid": os.getpid(), "pgid": os.getpgid(0), "phase": args.phase, "args": vars(args),
        "started": mp.iso(mp.utcnow()),
    })

    lanes: list[threading.Thread] = []
    if args.phase == "smoke":
        label = labels[0]
        stamp = mp.utcnow().strftime("%Y%m%dT%H%M%S")
        duration = args.duration or mp.SMOKE_SECONDS
        lanes.append(threading.Thread(target=run_one, args=(
            f"smoke-{label}-{stamp}", "smoke", label, phase_dir / f"{label}-{stamp}", duration,
            mp.INITIAL_WORKSPACE, "Begin", f"Smoke test {mp.AGENTS[label][0]}")))
    elif args.phase == "play":
        duration = args.duration or mp.SESSION_SECONDS
        for label in labels:
            lanes.append(threading.Thread(target=play_lane, args=(label, args.sessions, duration)))
    else:
        duration = args.duration or mp.EVAL_SECONDS
        tasks = [int(t) for t in args.tasks.split(",")]
        conditions = [c.strip() for c in args.conditions.split(",")]
        for c in conditions:
            if c not in ("played", "noplay"):
                raise SystemExit(f"unknown condition {c}")
        if "played" in conditions:
            for label in labels:
                played_workspace(label)  # fail before starting anything
        for label in labels:
            lanes.append(threading.Thread(target=eval_lane, args=(label, duration, tasks, conditions)))

    for i, lane in enumerate(lanes):
        lane.start()
        if i + 1 < len(lanes):
            time.sleep(20)  # stagger world/agent start-up
    for lane in lanes:
        while lane.is_alive():
            lane.join(timeout=1)
    mp.regenerate_index()
    mp.log(f"{args.phase} schedule finished")
    return 0


if __name__ == "__main__":
    sys.exit(main())

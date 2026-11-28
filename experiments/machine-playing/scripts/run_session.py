#!/usr/bin/env python3
"""Run one agent session: fresh Mesa world + fresh sandboxed Claude Code session on Bedrock.

The session stops on its timer (measured from agent start), then the agent and world
are stopped and the session is archived in the paper's hour_XX layout:

    <out>/recording.clawrec   world recording (SQLite, zstd JSON)
    <out>/session.jsonl       Claude Code transcript
    <out>/workspace/          workspace snapshot at the end of the session
    <out>/meta.json           what ran, when, spectator URL, versions
    <out>/agent/              the clawblox agent dir (live state, logs, runtime)
    <out>/world/              world recordings, log and command file
"""

from __future__ import annotations

import argparse
import importlib.metadata
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mpcommon as mp  # noqa: E402


class Stop(Exception):
    pass


def on_signal(signum, _frame):
    raise Stop(f"signal {signum}")


class Tee:
    def __init__(self, stream, path: Path):
        self.stream = stream
        self.file = open(path, "a", buffering=1)

    def write(self, data):
        self.stream.write(data)
        self.file.write(data)

    def flush(self):
        self.stream.flush()
        self.file.flush()


def tool_version(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def wait_for_spectator_url(log_file: Path, timeout: float = 60) -> str | None:
    pattern = re.compile(r"Spectator frontend: (\S+spectator_token=[0-9a-zA-Z-]+)")
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            match = pattern.search(log_file.read_text(errors="replace"))
        except OSError:
            match = None
        if match:
            return match.group(1)
        time.sleep(0.5)
    return None


def world_alive(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api.md", timeout=5) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


TRUST_PATTERNS = re.compile(
    r"(trust the files in this folder|do you trust|trust this folder|Yes, I trust)", re.I
)


def trust_watchdog(pane: str, stop: threading.Event, events: list) -> None:
    """Accept Claude Code's folder-trust prompt if it shows up anyway (it should not)."""
    end = time.monotonic() + 180
    while not stop.is_set() and time.monotonic() < end:
        out = subprocess.run(
            ["tmux", "capture-pane", "-p", "-t", pane], capture_output=True, text=True
        ).stdout
        if TRUST_PATTERNS.search(out):
            subprocess.run(["tmux", "send-keys", "-t", pane, "Enter"])
            events.append({"time": mp.iso(mp.utcnow()), "event": "trust-prompt-accepted"})
            mp.log("trust prompt detected; sent Enter")
            time.sleep(5)
        stop.wait(3)


def find_transcript(agent_dir: Path) -> Path | None:
    sid_file = agent_dir / "claude_session_id.txt"
    sid = sid_file.read_text().strip() if sid_file.exists() else ""
    candidates = [p for p in agent_dir.rglob("*.jsonl") if "projects" in p.parts]
    if sid:
        exact = [p for p in candidates if p.stem == sid]
        if exact:
            return max(exact, key=lambda p: p.stat().st_size)
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def kill_leftovers(tmux_dir: Path, agent_dir: Path) -> None:
    env = dict(os.environ, TMUX_TMPDIR=str(tmux_dir))
    subprocess.run(["tmux", "kill-server"], env=env, capture_output=True)
    subprocess.run(["pkill", "-TERM", "-f", str(agent_dir) + "/"], capture_output=True)
    time.sleep(2)
    subprocess.run(["pkill", "-KILL", "-f", str(agent_dir) + "/"], capture_output=True)
    shutil.rmtree(tmux_dir, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--phase", required=True, help="smoke | play | eval (index grouping)")
    ap.add_argument("--run-id", required=True, help="unique id, e.g. play-eko-s01")
    ap.add_argument("--label", required=True, choices=sorted(mp.AGENTS))
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--duration", type=int, default=mp.SESSION_SECONDS, help="seconds from agent start")
    ap.add_argument("--port", type=int, help="default: the agent's own port")
    ap.add_argument("--model", default=mp.DEFAULT_MODEL)
    ap.add_argument("--initial-prompt", default="Begin")
    ap.add_argument("--workspace-from", type=Path, default=mp.INITIAL_WORKSPACE)
    ap.add_argument("--title", default="", help="label shown in the index")
    ap.add_argument("--dry-run", action="store_true",
                    help="everything except starting Claude Code (no Bedrock calls)")
    args = ap.parse_args()

    name, default_port = mp.AGENTS[args.label]
    port = args.port or default_port
    out: Path = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        print(f"refusing to overwrite non-empty {out}", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    sys.stdout = Tee(sys.__stdout__, out / "runner.log")
    sys.stderr = Tee(sys.__stderr__, out / "runner.log")
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, on_signal)

    agent_dir = out / "agent"
    world_state = out / "world"
    tmux_dir = Path("/tmp/cbx") / args.run_id
    tmux_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmux_session = f"mp-{args.run_id}"
    workspace_src = args.workspace_from.resolve()

    meta = {
        "phase": args.phase,
        "run_id": args.run_id,
        "label": args.label,
        "name": name,
        "title": args.title or args.run_id,
        "model": args.model,
        "port": port,
        "initial_prompt": args.initial_prompt,
        "duration_s": args.duration,
        "workspace_from": str(workspace_src),
        "sandbox": True,
        "auto_continue_prompt": mp.AUTO_CONTINUE,
        "claude_code_version": tool_version(["claude", "--version"]),
        "clawblox_cli_version": tool_version(["clawblox", "--version"]),
        "clawblox_python_version": importlib.metadata.version("clawblox"),
        "out_dir": str(out),
        "tmux_attach": f"TMUX_TMPDIR={tmux_dir} tmux attach -t {tmux_session}",
        "state": "starting",
        "created": mp.iso(mp.utcnow()),
        "events": [],
    }

    def save(**fields):
        meta.update(fields)
        mp.write_json(out / "meta.json", meta)
        status_fields = {k: meta.get(k) for k in (
            "label", "name", "title", "port", "state", "spectator_url", "agent_started",
            "deadline", "ended", "out_dir", "tmux_attach", "model", "initial_prompt", "error",
        )}
        mp.update_status(args.phase, args.run_id, **status_fields)
        mp.regenerate_index()

    save()
    world = agent = None
    watchdog_stop = threading.Event()
    exit_code = 0
    try:
        mp.log(f"{args.run_id}: {name} on port {port}, {args.duration}s, model {args.model}")
        creds = mp.credentials_valid_for(args.duration + 15 * 60)
        meta["aws_credentials_expire"] = mp.iso(creds["_expiration"])

        for key in mp.SCRUB_ENV:
            os.environ.pop(key, None)
        os.environ.update(mp.bedrock_env(creds))
        os.environ["CLAUDE_CONFIG_DIR"] = str(agent_dir / "home" / ".claude")
        os.environ["CLAWBLOX_BIN"] = str(mp.CLAWBLOX_RUN_WRAPPER)
        os.environ["TMUX_TMPDIR"] = str(tmux_dir)

        mp.seed_claude_config(agent_dir / "home" / ".claude", ["/workspace", str(agent_dir / "workspace")])
        mp.copy_workspace(workspace_src, agent_dir / "workspace")
        meta["initial_workspace_files"] = sorted(
            str(p.relative_to(agent_dir / "workspace")) for p in (agent_dir / "workspace").rglob("*") if p.is_file()
        )

        import clawblox

        world = clawblox.World(dir=str(mp.WORLD_DIR))
        started_world = world.start(
            port=port,
            record=True,
            record_dir=world_state / "recordings",
            _tmux_session=tmux_session,
        )
        spectator = wait_for_spectator_url(Path(started_world.log_file))
        if not spectator:
            raise RuntimeError(f"world did not report a spectator URL; see {started_world.log_file}")
        save(state="world-started", spectator_url=spectator, world_log=str(started_world.log_file))
        mp.log(f"spectator: {spectator}")

        agent = clawblox.Agent(
            agent="claude",
            name=name,
            dir=agent_dir,
            model=args.model,
            sandbox=True,
            auto_continue_prompt=mp.AUTO_CONTINUE,
        )
        access = world.connect(agent=agent)
        system_prompt = mp.fill_system_prompt(
            name, agent.visible_workspace_dir, access["base_url"], access["session"]
        )
        (out / "system_prompt.md").write_text(system_prompt)

        if args.dry_run:
            started = None
            agent = None
            mp.log("dry run: not starting Claude Code")
        else:
            started = agent.start(initial_prompt=args.initial_prompt, system_prompt=system_prompt)
        t0 = mp.utcnow()
        deadline_mono = time.monotonic() + args.duration
        save(
            state="running",
            agent_started=mp.iso(t0),
            deadline=mp.iso(t0 + mp.dt.timedelta(seconds=args.duration)),
            agent_pane=started.tmux_pane_id if started else None,
            dry_run=args.dry_run,
        )
        mp.log(f"agent started; attach with: {meta['tmux_attach']}")
        if started and started.tmux_pane_id:
            threading.Thread(
                target=trust_watchdog,
                args=(started.tmux_pane_id, watchdog_stop, meta["events"]),
                daemon=True,
            ).start()

        failures = 0
        next_check = time.monotonic() + 30
        while (remaining := deadline_mono - time.monotonic()) > 0:
            time.sleep(min(5, remaining))
            if time.monotonic() >= next_check:
                next_check = time.monotonic() + 30
                failures = 0 if world_alive(port) else failures + 1
                if failures >= 3:
                    raise RuntimeError("world stopped responding")
        meta["timer_end"] = mp.iso(mp.utcnow())
        mp.log("timer reached; stopping")
        final_state = "done"
    except Stop as err:
        mp.log(f"interrupted: {err}")
        meta["timer_end"] = mp.iso(mp.utcnow())
        final_state, exit_code = "interrupted", 3
        meta["error"] = str(err)
    except Exception as err:  # noqa: BLE001
        mp.log(f"failed: {err!r}")
        meta["timer_end"] = mp.iso(mp.utcnow())
        final_state, exit_code = "failed", 1
        meta["error"] = repr(err)
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        watchdog_stop.set()
        if agent is not None:
            try:
                agent.stop(grace_seconds=10)
            except Exception as err:  # noqa: BLE001
                mp.log(f"agent.stop failed: {err!r}")
        if world is not None:
            try:
                world.stop()
            except Exception as err:  # noqa: BLE001
                mp.log(f"world.stop failed: {err!r}")
        kill_leftovers(tmux_dir, agent_dir)

    # Archive (paper hour_XX layout).
    recs = sorted((world_state / "recordings").glob("*.clawrec"), key=lambda p: p.stat().st_mtime)
    if recs:
        shutil.copy2(recs[-1], out / "recording.clawrec")
        toml = recs[-1].with_suffix(".replay.toml")
        if toml.exists():
            shutil.copy2(toml, out / "recording.replay.toml")
    transcript = find_transcript(agent_dir)
    if transcript:
        shutil.copy2(transcript, out / "session.jsonl")
        meta["transcript_source"] = str(transcript)
    if (agent_dir / "workspace").exists():
        shutil.copytree(agent_dir / "workspace", out / "workspace", symlinks=True,
                        ignore=shutil.ignore_patterns(".venv"))
    for src, dst in ((world_state / "logs" / "world.log", "world.log"), (agent_dir / "logs" / "agent.log", "agent.log")):
        if src.exists():
            shutil.copy2(src, out / dst)
    required = ("recording.clawrec", "workspace") if args.dry_run else ("recording.clawrec", "session.jsonl", "workspace")
    missing = [n for n in required if not (out / n).exists()]
    if missing:
        meta["archive_missing"] = missing
        if final_state == "done":
            final_state, exit_code = "failed", 1
            meta["error"] = f"archive incomplete: missing {missing}"
    save(state=final_state, ended=mp.iso(mp.utcnow()))
    mp.log(f"{args.run_id}: {final_state}; archive at {out}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

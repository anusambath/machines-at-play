#!/usr/bin/env python3
"""Replay servers for finished runs, plus browser copies of each run's memory files.

    replays.py start [play|eval|all]   start replay servers (default: all)
    replays.py stop                    stop every replay server started here
    replays.py status                  show which replay servers answer
    replays.py memory                  (re)write the memory-file pages

Ports (8080/8081 stay free for live worlds):
    play  eko  session_N      -> 9100+N     play  nova session_N      -> 9200+N
    eval  eko-played task_N   -> 9310+N     eval  eko-noplay task_N   -> 9320+N
    eval  nova-played task_N  -> 9410+N     eval  nova-noplay task_N  -> 9420+N
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mpcommon as mp  # noqa: E402

EXP = Path(__file__).resolve().parents[1]
RUNS = mp.RUNS
LOGS = RUNS / "replay-logs"
MEMORY = RUNS / "memory"
WORLD = mp.WORLD_DIR
WINDOWS_OUT = mp.WINDOWS_OUT

PLAY_BASE = {"eko": 9100, "nova": 9200}
EVAL_BASE = {"eko-played": 9310, "eko-noplay": 9320, "nova-played": 9410, "nova-noplay": 9420}
MAX_MEMORY_FILE = 2_000_000  # bytes; larger workspace files are listed but not copied


def rel_key(out_dir: str | Path) -> str | None:
    """'play/eko/session_01' or 'eval/eko-played/task_1' for a run directory, else None."""
    try:
        return Path(out_dir).resolve().relative_to(RUNS.resolve()).as_posix()
    except ValueError:
        return None


def port_for(key: str | None) -> int | None:
    if not key:
        return None
    m = re.fullmatch(r"play/(\w+)/session_(\d+)", key)
    if m and m.group(1) in PLAY_BASE:
        return PLAY_BASE[m.group(1)] + int(m.group(2))
    m = re.fullmatch(r"eval/([\w-]+)/task_(\d+)", key)
    if m and m.group(1) in EVAL_BASE:
        return EVAL_BASE[m.group(1)] + int(m.group(2))
    return None


def runs() -> list[tuple[str, int, Path]]:
    found = []
    for rec in sorted(RUNS.glob("*/*/*/recording.clawrec")):
        key = rel_key(rec.parent)
        port = port_for(key)
        if port:
            found.append((key, port, rec.parent))
    return found


def up(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://localhost:{port}/replay/info", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def agent_message_count(port: int) -> str:
    try:
        with urllib.request.urlopen(f"http://localhost:{port}/replay/agent", timeout=5) as r:
            data = json.load(r)
        msgs = data.get("messages") if isinstance(data, dict) else data
        return str(len(msgs or []))
    except (OSError, ValueError):
        return "?"


def log_name(key: str) -> str:
    return key.replace("/", "_")


def start(which: str) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    for key, port, d in runs():
        if which != "all" and not key.startswith(which + "/"):
            continue
        if up(port):
            print(f"{key}: already on {port}")
            continue
        args = ["clawblox", "replay", str(d / "recording.clawrec"), "--port", str(port), "--world-dir", str(WORLD)]
        if (d / "session.jsonl").exists():
            args += ["--agent", str(d / "session.jsonl")]
        log = open(LOGS / f"{log_name(key)}.log", "wb")
        proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                cwd=str(WORLD.parent.parent), start_new_session=True)
        (LOGS / f"{log_name(key)}.pid").write_text(str(proc.pid))
        # Wait for it before starting the next one: they share the world's renderer build.
        for _ in range(60):
            if up(port) or proc.poll() is not None:
                break
            time.sleep(1)
        print(f"{key}: {'up' if up(port) else 'FAILED, see ' + str(LOGS / (log_name(key) + '.log'))} on {port}")


def stop() -> None:
    for pid_file in LOGS.glob("*.pid"):
        try:
            os.killpg(int(pid_file.read_text()), signal.SIGTERM)
        except (ProcessLookupError, ValueError, PermissionError):
            pass
        pid_file.unlink(missing_ok=True)
    # Also catch replay servers whose pid file is gone (e.g. started by an older script).
    subprocess.run(["pkill", "-f", f"clawblox replay {RUNS}/"], check=False)
    print("stopped")


def status() -> None:
    for key, port, _ in runs():
        print(f"{key:28} {port}  " + (f"up, agent messages={agent_message_count(port)}" if up(port) else "down"))


def memory_files(workspace: Path) -> list[Path]:
    """Every file in the agent's workspace except Claude Code's own .claude folder, memory files first."""
    files = [p for p in workspace.rglob("*") if p.is_file() and ".claude" not in p.relative_to(workspace).parts]
    order = {"SOUL.md": 0, "SEMANTIC_MEMORY.md": 1, "EPISODIC_MEMORY.md": 2, "EPISODIC_MEMORY.jsonl": 3}
    return sorted(files, key=lambda p: (order.get(p.name, 9), p.relative_to(workspace).as_posix()))


def memory_page(key: str, src: Path, rel: str) -> str:
    size = src.stat().st_size
    if size > MAX_MEMORY_FILE:
        body = f"<p>File is {size} bytes; not copied. Open it at <code>{html.escape(str(src))}</code>.</p>"
    else:
        text = src.read_text(errors="replace")
        if src.suffix == ".jsonl":
            lines = []
            for line in text.splitlines():
                try:
                    lines.append(json.dumps(json.loads(line), indent=2, ensure_ascii=False))
                except ValueError:
                    lines.append(line)
            text = "\n\n".join(lines)
        body = f"<pre>{html.escape(text)}</pre>"
    return ("<!doctype html><meta charset='utf-8'>"
            f"<title>{html.escape(key)}: {html.escape(rel)}</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:24px}pre{white-space:pre-wrap;"
            "font-size:13px;background:#f6f8fa;padding:12px;border-radius:6px}</style>"
            f"<h2>{html.escape(key)} &mdash; {html.escape(rel)}</h2>"
            f"<p style='font-size:12px;color:#57606a'>Copy of <code>{html.escape(str(src))}</code> "
            f"({size} bytes), the workspace at the end of this run.</p>{body}")


def write_memory_pages(run_dir: Path) -> list[tuple[str, str]]:
    """Write browser pages for one run's workspace; return (label, href relative to runs/) pairs."""
    key = rel_key(run_dir)
    ws = run_dir / "workspace"
    if not key or not ws.is_dir():
        return []
    out_dir = MEMORY / key
    if out_dir.exists():
        shutil.rmtree(out_dir)
    links = []
    for src in memory_files(ws):
        rel = src.relative_to(ws).as_posix()
        dest = out_dir / (rel.replace("/", "__") + ".html")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(memory_page(key, src, rel))
        links.append((rel, dest.relative_to(RUNS).as_posix()))
    return links


def sync_memory_to_windows() -> None:
    if not WINDOWS_OUT:
        return
    target = WINDOWS_OUT / "memory"
    if target.exists():
        shutil.rmtree(target)
    if MEMORY.exists():
        shutil.copytree(MEMORY, target)


def write_all_memory() -> None:
    n = 0
    for run_dir in sorted({p.parent for p in RUNS.glob("*/*/*/workspace")}):
        n += len(write_memory_pages(run_dir))
    sync_memory_to_windows()
    print(f"wrote {n} memory pages under {MEMORY}" + (f" and {WINDOWS_OUT / 'memory'}" if WINDOWS_OUT else ""))


def regenerate_index() -> None:
    subprocess.run([sys.executable, str(EXP / "scripts" / "make_index.py")], check=False, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "start":
        start(sys.argv[2] if len(sys.argv) > 2 else "all")
        regenerate_index()
    elif cmd == "stop":
        stop()
    elif cmd == "status":
        status()
    elif cmd == "memory":
        regenerate_index()  # make_index writes the memory pages
    else:
        print(__doc__)
        sys.exit(2)

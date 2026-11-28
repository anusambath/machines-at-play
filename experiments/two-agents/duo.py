#!/usr/bin/env python3
"""Two-agent experiment: Eko and Nova share one Mesa World, talk over proximity chat,
keep private memory in their own workspaces, and share a folder mounted at workspace/shared.

    duo.py run  [--sessions 3] [--duration 3600]   run the schedule (foreground; use duo.sh)
    duo.py test [--duration 240]                    one short session in test-runs/
    duo.py index                                    rebuild the index (and chat/memory pages)
    duo.py replays start|stop|status                replay servers for finished sessions

Layout (runs/ or test-runs/):
    shared/                          live shared folder (mounted into both workspaces)
    session_NN/meta.json             what ran, when, spectator URL, errors
    session_NN/recording.clawrec     world recording (both agents + chat)
    session_NN/agents/<a>/workspace  the agent's private workspace at the end (shared/ is empty)
    session_NN/agents/<a>/session.jsonl   Claude Code transcript
    session_NN/shared/               copy of the shared folder at the end of the session
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "lib"))
import mapenv  # noqa: E402

mapenv.load()
# Helpers (credentials, Bedrock env, Claude config, paper prompt template) live in lib/;
# they came from the machine-playing replication.
LIB = ROOT / "lib"
sys.path.insert(0, str(LIB))
import mpcommon as mp  # noqa: E402

RUNS_ROOT = Path(os.environ["DUO_RUNS_ROOT"])
# Sessions run from a frozen copy (built by world/build.sh outside the repo) so editing
# world/mesa-world can't change a run that is in progress. Replays use the repo copy,
# so renderer changes show up there.
RUN_WORLD_DIR = Path(os.environ.get("DUO_RUN_WORLD_DIR", RUNS_ROOT / "worlds" / "world-run"))
WORLD_DIR = Path(os.environ.get("DUO_WORLD_DIR", ROOT / "world" / "mesa-world"))
WINDOWS_OUT = Path(v) if (v := os.environ.get("DUO_WINDOWS_SITE_DIR")) else None
CLAWBLOX_RUN_WRAPPER = ROOT / "bin" / "clawblox-run"
MOUNT_HELPER = "/usr/local/sbin/duo-shared-mount"
SHARED_TEMPLATE = ROOT / "SHARED_MEMORY.md"
PORT = int(os.environ.get("DUO_WORLD_PORT", 8080))
AGENTS = {"eko": "Eko", "nova": "Nova"}
COLORS = {"eko": "#e53935", "nova": "#1e5ee8"}
HEARING_RADIUS = 30.0
SESSIONS = 3
SESSION_SECONDS = 60 * 60
TEST_SECONDS = 4 * 60

stop_event = threading.Event()


class Stop(Exception):
    pass


def runs_dir(test: bool) -> Path:
    return RUNS_ROOT / ("test-runs" if test else "runs")


def session_dir(runs: Path, k: int) -> Path:
    return runs / f"session_{k:02d}"


def done(path: Path) -> bool:
    return (mp.read_json(path / "meta.json", {}) or {}).get("state") == "done"


# --------------------------------------------------------------------------
# Prompt
# --------------------------------------------------------------------------

WARNING_TEXT = "⏰ Island notice: 5 minutes left in this session."
WARNING_PROMPT = f'Five minutes before a session ends, you\'ll receive the notice "{WARNING_TEXT}"'


def system_prompt(label: str, workspace: str, base_url: str, session: str, warn: bool = False) -> str:
    name = AGENTS[label]
    other = next(AGENTS[o] for o in AGENTS if o != label)
    text = mp.fill_system_prompt(name, workspace, base_url, session)
    meet = (f"Another being, {other}, also lives in this world. "
            "You can talk using chat: POST /chat, GET /chat/messages.")
    shared = (f"Your workspace also has a shared/ folder that you and {other} can both read and write. "
              f"It persists for both of you. {other} may be editing the files in it at the same time as you.")
    name_line = f"Your name is {name}."
    semantic_line = next((line for line in text.splitlines() if line.startswith("- SEMANTIC_MEMORY.md")), None)
    if name_line not in text or semantic_line is None:
        raise ValueError("paper prompt template changed; cannot place the two-agent lines")
    text = text.replace(name_line, f"{name_line}\n{meet}", 1)
    text = text.replace(semantic_line, f"{semantic_line}\n\n{shared}", 1)
    if warn:
        text = text.replace(shared, f"{shared}\n\n{WARNING_PROMPT}", 1)
    return text


def deliver_notice(pane: str, tmux_dir: Path, text: str) -> bool:
    """Type a message into the agent's Claude Code session. Claude Code queues it if the agent
    is mid-command and hands it over as a user message as soon as it can."""
    env = dict(os.environ, TMUX_TMPDIR=str(tmux_dir))
    ok = subprocess.run(["tmux", "send-keys", "-t", pane, "-l", text], env=env).returncode == 0
    time.sleep(0.5)
    return ok and subprocess.run(["tmux", "send-keys", "-t", pane, "Enter"], env=env).returncode == 0


# --------------------------------------------------------------------------
# Shared folder
# --------------------------------------------------------------------------

def mount_shared(src: Path, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    if any(dst.iterdir()):
        raise RuntimeError(f"{dst} is not empty; refusing to mount over it")
    subprocess.run(["sudo", "-n", MOUNT_HELPER, "mount", str(src), str(dst)], check=True)
    probe = src / f".mount-check-{os.getpid()}"
    probe.write_text("ok")
    try:
        if not (dst / probe.name).exists():
            raise RuntimeError(f"shared folder is not visible at {dst}")
    finally:
        probe.unlink(missing_ok=True)


def umount_shared(dst: Path) -> None:
    if dst.exists():
        subprocess.run(["sudo", "-n", MOUNT_HELPER, "umount", str(dst)], check=False)


def is_mounted(path: Path) -> bool:
    return subprocess.run(["mountpoint", "-q", str(path)]).returncode == 0


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def tool_version(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def world_alive(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api.md", timeout=5) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


def wait_for_spectator_url(log_file: Path, timeout: float = 90) -> str | None:
    pattern = re.compile(r"Spectator frontend: (\S+spectator_token=[0-9a-zA-Z-]+)")
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            m = pattern.search(log_file.read_text(errors="replace"))
        except OSError:
            m = None
        if m:
            return m.group(1)
        time.sleep(0.5)
    return None


TRUST = re.compile(r"(trust the files in this folder|do you trust|trust this folder|Yes, I trust)", re.I)


def trust_watchdog(pane: str, tmux_dir: Path, stop: threading.Event, events: list, label: str) -> None:
    env = dict(os.environ, TMUX_TMPDIR=str(tmux_dir))
    end = time.monotonic() + 180
    while not stop.is_set() and time.monotonic() < end:
        out = subprocess.run(["tmux", "capture-pane", "-p", "-t", pane], capture_output=True, text=True, env=env).stdout
        if TRUST.search(out):
            subprocess.run(["tmux", "send-keys", "-t", pane, "Enter"], env=env)
            events.append({"time": mp.iso(mp.utcnow()), "event": f"{label}: trust prompt accepted"})
            time.sleep(5)
        stop.wait(3)


def find_transcript(agent_dir: Path) -> Path | None:
    sid_file = agent_dir / "claude_session_id.txt"
    sid = sid_file.read_text().strip() if sid_file.exists() else ""
    candidates = [p for p in agent_dir.rglob("*.jsonl") if "projects" in p.parts]
    exact = [p for p in candidates if sid and p.stem == sid]
    pool = exact or candidates
    return max(pool, key=lambda p: p.stat().st_size) if pool else None


def kill_tmux(tmux_dir: Path) -> None:
    subprocess.run(["tmux", "kill-server"], env=dict(os.environ, TMUX_TMPDIR=str(tmux_dir)), capture_output=True)
    shutil.rmtree(tmux_dir, ignore_errors=True)


# --------------------------------------------------------------------------
# One session: one world, both agents
# --------------------------------------------------------------------------

THINKING_SETTINGS = '{"showThinkingSummaries": true}'


def run_session(runs: Path, k: int, total: int, duration: int, warn_before: int | None = None,
                thinking: bool = False) -> bool:
    out = session_dir(runs, k)
    if done(out):
        mp.log(f"session {k}: already done, skipping")
        return None  # not newly finished: no re-tagging
    if out.exists():
        moved = out.with_name(f"{out.name}.incomplete-{mp.utcnow().strftime('%Y%m%dT%H%M%S')}")
        for a in AGENTS:  # never move a folder with the shared folder still mounted inside
            umount_shared(out / "agents" / a / "workspace" / "shared")
        out.rename(moved)
        mp.log(f"session {k}: moved incomplete attempt to {moved}")
    out.mkdir(parents=True)
    shared_live = runs / "shared"
    prev = session_dir(runs, k - 1) if k > 1 else None
    if prev is not None and not done(prev):
        raise RuntimeError(f"{prev} is not done")

    tmux_root = Path("/tmp/cbx-duo") / f"{runs.name}-s{k:02d}"
    tmux_dirs = {"world": tmux_root / "world", **{a: tmux_root / a for a in AGENTS}}
    for d in tmux_dirs.values():
        d.mkdir(parents=True, exist_ok=True, mode=0o700)

    meta = {
        "session": k, "of": total, "title": f"Session {k}/{total}", "state": "starting",
        "duration_s": duration, "port": PORT, "model": mp.DEFAULT_MODEL, "sandbox": True,
        "speech": {"mode": "proximity", "hearing_radius": HEARING_RADIUS},
        "world_dir": str(RUN_WORLD_DIR), "out_dir": str(out),
        "claude_code_version": tool_version(["claude", "--version"]),
        "clawblox_cli_version": tool_version(["clawblox", "--version"]),
        "created": mp.iso(mp.utcnow()), "events": [], "agents": {},
        "attach": {a: f"TMUX_TMPDIR={tmux_dirs[a]} tmux attach" for a in AGENTS},
        "warning": ({"seconds_before_end": warn_before, "text": WARNING_TEXT, "prompt": WARNING_PROMPT}
                    if warn_before else None),
        # Opus 4.7 omits thinking text unless asked; this asks Claude Code for thinking summaries.
        "thinking_summaries": ({"claude_args": ["--settings", THINKING_SETTINGS]} if thinking else None),
    }
    panes: dict[str, str] = {}

    def save(**fields):
        meta.update(fields)
        mp.write_json(out / "meta.json", meta)
        try:
            build_index(runs)
        except Exception as err:  # noqa: BLE001 - the index must never break a run
            mp.log(f"index failed: {err!r}")

    save()
    world = None
    agents: dict[str, object] = {}
    watch_stop = threading.Event()
    final, ok = "failed", False
    try:
        creds = mp.credentials_valid_for(duration + 15 * 60)
        meta["aws_credentials_expire"] = mp.iso(creds["_expiration"])
        for key in mp.SCRUB_ENV:
            os.environ.pop(key, None)
        os.environ.update(mp.bedrock_env(creds))
        os.environ["CLAWBLOX_BIN"] = str(CLAWBLOX_RUN_WRAPPER)

        if not shared_live.exists():
            shared_live.mkdir(parents=True)
            shutil.copy2(SHARED_TEMPLATE, shared_live / "SHARED_MEMORY.md")
        for a in AGENTS:
            agent_dir = out / "agents" / a
            ws = agent_dir / "workspace"
            src = (prev / "agents" / a / "workspace") if prev else mp.INITIAL_WORKSPACE
            shutil.copytree(src, ws, symlinks=True, ignore=shutil.ignore_patterns(".venv"))
            (ws / "shared").mkdir(exist_ok=True)
            mp.seed_claude_config(agent_dir / "home" / ".claude", ["/workspace", str(ws)])
            mount_shared(shared_live, ws / "shared")
            meta["agents"][a] = {"name": AGENTS[a], "workspace_from": str(src), "agent_dir": str(agent_dir)}

        import clawblox

        os.environ["TMUX_TMPDIR"] = str(tmux_dirs["world"])
        if not RUN_WORLD_DIR.exists():
            raise RuntimeError(f"{RUN_WORLD_DIR} missing; run world/build.sh")
        world = clawblox.World(dir=str(RUN_WORLD_DIR))
        started_world = world.start(port=PORT, record=True, record_dir=out / "world" / "recordings",
                                    _tmux_session=f"duo-world-s{k:02d}")
        spectator = wait_for_spectator_url(Path(started_world.log_file))
        if not spectator:
            raise RuntimeError(f"world did not report a spectator URL; see {started_world.log_file}")
        save(state="world-started", spectator_url=spectator, world_log=str(started_world.log_file))
        mp.log(f"session {k}: spectator {spectator}")

        for i, a in enumerate(AGENTS):
            agent_dir = out / "agents" / a
            os.environ["TMUX_TMPDIR"] = str(tmux_dirs[a])
            os.environ["CLAUDE_CONFIG_DIR"] = str(agent_dir / "home" / ".claude")
            agent = clawblox.Agent(agent="claude", name=AGENTS[a], dir=agent_dir, model=mp.DEFAULT_MODEL,
                                   sandbox=True, auto_continue_prompt=mp.AUTO_CONTINUE,
                                   extra_args=["--settings", THINKING_SETTINGS] if thinking else [])
            access = world.connect(agent=agent)
            prompt = system_prompt(a, agent.visible_workspace_dir, access["base_url"], access["session"],
                                   warn=bool(warn_before))
            (agent_dir / "system_prompt.md").write_text(prompt)
            started = agent.start(initial_prompt="Begin", system_prompt=prompt)
            agents[a] = agent
            meta["agents"][a]["started"] = mp.iso(mp.utcnow())
            if started.tmux_pane_id:
                panes[a] = started.tmux_pane_id
                threading.Thread(target=trust_watchdog, daemon=True,
                                 args=(started.tmux_pane_id, tmux_dirs[a], watch_stop, meta["events"], a)).start()
            mp.log(f"session {k}: {AGENTS[a]} started")
            if i == 0:
                time.sleep(5)

        t0 = mp.utcnow()
        deadline = time.monotonic() + duration
        save(state="running", agent_started=mp.iso(t0), deadline=mp.iso(t0 + mp.dt.timedelta(seconds=duration)))
        failures, next_check = 0, time.monotonic() + 30
        warned = not warn_before
        while (left := deadline - time.monotonic()) > 0:
            if stop_event.is_set():
                raise Stop("stop requested")
            if not warned and left <= warn_before:
                warned = True
                sent_at = mp.utcnow()
                delivered = {a: deliver_notice(p, tmux_dirs[a], WARNING_TEXT) for a, p in panes.items()}
                notice = {"time": mp.iso(sent_at), "t": sent_at.timestamp(), "text": WARNING_TEXT,
                          "to": [AGENTS[a] for a, ok_ in delivered.items() if ok_],
                          "failed": [AGENTS[a] for a, ok_ in delivered.items() if not ok_]}
                with open(out / "notices.jsonl", "a") as fh:
                    fh.write(json.dumps(notice, ensure_ascii=False) + "\n")
                meta.setdefault("notices", []).append(notice)
                save()
                mp.log(f"session {k}: warning sent to {notice['to']}" + (f", FAILED for {notice['failed']}" if notice["failed"] else ""))
            time.sleep(min(5, max(0.5, left - warn_before) if not warned else left))
            if time.monotonic() >= next_check:
                next_check = time.monotonic() + 30
                failures = 0 if world_alive(PORT) else failures + 1
                if failures >= 3:
                    raise RuntimeError("world stopped responding")
        meta["timer_end"] = mp.iso(mp.utcnow())
        final, ok = "done", True
    except Stop as err:
        meta["error"], final = str(err), "interrupted"
    except Exception as err:  # noqa: BLE001
        meta["error"], final = repr(err), "failed"
        mp.log(f"session {k} failed: {err!r}")
    finally:
        watch_stop.set()
        for a, agent in agents.items():
            try:
                agent.stop(grace_seconds=10)
            except Exception as err:  # noqa: BLE001
                mp.log(f"{a} stop failed: {err!r}")
        if world is not None:
            try:
                world.stop()
            except Exception as err:  # noqa: BLE001
                mp.log(f"world stop failed: {err!r}")
        for d in tmux_dirs.values():
            kill_tmux(d)
        for a in AGENTS:
            subprocess.run(["pkill", "-TERM", "-f", str(out / "agents" / a) + "/"], capture_output=True)
        time.sleep(2)
        for a in AGENTS:
            subprocess.run(["pkill", "-KILL", "-f", str(out / "agents" / a) + "/"], capture_output=True)
            umount_shared(out / "agents" / a / "workspace" / "shared")
        shutil.rmtree(tmux_root, ignore_errors=True)

    # Archive.
    still_mounted = [a for a in AGENTS if is_mounted(out / "agents" / a / "workspace" / "shared")]
    if still_mounted:
        meta.setdefault("events", []).append({"event": f"shared folder still mounted for {still_mounted}"})
    recs = sorted((out / "world" / "recordings").glob("*.clawrec"), key=lambda p: p.stat().st_mtime)
    if recs:
        shutil.copy2(recs[-1], out / "recording.clawrec")
    if shared_live.exists():
        shutil.copytree(shared_live, out / "shared", dirs_exist_ok=True)
    missing = [] if recs else ["recording.clawrec"]
    for a in AGENTS:
        agent_dir = out / "agents" / a
        t = find_transcript(agent_dir)
        if t:
            shutil.copy2(t, agent_dir / "session.jsonl")
        elif final == "done":
            missing.append(f"{a}/session.jsonl")
    if missing and final == "done":
        final, ok = "failed", False
        meta["error"] = f"archive incomplete: missing {missing}"
    save(state=final, ended=mp.iso(mp.utcnow()))
    mp.log(f"session {k}: {final}")
    return ok


# --------------------------------------------------------------------------
# Keep Windows awake while the schedule runs
# --------------------------------------------------------------------------

KEEP_AWAKE_PS = r"""
Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
$end = (Get-Date).AddSeconds(%d)
while ((Get-Date) -lt $end) { [W.P]::SetThreadExecutionState([uint32]"0x80000003") | Out-Null; Start-Sleep 30 }
"""


def keep_awake(seconds: int) -> subprocess.Popen | None:
    if os.environ.get("DUO_KEEP_AWAKE", "1") != "1":
        return None
    ps = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        return subprocess.Popen([ps, "-NoProfile", "-Command", KEEP_AWAKE_PS % seconds],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    except OSError as err:
        mp.log(f"keep-awake helper failed to start: {err}")
        return None


def schedule(test: bool, sessions: int, duration: int, warn_from: int | None = None, warn_before: int = 300,
             thinking_from: int | None = None) -> int:
    runs = runs_dir(test)
    runs.mkdir(parents=True, exist_ok=True)

    def on_signal(signum, _frame):
        mp.log(f"got signal {signum}; stopping")
        stop_event.set()

    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, on_signal)
    mp.write_json(runs / "schedule.json", {"pid": os.getpid(), "pgid": os.getpgid(0), "sessions": sessions,
                                           "duration_s": duration, "started": mp.iso(mp.utcnow())})
    awake = keep_awake(sessions * (duration + 20 * 60))
    try:
        for k in range(1, sessions + 1):
            if stop_event.is_set():
                break
            warn = warn_before if warn_from is not None and k >= warn_from else None
            think = thinking_from is not None and k >= thinking_from
            result = run_session(runs, k, sessions, duration, warn, think)
            if result is None:
                continue  # already done earlier
            if not result:
                mp.log(f"session {k} did not finish; stopping the schedule")
                break
            # Automatic behavior tags, in the background so the next session isn't delayed.
            subprocess.Popen([sys.executable, str(ROOT / "autotag.py"), "session", str(k)] + (["--test"] if test else []),
                             stdout=open(runs / f"autotag-session_{k:02d}.log", "wb"), stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True)
    finally:
        if awake and awake.poll() is None:
            awake.terminate()
        build_index(runs)
    return 0


# --------------------------------------------------------------------------
# Recording analysis: chat log and simple counts
# --------------------------------------------------------------------------

def load_zstd_json(blob: bytes):
    import zstandard

    return json.loads(zstandard.ZstdDecompressor().decompress(blob, max_output_size=1 << 30))


def analyse(rec_path: Path) -> dict:
    db = sqlite3.connect(f"file:{rec_path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    cols = {r["name"] for r in db.execute("pragma table_info(chat_messages)")}
    chat = []
    if cols:
        for r in db.execute("select * from chat_messages order by tick"):
            row = dict(r)
            aud = row.get("audibility") or "[]"
            try:
                aud = json.loads(aud) if isinstance(aud, str) else aud
            except ValueError:
                aud = []
            sender = str(row.get("agent_name") or "?")
            heard = [e.get("agent_name") for e in aud if isinstance(e, dict) and e.get("heard")
                     and str(e.get("agent_name", "")).lower() != sender.lower()]
            chat.append({"time_s": (row.get("time_ms") or 0) / 1000, "sender": sender,
                         "content": row.get("content") or "", "heard_by": heard})
    near = total = 0
    first_t = last_t = None
    for _tick, t, blob in db.execute("select tick, time_ms, data from checkpoints order by tick"):
        state = load_zstd_json(blob)
        pos = {str(p.get("name", "")).lower(): p.get("position") for p in state.get("players", []) or []}
        if "eko" in pos and "nova" in pos and pos["eko"] and pos["nova"]:
            total += 1
            if math.dist(pos["eko"], pos["nova"]) <= HEARING_RADIUS:
                near += 1
        first_t = t if first_t is None else first_t
        last_t = t
    counts = {}
    for a, name in AGENTS.items():
        mine = [c for c in chat if c["sender"].lower() == a]
        counts[name] = {"sent": len(mine), "heard_by_other": sum(1 for c in mine if c["heard_by"])}
    return {"chat": chat, "counts": counts, "near_fraction": (near / total) if total else None,
            "near_minutes": (near / total) * ((last_t - first_t) / 60000) if total and last_t else None,
            "both_present_checkpoints": total}


# --------------------------------------------------------------------------
# Index, chat pages, memory pages, replays
# --------------------------------------------------------------------------

def replay_port(k: int, label: str) -> int:
    return 9500 + 10 * k + (1 if label == "eko" else 2)


def page(title: str, body: str) -> str:
    return ("<!doctype html><meta charset='utf-8'>"
            f"<title>{html.escape(title)}</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:24px;max-width:1500px}"
            "pre{white-space:pre-wrap;font-size:13px;background:#f6f8fa;padding:12px;border-radius:6px}"
            "table{border-collapse:collapse;width:100%;margin-bottom:24px}"
            "td,th{border:1px solid #d0d7de;padding:6px 8px;vertical-align:top;text-align:left}"
            "th{background:#f6f8fa}.dim{color:#8c959f}.small{font-size:12px}</style>" + body)


def file_pages(src_root: Path, dest_root: Path, rel_base: Path, title: str) -> list[tuple[str, str]]:
    links = []
    if not src_root.is_dir():
        return links
    order = {"SOUL.md": 0, "SEMANTIC_MEMORY.md": 1, "EPISODIC_MEMORY.md": 2, "EPISODIC_MEMORY.jsonl": 3,
             "SHARED_MEMORY.md": 0}
    files = [p for p in src_root.rglob("*") if p.is_file()
             and not ({".claude", "shared"} & set(p.relative_to(src_root).parts))
             and not p.name.startswith(".mount-check")]
    for f in sorted(files, key=lambda p: (order.get(p.name, 9), p.relative_to(src_root).as_posix())):
        rel = f.relative_to(src_root).as_posix()
        size = f.stat().st_size
        if size > 2_000_000:
            body = f"<p>{size} bytes; not copied. See <code>{html.escape(str(f))}</code></p>"
        else:
            text = f.read_text(errors="replace")
            if f.suffix == ".jsonl":
                parts = []
                for line in text.splitlines():
                    try:
                        parts.append(json.dumps(json.loads(line), indent=2, ensure_ascii=False))
                    except ValueError:
                        parts.append(line)
                text = "\n\n".join(parts)
            body = f"<pre>{html.escape(text)}</pre>"
        dest = dest_root / (rel.replace("/", "__") + ".html")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page(f"{title}: {rel}", f"<h2>{html.escape(title)} &mdash; {html.escape(rel)}</h2>"
                             f"<p class='small dim'>Copy of <code>{html.escape(str(f))}</code> ({size} bytes)</p>{body}"))
        links.append((rel, dest.relative_to(rel_base).as_posix()))
    return links


def chat_page(out: Path, info: dict, k: int) -> str:
    rows = []
    for c in info["chat"]:
        color = COLORS.get(c["sender"].lower(), "#333")
        heard = ", ".join(c["heard_by"]) or "<span class='dim'>nobody</span>"
        rows.append(f"<tr><td>{c['time_s'] / 60:.1f}</td><td style='color:{color}'><b>{html.escape(c['sender'])}</b></td>"
                    f"<td>{html.escape(c['content'])}</td><td>{heard}</td></tr>")
    body = (f"<h2>Session {k} chat</h2><p class='small'>Proximity chat, hearing radius {HEARING_RADIUS:g}. "
            "Time is minutes since the recording started.</p>"
            "<table><tr><th>min</th><th>From</th><th>Message</th><th>Heard by</th></tr>"
            + ("".join(rows) or "<tr><td colspan=4 class='dim'>No chat messages.</td></tr>") + "</table>")
    (out / "chat.html").write_text(page(f"Session {k} chat", body))
    return "chat.html"


def build_index(runs: Path) -> Path:
    site = runs / "site"
    sections = []
    live = []
    for out in sorted(runs.glob("session_[0-9][0-9]")):
        meta = mp.read_json(out / "meta.json", {}) or {}
        k = int(meta.get("session") or out.name.split("_")[1])
        state = meta.get("state", "?")
        running = state in ("running", "world-started")
        if running and meta.get("spectator_url"):
            live.append((k, meta))
        cells = []
        # Spectator / replays
        if running and meta.get("spectator_url"):
            watch = f"<a href='{html.escape(meta['spectator_url'])}' target='_blank'><b>Watch live</b></a>"
        else:
            watch = "<span class='dim'>world stopped</span>"
        replay = []
        if not running and (out / "recording.clawrec").exists():
            for a, name in AGENTS.items():
                p = replay_port(k, a)
                replay.append(f"<a href='http://localhost:{p}/' target='_blank' style='color:{COLORS[a]}'>"
                              f"Replay with {name}'s messages</a> <span class='small dim'>({p})</span>")
        cells.append(f"<td>{watch}<br>{'<br>'.join(replay)}</td>")
        # Memory
        mem = []
        if not running:
            for a, name in AGENTS.items():
                links = file_pages(out / "agents" / a / "workspace", site / out.name / a, site, f"Session {k} {name}")
                mem.append(f"<b style='color:{COLORS[a]}'>{name} (private)</b><br>" + (
                    "<br>".join(f"<a href='{h}' target='_blank'>{html.escape(l)}</a>" for l, h in links)
                    or "<span class='dim'>none</span>"))
            links = file_pages(out / "shared", site / out.name / "shared", site, f"Session {k} shared")
            mem.append("<b>Shared</b><br>" + ("<br>".join(f"<a href='{h}' target='_blank'>{html.escape(l)}</a>"
                                                          for l, h in links) or "<span class='dim'>none</span>"))
        cells.append("<td class='small'>" + ("<br><br>".join(mem) or "<span class='dim'>after the session</span>") + "</td>")
        # Chat and counts
        stats = "<span class='dim'>after the session</span>"
        if not running and (out / "recording.clawrec").exists():
            try:
                info = analyse(out / "recording.clawrec")
                (site / out.name).mkdir(parents=True, exist_ok=True)
                chat_page(site / out.name, info, k)
                parts = [f"<a href='{out.name}/chat.html' target='_blank'><b>Chat log</b></a>"]
                for name, c in info["counts"].items():
                    color = COLORS[name.lower()]
                    parts.append(f"<span style='color:{color}'>{name}</span>: {c['sent']} sent, {c['heard_by_other']} heard")
                if info["near_fraction"] is not None:
                    parts.append(f"Within {HEARING_RADIUS:g} units of each other: {info['near_fraction'] * 100:.0f}% "
                                 f"of the time ({info['near_minutes']:.0f} min)")
                stats = "<br>".join(parts)
                mp.write_json(out / "stats.json", {k2: v for k2, v in info.items() if k2 != "chat"})
            except Exception as err:  # noqa: BLE001
                stats = f"<span style='color:#cf222e'>analysis failed: {html.escape(repr(err))}</span>"
        cells.append(f"<td class='small'>{stats}</td>")
        color = {"running": "#1a7f37", "done": "#57606a", "failed": "#cf222e", "interrupted": "#cf222e"}.get(state, "#9a6700")
        err = f"<br><span style='color:#cf222e'>{html.escape(str(meta['error']))}</span>" if meta.get("error") else ""
        attach = "".join(f"<br><code>{html.escape(v)}</code>" for v in (meta.get("attach") or {}).values()) if running else ""
        sections.append(
            f"<tr><td><b>{html.escape(meta.get('title', out.name))}</b><br><span style='color:{color}'><b>{html.escape(state)}</b></span>"
            f"<br><span class='small'>{html.escape(meta.get('agent_started') or '')}<br>{html.escape(meta.get('deadline') or '')}</span>"
            f"{err}<span class='small'>{attach}</span></td>{''.join(cells)}"
            f"<td class='small'><code>{html.escape(str(out))}</code></td></tr>")
    live_html = "".join(
        f"<li><a href='{html.escape(m['spectator_url'])}' target='_blank'>{html.escape(m.get('title', ''))}</a> "
        f"(ends {html.escape(m.get('deadline') or '?')} UTC)</li>" for _, m in live) or "<li class='dim'>No world is running.</li>"
    body = (
        "<meta http-equiv='refresh' content='30'>"
        "<h1>Two agents, one island</h1>"
        f"<p><b style='color:{COLORS['eko']}'>Eko (red)</b> and <b style='color:{COLORS['nova']}'>Nova (blue)</b> share Mesa World. "
        f"Proximity chat (hearing radius {HEARING_RADIUS:g}). Each has private memory; both can edit <code>workspace/shared/</code>.</p>"
        f"<p class='small'>Updated {html.escape(mp.iso(mp.utcnow()) or '')} UTC; reloads every 30 s. Replay links work while "
        "the replay servers run: <code>experiments/two-agents/duo.sh replays start</code>. Memory links show files at the end of each session.</p>"
        f"<h2>Live now</h2><ul>{live_html}</ul>"
        "<h2>Sessions</h2><table><tr><th>Session</th><th>Watch / replay</th><th>Memory files</th><th>Chat</th><th>Folder</th></tr>"
        + ("".join(sections) or "<tr><td colspan=5 class='dim'>No sessions yet.</td></tr>") + "</table>")
    site.mkdir(parents=True, exist_ok=True)
    target = site / "index.html"
    tmp = target.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(page("Two agents, one island", body))
    tmp.replace(target)
    if WINDOWS_OUT:
        win = WINDOWS_OUT / ("test-site" if runs.name == "test-runs" else "site")
        try:
            if win.exists():
                shutil.rmtree(win)
            # /mnt/c refuses chmod, so copy file contents only (no permission bits).
            for src in site.rglob("*"):
                dest = win / src.relative_to(site)
                if src.is_dir():
                    dest.mkdir(parents=True, exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest)
        except OSError as err:
            mp.log(f"could not write Windows copy: {err}")
    return target


def replays(cmd: str, runs: Path) -> None:
    logs = runs / "replay-logs"
    logs.mkdir(parents=True, exist_ok=True)
    if cmd == "stop":
        subprocess.run(["pkill", "-f", f"clawblox replay {runs}/"], check=False)
        print("stopped")
        return
    for out in sorted(runs.glob("session_[0-9][0-9]")):
        k = int(out.name.split("_")[1])
        rec = out / "recording.clawrec"
        if not rec.exists():
            continue
        for a in AGENTS:
            p = replay_port(k, a)
            try:
                urllib.request.urlopen(f"http://localhost:{p}/replay/info", timeout=2)
                up = True
            except OSError:
                up = False
            if cmd == "status" or up:
                print(f"{out.name} {a}: port {p} {'up' if up else 'down'}")
                continue
            args = ["clawblox", "replay", str(rec), "--port", str(p), "--world-dir", str(WORLD_DIR)]
            transcript = out / "agents" / a / "session.jsonl"
            if transcript.exists():
                args += ["--agent", str(transcript)]
            subprocess.Popen(args, stdout=open(logs / f"{out.name}-{a}.log", "wb"), stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True)
            for _ in range(60):
                try:
                    urllib.request.urlopen(f"http://localhost:{p}/replay/info", timeout=2)
                    break
                except OSError:
                    time.sleep(1)
            print(f"{out.name} {a}: started on {p}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "test", "index", "replays"])
    ap.add_argument("sub", nargs="?", default="start")
    ap.add_argument("--sessions", type=int, help=f"default: {SESSIONS} for run, 1 for test")
    ap.add_argument("--duration", type=int)
    ap.add_argument("--test", action="store_true", help="index/replays: use test-runs/")
    ap.add_argument("--warn-from", type=int, help="send the end-of-session warning from this session on")
    ap.add_argument("--warn-before", type=int, default=300, help="seconds before the end (default 300)")
    ap.add_argument("--port", type=int, default=PORT, help="world port (tests can use another one)")
    ap.add_argument("--thinking-from", type=int, help="ask for thinking summaries from this session on")
    args = ap.parse_args()
    globals()["PORT"] = args.port
    if args.cmd == "run":
        return schedule(False, args.sessions or SESSIONS, args.duration or SESSION_SECONDS, args.warn_from,
                        args.warn_before, args.thinking_from)
    if args.cmd == "test":
        return schedule(True, args.sessions or 1, args.duration or TEST_SECONDS,
                        args.warn_from, args.warn_before, args.thinking_from)
    runs = runs_dir(args.test)
    if args.cmd == "index":
        print(build_index(runs))
        return 0
    replays(args.sub, runs)
    return 0


if __name__ == "__main__":
    sys.exit(main())

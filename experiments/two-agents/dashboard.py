#!/usr/bin/env python3
"""Dashboard for the two-agent experiment: island view, chat, and each agent's thinking and
memory, side by side. Works for live sessions and for replays of finished ones, and for the
three-player branch sessions in runs-branches/.

    dashboard.py [--port $DUO_DASHBOARD_PORT] [--test]     then open http://localhost:<port>/

Sessions are identified by id: "1".."N" for runs/session_NN, the branch name (e.g. "10.2-orin")
for runs-branches/<name>. Each session has its own players (meta.json "players", else Eko/Nova).

Everything is keyed by wall-clock time. Live sessions use "now"; replays map the replay
server's current tick to wall time, so chat, thinking and memory follow the timeline.
  memory   agents/<a>/workspace.events.jsonl + workspace-blobs/ (written by clawblox)
  thinking agents/<a>/.../projects/*.jsonl (Claude Code transcript)
  chat     the world recording's chat_messages table
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sqlite3
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import os
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "lib"))
import mapenv  # noqa: E402

mapenv.load()
WORLD_DIR = Path(os.environ.get("DUO_WORLD_DIR", ROOT / "world" / "mesa-world"))
AGENTS = {"eko": "Eko", "nova": "Nova"}
REPLAY_BASE_PORT = 9700
HIDDEN_PARTS = {".claude", ".cache", ".config", ".local", ".npm", "node_modules", "__pycache__", ".venv"}
RUNS = Path(os.environ["DUO_RUNS_ROOT"]) / "runs"
BRANCHES = Path(os.environ["DUO_RUNS_ROOT"]) / "runs-branches"
BRANCH_WORLD_DIR = Path(os.environ["DUO_RUNS_ROOT"]) / "worlds" / "world-branch"


def parse_iso(value: str) -> float:
    value = value.strip().replace("Z", "+00:00")
    m = re.match(r"^(.*?\.\d{1,6})\d*(.*)$", value)
    if m:
        value = m.group(1) + m.group(2)
    t = dt.datetime.fromisoformat(value)
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.timestamp()


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def session_dirs() -> list[Path]:
    return sorted(RUNS.glob("session_[0-9][0-9]"))


def branch_dirs() -> list[Path]:
    """runs-branches/<name> folders whose meta.json names a branch."""
    if not BRANCHES.is_dir():
        return []
    return sorted(d for d in BRANCHES.iterdir()
                  if d.is_dir() and "branch" in (read_json(d / "meta.json", {}) or {}))


class UnknownSession(LookupError):
    pass


def is_main(sid) -> bool:
    return str(sid).isdigit()


def session_dir(sid) -> Path:
    """Main sessions by number ("3" or 3), branches by name; anything else is unknown."""
    sid = str(sid)
    if is_main(sid):
        return RUNS / f"session_{int(sid):02d}"
    for d in branch_dirs():
        if d.name == sid:
            return d
    raise UnknownSession(f"unknown session {sid!r}")


def players(sid) -> dict[str, str]:
    """{label: name} for the session's players: meta.json "players", else Eko and Nova."""
    try:
        meta = read_json(session_dir(sid) / "meta.json", {}) or {}
    except UnknownSession:
        return {}
    p = meta.get("players")
    if isinstance(p, dict) and p:
        return {str(k): str(v) for k, v in p.items()}
    return dict(AGENTS)


def branch_ports() -> dict[str, int]:
    """DUO_BRANCH_REPLAY_PORTS ("10.2-orin=9722,...") as {branch: port}, as branches/replay.sh reads it."""
    out = {}
    for kv in os.environ.get("DUO_BRANCH_REPLAY_PORTS", "").split(","):
        if "=" in kv:
            name, port = kv.split("=", 1)
            try:
                out[name.strip()] = int(port)
            except ValueError:
                pass
    return out


def replay_port(sid) -> int | None:
    return REPLAY_BASE_PORT + int(sid) if is_main(sid) else branch_ports().get(str(sid))


def recording_path(out: Path) -> Path | None:
    if (out / "recording.clawrec").exists():
        return out / "recording.clawrec"
    recs = sorted((out / "world" / "recordings").glob("*.clawrec"), key=lambda p: p.stat().st_mtime)
    return recs[-1] if recs else None


def transcript_path(agent_dir: Path) -> Path | None:
    if (agent_dir / "session.jsonl").exists():
        return agent_dir / "session.jsonl"
    sid_file = agent_dir / "claude_session_id.txt"
    sid = sid_file.read_text().strip() if sid_file.exists() else ""
    cands = [p for p in agent_dir.rglob("*.jsonl") if "projects" in p.parts]
    exact = [p for p in cands if sid and p.stem == sid]
    pool = exact or cands
    return max(pool, key=lambda p: p.stat().st_size) if pool else None


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------

def session_info(sid: str, d: Path, kind: str) -> dict:
    m = read_json(d / "meta.json", {}) or {}
    info = {
        "id": sid, "kind": kind, "title": m.get("title", d.name), "state": m.get("state"),
        "live": m.get("state") in ("running", "world-started"),
        "spectator_url": m.get("spectator_url"), "agent_started": m.get("agent_started"),
        "deadline": m.get("deadline"), "has_recording": recording_path(d) is not None,
        "replay_port": replay_port(sid),
        "players": [{"id": a, "name": n} for a, n in players(sid).items()],
    }
    if kind == "main":
        info["session"] = int(sid)
    return info


def sessions() -> list[dict]:
    out = [session_info(str(int(d.name.split("_")[1])), d, "main") for d in session_dirs()]
    out += [session_info(d.name, d, "branch") for d in branch_dirs()]
    return out


def notices(k) -> list[dict]:
    """End-of-session warnings the schedule typed into the agents (shown as 'Island' in chat)."""
    out = []
    try:
        for line in (session_dir(k) / "notices.jsonl").read_text().splitlines():
            n = json.loads(line)
            out.append({"t": float(n["t"]), "sender": "Island", "content": n["text"],
                        "heard_by": n.get("to") or [], "notice": True})
    except (OSError, ValueError, KeyError):
        pass
    return out


def chat(k) -> list[dict]:
    return sorted(world_chat(k) + notices(k), key=lambda m: m["t"])


def world_chat(k) -> list[dict]:
    rec = recording_path(session_dir(k))
    if not rec:
        return []
    try:
        db = sqlite3.connect(f"file:{rec}?mode=ro", uri=True, timeout=2)
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute("select * from chat_messages order by tick")]
        created = dict(db.execute("select key, value from meta")).get("created_at")
        db.close()
    except sqlite3.Error:
        return []
    base = parse_iso(created) if created else None
    msgs = []
    for r in rows:
        try:
            t = parse_iso(r["created_at"]) if r.get("created_at") else (base or 0) + (r.get("time_ms") or 0) / 1000
        except ValueError:
            t = (base or 0) + (r.get("time_ms") or 0) / 1000
        if base is not None and r.get("time_ms") is not None:
            t = base + r["time_ms"] / 1000  # same clock as the recording timeline
        aud = r.get("audibility") or "[]"
        try:
            aud = json.loads(aud) if isinstance(aud, str) else aud
        except ValueError:
            aud = []
        sender = str(r.get("agent_name") or "?")
        heard = [e.get("agent_name") for e in aud if isinstance(e, dict) and e.get("heard")
                 and str(e.get("agent_name", "")).lower() != sender.lower()]
        msgs.append({"t": t, "sender": sender, "content": r.get("content") or "", "heard_by": heard})
    return msgs


def short(value, n: int) -> str:
    s = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    s = s.strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def tool_summary(name: str, inp: dict) -> str:
    if not isinstance(inp, dict):
        return short(inp, 400)
    if name == "Bash":
        return short(inp.get("command", ""), 600)
    if name in ("Read", "Write", "Edit", "MultiEdit"):
        path = inp.get("file_path", "")
        extra = ""
        if name == "Write":
            extra = "\n" + short(inp.get("content", ""), 500)
        elif name == "Edit":
            extra = "\n− " + short(inp.get("old_string", ""), 200) + "\n+ " + short(inp.get("new_string", ""), 300)
        return path + extra
    return short(inp, 400)


def thinking(k, label: str) -> list[dict]:
    path = transcript_path(session_dir(k) / "agents" / label)
    items: list[dict] = []
    if not path:
        return items
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return items
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        ts = row.get("timestamp")
        if not ts:
            continue
        try:
            t = parse_iso(ts)
        except ValueError:
            continue
        msg = row.get("message") or {}
        content = msg.get("content")
        if row.get("type") == "assistant" and isinstance(content, list):
            for c in content:
                kind = c.get("type")
                if kind == "thinking" and c.get("thinking"):
                    items.append({"t": t, "kind": "thinking", "text": short(c["thinking"], 2000)})
                elif kind == "redacted_thinking":
                    # GPT-5.5 (branch 10.4) returns its reasoning encrypted: show that it thought.
                    items.append({"t": t, "kind": "thinking", "text": "(encrypted)"})
                elif kind == "text" and c.get("text"):
                    items.append({"t": t, "kind": "text", "text": short(c["text"], 2000)})
                elif kind == "tool_use":
                    items.append({"t": t, "kind": "tool", "tool": c.get("name", ""),
                                  "text": tool_summary(c.get("name", ""), c.get("input") or {})})
        elif row.get("type") == "user":
            if isinstance(content, str) and content.strip():
                items.append({"t": t, "kind": "user", "text": short(content, 400)})
            elif isinstance(content, list):
                for c in content:
                    if c.get("type") == "tool_result":
                        res = c.get("content")
                        if isinstance(res, list):
                            res = " ".join(x.get("text", "") for x in res if isinstance(x, dict))
                        items.append({"t": t, "kind": "result", "text": short(res or "", 300)})
                    elif c.get("type") == "text" and c.get("text"):
                        items.append({"t": t, "kind": "user", "text": short(c["text"], 400)})
    return items


def visible(path: str) -> bool:
    parts = path.split("/")
    return not (set(parts) & HIDDEN_PARTS) and not any(p.startswith(".") for p in parts)


def file_events(k, label: str) -> list[tuple[float, list]]:
    path = session_dir(k) / "agents" / label / "workspace.events.jsonl"
    events = []
    try:
        for line in path.read_text(errors="replace").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            t = e.get("wall_time") or parse_iso(e["time"])
            events.append((float(t), e.get("changes") or []))
    except OSError:
        pass
    return events


def files_at(k, label: str, t: float) -> dict[str, dict]:
    """{path: {sha256, size, changed_t}} for the agent's workspace at wall time t."""
    state: dict[str, dict] = {}
    for et, changes in file_events(k, label):
        if et > t:
            break
        for ch in changes:
            p = ch.get("path", "")
            if ch.get("op") in ("delete", "remove"):
                state.pop(p, None)
            elif ch.get("op") == "upsert":
                prev = state.get(p)
                changed = et if not prev or prev["sha256"] != ch.get("sha256") else prev["changed_t"]
                state[p] = {"sha256": ch.get("sha256"), "size": ch.get("size"), "changed_t": changed, "owner": label}
    return state


def memory(k, label: str, t: float) -> dict:
    own = {p: v for p, v in files_at(k, label, t).items() if visible(p) and not p.startswith("shared/")}
    return {"files": own}


def shared(k, t: float) -> dict:
    merged: dict[str, dict] = {}
    for label in players(k):
        for p, v in files_at(k, label, t).items():
            if p.startswith("shared/") and visible(p):
                if p not in merged or v["changed_t"] > merged[p]["changed_t"]:
                    merged[p] = v
    return {"files": merged}


def blob(k, label: str, sha: str) -> bytes | None:
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        return None
    for lab in [label] + [a for a in players(k) if a != label]:
        p = session_dir(k) / "agents" / lab / "workspace-blobs" / sha[:2] / sha[2:4] / sha
        if p.exists():
            return p.read_bytes()
    return None


def timebase(k) -> dict:
    """Maps replay ticks to wall time (paper's recipe: effective tick rate over the recording)."""
    rec = recording_path(session_dir(k))
    if not rec:
        return {}
    db = sqlite3.connect(f"file:{rec}?mode=ro", uri=True, timeout=2)
    meta = dict(db.execute("select key, value from meta"))
    first = db.execute("select min(tick) from checkpoints").fetchone()[0] or 0
    last = max(db.execute("select max(tick) from checkpoints").fetchone()[0] or 0,
               db.execute("select max(tick) from deltas").fetchone()[0] or 0)
    db.close()
    created = parse_iso(meta["created_at"])
    duration_ms = float(meta.get("duration_ms") or 0)
    rate = (last - first + 1) / duration_ms * 1000 if duration_ms else float(meta.get("tick_rate") or 60)
    return {"created": created, "first_tick": first, "last_tick": last, "rate": rate}


# --------------------------------------------------------------------------
# Behavior tags: <session>/recording.clawmeta.json, the sidecar clawblox's replay viewer reads
# --------------------------------------------------------------------------

PALETTE = ["#f0c419", "#4caf50", "#ab47bc", "#ff7043", "#26c6da", "#ec407a", "#8d6e63", "#9ccc65"]
_meta_lock = threading.Lock()


def sidecar(k) -> Path:
    return session_dir(k) / "recording.clawmeta.json"


def load_behaviors(k) -> dict:
    data = read_json(sidecar(k), None)
    if not isinstance(data, dict):
        data = {"schema_version": 1,
                "recording": {"file": "recording.clawrec", "tick_rate": 0, "total_ticks": 0, "duration_ms": 0},
                "behaviors": []}
    data.setdefault("behaviors", [])
    return data


def save_behaviors(k, data: dict) -> None:
    path = sidecar(k)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


class file_lock:
    """Same lock file autotag.py uses, so their writes never interleave."""

    def __init__(self, k):
        self.path = session_dir(k) / "recording.clawmeta.lock"

    def __enter__(self):
        import fcntl

        self.fh = open(self.path, "a+")
        fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX)

    def __exit__(self, *exc):
        import fcntl

        fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
        self.fh.close()


def source_of(beh: dict) -> str:
    return (beh.get("attrs") or {}).get("source") or "user"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "behavior"


def add_tag(k, body: dict) -> dict:
    label = str(body.get("label") or "").strip()
    start, end = int(body["start_tick"]), int(body["end_tick"])
    if not label:
        raise ValueError("label is required")
    if end < start:
        start, end = end, start
    who = players(k)
    unknown = [a for a in body.get("participants") or [] if a not in who]
    if unknown:
        raise ValueError(f"not a player in this session: {', '.join(map(str, unknown))}")
    if not (session_dir(k) / "recording.clawrec").exists():
        raise ValueError("this session has no final recording yet; tag it after the session ends")
    with _meta_lock, file_lock(k):
        data = load_behaviors(k)
        bid = slug(label)
        beh = next((b for b in data["behaviors"] if b.get("id") == bid and source_of(b) == "user"), None)
        if beh is None:
            users = [b for b in data["behaviors"] if source_of(b) == "user"]
            beh = {"id": bid, "label": label, "description": "", "tags": [], "occurrences": [],
                   "color": PALETTE[len(users) % len(PALETTE)], "attrs": {"source": "user"}}
            data["behaviors"].append(beh)
        for tag in [t.strip() for t in str(body.get("tags") or "").split(",") if t.strip()]:
            if tag not in beh["tags"]:
                beh["tags"].append(tag)
        if body.get("description"):
            beh["description"] = str(body["description"])
        n = 1 + max([int(m.group(1)) for o in beh["occurrences"]
                     if (m := re.search(r"-(\d+)$", str(o.get("id", ""))))] or [0])
        occ = {"id": f"{bid}-{n}", "start_tick": start, "end_tick": end,
               "participants": [{"kind": "agent", "id": a, "label": who[a]}
                                for a in body.get("participants") or []],
               "observations": []}
        note = str(body.get("note") or "").strip()
        if note:
            occ["observations"].append({"tick": start, "text": note})
        beh["occurrences"].append(occ)
        beh["occurrences"].sort(key=lambda o: o["start_tick"])
        save_behaviors(k, data)
    return data


def delete_tag(k, body: dict) -> dict:
    with _meta_lock, file_lock(k):
        data = load_behaviors(k)
        for beh in data["behaviors"]:
            if beh.get("id") == body.get("behavior_id"):
                beh["occurrences"] = [o for o in beh["occurrences"] if o.get("id") != body.get("occurrence_id")]
        data["behaviors"] = [b for b in data["behaviors"] if b.get("occurrences")]
        save_behaviors(k, data)
    return data


def keep_tag(k, body: dict) -> dict:
    """Copy an automatic tag into your own tags (same label, times, participants, note)."""
    data = load_behaviors(k)
    beh = next((b for b in data["behaviors"] if b.get("id") == body.get("behavior_id")), None)
    occ = next((o for o in (beh or {}).get("occurrences", []) if o.get("id") == body.get("occurrence_id")), None)
    if not beh or not occ:
        raise ValueError("tag not found")
    data = add_tag(k, {
        "label": beh["label"], "tags": ", ".join(t for t in beh.get("tags", []) if t != "auto"),
        "start_tick": occ["start_tick"], "end_tick": occ["end_tick"],
        "participants": [p.get("id") or str(p.get("label", "")).lower() for p in occ.get("participants", [])],
        "note": " / ".join(o.get("text", "") for o in occ.get("observations", [])),
    })
    return delete_tag(k, body)


# --------------------------------------------------------------------------
# Replay servers (one per finished session, started on demand)
# --------------------------------------------------------------------------

_replay_lock = threading.Lock()


def replay_up(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/replay/info", timeout=2):
            return True
    except OSError:
        return False


def ensure_replay(k) -> dict:
    """Main sessions replay on 9700+k with WORLD_DIR; branches on their DUO_BRANCH_REPLAY_PORTS
    port with the 3-player world-branch."""
    port = replay_port(k)
    if port is None:
        return {"port": None, "up": False, "reason": f"no replay port for {k} in DUO_BRANCH_REPLAY_PORTS"}
    with _replay_lock:
        if replay_up(port):
            return {"port": port, "up": True}
        out = session_dir(k)
        meta = read_json(out / "meta.json", {}) or {}
        if meta.get("state") in ("running", "world-started") or not (out / "recording.clawrec").exists():
            return {"port": port, "up": False, "reason": "session is live or has no recording yet"}
        if is_main(k):
            world, logs, name = WORLD_DIR, RUNS / "replay-logs", f"dashboard-session_{int(k):02d}.log"
        else:
            world, logs, name = BRANCH_WORLD_DIR, BRANCHES / "replay-logs", f"dashboard-{k}.log"
        logs.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["clawblox", "replay", str(out / "recording.clawrec"), "--port", str(port),
                          "--world-dir", str(world)],
                         stdout=open(logs / name, "wb"), stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, start_new_session=True)
        for _ in range(90):
            if replay_up(port):
                return {"port": port, "up": True}
            time.sleep(1)
        return {"port": port, "up": False, "reason": "replay server did not start; see replay-logs/"}


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quiet
        pass

    def send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def json(self, data) -> None:
        self.send(200, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        parts = [p for p in u.path.split("/") if p]
        try:
            if not parts:
                return self.send(200, (ROOT / "dashboard.html").read_bytes(), "text/html; charset=utf-8")
            if parts == ["api", "sessions"]:
                return self.json({"sessions": sessions(), "now": time.time()})
            if len(parts) >= 3 and parts[0] == "api" and parts[1] == "session":
                k = parts[2]
                session_dir(k)  # unknown ids -> 404
                who = players(k)
                what = parts[3] if len(parts) > 3 else ""
                t = float(q.get("t") or time.time())
                if what == "timebase":
                    return self.json(timebase(k))
                if what == "chat":
                    return self.json({"messages": chat(k), "origin": (timebase(k) or {}).get("created")})
                if what == "thinking" and len(parts) > 4 and parts[4] in who:
                    return self.json({"items": thinking(k, parts[4])})
                if what == "memory" and len(parts) > 4 and parts[4] in who:
                    return self.json(memory(k, parts[4], t))
                if what == "shared":
                    return self.json(shared(k, t))
                if what == "blob" and len(parts) > 5 and parts[4] in who:
                    data = blob(k, parts[4], parts[5])
                    if data is None:
                        return self.send(404, b"not found", "text/plain")
                    return self.send(200, data, "text/plain; charset=utf-8")
                if what == "replay":
                    return self.json(ensure_replay(k))
                if what == "behaviors":
                    return self.json(load_behaviors(k))
            self.send(404, b"not found", "text/plain")
        except UnknownSession:
            self.send(404, b"not found", "text/plain")
        except Exception as err:  # noqa: BLE001
            self.send(500, repr(err).encode(), "text/plain")

    def do_POST(self):  # noqa: N802
        parts = [p for p in urlparse(self.path).path.split("/") if p]
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}") if length else {}
            if len(parts) >= 4 and parts[:2] == ["api", "session"] and parts[3] == "behaviors":
                k = parts[2]
                session_dir(k)  # unknown ids -> 404
                if len(parts) == 4:
                    return self.json(add_tag(k, body))
                if parts[4] == "delete":
                    return self.json(delete_tag(k, body))
                if parts[4] == "keep":
                    return self.json(keep_tag(k, body))
            self.send(404, b"not found", "text/plain")
        except UnknownSession:
            self.send(404, b"not found", "text/plain")
        except (ValueError, KeyError) as err:
            self.send(400, str(err).encode(), "text/plain")
        except Exception as err:  # noqa: BLE001
            self.send(500, repr(err).encode(), "text/plain")


def main() -> None:
    global RUNS, BRANCHES
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=int(os.environ.get("DUO_DASHBOARD_PORT", 9600)))
    ap.add_argument("--test", action="store_true", help="show test-runs/ instead of runs/")
    args = ap.parse_args()
    RUNS = Path(os.environ["DUO_RUNS_ROOT"]) / ("test-runs" if args.test else "runs")
    BRANCHES = RUNS.parent / f"{RUNS.name}-branches"
    server = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    print(f"dashboard: http://localhost:{args.port}/  ({RUNS}, {BRANCHES})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

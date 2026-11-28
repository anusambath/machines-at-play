#!/usr/bin/env python3
"""Extract readable text from experiment 2: chat logs, distance timelines, agent transcripts.
Run with the repo venv:  "$MAP_PYTHON" analysis/extract.py
Reads $DUO_RUNS_ROOT/runs, writes into data/two-agents/derived/ (see analysis/paths.py)."""
import paths  # repo paths from .env (analysis/paths.py)
import json, math, sqlite3, sys, collections, re
from pathlib import Path
import zstandard

ROOT = paths.RUNS
OUT = paths.OUT
OUT.mkdir(parents=True, exist_ok=True)
D = zstandard.ZstdDecompressor()


def load(blob):
    return json.loads(D.decompress(blob, max_output_size=1 << 30))


def mmss(s):
    s = max(0, s)
    return f"{int(s // 60):02d}:{int(s % 60):02d}"


def recording(sess: Path):
    db = sqlite3.connect(f"file:{sess / 'recording.clawrec'}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    rows = list(db.execute("select tick, time_ms, data from checkpoints order by tick"))
    t0 = rows[0]["time_ms"] if rows else 0
    # distance / positions per 30 s
    timeline = []
    last_bucket = -1
    for r in rows:
        st = load(r["data"])
        t = (r["time_ms"] - t0) / 1000
        b = int(t // 30)
        if b == last_bucket:
            continue
        last_bucket = b
        pos = {str(p.get("name", "")).lower(): p.get("position") for p in st.get("players", []) or []}
        e, n = pos.get("eko"), pos.get("nova")
        d = math.dist(e, n) if e and n else None
        timeline.append((t, e, n, d))
    chat = []
    cols = {c["name"] for c in db.execute("pragma table_info(chat_messages)")}
    if cols:
        for r in db.execute("select * from chat_messages order by tick"):
            row = dict(r)
            aud = row.get("audibility") or "[]"
            try:
                aud = json.loads(aud) if isinstance(aud, str) else aud
            except ValueError:
                aud = []
            sender = str(row.get("agent_name") or "?")
            heard = [a.get("agent_name") for a in aud if isinstance(a, dict) and a.get("heard")
                     and str(a.get("agent_name", "")).lower() != sender.lower()]
            chat.append(((row.get("time_ms") or 0) / 1000 - t0 / 1000 if (row.get("time_ms") or 0) > 1e11 else (row.get("time_ms") or 0) / 1000,
                         sender, bool(heard), row.get("content") or ""))
    return t0, timeline, chat


def transcript(path: Path):
    """Yield (timestamp, kind, text) from a Claude Code session.jsonl."""
    out = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            j = json.loads(line)
        except ValueError:
            continue
        ts = j.get("timestamp", "")
        typ = j.get("type")
        msg = j.get("message") or {}
        content = msg.get("content")
        if typ == "user":
            if isinstance(content, str):
                out.append((ts, "USER", content))
            elif isinstance(content, list):
                for c in content:
                    if c.get("type") == "text":
                        out.append((ts, "USER", c.get("text", "")))
                    elif c.get("type") == "tool_result":
                        cc = c.get("content")
                        if isinstance(cc, list):
                            cc = " ".join(x.get("text", "") for x in cc if isinstance(x, dict))
                        out.append((ts, "RESULT", str(cc)))
        elif typ == "assistant" and isinstance(content, list):
            for c in content:
                t = c.get("type")
                if t == "text":
                    out.append((ts, "SAY", c.get("text", "")))
                elif t == "thinking":
                    out.append((ts, "THINK", c.get("thinking", "")))
                elif t == "tool_use":
                    inp = c.get("input") or {}
                    s = inp.get("command") or inp.get("file_path") or json.dumps(inp)[:300]
                    if c.get("name") in ("Write", "Edit") :
                        s = f"{c.get('name')} {inp.get('file_path')} :: " + (inp.get("new_string") or inp.get("content") or "")[:600]
                    out.append((ts, "TOOL:" + c.get("name", "?"), str(s)))
        elif typ == "system":
            out.append((ts, "SYSTEM", str(j.get("content", ""))[:300]))
    return out


def main():
    summary = {}
    for sess in sorted(ROOT.glob("session_*")):
        k = sess.name[-2:]
        t0, timeline, chat = recording(sess)
        with open(OUT / f"chat_s{k}.md", "w") as f:
            f.write(f"# Session {k} chat (time from recording start)\n\n")
            for t, s, h, c in chat:
                f.write(f"- {mmss(t)} **{s}**{'' if h else ' (unheard)'}: {c}\n")
        with open(OUT / f"distance_s{k}.tsv", "w") as f:
            f.write("t\teko\tnova\tdist\n")
            for t, e, n, d in timeline:
                fe = ",".join(f"{v:.0f}" for v in e) if e else "-"
                fn = ",".join(f"{v:.0f}" for v in n) if n else "-"
                f.write(f"{mmss(t)}\t{fe}\t{fn}\t{'' if d is None else f'{d:.1f}'}\n")
        summary[k] = {"chat": len(chat)}
        for a in ("eko", "nova"):
            p = sess / "agents" / a / "session.jsonl"
            if not p.exists():
                continue
            items = transcript(p)
            kinds = collections.Counter(i[1] for i in items)
            summary[k][a] = dict(kinds)
            with open(OUT / f"transcript_s{k}_{a}.md", "w") as f:
                for ts, kind, text in items:
                    if kind == "RESULT":
                        text = text[:400]
                    f.write(f"[{ts[11:19]}] {kind}: {text}\n")
            # narrative only: thinking + said text + user msgs
            with open(OUT / f"narrative_s{k}_{a}.md", "w") as f:
                for ts, kind, text in items:
                    if kind in ("SAY", "THINK", "USER"):
                        f.write(f"[{ts[11:19]}] {kind}: {text}\n\n")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


main()

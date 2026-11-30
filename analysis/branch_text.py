#!/usr/bin/env python3
"""Timed text for the branch sessions 10.2-10.4, in the same formats as the main-session extracts.
Run with the repo venv:  "$MAP_PYTHON" analysis/branch_text.py
Reads $DUO_RUNS_ROOT/runs-branches/<branch> (see analysis/paths.py) and writes into data/two-agents/derived/:
  chat_10.N.md             '- mm:ss **Name**[ (unheard)]: text', time from recording start (like chat_sNN.md)
  think_10.N_<agent>.md    '### MMM.M min' thinking blocks and '> SAID (m.m): ...' lines, minutes from the
                           agent's transcript start (like think_sNN_<agent>.md). An agent whose thinking is
                           only redacted_thinking blocks gets a first line saying so.
Run tools/scrub.py on the written files afterwards."""
import paths  # repo paths from .env (analysis/paths.py)
import json, sqlite3
from datetime import datetime

BRANCHES = ["10.2-orin", "10.3-sable", "10.4-sable-gpt"]


def mmss(s):
    s = max(0, s)
    return f"{int(s // 60):02d}:{int(s % 60):02d}"


def chat(rec):
    db = sqlite3.connect(f"file:{rec}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    out = []
    for r in db.execute("select time_ms, agent_name, content, audibility from chat_messages order by tick"):
        sender = str(r["agent_name"] or "?")
        try:
            aud = json.loads(r["audibility"] or "[]")
        except ValueError:
            aud = []
        heard = [a for a in aud if isinstance(a, dict) and a.get("heard")
                 and str(a.get("agent_name", "")).lower() != sender.lower()]
        out.append(f"- {mmss((r['time_ms'] or 0) / 1000)} **{sender}**{'' if heard else ' (unheard)'}: {r['content'] or ''}\n")
    db.close()
    return out


def thinking(path):
    t0 = None
    lines, redacted, n = [], 0, 0
    for line in path.read_text(errors="replace").splitlines():
        try:
            j = json.loads(line)
        except ValueError:
            continue
        ts = j.get("timestamp")
        if not ts:
            continue
        t = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp(); t0 = t0 or t
        c = (j.get("message") or {}).get("content")
        if j.get("type") != "assistant" or not isinstance(c, list):
            continue
        for b in c:
            if b.get("type") == "thinking" and (b.get("thinking") or "").strip():
                n += 1
                lines.append(f"### {(t - t0) / 60:05.1f} min\n{b['thinking'].strip()}\n")
            elif b.get("type") == "redacted_thinking":
                redacted += 1
            elif b.get("type") == "text" and b.get("text", "").strip():
                lines.append(f"> SAID ({(t - t0) / 60:.1f}): {b['text'].strip()[:300]}\n")
    if not n and redacted:
        lines.insert(0, f"(thinking encrypted: {redacted} blocks; only spoken text below)\n")
    return lines


def main():
    for b in BRANCHES:
        d = paths.BRANCHES / b
        n = b.split("-")[0]
        meta = json.loads((d / "meta.json").read_text())
        with open(paths.OUT / f"chat_{n}.md", "w") as f:
            f.write(f"# Branch {n} chat (time from recording start)\n\n")
            f.writelines(chat(d / "recording.clawrec"))
        for label in meta["players"]:
            (paths.OUT / f"think_{n}_{label}.md").write_text("\n".join(thinking(d / "agents" / label / "session.jsonl")))
            print("wrote", paths.OUT / f"think_{n}_{label}.md")
        print("wrote", paths.OUT / f"chat_{n}.md")


main()

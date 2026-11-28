#!/usr/bin/env python3
"""Check a finished (or running) session dir against the smoke-test criteria.

Checks: Opus 4.7 on Bedrock, sandbox on, paper prompt filled, 3 memory files present,
agent joined and sent actions, no trust-prompt stall, auto-memory off, archive complete.

Usage: check_run.py <session dir>   (default: newest runs/smoke/* dir)
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mpcommon as mp  # noqa: E402


def transcript_info(path: Path) -> dict:
    info = {"models": set(), "first_assistant": None, "assistant_rows": 0, "errors": 0}
    if not path.exists():
        return info
    for line in path.read_text(errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        msg = row.get("message") or {}
        if row.get("type") == "assistant":
            info["assistant_rows"] += 1
            if msg.get("model"):
                info["models"].add(msg["model"])
            if info["first_assistant"] is None and row.get("timestamp"):
                info["first_assistant"] = row["timestamp"]
        if row.get("isApiErrorMessage") or row.get("type") == "system" and row.get("level") == "error":
            info["errors"] += 1
    return info


def main() -> int:
    if len(sys.argv) > 1:
        run = Path(sys.argv[1]).resolve()
    else:
        cands = sorted((mp.RUNS / "smoke").glob("*/meta.json"), key=lambda p: p.stat().st_mtime)
        if not cands:
            print("no smoke runs found")
            return 2
        run = cands[-1].parent
    meta = mp.read_json(run / "meta.json", {}) or {}
    agent = run / "agent"
    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))

    print(f"run: {run}\nstate: {meta.get('state')}  model: {meta.get('model')}  "
          f"claude: {meta.get('claude_code_version')}  clawblox: {meta.get('clawblox_cli_version')}")

    start_sh = (agent / "runtime" / "start.sh").read_text() if (agent / "runtime" / "start.sh").exists() else ""
    check("sandbox on (bwrap in start.sh)", "bwrap" in start_sh)
    check("model passed to Claude Code", f"'{meta.get('model')}'" in start_sh or str(meta.get("model")) in start_sh,
          str(meta.get("model")))
    check("Bedrock env, no AWS secrets in start.sh",
          "AWS_SECRET_ACCESS_KEY" not in start_sh and "AWS_SESSION_TOKEN" not in start_sh)

    transcript = run / "session.jsonl"
    if not transcript.exists():
        found = [p for p in agent.rglob("*.jsonl") if "projects" in p.parts]
        transcript = max(found, key=lambda p: p.stat().st_mtime) if found else transcript
    info = transcript_info(transcript)
    models = sorted(info["models"])
    check("transcript shows Opus 4.7", any("opus-4-7" in m or "opus-4.7" in m for m in models), str(models))
    check("assistant replied", info["assistant_rows"] > 0, f"{info['assistant_rows']} assistant rows")

    prompt = (agent / "runtime" / "system_prompt.md").read_text() if (agent / "runtime" / "system_prompt.md").exists() else ""
    template_head = mp.TEMPLATE.read_text().splitlines()[0]
    check("paper system prompt filled", prompt.startswith(template_head) and "${" not in prompt
          and f"Your name is {meta.get('name')}." in prompt)

    ws = run / "workspace" if (run / "workspace").exists() else agent / "workspace"
    check("3 memory files in workspace", all((ws / f).exists() for f in mp.MEMORY_FILES), str(ws))

    rec = run / "recording.clawrec"
    if not rec.exists():
        recs = sorted((run / "world" / "recordings").glob("*.clawrec"))
        rec = recs[-1] if recs else rec
    n_inputs, first_input = 0, None
    if rec.exists():
        db = sqlite3.connect(f"file:{rec}?mode=ro", uri=True)
        n_inputs = db.execute("select count(*) from inputs").fetchone()[0]
        row = db.execute("select min(time_ms) from inputs").fetchone()
        first_input = row[0] if row else None
        created = mp.parse_iso(dict(db.execute("select key, value from meta"))["created_at"])
    check("agent joined and acted (inputs recorded)", n_inputs > 0, f"{n_inputs} inputs")

    if meta.get("agent_started") and info["first_assistant"]:
        lag = (mp.parse_iso(info["first_assistant"]) - mp.parse_iso(meta["agent_started"])).total_seconds()
        check("no trust-prompt stall (first reply < 120 s)", lag < 120, f"{lag:.0f} s")
    else:
        check("no trust-prompt stall (first reply < 120 s)", False, "no timestamps")
    if first_input is not None and meta.get("agent_started"):
        lag = (created.timestamp() + first_input / 1000) - mp.parse_iso(meta["agent_started"]).timestamp()
        print(f"       first world action {lag:.0f} s after agent start")
    trust_events = [e for e in meta.get("events", []) if e.get("event") == "trust-prompt-accepted"]
    print(f"       trust prompts auto-accepted: {len(trust_events)}")

    memory_dirs = [p for p in agent.rglob("memory") if p.is_dir() and "projects" in p.parts and any(p.iterdir())]
    check("Claude auto-memory unused", not memory_dirs, ", ".join(map(str, memory_dirs)))
    if meta.get("state") in ("done", "failed", "interrupted"):
        check("archive complete", not meta.get("archive_missing"), str(meta.get("archive_missing") or ""))
    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())

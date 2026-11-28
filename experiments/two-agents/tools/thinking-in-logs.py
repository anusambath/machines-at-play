#!/usr/bin/env python3
"""Look for thinking text in the agents' terminal logs (what Claude Code drew on screen)."""
import os
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402
mapenv.load()
runs = Path(os.environ["DUO_RUNS_ROOT"]) / "runs"
ansi = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[\]P^_][^\x07\x1b]*(\x07|\x1b\\)|\x1b[@-Z\\-_]")
for s in sorted(runs.glob("session_0[1-9]")):
    for a in ("eko", "nova"):
        logs = list((s / "agents" / a).rglob("agent.log"))
        if not logs:
            print(f"{s.name} {a}: no agent.log")
            continue
        text = ansi.sub("", logs[0].read_text(errors="replace"))
        markers = {k: len(re.findall(p, text)) for k, p in {
            "'Thinking' indicator": r"(?i)\bthinking\b",
            "'∴ Thought' / 'Thought for' lines": r"∴|Thought for \d",
            "ctrl+o to show thinking": r"(?i)ctrl\+o",
        }.items()}
        sample = re.search(r"(?i)(∴[^\n]{0,160}|thought for[^\n]{0,160})", text)
        print(f"{s.name} {a}: {logs[0].stat().st_size // 1024} KB; " + ", ".join(f"{k}: {v}" for k, v in markers.items()))
        if sample:
            print("    e.g.", sample.group(0)[:180])

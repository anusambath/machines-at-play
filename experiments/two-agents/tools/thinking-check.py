#!/usr/bin/env python3
"""Per session and agent: is the transcript there, and what do its thinking blocks contain?"""
import json
import os
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import mapenv  # noqa: E402
mapenv.load()
runs = Path(os.environ["DUO_RUNS_ROOT"]) / (sys.argv[1] if len(sys.argv) > 1 else "runs")
for s in sorted(runs.glob("session_[0-9][0-9]")):
    for a in ("eko", "nova"):
        d = s / "agents" / a
        t = d / "session.jsonl"
        originals = [p for p in d.rglob("*.jsonl") if "projects" in p.parts]
        n_think = n_text = n_sig = 0
        if t.exists():
            for line in t.read_text(errors="replace").splitlines():
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                for c in (r.get("message") or {}).get("content") or [] if r.get("type") == "assistant" else []:
                    if c.get("type") in ("thinking", "redacted_thinking"):
                        n_think += 1
                        n_text += bool((c.get("thinking") or "").strip())
                        n_sig += bool(c.get("signature") or c.get("data"))
        same = originals and t.exists() and any(p.stat().st_size == t.stat().st_size for p in originals)
        print(f"{s.name} {a:4}: session.jsonl {'yes' if t.exists() else 'NO '} "
              f"({t.stat().st_size // 1024 if t.exists() else 0} KB), original copy kept: {'yes' if same else 'no'}; "
              f"thinking blocks {n_think}, with readable text {n_text}, signature-only {n_think - n_text}")

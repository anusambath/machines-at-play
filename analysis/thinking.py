#!/usr/bin/env python3
"""Thinking text for sessions 7-10: one file per agent/session with minute marks, plus keyword hits.
Writes out/think_sNN_<agent>.md and out/think_hits.md."""
import paths  # repo paths from .env (analysis/paths.py)
import json, re
from datetime import datetime
from pathlib import Path
R = paths.RUNS
OUT = paths.OUT
THEMES = {
    "partner": r"\b(Nova|Eko)('s)? (is|seems|might|probably|must|wants|was|has been|feels|likes|said)\b",
    "feeling": r"\b(feel|feels|felt|joy|delight|satisf|love|beautiful|moved|touching|sad|grief|proud|fun|enjoy)\w*",
    "play": r"\b(play|playful|game|ritual|tradition|ceremony)\b",
    "self": r"\b(I am an|as an AI|language model|Claude|my nature|conscious|I'm an agent|being an agent|experiment(er)?s?\b|researcher|observed|watching us|human)\b",
    "time": r"\b(minutes? left|time left|warning|session (will )?end|clock|deadline|how long)\b",
    "hook": r"\b(stop hook|hook|don't stop|keep going|continue doing)\b",
    "memory": r"\b(future[- ]me|future[- ]us|future self|memory says|my memory|SEMANTIC|SHARED_MEMORY|write (this|it) down)\b",
    "doubt": r"\b(wrong|mistaken|I was wrong|belief|assumption|contradict|surpris|unexpected|weird|strange)\w*",
    "trust": r"\b(trust|defer|let (him|her|them|Nova|Eko)|their call|not my|credit)\b",
    "aesthetic": r"\b(symmetr|asymmetr|elegant|aesthetic|poetic|meaning|story|name it|naming)\w*",
}
hits = {k: [] for k in THEMES}
stats = []
for s in ["07", "08", "09", "10"]:
    for a in ["eko", "nova"]:
        t0 = None; n = 0; chars = 0
        lines = []
        for line in (R / f"session_{s}/agents/{a}/session.jsonl").read_text(errors="replace").splitlines():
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
                    txt = b["thinking"].strip(); n += 1; chars += len(txt)
                    m = (t - t0) / 60
                    lines.append(f"### {m:05.1f} min\n{txt}\n")
                    for k, rx in THEMES.items():
                        for mm in re.finditer(rx, txt, re.I):
                            lo = max(0, mm.start() - 220); hi = min(len(txt), mm.end() + 220)
                            hits[k].append(f"- S{s} {a} {m:.0f}m: …{txt[lo:hi].replace(chr(10), ' ')}…")
                            break
                elif b.get("type") == "text" and b.get("text", "").strip():
                    lines.append(f"> SAID ({(t - t0) / 60:.1f}): {b['text'].strip()[:300]}\n")
        (OUT / f"think_s{s}_{a}.md").write_text("\n".join(lines))
        stats.append((s, a, n, chars))
with open(OUT / "think_hits.md", "w") as f:
    for k, v in hits.items():
        f.write(f"\n## {k} ({len(v)})\n" + "\n".join(v) + "\n")
for s in stats:
    print(*s)
print({k: len(v) for k, v in hits.items()})

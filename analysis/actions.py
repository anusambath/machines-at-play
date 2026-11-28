#!/usr/bin/env python3
"""Count world actions per agent/session straight from session.jsonl (multi-line commands included).
Also: Jump->Throw pairs inside one command, first file reads, use of `date`, helper scripts."""
import paths  # repo paths from .env (analysis/paths.py)
import json, re, collections
from pathlib import Path
R = paths.RUNS
TYPE = re.compile(r'"type"\s*:\s*"(MoveTo|Jump|Stop|Pickup|Place|Throw)"')
for s in ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]:
    for a in ["eko", "nova"]:
        c = collections.Counter(); jt = 0; chat = 0; first_reads = []; dates = 0; writes_tmp = set()
        for line in (R / f"session_{s}/agents/{a}/session.jsonl").read_text(errors="replace").splitlines():
            try:
                j = json.loads(line)
            except ValueError:
                continue
            if j.get("type") != "assistant":
                continue
            for b in (j.get("message") or {}).get("content") or []:
                if b.get("type") != "tool_use":
                    continue
                inp = b.get("input") or {}
                cmd = inp.get("command") or ""
                if b.get("name") == "Read" and len(first_reads) < 6:
                    first_reads.append(Path(inp.get("file_path", "")).name)
                if b.get("name") == "Write":
                    writes_tmp.add(inp.get("file_path"))
                t = TYPE.findall(cmd)
                c.update(t)
                jt += sum(1 for i in range(len(t) - 1) if t[i] == "Jump" and t[i + 1] == "Throw")
                if "/chat" in cmd and "messages" not in cmd.split("/chat")[1][:10]:
                    chat += 1
                if re.search(r"\bdate\b", cmd):
                    dates += 1
        print(f"{s} {a} {dict(c)} jump->throw={jt} chat_posts={chat} date_calls={dates} first_reads={first_reads} writes={sorted(w for w in writes_tmp if w)}")

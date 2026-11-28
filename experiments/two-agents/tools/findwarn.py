#!/usr/bin/env python3
"""Show transcript rows that mention the warning, and the agent's next text after it."""
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
hit = None
for i, r in enumerate(rows):
    blob = json.dumps(r, ensure_ascii=False)
    if "Island notice" in blob and "system_prompt" not in blob and "appendSystemPrompt" not in blob:
        where = blob.find("Island notice")
        print(f"row {i} type={r.get('type')} sub={r.get('subtype') or (r.get('attachment') or {}).get('type')} ts={r.get('timestamp')}")
        print("   ", blob[max(0, where - 160): where + 80].replace("\\n", " "))
        if hit is None and r.get("type") in ("user", "attachment", "queue-operation"):
            hit = i
if hit is not None:
    for r in rows[hit + 1:]:
        if r.get("type") == "assistant":
            for p in (r.get("message") or {}).get("content") or []:
                if p.get("type") == "text":
                    print("NEXT TEXT:", r.get("timestamp"), p["text"][:400].replace("\n", " "))
                    raise SystemExit
print("no assistant text after it")

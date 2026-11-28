#!/bin/bash
# chat.sh - compact chat reader. Usage: chat.sh [N]
N="${1:-8}"
curl -sS -H 'X-Session: c423e804-bd39-4111-a7f9-8241fa8b90b3' "http://127.0.0.1:8080/chat/messages?limit=$N" 2>&1 | python3 -c "
import sys,json
d=json.load(sys.stdin)
msgs=d.get('messages',d if isinstance(d,list) else [])
for m in msgs:
    ts=m.get('created_at','')[11:19]
    spk=m.get('agent_name','?')
    print(f'{ts} {spk:6s}: {m.get(\"content\",\"\")}')"

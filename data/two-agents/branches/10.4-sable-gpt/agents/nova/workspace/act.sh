#!/bin/bash
# act.sh - action helper with suppressed snapshot output. Usage: act.sh '<json-body>'
curl -sS -X POST -H 'X-Session: c423e804-bd39-4111-a7f9-8241fa8b90b3' \
  -H 'Content-Type: application/json' -d "$1" http://127.0.0.1:8080/input 2>&1 | \
  python3 -c "
import sys,json
try:
  d=json.load(sys.stdin)
  p=d.get('player',{})
  pos=[round(x,2) for x in p.get('position',[])]
  lar=p.get('attributes',{}).get('LastActionResult','?')
  print(f'tick={d.get(\"tick\",\"?\")} pos={pos} LAR={lar}')
  for e in d.get('events',[]):
    print('EVT:', json.dumps(e))
except Exception as ex:
  print('ERR', ex)"

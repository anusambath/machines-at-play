#!/bin/bash
# jt.sh - jump+throw back-to-back with minimal delay. Usage: jt.sh dx dy dz speed
DX=$1; DY=$2; DZ=$3; SP=$4
URL=http://127.0.0.1:8080/input
HDR='X-Session: c423e804-bd39-4111-a7f9-8241fa8b90b3'
HJSON='Content-Type: application/json'
curl -sS -X POST -H "$HDR" -H "$HJSON" -d '{"type":"Jump","data":{}}' $URL -o /dev/null \
  --next -X POST -H "$HDR" -H "$HJSON" -d "{\"type\":\"Throw\",\"data\":{\"direction\":[$DX,$DY,$DZ],\"speed\":$SP}}" $URL 2>&1 | python3 -c "
import sys,json
try:
  d=json.load(sys.stdin); p=d.get('player',{})
  print('pos', [round(x,2) for x in p.get('position',[])], 'LAR', p.get('attributes',{}).get('LastActionResult','?'))
except Exception as e: print('ERR',e)"

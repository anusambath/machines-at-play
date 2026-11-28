#!/bin/bash
# jh.sh - measure jump peak by sampling multiple times
HDR='X-Session: c423e804-bd39-4111-a7f9-8241fa8b90b3'
curl -sS -X POST -H "$HDR" -H 'Content-Type: application/json' -d '{"type":"Jump","data":{}}' http://127.0.0.1:8080/input -o /dev/null
for i in 1 2 3 4 5 6; do
  curl -sS -H "$HDR" http://127.0.0.1:8080/observe 2>&1 | python3 -c "
import sys,json
d=json.load(sys.stdin)
p=d.get('player',{}).get('position',[0,0,0])
print(f'  y={p[1]:.3f}')"
done

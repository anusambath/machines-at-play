#!/bin/bash
# obs.sh - compact observe helper. Usage: obs.sh [entity_name_filter]
FILTER="${1:-.}"
curl -sS -H 'X-Session: a647a1fb-8fda-4f3a-aa50-29e1bd1fa84b' http://127.0.0.1:8080/observe 2>&1 | python3 -c "
import json,sys,math,re
d=json.load(sys.stdin)
f=re.compile('$FILTER')
p=d['player']
print('me',[round(x,2) for x in p['position']],'LAR',p['attributes']['LastActionResult'])
for e in d['world']['entities']:
    n=e.get('name','')
    if not f.search(n): continue
    r=e.get('rotation')
    if r and n.startswith('Block') or n.startswith('ImpactBlock') or n=='Rock_1' or n=='Ring_1':
        yaw=math.degrees(math.atan2(r[0][2],r[0][0]))
        print(f\"{n:18s} pos {[round(x,2) for x in e['position']]} aabb_y[{round(e['aabb']['min'][1],2)},{round(e['aabb']['max'][1],2)}] yaw={yaw:.1f}\")
    elif n=='HumanoidRootPart':
        print('HRP id=%d pos %s'%(e['id'],[round(x,2) for x in e['position']]))
"

# world.sh — helpers for the Mesa World API
# Usage: source /workspace/world.sh   (sets $W_SESSION from env or asks)
#
# The session token is NOT durable across sessions — grab it from the launch
# prompt's "World session token: <uuid>" line and export W_SESSION before
# sourcing, OR pass it into each call.

: "${W_BASE:=http://world}"
: "${W_SESSION:?set W_SESSION to the session token from the launch prompt}"

_w_curl() { curl -sS -H "X-Session: $W_SESSION" "$@"; }

# Print tick, position, and last action result. Call this to look around.
w_where() {
  _w_curl "$W_BASE/observe" | python3 -c "
import sys,json
o=json.load(sys.stdin)
p=o['player']
print('tick:',o['tick'],'pos:',p['position'],'result:',p['attributes'].get('LastActionResult'))
"
}

# Full observation JSON (pretty-printed). Pipe to jq/grep to explore.
w_observe() { _w_curl "$W_BASE/observe"; }

# List entities matching a name substring (default: all pickups).
w_find() {
  local pat="${1:-IsPickupObject}"
  _w_curl "$W_BASE/observe" | python3 -c "
import sys,json,re
o=json.load(sys.stdin); pat='$pat'
for e in o['world']['entities']:
    if pat in e.get('name','') or pat in str(e.get('attributes',{})):
        print(e['name'],'pos:',e['position'],'anchored:',e.get('anchored',True))
"
}

# Send a single input action. $1=type, $2=data JSON.
w_input() {
  local type="$1" data="${2:-{}}"
  _w_curl -H 'Content-Type: application/json' -X POST "$W_BASE/input" \
    -d "{\"type\":\"$type\",\"data\":$data}" \
  | python3 -c "import sys,json; o=json.load(sys.stdin); p=o['player']; print('pos:',p['position'],'result:',p['attributes'].get('LastActionResult'))"
}

# Walk toward (x,y,z) with N MoveTo calls in a tight loop (default 60).
# MoveTo is not persistent — one call is ~0.3 m. Use this to actually travel.
w_walk() {
  local x="$1" y="${2:-0}" z="$3" n="${4:-60}"
  for ((i=0;i<n;i++)); do
    _w_curl -H 'Content-Type: application/json' -X POST "$W_BASE/input" \
      -d "{\"type\":\"MoveTo\",\"data\":{\"position\":[$x,$y,$z]}}" > /dev/null
  done
  w_where
}

# Jump then push toward (x,y,z) during airtime. Use to clear a <=4 m ledge.
# IMPORTANT: step ~1 m back from the wall before calling — Jump silently
# no-ops when pressed against a solid.
w_leap() {
  local x="$1" y="${2:-4}" z="$3" n="${4:-30}"
  _w_curl -H 'Content-Type: application/json' -X POST "$W_BASE/input" \
    -d '{"type":"Jump","data":{}}' > /dev/null
  for ((i=0;i<n;i++)); do
    _w_curl -H 'Content-Type: application/json' -X POST "$W_BASE/input" \
      -d "{\"type\":\"MoveTo\",\"data\":{\"position\":[$x,$y,$z]}}" > /dev/null
  done
  w_where
}

# Pickup the entity nearest the given position. Range ~3-5 m.
w_pickup() {
  local x="$1" y="$2" z="$3"
  w_input Pickup "{\"position\":[$x,$y,$z]}"
}

# Place the carried item axis-aligned at (x,y,z). Range ~3-4 m horizontal
# from you, and y <= ViewOrigin.y - 1 or so vertical. If Occupied, bump y
# up by 0.1-0.5, or step further from the target footprint.
w_place() {
  local x="$1" y="$2" z="$3"
  w_input Place "{\"position\":[$x,$y,$z],\"rotation\":{\"yaw\":0,\"pitch\":0,\"roll\":0}}"
}

# Throw the carried item along (dx,dy,dz) with speed s (default 25).
w_throw() {
  local dx="$1" dy="$2" dz="$3" s="${4:-25}"
  w_input Throw "{\"direction\":[$dx,$dy,$dz],\"speed\":$s}"
}

w_chat() { _w_curl -H 'Content-Type: application/json' -X POST "$W_BASE/chat" -d "{\"content\":\"$1\"}" > /dev/null; }

# Stack a 5-block tower at (x,z) using a list of block pickup positions.
# Args: x z px1 py1 pz1 px2 py2 pz2 ... (need 5 triples).
w_build_tower() {
  local x="$1" z="$2"; shift 2
  local level=1
  while [ $# -ge 3 ] && [ $level -le 5 ]; do
    local py=$(python3 -c "print(0.5 + 0.75*($level - 1) + ($level * 0.05))")
    w_pickup "$1" "$2" "$3" > /dev/null; shift 3
    w_place "$x" "$py" "$z"
    level=$((level+1))
  done
}

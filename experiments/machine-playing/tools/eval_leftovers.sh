#!/usr/bin/env bash
# Report any leftover experiment processes, tmux servers or open ports.
echo "== processes"
ps -eo pid,args | grep -E 'run_schedule|run_session|clawblox run|bwrap|/claude|tmux' | grep -v -E 'grep|eval_leftovers' || echo none
echo "== tmux dirs"; ls -A /tmp/cbx 2>/dev/null || echo none
echo "== ports"; ss -ltn | grep -E ':(8080|8081)\b' || echo "8080/8081 free"
source "$(dirname "${BASH_SOURCE[0]}")/../../../lib/env.sh"
echo "== git"; git -C "$MAP_REPO" status --short | head

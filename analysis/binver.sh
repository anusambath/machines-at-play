#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Was the clawblox engine changed between session 6 (06:25 UTC) and session 7 (17:52 UTC)?
B=$(command -v clawblox || ls ~/.local/bin/clawblox ~/.cargo/bin/clawblox 2>/dev/null | head -1)
echo "binary: $B"
ls -la --time-style=full-iso "$(readlink -f "$B")"
timeout 5 "$B" --version 2>&1 | head -2
R=$RUNS
for s in 06 07; do
  echo "== s$s world.log head"
  head -5 $R/session_$s/world/logs/world.log | cut -c1-200
  grep -m2 -i 'compat\|physics' $R/session_$s/world/logs/world.log | cut -c1-200
done
grep -n 'clawblox' $DUO_HOME/bin/clawblox-run | head -5

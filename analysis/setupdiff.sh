#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# What changed in the setup between session 6 and session 7+?
R=$RUNS
diff <(python3 -m json.tool $R/session_06/meta.json) <(python3 -m json.tool $R/session_07/meta.json)
echo "--- s10 vs s07"
diff <(python3 -m json.tool $R/session_07/meta.json) <(python3 -m json.tool $R/session_10/meta.json)
echo "--- schedule log"
cat $R/schedule-20261127T175205Z.log
echo "--- world dirs"
ls -la $R/session_06/world $R/session_07/world 2>/dev/null | head -30
diff -rq $R/session_06/world $R/session_07/world 2>/dev/null | head
echo "--- clawblox version"; clawblox --version 2>/dev/null; ~/.local/bin/clawblox --version 2>/dev/null
echo "--- system prompt diff s06 vs s07 (eko)"
diff $R/session_06/agents/eko/system_prompt.md $R/session_07/agents/eko/system_prompt.md

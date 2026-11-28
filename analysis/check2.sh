#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Does /observe/image fail in experiment 1 too? Where does the "Path is not in" error come from?
M="$MP_RUNS"
echo "exp1 transcripts mentioning observe/image:"; grep -rl 'observe/image' $M --include=session.jsonl 2>/dev/null | wc -l
echo "exp1 transcripts with Path-is-not-in error:"; grep -rl 'Path is not in' $M --include=session.jsonl 2>/dev/null | wc -l
echo "exp1 transcripts with image result:"; grep -rl '"type":"image"' $M --include=session.jsonl 2>/dev/null | wc -l
T="$DUO_RUNS_ROOT"
echo "exp2 Path-is-not-in:"; grep -rl 'Path is not in' $T/runs --include=session.jsonl | wc -l
grep -rn 'Path is not in' $T/runs/session_01/agents/eko/runtime/ $DUO_HOME/lib 2>/dev/null | head -3
grep -rn 'observe/image\|allow.*path\|api_paths' $T/runs/session_01/agents/eko/runtime/*.json $T/runs/session_01/agents/eko/runtime/start.sh 2>/dev/null | head -5
which clawblox; grep -rl 'Path is not in' $(dirname $(readlink -f $(which clawblox)))/.. 2>/dev/null | head -3

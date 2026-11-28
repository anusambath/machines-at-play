#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
R=$RUNS
for s in 01 02 03 04 05 06; do
  for a in eko nova; do
    d=$R/session_$s/agents/$a
    echo "== $s $a"
    ls -la $d/session/ 2>/dev/null | tail -n +4
    wc -l $d/session.jsonl
    echo "recovery:"; tail -5 $d/runtime/recovery.log 2>/dev/null
    ls $d/sandbox-home/.claude/projects/*/ 2>/dev/null | head
  done
done
grep -o '"type": *"[A-Za-z]*"' $R/session_06/agents/eko/session.jsonl | sort | uniq -c | head -20

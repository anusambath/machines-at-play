#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Memory file sizes at end of each session, SOUL.md changes, and shared-file edit counts by agent.
R=$RUNS
M=$(find $DUO_HOME/materials -name SOUL.md | head -1)
echo "materials SOUL: $M"
for s in 01 02 03 04 05 06; do
  for a in eko nova; do
    w=$R/session_$s/agents/$a/workspace
    printf "%s %-4s sem=%6s epi_jsonl=%6s epi_lines=%4s soul_changed=%s\n" $s $a \
      $(stat -c %s $w/SEMANTIC_MEMORY.md) $(stat -c %s $w/EPISODIC_MEMORY.jsonl) $(wc -l < $w/EPISODIC_MEMORY.jsonl) \
      $(cmp -s $w/SOUL.md $M && echo no || echo YES)
  done
  printf "%s shared=%s\n" $s $(stat -c %s $R/session_$s/shared/SHARED_MEMORY.md 2>/dev/null)
done
echo "--- workspace events touching shared, per agent and session"
for s in 01 02 03 04 05 06; do
  for a in eko nova; do
    printf "%s %s shared_events=%s\n" $s $a $(grep -c 'shared/' $R/session_$s/agents/$a/workspace.events.jsonl 2>/dev/null)
  done
done
head -c 600 $R/session_01/agents/eko/workspace.events.jsonl; echo
echo "--- Eko extra files"; ls -la $R/session_06/agents/eko/workspace/.bashrc $R/session_06/agents/eko/workspace/.mcp.json

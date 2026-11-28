#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# What the newcomers wrote into their own memory, and what the veterans wrote about them.
B=$BRANCHES
for x in 10.2-orin:orin:Orin 10.3-sable:sable:Sable 10.4-sable-gpt:sable:Sable; do
  IFS=: read -r b a n <<<"$x"
  w=$B/$b/agents/$a/workspace
  echo "=== $b $n: semantic $(wc -c <"$w/SEMANTIC_MEMORY.md") B, episodic jsonl $(wc -l <"$w/EPISODIC_MEMORY.jsonl" 2>/dev/null || echo 0) lines"
  echo "  mentions in own memory: Eko=$(cat "$w"/*.md "$w"/*.jsonl 2>/dev/null | grep -o 'Eko' | wc -l) Nova=$(cat "$w"/*.md "$w"/*.jsonl 2>/dev/null | grep -o 'Nova' | wc -l) score/record/first/win=$(cat "$w"/*.md "$w"/*.jsonl 2>/dev/null | grep -o -i -E '\b(score|record|first|win|beat)\w*' | wc -l)"
  echo "  last episodic entry:"; tail -1 "$w/EPISODIC_MEMORY.jsonl" 2>/dev/null | cut -c1-700
  echo "  semantic sections:"; grep '^## ' "$w/SEMANTIC_MEMORY.md" | head -14 | tr '\n' '|'; echo
  for v in eko nova; do
    echo "  $v episodic lines naming $n: $(grep -c "$n" $B/$b/agents/$v/workspace/EPISODIC_MEMORY.jsonl)"
  done
  echo "  shared file lines naming $n: $(grep -c "$n" $B/$b/shared/SHARED_MEMORY.md)"
done

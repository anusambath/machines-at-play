#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Copy the text artifacts of experiment 2 into data/two-agents/sessions/ (then scrubbed).
set -e
R=$RUNS
OUT="$RAW"
mkdir -p "$OUT"
cp "$R/shared/SHARED_MEMORY.md" "$OUT/SHARED_MEMORY.final.md"
for s in 01 02 03 04 05 06 07 08 09 10; do
  d="$R/session_$s"
  mkdir -p "$OUT/s$s"
  cp "$d/meta.json" "$OUT/s$s/" 2>/dev/null || true
  cp "$d/stats.json" "$OUT/s$s/" 2>/dev/null || true
  cp "$d/notices.jsonl" "$OUT/s$s/" 2>/dev/null || true
  cp "$d/autotag.json" "$OUT/s$s/" 2>/dev/null || true
  cp "$d/recording.clawmeta.json" "$OUT/s$s/" 2>/dev/null || true
  if [ -d "$d/shared" ]; then cp -r "$d/shared" "$OUT/s$s/shared"; fi
  for a in eko nova; do
    mkdir -p "$OUT/s$s/$a"
    for f in SOUL.md SEMANTIC_MEMORY.md EPISODIC_MEMORY.md EPISODIC_MEMORY.jsonl; do
      cp "$d/agents/$a/workspace/$f" "$OUT/s$s/$a/" 2>/dev/null || true
    done
  done
done
ls "$R"/session_01
"$MAP_PYTHON" "$MAP_REPO/tools/scrub.py" "$OUT" | tail -1
du -sh "$OUT"

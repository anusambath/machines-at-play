#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Chat counts, hearing-range share, activity buckets and action counts for sessions 7-10.
A="$ANALYSIS"
R=$RUNS
python3 $A/buckets.py
python3 $A/actions.py | cut -c1-260
for s in 07 08 09 10; do
  python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(sys.argv[2], d['counts'], round(d['near_fraction'], 2))" $R/session_$s/stats.json $s
done
python3 $A/stops.py 2>/dev/null | tail -8

#!/bin/bash
# Summarise the LiteLLM proxy log: HTTP status counts and distinct exception lines.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../../lib/env.sh"
L="$DUO_RUNS_ROOT/proxy/litellm.log"
echo "status codes:"; grep -oE 'HTTP/1\.1" [0-9]+' "$L" | sort | uniq -c
echo "exceptions:"; grep -iE 'exception|traceback' "$L" | cut -c1-200 | sort | uniq -c | head

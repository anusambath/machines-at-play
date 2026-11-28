#!/bin/bash
# Does Claude Code run on GPT-5.5 through the local proxy, including tool use (Bash)?
# Uses a throwaway config dir and working dir; outside the sandbox.
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../../lib/env.sh"
D="$DUO_RUNS_ROOT/proxy"
M="$MAP_PROXY_MODEL_NAME"
W=$(mktemp -d); C=$(mktemp -d)
echo "hello from the island" > "$W/note.txt"
cd "$W"
env -u CLAUDE_CODE_USE_BEDROCK -u AWS_PROFILE -u AWS_REGION -u ANTHROPIC_MODEL \
  CLAUDE_CONFIG_DIR="$C" ANTHROPIC_BASE_URL="http://127.0.0.1:$DUO_LITELLM_PORT" ANTHROPIC_AUTH_TOKEN="$(cat "$D/litellm.key")" \
  ANTHROPIC_DEFAULT_HAIKU_MODEL="$M" ANTHROPIC_DEFAULT_SONNET_MODEL="$M" ANTHROPIC_DEFAULT_OPUS_MODEL="$M" \
  ANTHROPIC_SMALL_FAST_MODEL="$M" CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_TELEMETRY=1 \
  timeout 240 ~/.local/bin/claude -p --model "$M" --permission-mode bypassPermissions --output-format json \
  "Use the Bash tool to run: cat note.txt && date -u +%Y . Then tell me the file's contents and the year." > /tmp/ccg.json 2>/tmp/ccg.err
echo "exit $?"
python3 -c 'import json; d=json.load(open("/tmp/ccg.json")); print("result:", str(d.get("result"))[:300]); print("turns:", d.get("num_turns"), "is_error:", d.get("is_error"))' 2>/dev/null || { head -c 800 /tmp/ccg.json; head -c 800 /tmp/ccg.err; }
rm -rf "$W" "$C" /tmp/ccg.json /tmp/ccg.err

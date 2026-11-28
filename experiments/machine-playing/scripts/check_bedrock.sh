#!/usr/bin/env bash
# One tiny Bedrock call through Claude Code, using the same credential path as the agents
# (temporary keys exported as env vars, fresh config dir without login credentials).
#   check_bedrock.sh [MODEL_ID]   default: $MP_MODEL from the repo config
#   check_bedrock.sh --list       list Opus inference profiles visible to the account
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../../lib/env.sh"
AWS_EXE="$MAP_AWS_EXE"
PROFILE="$MAP_AWS_SSO_PROFILE"
REGION="$MAP_AWS_REGION"
if [[ "${1:-}" == "--list" ]]; then
  "$AWS_EXE" bedrock list-inference-profiles --region "$REGION" --profile "$PROFILE" \
    --query "inferenceProfileSummaries[?contains(inferenceProfileId, 'opus')].[inferenceProfileId,status]" \
    --output text
  exit 0
fi
MODEL="${1:-$MP_MODEL}"
creds="$("$MAP_AWS_CREDS_CMD")" || {
  echo "AWS credentials failed. Log in again on Windows: aws sso login --profile $PROFILE" >&2; exit 1; }
read -r AK SK ST EXP < <(python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["AccessKeyId"], d["SecretAccessKey"], d.get("SessionToken",""), d["Expiration"])' <<<"$creds")
echo "credentials expire: $EXP"
cfg="$(mktemp -d)"
trap 'rm -rf "$cfg"' EXIT
echo '{"hasCompletedOnboarding": true}' >"$cfg/.claude.json"
env -u AWS_PROFILE -u ANTHROPIC_API_KEY \
  CLAUDE_CONFIG_DIR="$cfg" CLAUDE_CODE_USE_BEDROCK=1 AWS_REGION="$REGION" \
  AWS_ACCESS_KEY_ID="$AK" AWS_SECRET_ACCESS_KEY="$SK" AWS_SESSION_TOKEN="$ST" \
  ANTHROPIC_SMALL_FAST_MODEL="$MAP_HAIKU_MODEL" \
  ANTHROPIC_DEFAULT_HAIKU_MODEL="$MAP_HAIKU_MODEL" \
  timeout 120 claude -p "Reply with exactly: BEDROCK_OK" --model "$MODEL" --output-format json \
  | python3 -c 'import json,sys
raw=sys.stdin.read()
try:
    d=json.loads(raw)
except ValueError:
    print(raw[:1500]); sys.exit(1)
print("result:", d.get("result")); print("is_error:", d.get("is_error"))
print("models:", list((d.get("modelUsage") or {}).keys())); print("cost_usd:", d.get("total_cost_usd"))
sys.exit(1 if d.get("is_error") else 0)'

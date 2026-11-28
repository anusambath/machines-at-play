#!/bin/bash
# Feasibility check for a GPT-backed agent: can we reach Bedrock's OpenAI-compatible endpoints?
# Makes a short-term Bedrock API key from the existing SSO-based credentials (never printed),
# then asks two endpoint styles for a one-word reply. Prints only status codes and short bodies.
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../../lib/env.sh"
T="$DUO_RUNS_ROOT/proxy/tokgen"
if [[ ! -x "$T/bin/python" ]]; then
  ~/.local/bin/uv venv -q "$T" && ~/.local/bin/uv pip install -q --python "$T/bin/python" aws-bedrock-token-generator boto3 >/dev/null
fi
TOKEN=$(AWS_PROFILE="$MAP_BEDROCK_PROFILE" AWS_REGION="$MAP_AWS_REGION" "$T/bin/python" - <<'EOF'
import os
from aws_bedrock_token_generator import provide_token
print(provide_token(region=os.environ["AWS_REGION"]))
EOF
)
[[ -n "$TOKEN" ]] || { echo "could not make a Bedrock API key"; exit 1; }
echo "token: ok (${#TOKEN} chars)"
for MODEL in "${@:-openai.gpt-5.5 us.openai.gpt-5.5}"; do
  for URL in "https://bedrock-runtime.us-east-1.amazonaws.com/openai/v1/chat/completions" \
             "https://bedrock-mantle.us-east-1.api.aws/v1/chat/completions" \
             "https://bedrock-mantle.us-east-1.api.aws/v1/responses"; do
    if [[ "$URL" == */responses ]]; then
      BODY="{\"model\":\"$MODEL\",\"input\":\"Reply with the single word: ready\"}"
    else
      BODY="{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"user\",\"content\":\"Reply with the single word: ready\"}],\"max_tokens\":20}"
    fi
    code=$(curl -sS -m 60 -o /tmp/bo_check.json -w '%{http_code}' -H "Authorization: Bearer $TOKEN" \
      -H 'Content-Type: application/json' -d "$BODY" "$URL" 2>/tmp/bo_err.txt)
    echo "== $MODEL  $URL -> HTTP $code"
    head -c 400 /tmp/bo_check.json 2>/dev/null; head -c 200 /tmp/bo_err.txt; echo
  done
done
rm -f /tmp/bo_check.json /tmp/bo_err.txt

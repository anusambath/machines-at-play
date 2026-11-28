#!/bin/bash
# Local translator for branch 10.4: Claude Code -> LiteLLM (127.0.0.1:$DUO_LITELLM_PORT) -> GPT-5.5 on Bedrock.
#   proxy.sh install | start | stop | status | test
# The proxy key is random per start and stored in $DUO_RUNS_ROOT/proxy/litellm.key (mode 600); it only guards
# the local port. The venv lives in $DUO_LITELLM_VENV.
set -euo pipefail
B="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$B/../../../lib/env.sh"
D="$DUO_RUNS_ROOT/proxy"
mkdir -p "$D"
V="$DUO_LITELLM_VENV"
PORT="$DUO_LITELLM_PORT"
render_config() {
  sed -e "s|@MAP_PROXY_MODEL_NAME@|$MAP_PROXY_MODEL_NAME|" -e "s|@MAP_PROXY_BEDROCK_MODEL@|$MAP_PROXY_BEDROCK_MODEL|" \
      -e "s|@MAP_AWS_REGION@|$MAP_AWS_REGION|" -e "s|@MAP_BEDROCK_PROFILE@|$MAP_BEDROCK_PROFILE|" \
      "$B/litellm_config.template.yaml" > "$D/litellm_config.yaml"
}
case "${1:-}" in
  install)
    [[ -x "$V/bin/python" ]] || ~/.local/bin/uv venv -q --python 3.11 "$V"
    ~/.local/bin/uv pip install -q --python "$V/bin/python" 'litellm[proxy]' boto3
    render_config
    "$V/bin/litellm" --version 2>/dev/null | head -2 || true
    ;;
  start)
    render_config
    if curl -s -m 2 "http://127.0.0.1:$PORT/health/liveliness" >/dev/null; then echo "already running"; exit 0; fi
    umask 077
    head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | sed 's/^/sk-local-/' > "$D/litellm.key"
    LITELLM_MASTER_KEY=$(cat "$D/litellm.key") AWS_PROFILE="$MAP_BEDROCK_PROFILE" AWS_REGION="$MAP_AWS_REGION" \
      setsid nohup "$V/bin/litellm" --config "$D/litellm_config.yaml" --host 127.0.0.1 --port "$PORT" \
      >"$D/litellm.log" 2>&1 </dev/null &
    echo $! > "$D/litellm.pid"
    for _ in $(seq 1 60); do
      curl -s -m 2 "http://127.0.0.1:$PORT/health/liveliness" >/dev/null && { echo "proxy up on $PORT"; exit 0; }
      sleep 2
    done
    echo "proxy did not come up; see $D/litellm.log"; tail -20 "$D/litellm.log"; exit 1
    ;;
  stop)
    [[ -f "$D/litellm.pid" ]] && kill "$(cat "$D/litellm.pid")" 2>/dev/null || true
    rm -f "$D/litellm.pid"; echo "stopped"
    ;;
  status)
    curl -s -m 2 "http://127.0.0.1:$PORT/health/liveliness" && echo || echo "down"
    ;;
  test)
    K=$(cat "$D/litellm.key")
    echo "-- Anthropic-style /v1/messages:"
    curl -sS -m 120 "http://127.0.0.1:$PORT/v1/messages" -H "x-api-key: $K" -H 'anthropic-version: 2023-06-01' \
      -H 'Content-Type: application/json' \
      -d "{\"model\":\"$MAP_PROXY_MODEL_NAME\",\"max_tokens\":50,\"messages\":[{\"role\":\"user\",\"content\":\"Reply with the single word: ready\"}]}" | head -c 600; echo
    ;;
  *) echo "usage: $0 install|start|stop|status|test" >&2; exit 2 ;;
esac

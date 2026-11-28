#!/bin/bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/paths.sh"
# Which agent harnesses does the clawblox Python package support?
P=$("$MAP_PYTHON" -c 'import clawblox, os; print(os.path.dirname(clawblox.__file__))')
echo "files defining Agent:"; grep -rln 'class Agent' "$P" | head
echo "--- agent kind checks:"
grep -rn -E 'agent (not in|in|==) ' "$P" --include=*.py | head -15
grep -rn -i -E '"(claude|codex|opencode|gemini|openai)"' "$P" --include=*.py | head -15

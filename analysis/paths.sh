# shellcheck shell=bash
# Repo and run locations for the analysis shell scripts; same names as analysis/paths.py.
ANALYSIS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$ANALYSIS/../lib/env.sh"
RUNS="$DUO_RUNS_ROOT/runs"
BRANCHES="$DUO_RUNS_ROOT/runs-branches"
TEST_RUNS="$DUO_RUNS_ROOT/test-runs"
VENV_PY="$MAP_PYTHON"
OUT="$MAP_REPO/data/two-agents/derived"
RAW="$MAP_REPO/data/two-agents/sessions"
REPORTS="$MAP_REPO/reports/two-agents"

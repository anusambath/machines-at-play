"""Repo and run locations for the analysis scripts (from .env via lib/mapenv.py).

    RUNS      $DUO_RUNS_ROOT/runs            two-agents sessions 1-10 (restore from the release zips)
    BRANCHES  $DUO_RUNS_ROOT/runs-branches   branch sessions 10.2-10.4
    TEST_RUNS $DUO_RUNS_ROOT/test-runs
    OUT       data/two-agents/derived        derived JSON and text extracts (committed)
    RAW       data/two-agents/sessions       per-session memory files, meta, stats (committed)
    REPORTS   reports/two-agents             report.md and report2.html
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "lib"))
import mapenv  # noqa: E402

mapenv.load()
DUO_RUNS_ROOT = Path(os.environ["DUO_RUNS_ROOT"])
RUNS = DUO_RUNS_ROOT / "runs"
BRANCHES = DUO_RUNS_ROOT / "runs-branches"
TEST_RUNS = DUO_RUNS_ROOT / "test-runs"
VENV_PY = Path(os.environ["MAP_PYTHON"])
DATA = REPO / "data" / "two-agents"
OUT = DATA / "derived"
RAW = DATA / "sessions"
REPORTS = REPO / "reports" / "two-agents"
MP_RUNS = Path(os.environ["MP_RUNS"])

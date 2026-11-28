#!/usr/bin/env bash
# Build the run copies of Mesa World from the repo copy (world/mesa-world):
#   $DUO_RUNS_ROOT/worlds/world-run      plain frozen copy used by duo.py sessions
#   $DUO_RUNS_ROOT/worlds/world-branch   world-run + branch.patch (3 players, Orin/Sable spawns and colours),
#                                        renderer bundle rebuilt with esbuild; used by branch.py and replay.sh
# Sessions run from these copies so editing the repo world never changes a run in progress.
#
#   build.sh                          (re)build both copies; refuses while a session is running
#   build.sh --check DIR_RUN DIR_BRANCH   build, then diff the results against two reference copies
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../../lib/env.sh"
SRC="$HERE/mesa-world"
OUT="$DUO_RUNS_ROOT/worlds"
RUN="$OUT/world-run"
BR="$OUT/world-branch"

check_run=""; check_branch=""
if [[ "${1:-}" == --check ]]; then
  [[ $# -eq 3 ]] || { echo "usage: $0 [--check DIR_RUN DIR_BRANCH]" >&2; exit 2; }
  check_run="$2"; check_branch="$3"
elif [[ $# -gt 0 ]]; then
  echo "usage: $0 [--check DIR_RUN DIR_BRANCH]" >&2; exit 2
fi

# Refuse while a session or branch run could be using the copies.
for f in "$DUO_RUNS_ROOT"/runs/schedule.json "$DUO_RUNS_ROOT"/test-runs/schedule.json; do
  [[ -f "$f" ]] || continue
  pid=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pid"])' "$f")
  if kill -0 "$pid" 2>/dev/null; then echo "a session is running ($f, pid $pid); not rebuilding" >&2; exit 1; fi
done
if pgrep -f "$DUO_HOME/branches/branch.py run" >/dev/null; then
  echo "a branch session is running; not rebuilding" >&2; exit 1
fi
command -v esbuild >/dev/null || { echo "esbuild not found (see docs/setup-wsl-bedrock.md)" >&2; exit 1; }

mkdir -p "$OUT"
copy_world() {  # copy_world SRC DST
  rm -rf "$2"
  mkdir -p "$2"
  (cd "$1" && tar --exclude=./.clawblox --exclude=./node_modules -cf - .) | (cd "$2" && tar -xf -)
}

copy_world "$SRC" "$RUN.new"
rm -rf "$RUN"; mv "$RUN.new" "$RUN"
echo "built $RUN"

copy_world "$RUN" "$BR.new"
patch -s -p1 --forward --no-backup-if-mismatch -d "$BR.new" < "$HERE/branch.patch"
(cd "$BR.new" && esbuild renderer/src/index.js --bundle --format=esm --platform=browser --target=es2020 --sourcemap \
  --log-level=warning --outfile=renderer/dist/renderer.bundle.js)
grep -q '^max_players = 3$' "$BR.new/world.toml" || { echo "max_players edit missing" >&2; exit 1; }
rm -rf "$BR"; mv "$BR.new" "$BR"
echo "built $BR"

if [[ -n "$check_run" ]]; then
  rc=0
  diff -r --exclude=.clawblox --exclude=node_modules "$check_run" "$RUN" || rc=1
  diff -r --exclude=.clawblox --exclude=node_modules "$check_branch" "$BR" || rc=1
  [[ $rc == 0 ]] && echo "check: no differences" || echo "check: DIFFERENCES"
  exit $rc
fi

#!/usr/bin/env bash
# Repo build/test command: syntax-check every shell and Python file, run unit tests.
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../lib/env.sh"
cd "$MAP_REPO"
PY="${MAP_PYTHON:-python3}"
[[ -x "$PY" ]] || { echo "check: $PY missing, falling back to python3"; PY=python3; }
fail=0
mapfile -t files < <(git ls-files --cached --others --exclude-standard)

sh=()
py=()
for f in "${files[@]}"; do
  [[ -f "$f" ]] || continue
  case "$f" in
    *.sh) sh+=("$f") ;;
    *.py) py+=("$f") ;;
    *) head -c 64 "$f" 2>/dev/null | head -1 | grep -qE '^#!.*\b(bash|sh)\b' && sh+=("$f") ;;
  esac
done

for f in "${sh[@]}"; do
  bash -n "$f" || { echo "bash -n FAILED: $f"; fail=1; }
done
echo "bash -n: ${#sh[@]} files"

"$PY" - "${py[@]}" <<'EOF' || fail=1
import sys
bad = 0
for f in sys.argv[1:]:
    try:
        compile(open(f, "rb").read(), f, "exec")
    except SyntaxError as e:
        print(f"compile FAILED: {f}: {e}")
        bad = 1
print(f"compile ({sys.version.split()[0]}): {len(sys.argv) - 1} files")
sys.exit(bad)
EOF

python3 -m unittest discover -s tests -q || fail=1
[[ $fail == 0 ]] && echo "check: OK" || echo "check: FAILED"
exit $fail

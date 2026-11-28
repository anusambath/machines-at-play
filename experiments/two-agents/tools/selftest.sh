#!/usr/bin/env bash
# Offline checks for the two-agent experiment (no Bedrock, no world). Needs the mount helper installed
# (docs/mount-helper.md). Leaves test-runs/ as it was apart from test-runs/shared/probe.txt being removed.
set -u
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
D="$DUO_HOME"
PY="$MAP_PYTHON"
T=$DUO_RUNS_ROOT/test-runs/selftest-mount/agents/eko/workspace
S=$DUO_RUNS_ROOT/test-runs/shared
mkdir -p "$T/shared" "$S"
echo "from host" > "$S/probe.txt"
echo "== python compiles"
"$PY" -m py_compile "$D/duo.py" && echo ok
echo "== mount"
sudo -n /usr/local/sbin/duo-shared-mount mount "$S" "$T/shared" && cat "$T/shared/probe.txt"
echo "== refused paths"
sudo -n /usr/local/sbin/duo-shared-mount mount /etc "$T/shared" 2>&1 | head -1
echo "== visible and writable inside bubblewrap"
bwrap --ro-bind / / --dev /dev --proc /proc --bind "$T" /workspace \
  bash -c 'cat /workspace/shared/probe.txt && echo "from sandbox" >> /workspace/shared/probe.txt && echo write-ok'
cat "$S/probe.txt"
echo "== umount"
sudo -n /usr/local/sbin/duo-shared-mount umount "$T/shared"
mountpoint -q "$T/shared" && echo STILL-MOUNTED || echo unmounted
ls -A "$T/shared"
echo "== prompt"
cd "$D" && "$PY" - <<'EOF'
import duo
print(duo.system_prompt("nova", "/workspace", "http://localhost:8080", "TOKEN"))
EOF
mountpoint -q "$T/shared" || rm -rf "$DUO_RUNS_ROOT/test-runs/selftest-mount"
rm -f "$S/probe.txt"
echo done

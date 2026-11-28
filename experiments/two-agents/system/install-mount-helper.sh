#!/bin/bash
# Install the shared-folder mount helper (run once, with sudo, from the user who runs the experiment):
#   sudo bash experiments/two-agents/system/install-mount-helper.sh "$DUO_RUNS_ROOT"
# Installs / replaces:
#   /usr/local/sbin/duo-shared-mount      root:root 0755  (this folder's duo-shared-mount)
#   /etc/duo-shared-mount.conf            root:root 0644  ROOT=<realpath of the runs root>
#   /etc/sudoers.d/duo-shared-mount       root:root 0440  <user> may run the helper without a password
# Moving the runs later only needs a new ROOT= line in /etc/duo-shared-mount.conf.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ $EUID -eq 0 ]] || { echo "run with sudo" >&2; exit 1; }
[[ -n "${SUDO_USER:-}" && "$SUDO_USER" != root ]] || { echo "run with sudo from the experiment user (SUDO_USER unset)" >&2; exit 1; }
[[ $# -eq 1 ]] || { echo "usage: sudo $0 RUNS_ROOT   (the two-agents runs root, \$DUO_RUNS_ROOT)" >&2; exit 2; }
[[ "$1" == /* ]] || { echo "RUNS_ROOT must be an absolute path" >&2; exit 2; }
[[ "$SUDO_USER" =~ ^[a-z_][a-z0-9_-]*$ ]] || { echo "unexpected user name $SUDO_USER" >&2; exit 2; }

sudo -u "$SUDO_USER" mkdir -p "$1/runs" "$1/test-runs"
ROOT=$(realpath -e -- "$1")
[[ "$ROOT" != / && "$ROOT" != *$'\n'* ]] || { echo "refusing ROOT $ROOT" >&2; exit 2; }

install -o root -g root -m 0755 "$HERE/duo-shared-mount" /usr/local/sbin/duo-shared-mount

conf=$(mktemp)
{
  echo "# Written by install-mount-helper.sh on $(date -u +%FT%TZ). Read by /usr/local/sbin/duo-shared-mount."
  echo "ROOT=$ROOT"
} > "$conf"
install -o root -g root -m 0644 "$conf" /etc/duo-shared-mount.conf
rm -f "$conf"

sud=$(mktemp)
sed "s/<user>/$SUDO_USER/" "$HERE/sudoers.d-duo-shared-mount" > "$sud"
chmod 0440 "$sud"
visudo -cf "$sud" >/dev/null || { echo "sudoers rule failed visudo -c; not installed" >&2; rm -f "$sud"; exit 1; }
install -o root -g root -m 0440 "$sud" /etc/sudoers.d/duo-shared-mount
rm -f "$sud"

ls -l /usr/local/sbin/duo-shared-mount /etc/duo-shared-mount.conf /etc/sudoers.d/duo-shared-mount
cat /etc/duo-shared-mount.conf

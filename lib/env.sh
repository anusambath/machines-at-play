# shellcheck shell=bash
# Source this from repo scripts: loads .env + defaults via lib/mapenv.py.
MAP_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
_mapenv_out="$(python3 "$MAP_REPO/lib/mapenv.py" --shell)" || {
  echo "lib/env.sh: config load failed" >&2
  return 1 2>/dev/null || exit 1
}
eval "$_mapenv_out"
unset _mapenv_out
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) PATH="$HOME/.local/bin:$PATH" ;; esac
export PATH

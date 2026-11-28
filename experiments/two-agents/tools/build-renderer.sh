#!/usr/bin/env bash
# Rebuilds a world copy's renderer bundle the same way clawblox does (esbuild, ESM, browser).
#   build-renderer.sh [WORLD_DIR]   default: the repo world (world/mesa-world)
set -e
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../../../lib/env.sh"
W="${1:-$DUO_HOME/world/mesa-world}"
cd "$W"
esbuild renderer/src/index.js --bundle --format=esm --platform=browser --target=es2020 --sourcemap \
  --log-level=warning --outfile=renderer/dist/renderer.bundle.js
echo "built $W/renderer/dist/renderer.bundle.js ($(grep -c 'duo:camera' renderer/dist/renderer.bundle.js) follow hooks)"

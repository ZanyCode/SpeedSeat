#!/usr/bin/env bash
# SpeedSeat Flight launcher for Linux (see Start-FlightSim.bat for Windows).
set -euo pipefail
cd "$(dirname "$0")"
GODOT_VERSION=4.7.1-stable
GODOT=".engine/Godot_v${GODOT_VERSION}_linux.x86_64"
EXTRA=()
[[ "${1:-}" == "compat" ]] && EXTRA=(--rendering-method gl_compatibility)
if [[ ! -x "$GODOT" ]]; then
  echo "Downloading Godot ${GODOT_VERSION} (one time only)..."
  mkdir -p .engine
  curl -fL -o .engine/godot.zip "https://github.com/godotengine/godot/releases/download/${GODOT_VERSION}/Godot_v${GODOT_VERSION}_linux.x86_64.zip"
  unzip -o -q .engine/godot.zip -d .engine && rm .engine/godot.zip
fi
# Import on every start (seconds when unchanged) so scripts/assets added by a git pull are registered.
"$GODOT" --headless --import --path . >/dev/null 2>&1 || true
exec "$GODOT" --path . "${EXTRA[@]}"

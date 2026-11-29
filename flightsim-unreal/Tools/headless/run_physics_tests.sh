#!/usr/bin/env bash
# Builds and runs the flight-model tests without Unreal (seconds instead of an editor start; no GPU needed).
# Usage: Tools/headless/run_physics_tests.sh [test-name-prefix]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../../Source/SpeedSeatFlight"
OUT="${TMPDIR:-/tmp}/ssf_physics_tests"
CXX="${CXX:-g++}"
"$CXX" -std=c++17 -O2 -Wno-unused-parameter -I"$HERE/ue_shim" -I"$SRC" \
  "$SRC/FlightModel.cpp" "$SRC/FlightModelTests.cpp" "$HERE/run_tests.cpp" -o "$OUT"
"$OUT" "${1:-}"

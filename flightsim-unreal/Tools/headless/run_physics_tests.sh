#!/usr/bin/env bash
# Builds and runs the flight-model tests without Unreal (seconds instead of an editor start; no GPU needed).
# Usage: Tools/headless/run_physics_tests.sh [test-name-prefix]
#        Tools/headless/run_physics_tests.sh --csv out.csv   seat-cue trace (takeoff, 45 deg turn, landing) as CSV
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../../Source/SpeedSeatFlight"
OUT="${TMPDIR:-/tmp}/ssf_physics_tests"
CXX="${CXX:-g++}"
DEFS=()
CSV=""
if [[ "${1:-}" == "--csv" ]]; then
  CSV="${2:?usage: --csv out.csv}"
  DEFS=(-DSSF_TELEMETRY_CSV)
  OUT="${OUT}_csv"
fi
"$CXX" -std=c++17 -O2 -Wno-unused-parameter "${DEFS[@]}" -I"$HERE/ue_shim" -I"$SRC" \
  "$SRC/FlightModel.cpp" "$SRC/FlightDamage.cpp" "$SRC/FlightModelTests.cpp" "$HERE/run_tests.cpp" -o "$OUT"
if [[ -n "$CSV" ]]; then
  "$OUT" SpeedSeat.Flight.TelemetryTrace | tee >(grep -v '^CSV ' >&2) | sed -n 's/^CSV //p' > "$CSV"
  echo "wrote $CSV ($(($(wc -l < "$CSV") - 1)) frames at 60 Hz)" >&2
else
  "$OUT" "${1:-}"
fi

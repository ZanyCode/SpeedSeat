#!/usr/bin/env bash
# Builds and runs the tests of the campaign "Omas Stuhl" without Unreal (seconds).
# Usage: Tools/headless/run_campaign_tests.sh [test-name-prefix]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../../Source/SpeedSeatFlight"
OUT="${TMPDIR:-/tmp}/ssf_campaign_tests"
"${CXX:-g++}" -std=c++20 -O1 -Wall -Wno-unused-parameter -I"$HERE/../fight_desk/shim" -I"$HERE/ue_shim" -I"$SRC" \
  "$SRC/Campaign.cpp" "$SRC/CampaignStory.cpp" "$SRC/CampaignPlaces.cpp" "$SRC/CampaignTests.cpp" "$SRC/FortWeapons.cpp" "$HERE/run_tests.cpp" -o "$OUT"
"$OUT" "${1:-}"

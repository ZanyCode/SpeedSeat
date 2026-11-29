# Headless checks (no Unreal, no GPU)

Checks that run in seconds on any machine with a C++17 compiler (Linux, the cloud, GitHub Actions), so they never
wait for the editor, a level build or the one GPU on the dev PC.

## Flight-model tests
`./run_physics_tests.sh [prefix]` compiles `Source/SpeedSeatFlight/FlightModel.cpp` and `FlightModelTests.cpp` against a small
stand-in for the engine headers (`ue_shim/`) and runs the same `SpeedSeat.Flight.*` tests as
`UnrealEditor-Cmd ... -ExecCmds="Automation RunTests SpeedSeat.Flight"`, printing the same `MEASURE` lines. Whole suite: < 1 s.
`./run_physics_tests.sh --csv trace.csv` writes the seat cues of `SpeedSeat.Flight.TelemetryTrace` (takeoff, 45° turn, landing;
60 Hz, same filter and default gains as `FSpeedSeatTelemetry`) as CSV, for plotting or replaying against the backend.
GitHub runs it on every push that touches `FlightModel*` (`.github/workflows/flightsim-physics-tests.yml`).

Rules that keep this working:
- `FlightModel.*` and `FlightModelTests.cpp` include only `CoreMinimal.h` / `Misc/AutomationTest.h` and use plain math types
  (FVector, FQuat, FMath, FString, FRandomStream, TFunction). Engine-specific code (actors, components, UObjects) stays in
  `CessnaPawn.*`.
- If the flight model needs another engine helper, add it to `ue_shim/CoreMinimal.h` with UE semantics.
- The Unreal run stays the reference before a release; the headless run is for fast iteration and CI.

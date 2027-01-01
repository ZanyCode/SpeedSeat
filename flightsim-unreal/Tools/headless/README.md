# Headless checks (no Unreal, no GPU)

Checks that run in seconds on any machine with a C++17 compiler (Linux, the cloud, GitHub Actions), so they never
wait for the editor, a level build or the one GPU on the dev PC.

## Flight-model tests
`./run_physics_tests.sh [prefix]` compiles `Source/SpeedSeatFlight/FlightModel.cpp`, `FlightDamage.cpp` and `FlightModelTests.cpp` against a small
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

## Campaign
`./run_campaign_tests.sh [prefix]` lets a computer player win all eight missions of "Omas Stuhl" at the real places and lose every step once
(`CampaignTests.cpp`, `../dev/CAMPAIGN.md`). GitHub runs it on every push that touches `Campaign*`.

## All vehicles on Windows
`python Tools/physics_desk/run.py` builds and runs every check that needs no engine with Visual Studio's compiler (about 30 s): Cessna, Eurofighter,
model plane, jeep, person, the flight and damage tests above, and `PhysicsScenarios.h`: published numbers, equal behaviour at 30, 40, 60 and 144 fps,
even motion on the screen, and the seat at every start, reset, change of vehicle, pause and touchdown. `physics --csv <folder>` writes the time series.
`SpeedSeat.Physics.*` runs the same inside Unreal, `SpeedSeat.Level.*` flies at the real houses and palms of the island (`LevelPhysicsTests.cpp`).

## Seat-cue trace against the backend (Kriterium C, on the PC with the seat)
1. `./run_physics_tests.sh --csv trace.csv` (or take `flightsim-unreal-kritik/physik/werkstatt-c/telemetrie-trace.csv`):
   takeoff, 45° turn and landing as 60-Hz seat cues (columns `lateral`, `longitudinal` = the values the sim sends).
2. Start the SpeedSeat backend (`speedseat.exe`) with the seat connected and open the **Telemetry** view.
   For a log, set `SPEEDSEAT_DIAG_DIR` first (root CLAUDE.md, "Connection debugger").
3. `python Tools/headless/replay_telemetry.py trace.csv` sends the frames in real time as the same F1 25 motion packets
   the sim sends (UDP 127.0.0.1:20777). The Telemetry view should detect the game and plot the cues; the seat moves through
   the takeoff (tilts back), the 45° right turn (side tilt, about 2.2 cue units) and the landing.
4. Check: direction of both axes (right bank = the seat's right side goes down, nose up = tilts back), no clipping at the
   backend's output cap, no steps in the plot. A reversed side axis is the backend's side-tilt "Reverse" setting
   (the sim uses the F1 sign convention). Then fly the same circuit in the sim and compare the plots.

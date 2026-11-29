# SpeedSeat Flight

A small flight simulator for the SpeedSeat: one Cessna 172, a Caribbean island with a small
airport, a jungle, villages, boats, wildlife and a few things worth finding when you fly low.
It streams its motion to the SpeedSeat backend, so the seat follows the aircraft.

Built with Godot 4.7 (GDScript). Everything is generated in code or comes from CC0 assets
(see `assets/CREDITS.md`). Developer notes: `ARCHITECTURE.md`.

## Start

**Windows:** double-click `Start-FlightSim.bat`.

- If a packaged `build\SpeedSeatFlight.exe` exists, it is started.
- Otherwise the script downloads Godot 4.7.1 into `flightsim\.engine\` the first time
  (about 1 minute, includes importing the assets once) and then runs the game from the repo.
  Every start re-imports changed files (a few seconds), so a `git pull` takes effect at once.
- `Start-FlightSim.bat compat` starts with the OpenGL renderer, for old or Intel GPUs on
  which the default renderer (Vulkan / Forward+) does not start.

**Linux:** `./start-flightsim.sh` (same behaviour).

Each release also contains `SpeedSeatFlight.exe`, a single-file build that needs nothing else.

Start the SpeedSeat backend as usual. The game sends telemetry to `127.0.0.1:20777` and the
Telemetry view in the SpeedSeat UI shows **SpeedSeat Flight (Cessna)** as the detected game.

## Controls

The game works with keyboard, joysticks, gamepads and steering wheels. Bindings are
in `controls.cfg` (see "Files" below), which documents every option in its comments. You can also
change them in-game: **Esc → Controls** lists every connected device with live axis and
button values, and its **Bind** buttons let you move an axis or press a button to assign it.

| Keyboard | |
|---|---|
| W / S | pitch (nose down / up) |
| A / D | roll |
| Q / E | rudder |
| Shift / Ctrl | throttle up / down |
| F / V | flaps down / up |
| B | brake, P parking brake |
| Home / End | trim |
| C | camera (cockpit, chase, orbit, tower) |
| R | reset to the runway |
| H | hide HUD |
| Esc | menu (graphics, controls, resume) |

**Thrustmaster T150 (default wheel profile):**
- The wheel controls the ailerons.
- The **paddles** move the elevator: left paddle = nose up, right paddle = nose down. Holding a paddle longer gives more elevator, and the elevator
  stays where you leave it (Cross centres it).
- D-pad left / right = rudder, D-pad up / down = flaps.
- Gas pedal = throttle, brake pedal = brakes, Square = parking brake.
- In the air the rudder is coordinated automatically.

**Joysticks:** roll on axis 0, pitch on axis 1, throttle on axis 2 or 3, twist / rudder on axis 5.
Button 0 brakes and the hat looks around. If your stick differs, use Esc → Controls → Bind.
A Logitech G29 / G920 example profile is in the config file, commented out.

## Graphics

**Esc → Graphics** offers four presets:

| Preset | Contents |
|---|---|
| Low | For old laptops and Intel graphics. |
| Medium | For mid-range GPUs. |
| High | Full vegetation, SSAO. |
| Ultra | Everything at maximum: dense jungle, longest view distance, SSAO + SSIL. |

The first start picks a preset from the GPU, and your choice is saved.

## Seat tuning

The game sends "car-equivalent" accelerations with the same signs as F1:
- nose up tilts the seat back (like accelerating);
- a right bank lowers the right side.

So the backend's side-tilt **Reverse** setting that is right for F1 is right for the flight
sim too; leave it as it is for F1. Only if a direction still feels wrong, set
`invert_pitch` / `invert_roll` below.

Gains live in `settings.cfg`, section `[telemetry]`:

| Key | Effect |
|---|---|
| `pitch_gain` | attitude cue for pitch |
| `roll_gain` | attitude cue for roll |
| `longitudinal_force_gain` | felt acceleration, front axis |
| `lateral_force_gain` | felt acceleration, side axis |
| `invert_pitch`, `invert_roll` | flip a direction |

With the backend defaults (front 0.07, side 0.34), a 30° bank gives about half the side travel.
A 10° climb gives about a third of the front travel.

The backend's **Acceleration Boost** (Telemetry view) also scales nose-up / climb cues,
because those arrive as "accelerating". Leave it at 100 % for flying.

Pausing, crashing or resetting fades the seat to neutral over one second instead of jumping.

## Files

The game keeps its settings in the Godot user folder.

**Windows:** `%APPDATA%\Godot\app_userdata\SpeedSeat Flight\`
- `controls.cfg`: key, joystick and wheel bindings. Delete it to get the defaults back.
- `settings.cfg`: telemetry gains, graphics preset, and the easter eggs you have found.

## Development

```
godot --headless --path flightsim -s tests/run_tests.gd        # logic tests
godot --path flightsim -- --airborne --view=chase              # start in the air
```
More user arguments (`--autopilot`, `--hour=`, `--gfx=`, `--perf=`) are listed at the top
of `scripts/main.gd`.

# SpeedSeat Flight — architecture & contracts

Godot **4.7.1**, GDScript only, **no external assets**: every mesh, texture and sound is
generated in code (procedural) so the project is self-contained and licence-free.

## Target hardware
Target: max quality on High/Ultra (Forward+ default, e.g. RTX 3050), Low/Medium must run well on older GPUs (GTX 965M laptop, Intel HD 5600).
1920×1080@60. Renderer: **GL Compatibility** (OpenGL 3.3) by default — runs on both GPUs and is
what the cloud test box can render (Xvfb + llvmpipe). `Forward+` can be forced with
`--rendering-method forward_plus` (launcher "high quality" option), so **all shaders must
compile on both renderers** (no compute, no Forward+-only built-ins).

Budget (1080p on the 965M, 60 fps): < 300 draw calls, < 600k visible triangles, one
directional shadow (PSSM 2 splits, max distance ~ 400 m), no SSR/SSAO/SDFGI/volumetrics.
Use MultiMesh for repeated objects, merge static geometry, visibility ranges (HLOD) for
far objects.

## Coordinates & units
+X east, +Y up, **-Z north**, metres, seconds, kg. Sea level is y = 0.
A node's forward is `-basis.z`. Heading 0° = north (-Z), 90° = east (+X).
Airport placement lives **only** in `scripts/world/airport_layout.gd` (`AirportLayout`).

## Scene tree (built in code by `scripts/main.gd`)
```
Main (main.gd)
├─ Environment      scripts/world/environment_builder.gd  WorldEnvironment + sun + sky
├─ Island           scripts/world/island.gd               terrain mesh + beaches
├─ Water            scripts/world/water.gd + shaders/water.gdshader
├─ Airport          scripts/world/airport.gd              runway, markings, apron, hangar, tower, windsock
├─ Vegetation       scripts/world/vegetation.gd           palms, bushes (MultiMesh)
├─ Aircraft         scripts/aircraft/aircraft.gd          flight model (Node3D, own integration)
│  └─ CessnaModel   scripts/aircraft/cessna_model.gd      procedural visual model + cockpit
├─ CameraRig        scripts/aircraft/camera_rig.gd        cockpit / chase / orbit / tower views
└─ HUD              scripts/ui/hud.gd                     CanvasLayer with instruments
Autoloads: Controls (scripts/input/controls.gd), Telemetry (scripts/telemetry/speedseat_telemetry.gd)
```
Every builder script `extends Node3D` (HUD: `CanvasLayer`) and builds its children in `_ready()`.

## Contracts between modules

### Terrain — `Island` (class_name `Island`)
```gdscript
static func height_at(x: float, z: float) -> float   # terrain height, may be < 0 (sea floor)
static func surface_at(x: float, z: float) -> int     # Island.Surface.{WATER, SAND, GRASS, ROCK, RUNWAY}
```
Pure, deterministic (fixed seed), cheap (called by physics every tick for 3 wheels).
Flat at `AirportLayout.RUNWAY_ELEVATION` inside the airport flat area.

### Aircraft — `Aircraft` (class_name `Aircraft`, extends Node3D)
Integrates its own 6-DOF rigid body in `_physics_process` (120 Hz). Ground contact uses
`Island.height_at` (no Godot physics bodies needed). Public read-only state:
```gdscript
var velocity: Vector3            # world m/s
var angular_velocity: Vector3    # world rad/s
var accel_body_g: Vector3        # specific force in BODY axes in g (x right, y up, z back), what a pilot feels (1 g up when parked)
var airspeed_kt: float           # indicated airspeed, knots
var altitude_ft: float           # MSL
var vertical_speed_fpm: float
var heading_deg: float           # 0..360
var pitch_deg: float
var roll_deg: float              # right wing down positive
var aoa_deg: float
var rpm: float
var throttle: float              # 0..1   (control states after input smoothing)
var elevator: float              # -1..1  (+ = nose up)
var aileron: float               # -1..1  (+ = roll right)
var rudder: float                # -1..1  (+ = yaw right)
var flaps: float                 # 0..1   (0, 10, 20, 30 deg detents)
var brake: float                 # 0..1
var on_ground: bool
var crashed: bool
var stall_warning: bool
func reset_to_spawn() -> void
```
`CessnaModel` reads these from its parent to animate control surfaces, prop and gear.

### Controls autoload (`Controls`)
```gdscript
func axis(name: String) -> float   # "pitch","roll","yaw","throttle"(0..1),"brake"(0..1)
func pressed(action: String) -> bool   # one-shot: "flaps_down","flaps_up","camera_next","reset","pause","toggle_hud","parking_brake"
```
Bindings live in `user://controls.cfg` (created with defaults on first start, human-editable,
documented in README). Keyboard + any joystick / wheel / pedals through Godot's joypad API
(SDL3 in 4.5+: wheels show up as joypads with axes). Each binding: device index or "any",
axis index, invert, deadzone, expo; buttons by index. In-game remap screen = nice-to-have.

### Telemetry autoload (`Telemetry`)
Sends an **F1 25 motion packet** (29-byte header + 22×60-byte CarMotionData, little endian)
to `127.0.0.1:20777` at 60 Hz; the existing SpeedSeat backend parses it unchanged.
`packetFormat` = 2172 (parsed with the F1 25 layout; the SpeedSeat UI shows it as "SpeedSeat Flight (Cessna)"). gForceLateral/Longitudinal
are derived from `accel_body_g` plus an attitude cue (pitch/roll), gains in
`user://settings.cfg` `[telemetry]`.

## Testing
* Headless logic tests: `godot --headless --path flightsim -s tests/run_tests.gd`
* Screenshots: `xvfb-run -a -s "-screen 0 1920x1080x24" godot --path flightsim --rendering-driver opengl3 --write-movie out/frame.png --fixed-fps 30 --quit-after N -- --shot=<view>`
  (`main.gd` understands user args after `--`, see its header comment).

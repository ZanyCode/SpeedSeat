# SpeedSeat Flight — architecture & contracts

Godot **4.7.1**, GDScript only. Meshes, textures and sounds are generated in code, except the
**CC0** assets in `assets/` (Poly Haven plant models baked into game meshes / impostor sheets,
photo textures for terrain and runway; list + sources in `assets/CREDITS.md`). Everything stays
licence-free; only CC0 assets may be added.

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
├─ Airport          scripts/world/airport.gd              runway, markings, apron, hangar, tower, windsock,
│                    + airport_lights.gd                    airfield lights (AirportLights)
├─ Vegetation       scripts/world/vegetation.gd           plants, rocks, village (MultiMesh + impostors)
├─ Village          scripts/world/village.gd              harbour village: houses, church, rum shop, boats (layout: village_layout.gd)
├─ Life             scripts/world/life/life.gd            boats, birds, people, wildlife, easter eggs
├─ Soundscape       scripts/audio/soundscape.gd           procedural airflow / stall horn / tyres / ambience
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

## World look (terrain, vegetation)
* `Island` computes per-vertex zone weights (dry leeward scrub, montane cloud forest,
  mangrove, cultivated, plus sand / forest / rock) from height, slope, sea distance,
  windward east vs. leeward west and a moisture noise; `Island.grid_zones()` shares the same
  map with `Vegetation`. `shaders/terrain.gdshader` blends 10 photo texture layers
  (`assets/terrain/terrain_*.jpg`, Texture2DArray) with two-tap anti-tiling, macro variation,
  dirt roads from `Island.ROADS` and world-space normal maps.
* `Vegetation` scatters ~20 species (`assets/vegetation/plant_db.gd`, meshes in
  `assets/vegetation/meshes/`, one 8×8 atlas) per zone. Near: one MultiMesh per species
  (`Near_<id>`, `shaders/veg_near.gdshader`) rebuilt from 80 m cells around the camera when
  it moved > 12 m. Far: chunked impostor MultiMeshes (`FarBig_*`, `FarMid_*`, `FarSmall_*`,
  `shaders/veg_impostor.gdshader`, 8 azimuths × 3 elevations + top). Near and far cross-fade
  with a screen-door dither. `apply_vegetation_quality(density, dist)` is the preset hook.
  Near MultiMeshes cast no shadows; trees / palms / rocks within `SHADOW_NEAR` (80 m × range
  scale) are moved into a shadow-casting twin (`NearShadow_<id>`), which keeps the shadow
  pass small on dense slopes.
* The small cays get a 4 m terrain patch (`CayPatch_<i>`) with a smooth waterline ramp over
  the sunk LOD0 chunk; the water shader filters the sea-floor texture by hand so the foam
  line follows the cay shape and not the 20 m grid.
* Vegetation colour by zone: `Island` publishes the global shader uniforms `veg_zone_tex`
  (R dry scrub, G montane, B ravine bed) and `veg_zone_rect` (declared in `project.godot`);
  `veg_near` / `veg_impostor` grade rainforest crowns to deep blue-greens with it and leave the
  leeward scrub olive.
* The volcano (`Island._eval`, peak 0): flat crater floor (r < 110 m), rim and bowl, a steeper
  upper cone and 8 radial barrancas (`RAVINE_ANGLES`, none on the south face where the
  SPEEDSEAT monument sits); ravine beds get dense, darker forest. A sharp rim crest sits at
  r ~192 m. The barrancas (`_ravine_depth`) start 150 m out, meander (domain-warped course),
  have one tributary each, rounded walls, and get wider and shallower towards the coast
  (~88 m deep under the cone); `vegetation.gd` plants their beds (`Island.grid_curvature`)
  with extra canopy / kapok. `LifeLayout._falls_site` searches the terrain, so the falls
  follow the barranca shapes. Above
  `Island.SUMMIT_BARE` (298-341 m, ~70-80 % of the peak) the cone is bare: rock zone weight,
  jungle removed, `vegetation.gd` swaps trees for sparse grass, fern, thornbush and dark
  boulders (dark boulders also line the rim), and `terrain.gdshader` pulls the volcanic rock
  layer to cool dark basalt with procedural scree streaks and lava tongues in a polar frame
  round `crater_center` (they read at any distance, unlike the normal-map taps), plus a pale
  sulphur / ash crust on the crater floor.
* Vegetation impostors: `species_rock` (1 rock, 2 = island_tree_03, whose bake includes a pale
  rock slab that read as white specks from above; darkened in the shader). The impostor normal
  and near leaf atlases are filled behind the alpha (push-pull), so mip edges never pick up
  white or zero texels.
* Airfield lights (`scripts/world/airport_lights.gd`, `shaders/airport_lights.gdshader`): one
  MultiMesh of glow sprites (runway edge, threshold / end, PAPI, REIL, approach stub, taxiway
  centreline / edge, tower beacon). `lights` follows the hour (`AirportLights.night_factor`);
  the PAPI colour (`AirportLights.papi_is_white`, unit-tested) is computed per box in the
  shader from the camera angle; sprites keep a minimum on-screen size (clip-space, using the
  `viewport_h` uniform) and do not fade with distance at night, so the lit runway reads from
  5+ km. Night glow (`shaders/airport_glow.gdshader`, one draw call): tower cab, hangar doors,
  terminal windows and the floodlight pools under two apron poles; Forward+ adds two
  OmniLights there.
* Dusk / night (`environment_builder.gd` `set_hour`): from a low sun on, a flat cool twilight /
  moonlight fill takes over part of the sky ambient and the exposure rises at night, so the
  ground stays readable. The sky shader draws an orange / pink afterglow band at the real sun
  azimuth (`twilight`) and stars (`stars`); the global uniforms `sunset_glow` / `sunset_dir`
  give the water the afterglow reflection and darken the lagoon with the land.
* Renderer colour spaces: gl_compatibility hands source_color textures / uniforms through as
  sRGB values, Forward+ decodes them to linear (and treats vertex colours and constants as
  linear). Shaders tuned on Compatibility therefore re-encode (`pow(1/2.2)`) before fixed
  normalisations or grading and decode constant colours in Forward+ (`terrain`, `paved`,
  `veg_near` / `veg_impostor` `to_grade_space`, `water` / `sky` `tuned()`, airport shaders).
* Graphics presets (`scripts/settings/graphics_settings.gd`) scale vegetation density and
  range, terrain texture / normal-map range, shadows, and the Forward+ extras (SSAO on HIGH,
  SSAO + SSIL on ULTRA).
* The asset pipeline (Poly Haven download, Blender plant bakes, packing, compression) is in
  `tools/asset_pipeline/` (`build.sh`); its results in `assets/` are committed.

## Testing
* Headless logic tests: `godot --headless --path flightsim -s tests/run_tests.gd`
* Screenshots: `xvfb-run -a -s "-screen 0 1920x1080x24" godot --path flightsim --rendering-driver opengl3 --write-movie out/frame.png --fixed-fps 30 --quit-after N -- --shot=<view>`
  (`main.gd` understands user args after `--`, see its header comment).

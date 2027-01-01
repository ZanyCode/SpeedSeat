# SpeedSeat Flight (Unreal Engine 5.9)

A Cessna 172 over a Caribbean volcano island, made for the SpeedSeat motion seat. Successor of the Godot flight sim in `../flightsim/`.
The seat gets an F1-25 motion packet (packetFormat 2172) on UDP `127.0.0.1:20777`, exactly like the Godot version, so the SpeedSeat
backend needs no change; the Telemetry view shows "SpeedSeat Flight".

## Playing
- Packaged game: `Start-FlightSim.bat` (DirectX 12; `Start-FlightSim.bat compat` starts with DirectX 11 for old GPUs such as a GTX 965M; the player finds the same as a switch in the menu under Erweitert).
- Graphics: Esc → Grafik: Niedrig / Mittel / Hoch / Episch / Kino, switchable without restart; first start detects the GPU.
- Controls (Esc → Steuerung, saved in `Saved/controls.ini`): Thrustmaster T150 = ailerons on the wheel, paddles = elevator that stays
  where you leave it (right = nose up), D-pad = rudder / flaps, pedals = throttle / brake. Keyboard: W/S elevator, A/D ailerons, Q/E rudder,
  Shift/Ctrl throttle, F/V flaps, B brake, P parking brake, Home/End trim, C camera, R reset, H HUD, F1 all keys.
- The first start asks what to fly (mouse; arrows + Enter or the number; steering wheel or D-pad + any wheel button). Later starts
  propose the last choice; Esc → tab "Fahrzeuge" changes it any time. Saved in `[aircraft] type`;
  `-aircraft=eurofighter`, `-aircraft=modellflugzeug` or `-aircraft=jeep` for one run. The list is `Craft.h`.
- Model plane (30 cm, 20 g, stalls at about 4 m/s, 11 m/s at most): starts at the edge of a wood, needs 5 to 6 m of run at full power and then the
  stick back, flies level hands off with about half throttle, glides 7 m per metre of height without the motor, stalls with the stick held back; wheel = bank,
  paddles / stick = climb. It bounces off trunks, branches, roots, walls, ground and water. Taps below 2.4 m/s do nothing,
  harder hits bend and tear off propeller, wings, tail, fin or wheels, and it flies the way it then would. 2.5 s after a wreck came to rest a whole one goes on
  from where it flew 3 s before (R: from the start).
- Jeep: drives anywhere on the island and starts at its own course (ramps, washboard, banked curves, hill, crater, boulders) in the savanna 1.6 km north of the runway.
  It drifts easily (throttle in a curve, or the handbrake) and is caught by steering into the slide: the front wheels then turn as far as the direction of travel and beyond, at any speed.
  Wheel + pedals (left / right paddle: forwards / backwards) or W, S (brakes, then backwards), A, D; P handbrake, V puts it back on its wheels, F horn, R back to the course. It takes no damage.
  The seat moves as in a car, not as in the aircraft: it shows the forces (right-hand curve = seat left, gas = back, brakes = forward) and lies on slopes as the jeep does.
  Test run: `-aircraft=jeep -autopilot -nomenu -telemetryport=20999` drives laps and logs a line per second.
  `-aircraft=jeep -jeepcheck -nomenu -telemetryport=20999` also steers, rolls it over and drives across the island, takes pictures and quits.
- On foot (`-aircraft=zufuss`): starts on the plaza of the village. Mouse to look, W A S D to walk, Shift runs, Space jumps, swims in deep
  water; steep slopes, walls, trunks and thick branches stop you, swamp and water slow you down, falls do no harm. The seat stays level.
  G gets out of the standing Cessna, Eurofighter or jeep, and in again when you are next to it; it waits where you left it.
  Anywhere else G (or the model plane in Esc → "Fahrzeuge") throws the model plane from where you stand or swim, in the direction you look or
  the nearest one with room. Once it stands on the ground or water, G lets you go on by foot from there; R throws it again from where you stood.
  Test run: `-aircraft=zufuss -toycheck -nomenu -telemetryport=20999` does this at five places, logs lines `ToyCheck`, takes pictures and quits.
  T puts the **radio-controlled car** down in front of your feet instead; standing still, G or T goes on on foot from where the car is.
  Test run: `-aircraft=zufuss -rccheck -nomenu -telemetryport=20999` (village, edge of the wood, runway, beach; lines `CarCheck`).
- Radio-controlled car (1:10 buggy, 42 cm, 1.8 kg, four-wheel drive, 45 km/h): starts in the village. Steering, gas and brake like the jeep, Space or the
  button of the parking brake (held) is the handbrake: it locks the rear wheels for turns on the spot. A gyro steers into slides, in the air it straightens
  itself, on its roof it flips back after a second, in deep water it goes back to the last dry place. It takes no damage. `RcCarModel.*`, tests in `Tools/rccar_desk`.
- Apache (`-aircraft=apache`): made to be easy, it hovers hands off. Wheel turns the nose, paddles or W / S fly faster, slower and backwards (it keeps the speed it has),
  throttle climbs, brake sinks, Q / E slide sideways. It slows down above the ground, stops above water, climbs over hills by itself and lands anywhere; G gets out.
  A light bump pushes it away, a harder one breaks the tail rotor: it spins and can still be set down softly with the throttle. Weapons as in the Eurofighter, but usable
  everywhere: gun (Space) shoots where you look, X held fires small rockets, with a target locked a guided one, Y flares. `HeliModel.*`, `HeliAim.h`, tests in `Tools/heli_desk`.
- The camera behind the Eurofighter follows its nose up and down, through a loop as well; rolls leave the horizon level. Test run:
  `-aircraft=eurofighter -airborne -jetcamcheck -nomenu -telemetryport=20999` (dives, loop, roll, low climb; lines `JetCam`, pictures `jetcam_*.png`, quits).
- In the jet the throttle lights the afterburner above 80 %, the flap keys (F/V) work the landing gear, the brake is the airbrake in the
  air, and the elevator paddles spring back to neutral: hands off, the flight control computer holds the path. The seat moves like in the
  Cessna (bank left = seat left, nose up = seat back); only jumps are smoothed out (`JetSeatCues.h`).
- Time of day and how fast it runs: Esc → Tageszeit. Sound: Esc → Ton (5 volume sliders).
- Arcade fight over Isla Tormenta (a game, nothing about it is meant to be realistic): who flies near is warned, then slow rockets with fat smoke trails come up. Turn away, fly under 60 m over the water, turn hard at the last moment, or disable the six launchers with the Eurofighter (missiles X, cannon Space, flares Y; two missiles or one good burst each, everything refills). The third hit ends the flight. Then you may land. Menu: "Garnison: friedlich / verteidigt sich", "Werfer wieder aufstellen".
- Land anywhere, stand still and press G to get out: walk, run, explore, and press G beside the aircraft to get in and fly off again. The map shows where it is parked, the panel how far away. A hard landing is repaired meanwhile. Test: `-landcheck` (with `-aircraft=cessna|eurofighter`) plays such a visit on Isla Tormenta.
- 31 easter eggs, 9 of them on Isla Tormenta, most of those only on foot: fly low, the HUD tells you when you found one (counter in the menu, saved).
- Settings file: `Saved/settings.ini` ([telemetry] gains and signs, [graphics], [audio], [time], [eggs]).

## Minimum hardware (binding for every change)

The game has to run **at 40 fps or more on this laptop**, at 1080p, on the graphics setting `Niedrig` with DirectX 11,
and still look good there:

| Part | Target |
|---|---|
| Processor | Intel Core i7-5700HQ, 4 cores / 8 threads, 2.7 GHz (2015) |
| Memory | 16 GB |
| Graphics card | NVIDIA GeForce GTX 965M (feature level 12_1, no mesh shaders, no useful ray tracing) |
| System | Windows 10 Home 22H2, game on an SSD |

What follows from it:

- Every effect needs a version for `Niedrig`: no Lumen, no virtual shadow maps, no Nanite, no volumetric clouds, nothing
  that exists only with DirectX 12 or shader model 6. Check each new asset with `ssf.py shots ... --gfx 0 --dx11`.
- Every mesh with more than a few hundred triangles needs LODs, every texture mips and a sensible maximum size.
- Expensive things belong to a higher setting (`Config/DefaultScalability.ini`, `FlightGameMode.cpp`), never into all of them.
- Budget on the development PC (Ryzen 9 5900HX, RTX 3070 Laptop) with `Niedrig`, DirectX 11, 1080p, measured with
  `ssf.py perf ... --gfx 0 --dx11`: **graphics card at most 4 ms, game and render thread at most 14 ms each**. This is an
  estimate (the graphics card there is about 5.5 times slower, the processor about 1.6 times), not proof. Proof is only a
  measurement on the laptop.
- With DirectX 11 the measured time of the graphics card contains the time it waits for the processor. If it is equal to
  the render thread's, the processor is the limit; `ssf.py bench --dx12` shows what the card really needs.

**Where it stands** (2026-12-27, packaged game, `Niedrig`, DirectX 11, 1080p, development PC, graphics card 90 to 99 % busy): the lagoon view
takes the graphics card **about 7 ms, the target is 4 ms** (estimated 38 ms on the laptop, 25 ms would be 40 fps). It is the slowest
of the fixed views. Geometry is the limit there, not pixels: 50 % resolution instead of 75 % saves 0.4 ms, no water 0.1 ms, no sun
shadows 0.2 ms, but all view distances at a quarter save 1.8 ms.
By group (`--vars hide=...`): without the trees 4.8 ms, without houses and props 6.5, without the other plants 6.8; ground cover
and landscape make no measurable difference. The trees were measured with a last LOD of 74 to 198 triangles, seen up to 9 km.

**Measuring on the laptop**: copy the packaged folder, double-click `Benchmark.bat`, wait about 5 minutes, send back
`Benchmark-Ergebnis.txt` (next to it). It runs `-bench`: a flight, fourteen fixed views (four of them on the military island) and two jeep drives on `Niedrig` with
DirectX 11, then on `Mittel` if there were 50 fps. It uses its own settings folder, sends nothing to the seat, and the file
has no computer or user names. `ssf.py bench [--pkg <folder>] [--only jeep+dorf]` does the same here; `--vars r.Foo=1,r.Bar=0` measures each view again with one console variable changed at a time, which is the quickest way to see what something costs
(`hide=trees`, `plants`, `props`, `grass` or `land` leaves that group out).

## Assets
The models, textures, sounds and the map go through Git LFS to a server of our own, `https://assets.zanytek.org`, for approved people only.
`../.lfsconfig` points Git to it; GitHub, which is public, holds a small text file (placeholder) for each of them.

### Setup, once per clone
```
powershell -ExecutionPolicy Bypass -File tools\assets\setup.ps1
```
Run it in the folder of the repository, in a new clone as well as in an old one. It asks for the login (from Tobi, ZanyCode on GitHub; Windows
remembers it), downloads the assets, installs the Git hooks and checks the result. It ends with "Done" or with "NOT SET UP" and the reason.
Running it again repairs a clone and continues an interrupted download. Git LFS itself comes with Git for Windows.
From then on `git pull` brings assets along and `git push` uploads yours.

- **Without a login** the rest of the repository works as before and Git asks for nothing. The simulator can then only be built after generating
  all assets yourself: set the environment variable `SPEEDSEAT_SKIP_ASSET_CHECK=1` and follow all steps in "Building from source". To play,
  download `SpeedSeatFlight-win64.zip` from the [releases](https://github.com/ZanyCode/SpeedSeat/releases).
- **What is there**: `Content/Flight` and `Content/Maps` (all generated models, textures, materials and the map) and `Content/Data/audio/*.ssad`
  (the recordings). With them only steps 4 and 6 of "Building from source" are needed.
- GitHub Actions does not get the assets.

### Checks
| When | What | If something is wrong |
|---|---|---|
| Every compile and packaging, every start of the Unreal editor (also for scripts) | `tools/assets/verify.ps1`: no placeholders, nothing missing, Git LFS and its hooks active | Compile, packaging and scripts stop with the reason and the command above; the editor shows it in a window |
| Every commit (hook, installed by the setup) | `tools/assets/guard.sh`: no asset outside Git LFS, no other file over 1 MB in `flightsim-unreal/` | The commit is refused, with the commands to repair it |
| Every push, on GitHub (`check-assets.yml`; not with `[skip ci]` in the commit message) | the same, for people without the hook | The check turns red. The file is public by then, so take it out of the branch's history |

To check by hand: `powershell -ExecutionPolicy Bypass -File tools\assets\verify.ps1` (prints nothing if all is well).

### Adding and changing assets
**Every new asset goes into Git LFS, never into normal Git.** That happens by itself in the right folder:

- From Fab: `Tools/fab.py add` (next section) puts them into `Content/Fab/`.
- Others: `Content/Added/` (`/Game/Added` in the editor).
- Generated ones: run the script again and commit the changed files in `Content/Flight` and `Content/Maps`, together with `Content/Data/zones_*.png`
  if `make_island.py` ran. `Tools/out/` and `Downloads/` are not versioned, so `build_level.py` needs steps 0 to 3 below once in every clone.
- Recordings: `Content/Data/audio/*.ssad`.
- A new folder in `Content/` needs a line in `.gitattributes` and one in `.gitignore`; a new file type elsewhere a line in `.gitattributes`.
- `build_level.py` rebuilds the map, so what is placed in it by hand is lost on the next run.

Before a push, `python Tools/dev/check_refs.py` names every asset the game needs that is not in Git yet (it would be missing for everybody else).
Then commit and push as usual. `git lfs ls-files` lists what is in Git LFS.

## Finding and adding assets from Fab (Megascans)
`Tools/fab.py` searches Fab, shows pictures of the results and brings the chosen assets into the project, without anybody clicking anything.
All of Quixel's Megascans (about 9400 models and plants, 11000 surfaces, 2200 decals) and Megaplants (50 trees and shrubs) were free there on 2026-12-27.

```
python Tools/fab.py search "mossy cliff" --type 3d-model --count 24 --sheet Tools/out/cliffs.jpg   # look at the picture, then choose
python Tools/fab.py search "beach sand" --type material          # also: decal, hdri; plants are 3d-model
python Tools/fab.py search "coast rock" --source polyhaven       # CC0; to use one, add its id to Tools/fetch_polyhaven.py
python Tools/fab.py show <listingId>                             # real size in metres, texel density, tags, licence
python Tools/fab.py add <listingId> <listingId> [--tier low|mid|high|raw]     # mid = 2K textures (default), high = 4K
python Tools/fab.py library                                      # what the signed-in Epic account owns
python Tools/fab.py restore                                      # downloads what Tools/fab_assets.json lists and Content lacks
```

- Searching works on any PC. `add` and `library` need Unreal 5.9 and use the Fab tools for agents that Epic ships with it, signed in as the Unreal
  editor is. If they report that nobody is signed in: open the Fab tab in the Unreal editor and sign in there once (a person has to do that).
- They open a small project of their own (`Downloads/fab/Intake`) in a minimised second editor and close it again, so the flight simulator can stay
  open. An asset takes about 10 to 30 seconds. The very first Megascan in a new clone takes about 10 minutes, because Unreal compiles Fab's base materials.
- `add` writes the assets to `Content/Fab/Megascans/<3D|Plants|Surfaces|Decals>/<name>/<quality>/...` (`/Game/Fab/...`; do not move them, they refer to
  each other by path), notes them in `Tools/fab_assets.json` with triangle count and size, and adds their folder to `.gitignore`'s exceptions.
  Commit all three; the assets go through Git LFS. Another `--tier` is another path, so change the references and delete the old folder.
- **Placing them**: through the scripts, `build_level.py` rebuilds the map. `find_meshes("/Game/Fab/Megascans/3D/<name>")` gives the meshes for `spawn()`
  or a `ScatterLayer`; call `allow_instances()` for scattered ones and `setup_nanite()` for large rocks (3D scans come with one LOD and without Nanite).
  Surfaces are material instances with separate `T_*_B`, `_N` and `_ORM` textures, which the project's own landscape material can use.
- **Megaplants** are whole trees as skeletal meshes with Nanite foliage and need the plugin `ProceduralVegetationEditor` in `SpeedSeatFlight.uproject`. The
  island scatter only places static meshes. Not tried in the game yet, nor under DirectX 11; Megascans plants are simple static meshes with LODs.
- **Licence**: Fab Standard License. The assets may be used in the published game and shared with the people who work on it, but not passed on by
  themselves, so never put them in normal Git or a public download. Name what the game uses in `CREDITS.md`.
- Search for what is needed instead of copying the catalogue: Fab forbids scraping and allows 500 searches an hour (https://www.fab.com/llms.txt).
- While `add` or `library` runs, the second editor takes commands from any program on this PC (127.0.0.1:8137, no password). It is closed at the end.

## Working on the look: test scenes and pictures

`Tools/dev/ssf.py` is the one entry for everything that starts Unreal. It queues jobs, so several people or agents can share
one PC, keeps the motion seat still (`-telemetryport=20999`) and writes the duration of every job to
`Saved/Overhaul/timings.csv`.

| Command | Use |
|---|---|
| `ssf.py stage Tools/dev/stages/<x>.py --out <dir>` | pictures of a small test scene with one asset, seconds instead of minutes (`Content/Python/stage.py`) |
| `ssf.py shots <list> --out <dir> [--gfx 0 --dx11]` | the fixed review views on the real island (`Tools/shots/review`) |
| `ssf.py level <stage>` | rebuild only a part of the island (`landscape`, `sky`, `places`, ...) or `all` |
| `ssf.py bench` | the laptop's benchmark (see "Minimum hardware"); with `-- -trace=cpu,gpu,frame,region,bookmark -tracefile=<x.utrace>` and `Tools/dev/trace_stats.py <x.utrace>` it shows what the time is spent on |
| `ssf.py budget [SM_Palm] [--bad]` | triangles per LOD, materials, textures and instances of the assets, `!!` = above the laptop's budget |
| `motion_check.py <clip> [--still]` | faults that only show in motion (flicker, boiling grain, pop-in, ghosting) in a folder with every frame of a clip; says where and when, a person or agent then looks at `worst_*.png`. `--selftest` checks the checker. Needs numpy and opencv-python |
| `ssf.py perf`, `compile`, `package` | measuring, compiling, packaging; these wait until nothing else runs |

`package` also places all plants once (`-bakescatter`) and packs the result as `Content/Data/scatter.bin` (not in git), so that
the game does not have to search the ground for hundreds of thousands of plants at every start. If the file does not fit
the layers or, in the editor, the map any more, the game places them itself.

A picture is judged by somebody who sees only the pictures, with the brief `Tools/dev/REVIEWER.md`. 7 of 10 is the goal.

## Building from source
With the assets from Git LFS (see "Assets") only steps 4 and 6 are needed; the others generate the assets. To generate them in a clone
without a login, set `SPEEDSEAT_SKIP_ASSET_CHECK=1` first, otherwise the asset check stops the compile and the editor scripts.

Requirements: UE 5.9, Visual Studio 2022 Build Tools, Python 3 with numpy/scipy/Pillow/numba, Blender 5.2, ffmpeg.

0. `python Tools/make_stars.py` (night sky), `python Tools/make_clouds.py` (cloud map, cloud noise, high clouds); `blender.exe -b -P Tools/build_seagrid.py` (grid of the sea, only when it changes: delete `Content/Flight/Water/SM_SeaGrid.uasset` before); after step 1 also `python Tools/make_seamaps.py` (waves, foam, depth and reef of the sea)
1. `python Tools/make_island.py` (heightmap, erosion, zones, colour map, village layout, sound points; copy `Tools/out/zones/*.png` to `Content/Data/`), then `python Tools/make_groundcover.py` (which ground lies where, for the close-up view), then `python Tools/match_meadow_ground.py --new` (gives the meadow in the colour map the mean colour of the grass on it; `Content/Python/import_island_color.py` imports only that map)
2. Blender scripts (`blender -b -P Tools/<script>.py`): `build_cessna.py`, `build_cessna_damage.py` (after it: the break-off parts), `build_eurofighter.py`, `build_cockpit.py`, `build_vegetation.py`, `build_buildings.py`, `build_people.py` and `build_crew.py` (people, driver, pilot; before them once `python -I Tools/fetch_people.py` and `python Tools/make_people_textures.py`; import: `Content/Python/import_people.py`), `build_eggs.py`, `build_life.py`
   Cessna: `python Tools/make_livery.py`, `make_panel.py` and `make_cabin_textures.py` before `build_cessna.py` and `build_cockpit.py` (its shape is in `cessna_shape.py`,
   previews with `preview_cessna.py`); `SSF_STAGE=cessna` with `build_level.py` imports only the Cessna.
   Eurofighter textures before its Blender script: `python Tools/make_eurofighter_livery.py`, `python Tools/make_eurofighter_panel.py`; `build_eurofighter_cockpit.py` makes the cockpit, `build_eurofighter.py` the outside, then `make_eurofighter_mirrors.py` the picture in the mirrors.
   Model plane: `python Tools/make_modelplane_textures.py`, `blender -b -P Tools/build_modelplane.py`, then `build_level.py` with `SSF_ONLY=modelplane` (no level build). After changes to
   `build_vegetation.py` also run `blender -b -P Tools/make_tree_limbs.py` (branches and roots as obstacles, `TreeLimbs.inl`).
   Landmarks: `python Tools/fetch_polyhaven.py`, `python Tools/make_landmark_textures.py`, `blender -b -P Tools/build_landmarks.py` (after `build_eggs.py`; `-- ruin` for one,
   previews with `preview_landmarks.py`); materials are described in `Tools/landmark_materials.json`, the `places` stage imports them.
   Plants: `python Tools/make_leaf_sprites.py` (leaves cut out of the Poly Haven scans of step 3), `blender -b -P Tools/make_veg_cards.py` (twigs, fronds and
   grass as pictures with normals, 6 minutes), `make_tree_cards.py` (whole trees as pictures for the distance; again after changes to shapes or leaf colours), `build_vegetation.py`, then `SSF_STAGE=vegetation`; the undergrowth comes from Fab (`SCAN_PLANTS` in `build_level.py`).
   `SSF_ONLY=eurofighter` with `build_level.py` imports only the jet and leaves the level alone.
   Apache: `blender -b -P Tools/build_apache.py` (`-- --preview` for pictures, `-- --small` for a quick look; it needs Pillow, which the Python inside Blender lacks: `python -m pip install --target <folder> --python-version 3.13 --only-binary=:all: pillow`
   with the version that Blender has, `PYTHONPATH=<folder>` and `blender --python-use-system-env`), then `build_level.py` with `SSF_ONLY=apache`.
   Radio-controlled car: `blender -b -P Tools/build_rccar.py` (`-- --preview` for pictures), then `build_level.py` with `SSF_ONLY=rccar`.
   Jeep and its course: `python Tools/make_jeep_textures.py`, `blender -b -P Tools/build_jeep.py` (`-- --render` for previews), then `Content/Python/import_jeep.py` in the editor (needs the ground textures of `build_level.py`, no level build).
   Course of the jeep: `python Tools/make_course_textures.py` (compiles the shape of the course with Visual C++), `blender -b -P Tools/build_course_props.py` (`-- --render` for previews), then `Content/Python/import_course.py`; also after a change of the ground shader (`GROUND_HLSL`) or the colours of the landscape in `build_level.py`. At the end always `Content/Python/bake_course.py`: it works out the finished meshes and saves them in `Content/Flight/Jeep/Ground` (about 22 MB), which the game only loads; repeat it also after an island build that moves the ground under the course (the game log then says so). Without these files the game works the course out itself while it runs. Test scene: `Tools/dev/stages/course.py`.
3. `python Tools/fetch_polyhaven.py`, `python Tools/fetch_freesound_audio.py`, `python Tools/fetch_commons_audio.py batch Tools/audio_batch.txt`, `python Tools/prepare_audio.py`
4. `Build.bat SpeedSeatFlightEditor Win64 Development -Project=<path>/SpeedSeatFlight.uproject`
5. Level: `UnrealEditor.exe SpeedSeatFlight.uproject -ExecutePythonScript=Content/Python/build_level.py` (env `SSF_QUIT=1` closes the editor afterwards)
   After changes to the meadow material only: `Content/Python/build_field_grass.py` in the editor, no level build.
6. Package: `RunUAT BuildCookRun -project=... -platform=Win64 -clientconfig=Shipping -build -cook -stage -pak -iostore -archive -archivedirectory=Build/Package`
   (Shipping for players: a Development package opens Unreal's trace control port TCP 1985 on all adapters, and Windows asks
   for a firewall exception on the first start; the game itself asks once for the home network, see "Playing together")

Playing together: two games of the same version in one home network find each other by themselves (`FlightNet.h`), without a host or a menu.
Every game broadcasts on UDP 20790 (20791-20793 for more games on one PC) and sends its own state 60 times a second to the others, which show it as a
second `ACessnaPawn` (`RemotePawn.cpp`). Each PC computes only its own flight: no collisions between players yet, broken-off pieces and the time of day
are not shared. Raise `FNetState::VersionValue` with every change of the packet. Windows asks once per PC (and folder) whether the game may use the
network; without that the other one is not found. Off with `-nonet` and in photo, demo, tour and jeepcheck runs. Test with two copies of the package:
`-nomenu -telemetryport=20999 -netcheck=look` (`look` = camera on the other one, `out` gets out, `walk` walks, `break` damages; logs `NetCheck:` lines,
pictures in Saved/Screenshots/net_*.png).

Tests: `UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecCmds="Automation RunTests SpeedSeat;Quit" -unattended -nullrhi`
(25 tests: jet and seat limits, flight model against the C172 POH and the physics review, sound clips and offline sound renders into `Saved/AudioRender`).

Review screenshots: `UnrealEditor.exe SpeedSeatFlight.uproject /Game/Maps/Island -game -shotlist=Tools/shots/<list>.txt`
(photo runs freeze the easter-egg animations; `python Tools/egg_shots.py <list>` writes one proof photo per egg from
`Tools/out/eggs_placed.json`). Demo flight with screenshots `-demo=60`, audio recording `-recordaudio=60,name`.

Sightseeing flight: `-tour[=seconds]` (default 1800) - the autopilot flies 16 waypoints over all highlights, the camera
alternates chase / cockpit / orbit, the game quits at the end. Used for the showcase video and the 30-minute endurance
test; `python Tools/telemetry_check.py 1850 report.json` listens on UDP 20777 meanwhile (stop the SpeedSeat backend first)
and reports packet rate, format and the longest gap.
`-telemetryport=20999` sends the seat packets of a run somewhere else, so tests do not move the seat; `SpeedSeat.Seat.FlightPackets` with that
option and `python Tools/seat_packets.py 20999 170 <log> --limits` check the jet's seat cues from take-off to landing.

Performance (RTX 3050, 1080p, all ten review motifs): Episch 42-77 fps, Niedrig 100-220 fps; table in the review folder
(`Saved/Kritik/leistung-perf149.md`).

**Arcade fight** (`FortCombat`, `FortFight` rules, `FortWeapons` Eurofighter, `FortPilot`): `python Tools/fight_desk/run.py` plays the tests of the rules without Unreal in seconds, tune the numbers in the two headers with it. In the game: `-forttest=warn|aim|launch|incoming|flares|lock|cannon|disabled|allout` shows and repeats a state (console `fort.test`), `-fortpilot=straight|away|dodge|weave|sneak|attack|guns` lets the computer fly and logs the fight, `-fightpics=<folder>` takes pictures of it, `-nofight` switches it off.

**Isla Tormenta** (`Content/Maps/Tormenta`, streamed into the main map by `FortLevel`): `python Tools/make_fort.py` (shape, colour, maps; reads the roads in `Tools/out/fort_life.json` and `fort_side_roads.json`), `make_fort_nature.py` (plants, rocks, cliffs), `make_fort_ground.py` (gravel, tracks, oil, puddles, low grass), `make_seamaps.py fort`, `blender -b -P Tools/build_breakers.py -- fort`, then `python Tools/dev/ssf.py fort landscape,sea,nature`. The other stages are in `Content/Python/build_fort.py`. More vehicles, buildings and props: `Tools/tormenta/README.md`. The start switch `-fortcheck` logs whether the openings of bunker, silo and submarine pen are open; the editor always shows them closed.

## Layout
| Path | What |
|---|---|
| `Source/SpeedSeatFlight/FlightModel.*` | 6-DOF C172 model (240 Hz), including what missing or bent parts do to it |
| `Source/SpeedSeatFlight/FlightDamage.cpp` | Cessna: contacts with ground, water, trees and solid things, what breaks at which speed. The flight never ends by itself, R resets and repairs |
| `Source/SpeedSeatFlight/FlightObstacles.*` | what is near the Cessna: trees as trunk + crown shapes (no physics bodies), everything else by exact traces |
| `Source/SpeedSeatFlight/CessnaDamage.*` | the visible break-off parts (`SM_CessnaD_*`, import alone with `Content/Python/import_cessna_damage.py`) |
| `Source/SpeedSeatFlight/FlightControls.*`, `DirectInputDevices.*` | input, wheel profiles, binding wizard |
| `Source/SpeedSeatFlight/SpeedSeatTelemetry.*` | seat telemetry (F1-25 packet) |
| `Source/SpeedSeatFlight/CessnaPawn.*` | aircraft, cameras, cockpit animation, demo/shot modes |
| `Source/SpeedSeatFlight/JetModel.*`, `JetSeatCues.h`, `JetSound.*`, `EurofighterRig.*`, `PlayerModel.h` | Eurofighter: fly-by-wire flight model, seat limits, sound, 3D model and cockpit displays; `PlayerModel` switches between the aircraft (desk tests: `Tools/jet_desk`) |
| `Source/SpeedSeatFlight/JeepModel.*`, `JeepRig.*`, `JeepSound.*` | jeep: driving model on four sprung wheels, 3D model, sound (desk tests: `Tools/jeep_desk`) |
| `Source/SpeedSeatFlight/Campaign*` | the campaign "Omas Stuhl", eight missions: story, rules, displays (`Tools/dev/CAMPAIGN.md`; tests without Unreal: `Tools/headless/run_campaign_tests.sh`) |
| `Source/SpeedSeatFlight/WalkModel.*`, `WalkPawn.cpp`, `WalkSound.*` | the person on foot: movement, ground, start, getting out and in, footsteps (desk tests: `Tools/walk_desk`, checks in `WalkScenarios.h`) |
| `Source/SpeedSeatFlight/JeepCourseShape.h`, `JeepCourse.*`, `JeepCourseBake.h` | shape of the course, the actor that lays it over the landscape, and its finished meshes as files |
| `Source/SpeedSeatFlight/JeepCourseLook.h` | what is only seen of the course, never felt: small relief, apron, grass (also used by `Tools/make_course_textures.py`) |
| `Source/SpeedSeatFlight/Craft.h`, `ToyModel.*`, `ToyRig.*`, `ToySound.*`, `TreeLimbs.inl` | list of everything to fly or drive; model plane: flight model with bouncing, 3D model, sound, branches and roots of every plant (generated) |
| `Source/SpeedSeatFlight/RcCarModel.*`, `RcCarRig.*`, `RcSound.*` | radio-controlled car: driving model, 3D model with arms, shocks, antenna, dust and shade, sound |
| `Source/SpeedSeatFlight/HeliModel.*`, `HeliAim.h`, `HeliRig.*`, `HeliPawn.cpp`, `HeliSound.*` | Apache: flight model, where the gun points, 3D model with rotors, gun, displays and dust, its part of the pawn (cameras, network), sound (desk tests: `Tools/heli_desk`) |
| `Source/SpeedSeatFlight/FlightAudio.*` | mix of the Cessna, synthesised effects, recorded ambience, soundscape |
| `Source/SpeedSeatFlight/EngineSound.*`, `ThirdParty/FiringOrder` | piston engines of the Cessna and the jeep, simulated live from rpm, throttle and damage (desk tests: `Tools/engine_desk`) |
| `Source/SpeedSeatFlight/FlightHUD.*`, `HudText.*`, `CanvasPen.h`, `HudStyle.h` | instruments; text in its exact pixel size (never scale a canvas font, that is what looked pixelated), shapes with smooth edges, the colours and what each of them means |
| `Source/SpeedSeatFlight/FlightMap.*`, `Tools/make_map.py`, `Content/Python/import_map.py` | small map, large map (action `map_toggle`, key M) and the ground of the jet's map display. After a change of an island's terrain, roads or buildings run `make_map.py`, then `ssf.py py Content/Python/import_map.py`, and commit `map.json` with the pictures |
| `Source/SpeedSeatFlight/FlightMenu.cpp`, `ControlRows.h`, `MenuScene.cpp` | the menu (part of `AFlightHUD`), what can be bound, the camera on the own vehicle behind the menu. Pictures of all pages and of the instruments of every vehicle: `-menushots`, only some with `-menuonly=grafik+hud_` |
| `Source/SpeedSeatFlightLoading`, `Content/Data/menu`, `Content/Splash` | loading screen from the first second; pictures of the vehicles for the menu. Take them again with `python Tools/menu_pictures.py` when vehicles or island look different |
| `Source/SpeedSeatFlight/FlightDayNight.*`, `FlightEggs.*`, `FlightLife.*` | day/night (light table by sun height, for trials `-lighttable=<file>`; clouds of `Niedrig` painted into a panorama, `flight.CloudTiles`), easter eggs, boats/birds/dolphins |
| `Source/SpeedSeatFlight/IslandScatter.*` | vegetation scatter from the zone maps |
| `Source/SpeedSeatFlight/FieldFlora.*`, `FloraShapes.*`, `Content/Data/groundcover.png` | 12 plants and 8 insects, also computed at the start: `FloraShapes` builds them, `FieldFlora` sows them by area (meadow, wood edge, beach, swamp from `groundcover.png`) and moves the insects; they go and come with the computed grass |
| `Source/SpeedSeatFlight/FieldGrass.*`, `Content/Python/build_field_grass.py` | the meadow: every blade is computed when the game starts and laid out around the camera, the material gives it shape, wind and colour; nothing of it is stored in the package. In dry open land (colour map more red than green) the same blades are tall, dry and in tufts. `-altesgras` (or key N in development builds) shows the old grass cards, `-ohnegras` nothing at all, for measuring |
| `Content/Python/build_level.py`, `places.py` | builds the level: materials, landscape, water, sky, airport, village, harbour, eggs, life |
| `Tools/` | generators (island, textures, Blender models, audio) |

Credits and licences: `CREDITS.md`. `NOTICES.txt` must be added to the NOTICES.txt that Unreal puts into the package.

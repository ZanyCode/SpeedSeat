# The military island: plan and who owns what

Read `Tools/dev/ARTIST.md` first (rules, tools, reporting); this file adds to it and wins where they differ.

**What the player gets**: a second island, **Isla Tormenta**, 11 km east of the volcano island: a drowned crater whose bay is a
hidden naval harbour, with an airfield, a camp, a command bunker behind a blast door, a submarine pen in the cliff, a rocket silo
and a radar dome on the summit. Lorries drive, people work. Whoever flies near is warned, then shot at with rockets. In the
Eurofighter you can dodge, drop flares and shoot back with missiles and the cannon. When all six launchers are destroyed the
garrison gives up: then you land, get out (G) and explore on foot. A minimap shows both islands, the danger zone and the way.

**Tone**: adventure film, not war report. A made-up garrison with its own emblem (black storm bird on ochre), no flags, badges or
names of real countries, armies or makers. People are never shown wounded or dead: they run to shelter, crew leave a launcher
before it blows up, at the end they put their hands up or wave. Humour is welcome in what there is to discover.
**The secret** in the deepest room of the bunker: their wonder weapon is a gigantic SpeedSeat motion seat on three spindles.

## Facts
- Positions: `Tools/fort_layout.json` (metres from the island's centre; world = centre + local). Heights: `Tools/out/fort_meta.json`,
  written by `Tools/make_fort.py`. Until it exists use `z` of the pads.
- The island is a level of its own, `/Game/Maps/Tormenta`, built only by `Content/Python/build_fort.py` with stages like
  `build_level.py` (`ssf.py fort <stage>`); the game streams it in after the start (`FortLevel.cpp`). **Nobody changes `Island.umap`.**
- Places are put in by one module per area, called by `build_fort.py`: `fort_buildings.py`, `fort_vehicles.py`, `fort_people.py`,
  `fort_nature.py`, each with `build(c)` and an own folder of actors. Edit only your own module.
- C++: `FortState.h` is the contract between combat, life, map and sound. Extend it only by adding, tell the others in `changes.md`.
- Assets: `/Game/Flight/Fort/<Area>`. Pictures and logs: `Saved/Overhaul/fort_<area>/`.
- News that others need: one line in `Saved/Overhaul/fort/changes.md`; read it before each round.

## Areas (the ratings always use these names)
| Area | Owner's work | Files |
|---|---|---|
| fort_terrain | island shape, ground, coast, sea around it, plants, rocks, streaming | `make_fort.py`, `build_fort.py`, `fort_nature.py`, `FortLevel.*` |
| fort_buildings | airfield, camp, harbour, bunker, submarine pen, silo, radar, interiors, what there is to discover | `build_fort_buildings.py`, `fort_buildings.py` |
| fort_vehicles | rocket launchers whole and destroyed, rockets, radar cars, lorries, patrol boats, submarine, jet weapons | `build_fort_vehicles.py`, `fort_vehicles.py` |
| fort_people | soldiers and crews, poses and walk cycles, hair, faces, variety | `build_fort_people.py`, `fort_people.py` |
| fort_life | lorries on the roads, patrols, routines, alarm, giving up | `FortLife.*` |
| fort_combat | rockets, launchers' aim, warnings, flares, missiles, cannon, damage, tests | `FortCombat.*`, `FortWeapons.*` |
| fort_effects | smoke trails, explosions, fire, tracers, flares, sound of all of it | `FortEffects.*`, `FortSound.*` |
| fort_map | minimap, large map, markers, threat and weapon display | `FlightMap.*`, HUD files |

## Limits
- Laptop budget as in the README. The island may add **at most 1 ms** on `Niedrig` DX11 to a view that shows it, and nothing
  measurable to views of the main island. Everything that moves stands still when it is far away or out of sight.
- The game's zip is 1.7 GB of GitHub's 2 GB. **All new areas together: 200 MB** (terrain 60, buildings 50, vehicles 35, people 25,
  effects and sound 20, map 10). Use what the project has (kit, rocks, plants, people, textures) before adding new things.
- The motion seat: no new jolts. Hits, blasts and cannon go through the limits in `JetSeatCues.h` / `SeatMotion.h`; check with
  `Tools/seat_packets.py ... --limits`. Every start of the game with `-telemetryport=20999` (ssf.py does it).
- The controls page, wheel buttons and keys: new actions go through `ControlRows.h` like all others, and must not collide.
- Git: branch `claude/project-thread-jbuein`, local commits only, own paths only. About 170 files under `Content/Flight` were already
  changed and 860 were untracked before this work began: they are not yours, never commit, reset or delete them.
- Four old Unreal processes (started 27 and 28 December) belong to earlier work: leave them alone.

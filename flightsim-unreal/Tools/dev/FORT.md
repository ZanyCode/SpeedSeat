# The military island: plan and who owns what

Read `Tools/dev/ARTIST.md` first (rules, tools, reporting); this file adds to it and wins where they differ.

**Decided on 30.12.: the island is built WITHOUT combat.** No rockets that fly, no weapons, no target or threat displays, no
explosions, no destroyed launchers, no conditions before landing. This wins over every older line here, in `changes.md` and in briefs.

**What the player gets**: a second island, **Isla Tormenta**, 11 km east of the volcano island: a drowned crater whose bay is a
hidden naval harbour, with an airfield, a camp, a command bunker behind a blast door, a submarine pen in the cliff, a rocket silo
and a radar dome on the summit. Lorries drive, people work. The garrison is bored and glad about visitors: from the first minute
anybody may fly over, land, drive in or walk (G), look at everything and explore the open bunker. They wave, salute, turn their
heads at a low pass and say a line. The launchers are parked scenery. A minimap shows both islands and the way.

**Tone**: adventure film, not war report. A made-up garrison with its own emblem (black storm bird on ochre), no flags, badges or
names of real countries, armies or makers. People are never shown wounded, dead or afraid. Humour is welcome in what there is to discover.
**The secret** in the deepest room of the bunker: their wonder weapon is a gigantic SpeedSeat motion seat on three spindles.

## Facts
- Positions: `Tools/fort_layout.json` (metres from the island's centre; world = centre + local). Heights: `Tools/out/fort_meta.json`,
  written by `Tools/make_fort.py`. Until it exists use `z` of the pads.
- The island is a level of its own, `/Game/Maps/Tormenta`, built only by `Content/Python/build_fort.py` with stages like
  `build_level.py` (`ssf.py fort <stage>`); the game streams it in after the start (`FortLevel.cpp`). **Nobody changes `Island.umap`.**
- Places are put in by one module per area, called by `build_fort.py`: `fort_buildings.py`, `fort_vehicles.py`, `fort_people.py`,
  `fort_nature.py`, each with `build(c)` and an own folder of actors. Edit only your own module.
- C++: `FortState.h` is the contract between life, map and sound. Extend it only by adding, tell the others in `changes.md`.
- Assets: `/Game/Flight/Fort/<Area>`. Pictures and logs: `Saved/Overhaul/fort_<area>/`.
- News that others need: one line in `Saved/Overhaul/fort/changes.md`; read it before each round.

## Areas (the ratings always use these names)
| Area | Owner's work | Files |
|---|---|---|
| fort_terrain | island shape, ground, coast, sea around it, plants, rocks, streaming | `make_fort.py`, `build_fort.py`, `fort_nature.py`, `FortLevel.*` |
| fort_buildings | airfield, camp, harbour, bunker, submarine pen, silo, radar, interiors, what there is to discover | `build_fort_buildings.py`, `fort_buildings.py` |
| fort_vehicles | parked rocket launchers, radar cars, lorries, patrol boats, submarine, helicopter | `build_fort_vehicles.py`, `fort_vehicles.py` |
| fort_people | soldiers and crews, poses and walk cycles, hair, faces, variety | `build_fort_people.py`, `fort_people.py` |
| fort_life | lorries on the roads, patrols, routines, reactions to visitors | `FortLife.*` |
| fort_effects | dust, exhaust, chimney and kitchen smoke, steam, spray, welding sparks, lamps at night; sound of the base | `FortEffects.*`, `FortSound.*` |
| fort_map | minimap, large map, markers | `FlightMap.*`, HUD files |

## Limits
- Laptop budget as in the README. The island may add **at most 1 ms** on `Niedrig` DX11 to a view that shows it, and nothing
  measurable to views of the main island. Everything that moves stands still when it is far away or out of sight.
- The game's zip is 1.7 GB of GitHub's 2 GB. **All new areas together: 200 MB** (terrain 60, buildings 50, vehicles 35, people 25,
  effects and sound 20, map 10). Use what the project has (kit, rocks, plants, people, textures) before adding new things.
- The motion seat: nothing about it changes. Every start of the game with `-telemetryport=20999` (ssf.py does it).
- The controls page, wheel buttons and keys: new actions go through `ControlRows.h` like all others, and must not collide.
- Git: branch `claude/project-thread-jbuein`, local commits only, own paths only. About 170 files under `Content/Flight` were already
  changed and 860 were untracked before this work began: they are not yours, never commit, reset or delete them.
- Four old Unreal processes (started 27 and 28 December) belong to earlier work: leave them alone.

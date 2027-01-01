# The military island: plan and who owns what

Read `Tools/dev/ARTIST.md` first (rules, tools, reporting); this file adds to it and wins where they differ.

**Decided by Tobi on 31.12.: the fight comes after all** ("Now build the fight system where they fire at the plane and the plane can fire
back to disable their rocket launchers"). This replaces "without combat" of 30.12. **It is for a game and need not be realistic**: simple
arcade behaviour with made-up weapons and made-up numbers, tuned only for fun. No research into real weapons, no real names or data.

## The arcade fight
- **Warn**: from 5 km on the radar sees the plane: radio line and siren, a few seconds later a launcher turns towards it, beeps, then one
  rocket at a time (at most two in the air). Low over the water (under about 60 m) they do not see you: that is the way to sneak in.
- **Rockets** are slow, with a fat smoke trail, easy to see and to dodge: a hard turn at the right moment or a flare (Eurofighter), then
  they fly off and pop. A beginner in the Cessna who turns away at the first warning gets away every time.
- **Hits**: the first two shake the plane, smoke and cost some power, the third ends the flight as a crash does today. After a pause damage
  mends itself. Never two hits within 3 s.
- **Fire back (Eurofighter only)**: missiles that lock on a launcher after about a second in view, and a cannon with generous aim help. Two
  missiles or a good burst disable a launcher. Ammunition refills by itself after a while and at once on the home runway.
- **Apache**: the same fight with eight guided missiles, 38 small rockets in salvos and a gun that shoots where the pilot looks. Away from the island, and while the
  garrison is peaceful, its weapons work as well (`FFortFight::FreeFire`), they only hurt nothing.
- **Six launchers**, each can be disabled on its own and stays so for the session (also after a crash or a change of aircraft). The crew
  runs away first; then bang, smoke, a bent wreck with a white flag. Nobody is ever hurt.
- **All six disabled**: siren off, the garrison hangs out white bed sheets, waves and is as friendly as now: land, explore, everything open.
- **Menu**: "Garnison: verteidigt sich / friedlich" (UFortState::bHostile, saved, default verteidigt sich) and "Werfer wieder aufstellen".
- On the ground of the island, on foot or in a car nobody is fired at. Another player in the network: everybody has the fight on their own PC.

**What the player gets**: a second island, **Isla Tormenta**, 11 km east of the volcano island: a drowned crater whose bay is a
hidden naval harbour, with an airfield, a camp, a command bunker behind a blast door, a submarine pen in the cliff, a rocket silo
and a radar dome on the summit. Lorries drive, people work. The garrison defends itself until its six launchers are disabled (see above); then,
or with the peaceful garrison of the menu, anybody may land, drive in or walk (G), look at everything and explore the open bunker. They
wave, salute, turn their heads at a low pass and say a line. A minimap shows both islands, the danger zone and the way.

**Tone**: adventure film, not war report. A made-up garrison with its own emblem (black storm bird on ochre), no flags, badges or
names of real countries, armies or makers. People are never shown wounded or dead. Humour is welcome in what there is to discover.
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
| fort_vehicles | rocket launchers (parked, aiming, disabled), rockets, the jet's missiles, radar cars, lorries, patrol boats, submarine, helicopter | `build_fort_vehicles.py`, `fort_vehicles.py` |
| fort_people | soldiers and crews, poses and walk cycles, hair, faces, variety | `build_fort_people.py`, `fort_people.py` |
| fort_combat | rockets, launchers' aim, warnings, flares, missiles, cannon, hits, menu, tests | `FortCombat.*`, `FortWeapons.*` |
| fort_life | lorries on the roads, patrols, routines, alarm, giving up, reactions to visitors | `FortLife.*` |
| fort_effects | dust, exhaust, chimney and kitchen smoke, steam, spray, welding sparks, lamps at night, smoke trails, explosions, flares, tracers; sound of all of it | `FortEffects.*`, `FortSound.*` |
| fort_map | minimap, large map, markers, warning and weapon displays | `FlightMap.*`, HUD files |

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

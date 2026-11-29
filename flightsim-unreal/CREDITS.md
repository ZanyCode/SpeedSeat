# Credits – SpeedSeat Flight (Unreal)

Everything not listed here is made for this project: the island (procedural, `Tools/make_island.py` with erosion),
the Cessna 172, cockpit, buildings, boats, easter eggs, birds and dolphins (procedural Blender scripts in `Tools/`),
all textures drawn by script (`Tools/make_*.py`), the engine, propeller, wind and effect sounds (synthesised at runtime,
`Source/SpeedSeatFlight/FlightAudio.cpp`).

## Poly Haven (CC0, https://polyhaven.com)
Textures and models, no attribution required: rock_face_03 (cliffs), rock_face_01, coast_rocks_01, coast_rocks_02,
coast_land_rocks_02, sand_rocks_small_01 (rocks), coast_sand_01, aerial_beach_01, aerial_grass_rock, forest_ground_04,
brown_mud_leaves_01 (ground detail), asphalt_02 (runway).

## Sound recordings (Wikimedia Commons)
Loaded from `Content/Data/audio/` (made by `Tools/fetch_commons_audio.py` + `Tools/prepare_audio.py`, converted to mono 48 kHz,
loudness-normalised and high-passed; otherwise unchanged).

| File | Recording | Author | Licence |
|---|---|---|---|
| beach_waves | Ocean Waves on a Tropical Beach | Jarrod Stanley | CC0 |
| waterfall_rapids | Florida Rapids | Jarrod Stanley | CC0 |
| jungle_day | Toucans singing in the Amazonian rainforest, Brazil (404114) | Félix Blume | CC0 |
| jungle_dawn | Rainforest Dawn Chorus, Selaliparai | DivyaCM | CC BY 4.0 |
| jungle_walk | Walk in the rainforest | ezwa | Public domain |
| frogs_night_chorus | Night Chorus of Frogs and Toads in Niger Delta | ElemePodcast | CC BY 4.0 |
| pond_night | Nature sounds ambience in a Dordogne pond | Glaneur de sons | CC BY 3.0 |
| waves_crushing | Oceanwavescrushing | Luftrum | CC BY 3.0 |
| waves_pebble | On a pebble beach | earthcalling | Public domain |
| gull_1, gull_2 | Gull 1, Gull 2 | avphillips | Public domain |
| gull_herring | XC707075 European Herring Gull | Sonothèque ADVL | CC0 |
| rooster_1, rooster_2 | Medium / Small rooster crowing | alys | Public domain |

Links to every source page: `Content/Data/audio/CREDITS-audio.txt`.
CC BY licences: https://creativecommons.org/licenses/by/3.0/ and https://creativecommons.org/licenses/by/4.0/

## Engine
Unreal Engine 5.8, © Epic Games (Unreal Engine EULA).

## Easter eggs and animals
Procedurally modelled with Blender scripts (Tools/build_eggs.py, Tools/build_life.py, Tools/eggkit.py), own work, no external assets.


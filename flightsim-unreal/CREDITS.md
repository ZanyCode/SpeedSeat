# Credits – SpeedSeat Flight (Unreal)

Everything not listed here is made for this project: the island (procedural, `Tools/make_island.py` with erosion),
the Cessna 172, cockpit, buildings, boats, easter eggs, birds and dolphins (procedural Blender scripts in `Tools/`),
all textures drawn by script (`Tools/make_*.py`), the engine, propeller, wind and effect sounds (synthesised at runtime,
`Source/SpeedSeatFlight/FlightAudio.cpp`).

## Poly Haven (CC0, https://polyhaven.com)
Textures and models, no attribution required: rock_face_03 (cliffs), rock_face_01, coast_rocks_01, coast_rocks_02,
coast_land_rocks_02, sand_rocks_small_01 (rocks), coast_sand_01, aerial_beach_01, aerial_grass_rock, forest_ground_04,
brown_mud_leaves_01 (ground detail), asphalt_02 (runway).

## Sound recordings (Freesound)
55 clips from 46 recordings, listed in `Tools/audio_sources.tsv` (loaded by `Tools/fetch_freesound_audio.py`, converted by
`Tools/prepare_audio.py`). Changes to the recordings: cut to the seconds given, converted to mono 48 kHz, high-passed and adjusted in volume (one-shot sounds also faded in and out).
Steady insect tones were reduced with `Tools/detone_insects.py` in: jungle_day_2, jungle_day_3, jungle_day_4, jungle_day_5, jungle_day_6, jungle_day_7, jungle_day_8, jungle_night_1, jungle_night_2, jungle_night_3, jungle_night_4, jungle_night_5, jungle_night_6, jungle_night_7, surf_reef_2, village_day_1, village_day_2, village_day_3, village_day_4, village_day_6, village_day_7, village_night_1.

CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), attribution required:

| Clips | Recording | Author |
|---|---|---|
| jungle_day_1 | [Costa Rica Rainforest](https://freesound.org/people/RTB45/sounds/459925/) | RTB45 |
| jungle_day_2 | [Amazon Jungle - Day](https://freesound.org/people/RTB45/sounds/473569/) | RTB45 |
| jungle_day_6, jungle_day_7 | [AMBTrop_Daytime tropical forest_Tim Kahn_MKH80208030st](https://freesound.org/people/tim.kahn/sounds/813632/) | tim.kahn |
| surf_beach_2 | [Costa Rica - Pacific Coast Waves](https://freesound.org/people/RTB45/sounds/459337/) | RTB45 |
| surf_reef_1 | [Midway Island Surf](https://freesound.org/people/GaryEdstrom/sounds/164043/) | GaryEdstrom |
| surf_reef_3 | [Ballena Beach - Costa Rica](https://freesound.org/people/RTB45/sounds/459924/) | RTB45 |
| surf_cliff_1, surf_cliff_2 | [WATRSurf_huge waves crash against a rocky shore_Tim Kahn_MKH80208030st](https://freesound.org/people/tim.kahn/sounds/784171/) | tim.kahn |
| surf_cliff_5 | [sound from cliff inside sea waves shore quiet](https://freesound.org/people/Federico_Casazza/sounds/788299/) | Federico_Casazza |
| waterfall_1 | [Brazilian_Waterfall_River .wav](https://freesound.org/people/SuperStudioBR/sounds/669180/) | SuperStudioBR |
| waterfall_2 | [20160308_14.iguazu.waterfall.flac](https://freesound.org/people/dobroide/sounds/339795/) | dobroide |
| waterfall_3 | [lagoa do vento waterfall madeira](https://freesound.org/people/arablelands87/sounds/797747/) | arablelands87 |
| waterfall_5 | [Small Waterfalls, Mountain Stream, and Birds in a Taiwan Mountain](https://freesound.org/people/calebjay/sounds/684901/) | calebjay |
| waterfall_6 | [Ten minutes at: The Waterfall](https://freesound.org/people/Stagno/sounds/819979/) | Stagno |
| village_day_6 | [Zimbabwe, kylä / Zimbabwe, lively village, people talking, children playing, a rooster crowing](https://freesound.org/people/YleArkisto/sounds/303309/) | YleArkisto |
| village_night_1 | [Evening Ambience: House Near Beach with Crickets and Waves](https://freesound.org/people/Federico_Casazza/sounds/803555/) | Federico_Casazza |

CC0 1.0, no attribution required, with thanks to: alberto_cendra_woodman, aurelien.leveque, black_trillium, Clément_Baudet, craigsmith, el_boss, felix.blume, GirlWithSoundRecorder, gladkiy, jerry.berumen, jonasrocha, kyles, lutherclement, organicmanpl, richwise, rozhkovkirill, SarahAGGross, TRP.

Every clip with its source page: `Content/Data/audio/CREDITS-audio.txt`.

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


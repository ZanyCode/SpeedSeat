# Credits – SpeedSeat Flight (Unreal)

Everything not listed here is made for this project: the island (procedural, `Tools/make_island.py` with erosion),
the Cessna 172, the Eurofighter (proportions read off the public-domain drawing `Eurofighter_Typhoon_line_drawing.svg` by Inductiveload, Wikimedia Commons), the jeep and its course, cockpits, buildings, boats, easter eggs, birds and dolphins (procedural Blender scripts in `Tools/`),
all textures drawn by script (`Tools/make_*.py`), the jet, wind and effect sounds (synthesised at runtime,
`Source/SpeedSeatFlight/FlightAudio.cpp`, `JetSound.cpp`).

## Poly Haven (CC0, https://polyhaven.com)
Textures and models, no attribution required: rock_face_03 (cliffs), rock_face_01, coast_rocks_01, coast_rocks_02,
coast_land_rocks_02, sand_rocks_small_01 (rocks), coast_sand_01, aerial_beach_01, aerial_grass_rock, forest_ground_04,
brown_mud_leaves_01 (ground detail), forrest_ground_01, leaves_forest_ground, red_laterite_soil_stones, brown_mud_02,
shell_floor_01 (ground close up), bark_brown_02, palm_bark, fever_tree_bark (trunks), asphalt_02 (runway).
Leaves and grass blades cut out of the plant scans for the twig, frond and grass pictures (`Tools/make_leaf_sprites.py`): island_tree_01,
tree_small_02, jacaranda_tree, shrub_01, shrub_03, shrub_04, fern_02, grass_medium_02, grass_bermuda_01.
Landmarks: ship_pinnace, dutch_ship_medium (galleon, wreck), cannon_01, treasure_chest, wooden_barrels_01, mossy_rock, large_sandstone_blocks_01, dark_wooden_planks,
rusty_metal_02, worn_mossy_plasterwall, coral_mud_01, rough_plaster_broken, fabric_leather_02, rough_linen.

## Firing Order (MIT, https://github.com/Meenic/firing-order)
The engine and propeller sound of the Cessna and the engine sound of the jeep are computed with the engine simulation of Firing Order by Meenic
(`Source/SpeedSeatFlight/ThirdParty/FiringOrder`, sections 1 to 4 of commit 0c00b52 with small changes marked "SpeedSeat"; the two engines are our own entries).

```
MIT License

Copyright (c) 2026 Meenic

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Sound recordings (Freesound)
48 clips from 41 recordings, listed in `Tools/audio_sources.tsv` (loaded by `Tools/fetch_freesound_audio.py`, converted by
`Tools/prepare_audio.py`). Changes to the recordings: cut to the seconds given, converted to mono 48 kHz, high-passed and adjusted in volume (one-shot sounds also faded in and out).
Steady insect tones were reduced with `Tools/detone_insects.py` in: jungle_day_3, jungle_day_4, jungle_day_5, jungle_day_7, jungle_day_8, jungle_night_1, jungle_night_2, jungle_night_3, jungle_night_5, jungle_night_6, jungle_night_7, surf_lagoon_1, village_dawn_1, village_day_1, village_day_2, village_day_3, village_day_4, village_day_6, village_night_1.
Loud, steady insect choruses were turned down with `Tools/deband_insects.py` in the jungle, village and lagoon clips.

CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), attribution required:

| Clips | Recording | Author |
|---|---|---|
| jungle_day_1 | [Costa Rica Rainforest](https://freesound.org/people/RTB45/sounds/459925/) | RTB45 |
| jungle_day_7 | [AMBTrop_Daytime tropical forest_Tim Kahn_MKH80208030st](https://freesound.org/people/tim.kahn/sounds/813632/) | tim.kahn |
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

CC0 1.0, no attribution required, with thanks to: alberto_cendra_woodman, black_trillium, Clément_Baudet, craigsmith, el_boss, felix.blume, gladkiy, jerry.berumen, jonasrocha, kyles, lutherclement, richwise, rozhkovkirill, SarahAGGross, TRP.

Every clip with its source page: `Content/Data/audio/CREDITS-audio.txt`.

## Sound recordings (Wikimedia Commons)
Loaded from `Content/Data/audio/` (made by `Tools/fetch_commons_audio.py` + `Tools/prepare_audio.py`, converted to mono 48 kHz,
loudness-normalised and high-passed; the gulls are cut into single calls with short fades).

| File | Recording | Author | Licence |
|---|---|---|---|
| gull_call_* | Gull 1, Gull 2 | avphillips | Public domain |
| gull_call_* | XC707075 European Herring Gull | Sonothèque ADVL | CC0 |
| rooster_1, rooster_2 | Medium / Small rooster crowing | alys | Public domain |

Links to every source page: `Content/Data/audio/CREDITS-audio.txt`.

## Quixel Megascans (Fab Standard License, https://www.fab.com/eula)
Scanned ground, rock and plants, and the wall, floor and cloth surfaces, crates, barrels, sacks, tools, office, workshop and kitchen things of Isla Tormenta (`Tools/make_fort_surfaces.py`, `Content/Python/fort_props.py`) in `Content/Fab`, by Quixel. The list with the page of every asset: `Tools/fab_assets.json`.

## Engine
Unreal Engine 5.9, © Epic Games (Unreal Engine EULA).

## Village and airfield
Buildings, boats, vehicles and furniture: own models (`Tools/build_buildings.py` and the scripts it calls). Their surfaces, the streets and the apron are made by `Tools/make_kit_textures.py` from Poly Haven (CC0): box_profile_metal_sheet, concrete_block_wall, concrete_floor_worn_001, concrete_wall_008, denim_fabric_03, dirt, distressed_painted_planks, gravelly_sand, painted_plaster_wall, raked_dirt, reed_roof_04, rustic_stone_wall, rusty_metal_02, sandy_gravel, weathered_brown_planks, weathered_plank_siding, worn_asphalt, worn_corrugated_iron.

## Microsoft Rocketbox avatars (MIT, https://github.com/microsoft/Microsoft-Rocketbox)
Bodies, heads, clothes and their textures of the villagers, the airfield staff, the other player, the driver of the jeep, the pilot of the Cessna and the garrison of the military island (`Tools/people_rb.py`, `Tools/build_people.py`, `Tools/build_crew.py`, `Tools/build_fort_people.py`; downloaded by `Tools/fetch_people.py`). Poses, skin tones and colours were changed; hats, scarves, headset, baskets, crate and broom are own work. The licence asks for this notice in every copy:

> MIT License
>
> Copyright (c) 2020 Microsoft
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

## MakeHuman (CC0, https://github.com/makehumancommunity/makehuman and http://static.makehumancommunity.org/assets/assetpacks.html)
Arms and hands of the jeep's driver on the steering wheel (`Tools/build_crew.py`; downloaded by `Tools/fetch_people.py`). Pose, watch, plaited band and baked textures are own work.
- Base mesh, skeleton, weights, body targets and skins: MakeHuman team; sleeves from `namuhekam_male_polo_shirt`: namuhekam
- Hands of the Eurofighter's pilot (`Tools/build_eurofighter_pilot.py`): same base mesh, closed round stick and throttle; glove, sleeve and trousers are our own textures

## Easter eggs and animals
Procedurally modelled with Blender scripts (Tools/build_eggs.py, Tools/build_life.py, Tools/eggkit.py), own work, no external assets.

## Smoke, dust, spray, lamps and sounds of Isla Tormenta
Own work, no external assets: smoke and flames simulated and lit by `Tools/sim_fort_fx.py` (Blender) and `Tools/make_fort_fx.py`, the camp fire by `Tools/sim_fort_fire.py`; all sounds `fort_*.ssad` and the tune of the radio synthesised by `Tools/make_fort_audio.py`.

## Saira Semi Condensed (SIL Open Font License 1.1, https://github.com/google/fonts/tree/main/ofl/sairasemicondensed)
Font of the menu, the instruments and the Eurofighter's displays, by The Saira Project Authors (`Content/Data/fonts`, licence text in `OFL.txt` there).

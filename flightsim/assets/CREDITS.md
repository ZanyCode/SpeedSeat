# Asset credits

All third-party assets in this folder are **CC0 1.0 (public domain)** — no attribution is
required, it is given here anyway. Everything was processed for the game (decimated,
re-baked into leaf-cluster cards / impostor sheets, packed into atlases, colour-normalised,
stored as JPG / lossy WebP since Godot VRAM-compresses them on import);
the results are committed and `tools/asset_pipeline/build.sh` regenerates them from the sources.

## Poly Haven (https://polyhaven.com, licence: CC0)

### Plant models (assets/vegetation)
| Asset | Source | Used as |
|---|---|---|
| Island Tree 01 | https://polyhaven.com/a/island_tree_01 | rainforest canopy tree (`canopy`), flamboyant variant |
| Island Tree 02 | https://polyhaven.com/a/island_tree_02 | flat-crowned umbrella tree (`umbrella`), savanna tree, flamboyant variant |
| Island Tree 03 | https://polyhaven.com/a/island_tree_03 | twisted montane cloud-forest tree (`twisted`) |
| Jacaranda Tree | https://polyhaven.com/a/jacaranda_tree | emergent kapok / ceiba (`kapok`) |
| Tree Small 02 | https://polyhaven.com/a/tree_small_02 | rainforest mid layer (`midtree`), mangrove crown (`mangrove`, + procedural stilt roots) |
| Pachira Aquatica 01 | https://polyhaven.com/a/pachira_aquatica_01 | breadfruit-like broadleaf (`breadfruit`) |
| Searsia Lucida | https://polyhaven.com/a/searsia_lucida | dry leeward scrub tree (`scrubtree`) |
| Quiver Tree 02 | https://polyhaven.com/a/quiver_tree_02 | aloe / cactus-like succulent of the dry scrub (`aloe`) |
| Wild Rooibos Bush | https://polyhaven.com/a/wild_rooibos_bush | thorny dry bush (`thornbush`) |
| Shrub 02 | https://polyhaven.com/a/shrub_02 | sea-grape / generic bush (`seagrape`) |
| Fern 02 | https://polyhaven.com/a/fern_02 | forest-floor fern (`fern`) |
| Calathea Orbifolia 01 | https://polyhaven.com/a/calathea_orbifolia_01 | broadleaf undergrowth (`calathea`) |

### Rock models (assets/vegetation, scattered with the plants)
| Asset | Source | Used as |
|---|---|---|
| Coast Rocks 01 | https://polyhaven.com/a/coast_rocks_01 | rocky coast shelves (`rockshelf`) |
| Boulder 01 | https://polyhaven.com/a/boulder_01 | boulders on slopes and beaches (`boulder`) |
| Namaqualand Boulder 02 | https://polyhaven.com/a/namaqualand_boulder_02 | dark volcanic boulders (`boulder_dark`) |

### Textures
| Asset | Source | Used as |
|---|---|---|
| Coast Sand 01 | https://polyhaven.com/a/coast_sand_01 | terrain: dry beach sand |
| Damp Beach Sand | https://polyhaven.com/a/damp_beach_sand | terrain: wet sand |
| Rocky Terrain 02 | https://polyhaven.com/a/rocky_terrain_02 | terrain: lush grass |
| Sparse Grass | https://polyhaven.com/a/sparse_grass | terrain: dry grass (leeward) |
| Brown Mud Leaves 01 | https://polyhaven.com/a/brown_mud_leaves_01 | terrain: forest floor |
| Aerial Rocks 02 | https://polyhaven.com/a/aerial_rocks_02 | terrain: mossy rock |
| Rock Ground | https://polyhaven.com/a/rock_ground | terrain: bare volcanic rock / scree |
| Red Laterite Soil Stones | https://polyhaven.com/a/red_laterite_soil_stones | terrain: laterite dirt, roads |
| Coast Sand 04 | https://polyhaven.com/a/coast_sand_04 | terrain: mangrove mud |
| Leafy Grass | https://polyhaven.com/a/leafy_grass | terrain: village meadow / gardens |
| Asphalt 02 | https://polyhaven.com/a/asphalt_02 | runway / taxiway asphalt |
| Concrete Floor 02 | https://polyhaven.com/a/concrete_floor_02 | apron concrete |
| Palm Tree Bark | https://polyhaven.com/a/palm_tree_bark | palm, banana and tree-fern trunks (darkened) |

## Made for this project (CC0, same as the code)
* Tall grass clumps: crossed cards with a procedurally painted blade texture.
* Coconut palms (3 variants), banana plant, tree fern: procedural meshes built in Blender
  from Python; palm frond, dry frond, banana leaf, fern frond and coconut textures are
  procedurally painted.
* Impostor sheets and leaf-cluster cards: rendered with Blender Cycles from the models above.

## Aircraft
* Cessna 172 model (exterior, cockpit, gauges): procedural meshes built at runtime by
  `scripts/aircraft/model_*.gd`; no third-party models.
* `assets/aircraft/*.png` (cockpit_atlas, gauges, cabin_detail, paint_detail): procedurally
  painted by `assets/aircraft/src/gen_textures.py` (Python, PIL + numpy), made for this
  project (CC0, same as the code). Text on the panel, the placards and the gauges is set in
  Liberation Sans (SIL Open Font License 1.1) and DejaVu Sans Mono (Bitstream Vera licence).

#!/bin/bash
# Regenerates every CC0 asset under flightsim/assets (except assets/aircraft) from scratch:
# downloads the Poly Haven sources, paints the procedural textures, bakes the plants in
# Blender (real geometry -> leaf-cluster cards + decimated wood + impostor sheets), packs the
# atlases / PlantDB / meshes into the project and compresses the textures.
#
#   ASSET_WORK=/some/scratch/dir BLENDER=/path/to/blender GODOT=/path/to/godot ./build.sh
#
# Needs: curl, python3 with numpy + Pillow (WebP), Blender 4.5 (bundled numpy/OpenImageIO),
# Godot 4.7. Takes a few hours of CPU (Cycles bakes). All sources are CC0 (assets/CREDITS.md).
# The folder has a .gdignore so Godot never imports these scripts.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
P="$(cd "$HERE/../.." && pwd)"                 # flightsim/
: "${ASSET_WORK:?set ASSET_WORK to a scratch directory}"
: "${BLENDER:=blender}"
: "${GODOT:=godot}"
export ASSET_WORK
W="$ASSET_WORK"
mkdir -p "$W"
py() { python3 -I "$@"; }

# 1. Sources (Poly Haven API). Plant models at 2k, rocks at 1k, textures at 2k.
py "$HERE/ph_dl.py" "$W/ph" 2k island_tree_01 island_tree_02 island_tree_03 jacaranda_tree tree_small_02 \
	pachira_aquatica_01 searsia_lucida quiver_tree_02 wild_rooibos_bush shrub_02 fern_02 calathea_orbifolia_01
py "$HERE/ph_dl.py" "$W/ph" 1k coast_rocks_01 boulder_01 namaqualand_boulder_02
py "$HERE/ph_tex.py" "$W/tex" 2k coast_sand_01 damp_beach_sand rocky_terrain_02 sparse_grass brown_mud_leaves_01 \
	aerial_rocks_02 rock_ground red_laterite_soil_stones coast_sand_04 leafy_grass asphalt_02 concrete_floor_02 \
	palm_tree_bark

# 2. Procedural foliage textures + darkened palm bark.
py "$HERE/paint_textures.py" "$W/painted"
py - "$W" <<'EOF'
import sys, numpy as np
from PIL import Image
w = sys.argv[1]
a = np.asarray(Image.open(f"{w}/tex/palm_tree_bark/diff.jpg").convert("RGB")).astype(np.float32)
Image.fromarray(np.clip(a * [0.70, 0.64, 0.56], 0, 255).astype(np.uint8)).save(f"{w}/painted/palm_bark.png")
EOF

# 3. Terrain layers (Texture2DArray sheets) and runway / apron textures, normalised to a
#    neutral mean (the shaders tint them).
py "$HERE/terrain_arrays.py" "$W/tex" "$W/out_terrain" 1024
mkdir -p "$P/assets/terrain" "$P/assets/airport"
cp "$W/out_terrain/terrain_albedo.png" "$W/out_terrain/terrain_normal.png" "$P/assets/terrain/"
py - "$W" "$P" <<'EOF'
import sys, numpy as np
from PIL import Image
w, p = sys.argv[1], sys.argv[2]
for src, dst in (("asphalt_02", "asphalt"), ("concrete_floor_02", "concrete")):
    a = np.asarray(Image.open(f"{w}/tex/{src}/diff.jpg").convert("RGB").resize((1024, 1024), Image.LANCZOS)) / 255.0
    lin = a ** 2.2
    lin = lin / lin.reshape(-1, 3).mean(0) * 0.18
    Image.fromarray((np.clip(lin, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)).save(f"{p}/assets/airport/{dst}_albedo.png")
    n = Image.open(f"{w}/tex/{src}/nor_gl.jpg").convert("RGB").resize((1024, 1024), Image.LANCZOS)
    n.save(f"{p}/assets/airport/{dst}_normal.png")
EOF

# 4. Plant bakes (Blender, Cycles) and the procedural grass clump.
for cfg in plants plants2 plants3 plants4; do
	for name in $(py -c "import json,sys; print(' '.join(json.load(open(sys.argv[1]))['plants']))" "$HERE/$cfg.json"); do
		[ "$name" = grass_tall ] && continue
		"$BLENDER" -b --factory-startup --python "$HERE/bake_plant.py" -- "$HERE/$cfg.json" "$name" 2>&1 \
			| grep -E "\[bake\].*done|Error|Traceback" || true
	done
done
py "$HERE/make_grass.py" "$W/baked4"

# 5. Pack into the project (atlas, impostor sheets, PlantDB, meshes) and compress.
rm -rf "$W/packed"
py "$HERE/pack.py" "$W/packed" "$W/baked" "$W/baked2" "$W/baked3" "$W/baked4"
mkdir -p "$P/assets/vegetation/textures" "$P/assets/vegetation/meshes"
cp "$W/packed/textures/"*.png "$P/assets/vegetation/textures/"
cp "$W/packed/plant_db.gd" "$P/assets/vegetation/plant_db.gd"
py "$HERE/compress_assets.py" "$P"
"$GODOT" --headless --path "$P" -s "$HERE/convert_meshes.gd" -- "$W/packed/meshes" "$P/assets/vegetation/meshes"
"$GODOT" --headless --import --path "$P"

# Converts the project's big PNG textures to JPG / lossy WebP (Godot VRAM-compresses on
# import anyway), writes matching .import files and removes the PNGs.
#   python3 -I compress_assets.py <flightsim dir> [subset...]
import sys, os
from PIL import Image

P = sys.argv[1]
JOBS = {
    # path: (format, quality, importer kind)
    "assets/terrain/terrain_albedo.png": ("jpg", 86, "array"),
    "assets/terrain/terrain_normal.png": ("jpg", 80, "array"),
    "assets/airport/asphalt_albedo.png": ("jpg", 88, "tex"),
    "assets/airport/asphalt_normal.png": ("jpg", 88, "nrm"),
    "assets/airport/concrete_albedo.png": ("jpg", 88, "tex"),
    "assets/airport/concrete_normal.png": ("jpg", 88, "nrm"),
    "assets/vegetation/textures/veg_albedo.png": ("webp", 88, "tex"),
    "assets/vegetation/textures/veg_imp_albedo.png": ("webp", 90, "tex"),
    "assets/vegetation/textures/veg_imp_normal.png": ("webp", 88, "nrm"),
}
TEX = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=2
compress/high_quality=false
compress/normal_map={nm}
mipmaps/generate=true
mipmaps/limit=-1
detect_3d/compress_to=0
"""
ARR = """[remap]

importer="2d_array_texture"
type="CompressedTexture2DArray"

[params]

compress/mode=2
compress/high_quality=false
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit=-1
slices/horizontal=1
slices/vertical=10
"""
subset = sys.argv[2:]
for rel, (fmt, q, kind) in JOBS.items():
    if subset and not any(s in rel for s in subset):
        continue
    src = os.path.join(P, rel)
    if not os.path.exists(src):
        continue
    im = Image.open(src)
    dst = src[:-4] + "." + fmt
    if fmt == "jpg":
        im.convert("RGB").save(dst, quality=q, subsampling=0 if kind != "tex" else 2, optimize=True)
    else:
        if kind == "nrm":
            im = im.convert("RGB")
        im.save(dst, "WEBP", quality=q, method=6)
    with open(dst + ".import", "w") as f:
        f.write(ARR if kind == "array" else TEX.format(nm=2 if kind == "nrm" else 0))
    os.remove(src)
    if os.path.exists(src + ".import"):
        os.remove(src + ".import")
    print(rel, "->", os.path.basename(dst), os.path.getsize(dst) // 1024, "KB")

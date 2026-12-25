"""Downloads the CC0 Poly Haven assets used by the prototype into Downloads/polyhaven/<id>/.
Models as glTF (2k), textures as 2k JPG (diffuse, normal GL, ARM)."""
import json
import os
import sys
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Downloads", "polyhaven")
MODELS = ["island_tree_01", "island_tree_02", "island_tree_03", "jacaranda_tree", "tree_small_02",
          "shrub_01", "shrub_02", "shrub_03", "shrub_04", "fern_02", "grass_bermuda_01", "grass_medium_02",
          "coast_rocks_01", "coast_rocks_02", "coast_land_rocks_02", "rock_face_01", "sand_rocks_small_01",
          "modular_wooden_pier"]
TEXTURES = ["coast_sand_01", "aerial_beach_01", "aerial_grass_rock", "forest_ground_04", "rock_face_03",
            "asphalt_02", "brown_mud_leaves_01",
            # close-up ground (0.3-60 m, model plane and low passes): meadow, leaf litter, red tropical soil, wet mud,
            # beach sand with shells (real sizes 2 / 1.26 / 2 / 1.3 / 3 m)
            "forrest_ground_01", "leaves_forest_ground", "red_laterite_soil_stones", "brown_mud_02", "shell_floor_01",
            # trunks seen close up: broadleaf / mangrove bark, ringed palm trunk, green banana pseudostem
            "bark_brown_02", "palm_bark", "fever_tree_bark"]
UA = {"User-Agent": "speedseat-flight-asset-fetch"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def save(url, path):
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = get(url)
    with open(path, "wb") as f:
        f.write(data)


def main():
    for mid in MODELS:
        files = json.loads(get(f"https://api.polyhaven.com/files/{mid}"))
        g = files["gltf"]["2k"]["gltf"]
        d = os.path.join(ROOT, mid)
        save(g["url"], os.path.join(d, os.path.basename(g["url"])))
        for rel, inc in g.get("include", {}).items():
            save(inc["url"], os.path.join(d, rel))
        print("model", mid, flush=True)
    for tid in TEXTURES:
        try:
            files = json.loads(get(f"https://api.polyhaven.com/files/{tid}"))
        except Exception as e:  # noqa: BLE001
            print("missing texture", tid, e, flush=True)
            continue
        d = os.path.join(ROOT, tid)
        for key, name in (("Diffuse", "diff"), ("nor_gl", "nor_gl"), ("arm", "arm"), ("Displacement", "disp")):
            if key in files and "2k" in files[key]:
                fmt = "jpg" if "jpg" in files[key]["2k"] else "png"
                u = files[key]["2k"][fmt]["url"]
                save(u, os.path.join(d, f"{tid}_{name}_2k.{fmt}"))
        print("texture", tid, flush=True)


if __name__ == "__main__":
    sys.exit(main())

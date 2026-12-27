"""Downloads what the people are made of (MakeHuman, everything used is CC0) to Downloads/makehuman, about 1 GB, as data only:

    python -I Tools/fetch_people.py

base mesh, skeleton, weights and shapes from github.com/makehumancommunity/makehuman (makehuman/data, CC0 1.0, see its LICENSE.md), clothes, hair
and skins from the official asset packs (static.makehumancommunity.org/assets/assetpacks.html). A pack can hold single works under CC-BY:
the list packs/<name>.json in it says so, and this script removes every work that is not CC0.
"""
import glob
import json
import os
import shutil
import urllib.request
import zipfile

DEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Downloads", "makehuman")
RAW = "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/"
TREE = "https://api.github.com/repos/makehumancommunity/makehuman/git/trees/master?recursive=1"
PACK = "https://files.makehumancommunity.org/asset_packs/{0}/{0}_cc0.zip"
PACKS = "makehuman_system_assets system_clothes_materials01 system_hair_materials01 bodyparts05 dress01 hair01 pants01 shirts01 shoes01 skins01 skins02 skirts01".split()
BASE = {"makehuman/data/3dobjs/base.obj": "base.obj", "makehuman/data/rigs/default.mhskel": "default.mhskel", "makehuman/data/rigs/default_weights.mhw": "default_weights.mhw", "LICENSE.md": "LICENSE.md"}


def get(url, path):
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with urllib.request.urlopen(url) as r, open(path + ".part", "wb") as f:
        shutil.copyfileobj(r, f)
    os.replace(path + ".part", path)


def main():
    for a, b in BASE.items():
        get(RAW + a, os.path.join(DEST, b))
    root = "makehuman/data/targets/"
    for t in json.load(urllib.request.urlopen(TREE))["tree"]:
        if not t["path"].startswith(root) or not t["path"].endswith(".target"):
            continue
        rel = t["path"][len(root):]
        if rel.startswith("macrodetails/"):
            if rel.count("/") == 1:
                get(RAW + t["path"], os.path.join(DEST, os.path.basename(rel)))
        else:
            get(RAW + t["path"], os.path.join(DEST, "targets", rel))
    for p in PACKS:
        out = os.path.join(DEST, "x_" + p)
        if os.path.isdir(out):
            continue
        z = os.path.join(DEST, p + ".zip")
        get(PACK.format(p), z)
        with zipfile.ZipFile(z) as f:
            f.extractall(out)
        os.remove(z)
    for f in glob.glob(os.path.join(DEST, "x_*", "packs", "*.json")):
        for name, w in json.load(open(f, encoding="utf-8")).items():
            if isinstance(w, dict) and w.get("license", "CC0") != "CC0":
                for d in glob.glob(os.path.join(os.path.dirname(os.path.dirname(f)), "*", name)):
                    print("not CC0, removed:", name, w["license"])
                    shutil.rmtree(d)


if __name__ == "__main__":
    main()

"""Downloads what the people are made of, as data only: villagers and airfield staff are Microsoft Rocketbox avatars (MIT) in Downloads/rocketbox
(about 2 GB), the crew is MakeHuman (everything used is CC0) in Downloads/makehuman (about 1 GB):

    python -I Tools/fetch_people.py                 everything
    python -I Tools/fetch_people.py --garrison      only the soldiers and the cook of the military island (988 MB)

base mesh, skeleton, weights and shapes from github.com/makehumancommunity/makehuman (makehuman/data, CC0 1.0, see its LICENSE.md), clothes, hair
and skins from the official asset packs (static.makehumancommunity.org/assets/assetpacks.html). A pack can hold single works under CC-BY:
the list packs/<name>.json in it says so, and this script removes every work that is not CC0.
"""
import glob
import json
import os
import shutil
import sys
import urllib.request
import zipfile

DEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Downloads", "makehuman")
RAW = "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/"
TREE = "https://api.github.com/repos/makehumancommunity/makehuman/git/trees/master?recursive=1"
PACK = "https://files.makehumancommunity.org/asset_packs/{0}/{0}_cc0.zip"
PACKS = "makehuman_system_assets system_clothes_materials01 system_hair_materials01 bodyparts05 dress01 hair01 pants01 shirts01 shoes01 skins01 skins02 skirts01".split()
BASE = {"makehuman/data/3dobjs/base.obj": "base.obj", "makehuman/data/rigs/default.mhskel": "default.mhskel", "makehuman/data/rigs/default_weights.mhw": "default_weights.mhw", "LICENSE.md": "LICENSE.md"}

ROCKETBOX = "https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/0943055db6ec570bcef9f2c8b41c9e5467c808f9/"
AVATARS = {"Adults": """Male_Adult_01 Male_Adult_03 Male_Adult_06 Male_Adult_08 Male_Adult_09 Male_Adult_11 Male_Adult_12 Male_Adult_14 Male_Adult_15 Male_Adult_16 Male_Adult_17
Female_Adult_02 Female_Adult_03 Female_Adult_08 Female_Adult_11 Female_Adult_13 Female_Adult_17 Female_Party_02""", "Children": "Male_Child_02",
           "Professions": "Wood_Male_01 Construction_Male_02 Construction_Male_03 Construction_Male_08 Business_Female_01 Business_Male_05 Business_Male_06 Sports_Male_03 Sports_Male_04 Sports_Female_02 Medical_Female_01 Pilot_Male_03"}
GARRISON = "Military_Male_01 Military_Male_02 Military_Male_03 Military_Male_04 Military_Male_05 Military_Male_06 Military_Female_01 Military_Female_02 Chef_Female_01"


def rocketbox(names):
    dest = os.path.join(os.path.dirname(DEST), "rocketbox")
    get(ROCKETBOX + "LICENSE.md", os.path.join(dest, "LICENSE.md"))
    tree = json.load(urllib.request.urlopen("https://api.github.com/repos/microsoft/Microsoft-Rocketbox/git/trees/" + ROCKETBOX.split("/")[-2] + "?recursive=1"))["tree"]
    want = set(names)
    for t in tree:
        p = t["path"].split("/")
        if len(p) > 5 and p[:2] == ["Assets", "Avatars"] and p[3] in want and p[-1].endswith((".fbx", ".tga")) and not p[-1].endswith("_facial.fbx"):
            get(ROCKETBOX + t["path"], os.path.join(dest, *p[3:]))


def get(url, path):
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with urllib.request.urlopen(url) as r, open(path + ".part", "wb") as f:
        shutil.copyfileobj(r, f)
    os.replace(path + ".part", path)


def main():
    if "--garrison" in sys.argv:
        return rocketbox(GARRISON.split())
    rocketbox([n for v in AVATARS.values() for n in v.split()] + GARRISON.split())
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

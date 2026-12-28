"""Are the assets that the C++ code loads by name in the packaged game?   python Tools/dev/check_package.py [folder with Windows in it]

The cook follows the level only. What the code loads by its path has to lie in a folder of DirectoriesToAlwaysCook (Config/DefaultGame.ini), else it is
missing without a message, and only in the packaged game: the clouds of Niedrig were white sheets.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
pkg = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "Build", "PackageOverhaul")
packed = {m.group(1).decode().lower() for f in glob.glob(os.path.join(pkg, "Windows", "SpeedSeatFlight", "Content", "Paks", "*.utoc"))
          for m in re.finditer(rb"([A-Za-z0-9_\-]+)\.(?:uasset|umap)\0", open(f, "rb").read())}
missing = []
for f in glob.glob(os.path.join(ROOT, "Source", "**", "*.cpp"), recursive=True) + glob.glob(os.path.join(ROOT, "Source", "**", "*.h"), recursive=True):
    for m in re.finditer(r'"/Game/([^".]+)[^"]*"', open(f, encoding="utf-8", errors="replace").read()):
        folder, name = os.path.split(m.group(1))
        # a name with %s: every asset in Content that fits
        here = os.path.join(ROOT, "Content", folder.replace("%s", "*"), (name or "%s").replace("%s", "*").replace("%d", "*") + ".uasset")
        for a in glob.glob(here):
            n = os.path.basename(a)[:-7]
            if n.lower() not in packed:
                missing.append(f"{os.path.relpath(a, ROOT)}   <- {os.path.basename(f)}: {m.group(1)}")
print(f"{len(packed)} assets in the package, {len(set(missing))} that the code can load are missing")
print("\n".join("  " + m for m in sorted(set(missing))))
sys.exit(bool(missing))

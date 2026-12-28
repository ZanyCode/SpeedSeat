"""Zips the packaged game for the release: python Tools/dev/zip_release.py [folder with Windows in it]   (GitHub's limit: 2 GB per file)

Packs what tools/upload-flightsim.ps1 expects: the content of the Windows folder, without debug symbols and without what a run of the game left behind.
"""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "Build", "PackageOverhaul"), "Windows")
out = os.path.join(ROOT, "Build", "Release", "SpeedSeatFlight-win64.zip")
os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out + ".part", "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for folder, dirs, files in os.walk(src):
        rel = os.path.relpath(folder, src)
        if rel.replace("\\", "/") == "SpeedSeatFlight":
            dirs[:] = [d for d in dirs if d != "Saved"]
        for f in sorted(files):
            if not f.endswith(".pdb") and not f.startswith("Manifest_"):
                z.write(os.path.join(folder, f), os.path.normpath(os.path.join(rel, f)), zipfile.ZIP_STORED if f.endswith((".ucas", ".ssad")) else None)
os.replace(out + ".part", out)
size = os.path.getsize(out)
print(f"{out}: {size / 1e6:.0f} MB, {100 * size / 2**31:.0f} % of GitHub's limit")
sys.exit(size >= 2**31)

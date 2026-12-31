"""Lets the computer player fight and makes a sheet of pictures: python Tools/foot_desk/pics.py <name> [seconds] [every] [from] [game arguments...]"""
import glob
import os
import shutil
import subprocess
import sys

from PIL import Image

P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
name, secs, every, start, more = sys.argv[1], *(sys.argv[2:5] + ["60", "2", "8"][len(sys.argv[2:5]):]), sys.argv[5:]
d = os.path.join(P, "Saved", "Overhaul", "foot", name)
shutil.rmtree(d, ignore_errors=True)
os.makedirs(d)
gfx = next((a[4:] for a in more if a.startswith("gfx=")), "3")
subprocess.run([sys.executable, os.path.join(P, "Tools", "dev", "ssf.py"), "run", "--window", "--res", "1280x720", "--gfx", gfx, *(["--dx11"] if gfx == "0" else []), "--limit", "480", "--", "-aircraft=zufuss", "-nomenu", "-nonet",
                "-telemetryport=20999", "-footpilot", "-footpics=" + d.replace(os.sep, "/"), "-footevery=" + every, "-footfor=" + secs, "-DisableAllScreenMessages", *[a for a in more if not a.startswith("gfx=")]])
f = [p for p in sorted(glob.glob(os.path.join(d, "*.png"))) if int(os.path.basename(p)[:3]) * float(every) >= float(start)]
f = f[::max(1, len(f) // 12)][:12]
s = Image.new("RGB", (3 * 800, (len(f) + 2) // 3 * 450))
for k, p in enumerate(f):
    s.paste(Image.open(p).convert("RGB").resize((800, 450)), (k % 3 * 800, k // 3 * 450))
s.save(d + ".jpg", quality=86)
log = os.path.join(P, "Saved", "Overhaul", f"run_{os.environ.get('SSF_AGENT', 'main')}.log")
print("\n".join(x.strip()[30:260] for x in open(log, encoding="utf-8", errors="replace") if any(w in x for w in ("FootFight:", "FootPilot:", "Fatal", "Ensure cond"))))

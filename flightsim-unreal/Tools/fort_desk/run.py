"""Builds and runs the desk test of the life on Isla Tormenta without Unreal (seconds): python Tools/fort_desk/run.py [seconds of play] [seeds, e.g. 1,2,3] [debug]

debug: a slow build that stops at every access outside a list."""
import os
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SRC = os.path.join(os.path.dirname(TOOLS), "Source", "SpeedSeatFlight")
sys.path.insert(0, os.path.join(TOOLS, "physics_desk"))
from run import vcvars  # noqa: E402

debug = "debug" in sys.argv
sys.argv = [x for x in sys.argv if x != "debug"]
out = os.path.join(tempfile.gettempdir(), f"ssf_fort_desk_{os.getpid()}")
os.makedirs(out, exist_ok=True)
files = [f"{SRC}\\{f}" for f in os.listdir(SRC) if f in ("FortLifeRoads.cpp", "FortLifeCrowd.cpp")]
bat = os.path.join(out, "build.bat")
with open(bat, "w") as f:
    f.write(f'@call "{vcvars()}" >nul\n@cd /d "{out}"\n@cl /nologo /std:c++20 {"/MDd /Od /RTC1 /D_CRT_REPORT_STDERR" if debug else "/O2"} /W3 /EHsc /MP /D_CRT_SECURE_NO_WARNINGS /I "{SRC}" "{HERE}\\fort_test.cpp" ' + " ".join(f'"{x}"' for x in files) + " /Fe:fort.exe || exit /b 1\n")
b = subprocess.run(["cmd", "/c", bat], capture_output=True, text=True, errors="replace")
if b.returncode:
    print("\n".join([x for x in b.stdout.splitlines() if "error" in x][:12]) or b.stderr[-2000:])
    sys.exit(1)
print("\n".join(x for x in b.stdout.splitlines() if "warning" in x))
walk = os.environ.get("FORT_WALK") or os.path.join(os.path.dirname(TOOLS), "Content", "Data", "fort_walk.bin")
raw = os.path.join(out, "walk.raw")
if os.path.exists(walk):
    b = open(walk, "rb").read()
    open(raw, "wb").write(b[4:20] + zlib.decompress(b[24:]))
data = os.environ.get("FORT_LIFE_OUT") or os.path.join(os.path.dirname(TOOLS), "Content", "Data", "fort_life.txt")
seconds, seeds = (sys.argv[1:] + ["1200", "1,2,3"][len(sys.argv) - 1:])[:2]
bad = 0
for seed in seeds.split(","):
    print("--- seed", seed, flush=True)
    bad |= subprocess.run([os.path.join(out, "fort.exe"), data, seconds, seed, raw]).returncode
sys.exit(bad)

"""Plays the tests of the arcade fight (Source/SpeedSeatFlight/FortCombatTests.cpp) without Unreal, in seconds: python Tools/fight_desk/run.py [part of a test's name]"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SRC = os.path.join(os.path.dirname(TOOLS), "Source", "SpeedSeatFlight")
sys.path.insert(0, os.path.join(TOOLS, "physics_desk"))
from run import MODELS, vcvars  # noqa: E402

out = os.path.join(tempfile.gettempdir(), f"ssf_fight_desk_{os.getpid()}")
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "centre.cpp"), "w") as f:
    f.write('#include "FortState.h"\nconst FVector UFortState::Centre(150000.0, 1100000.0, 0.0);\n')
files = [f"{SRC}\\{m}.cpp" for m in MODELS + ["FortFight", "FortWeapons", "FortCombatTests"]] + [f"{TOOLS}\\headless\\run_tests.cpp", f"{out}\\centre.cpp"]
bat = os.path.join(out, "build.bat")
with open(bat, "w") as f:
    f.write(f'@call "{vcvars()}" >nul\n@cd /d "{out}"\n@cl /nologo /std:c++20 /utf-8 /O2 /EHsc /MP /D_CRT_SECURE_NO_WARNINGS /DSSF_DESK=1 /I "{HERE}\\shim" /I "{TOOLS}\\headless\\ue_shim" /I "{SRC}" '
            + " ".join(f'"{x}"' for x in files) + " /Fe:fight.exe || exit /b 1\n")
b = subprocess.run(["cmd", "/c", bat], capture_output=True, text=True, errors="replace")
if b.returncode:
    print("\n".join([x for x in b.stdout.splitlines() if "error" in x][:25]) or b.stderr[-2000:])
    sys.exit(1)
sys.exit(subprocess.run([os.path.join(out, "fight.exe"), "SpeedSeat.Fort.Fight" + ("." + sys.argv[1] if len(sys.argv) > 1 else "")]).returncode)

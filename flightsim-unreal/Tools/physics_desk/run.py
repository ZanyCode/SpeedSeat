"""Builds and runs the desk tests of all vehicles without Unreal (about 20 s).

    python Tools/physics_desk/run.py                      all: physics jet toy jeep walk rccar heli flight
    python Tools/physics_desk/run.py physics [--csv dir]  one of them; --csv: time series of the manoeuvres
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SRC = os.path.join(os.path.dirname(TOOLS), "Source", "SpeedSeatFlight")
MODELS = ["FlightModel", "FlightDamage", "JetModel", "ToyModel", "JeepModel", "WalkModel", "RcCarModel", "HeliModel"]
TESTS = {"physics": "physics_desk/physics_test.cpp", "jet": "jet_desk/jet_test.cpp", "toy": "jet_desk/toy_test.cpp",
         "jeep": "jeep_desk/jeep_test.cpp", "walk": "walk_desk/walk_test.cpp", "rccar": "rccar_desk/rccar_test.cpp", "heli": "heli_desk/heli_test.cpp"}
# FlightModelTests.cpp and FlightDamageTests.cpp with the stand-in of Tools/headless (which needs g++)
FLIGHT = ["FlightModel", "FlightDamage", "FlightModelTests", "FlightDamageTests"]


def vcvars():
    where = os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe")
    root = subprocess.run([where, "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
                          capture_output=True, text=True).stdout.strip()
    return os.path.join(root, r"VC\Auxiliary\Build\vcvars64.bat")


def main():
    args = sys.argv[1:]
    csv = os.path.abspath(args.pop(args.index("--csv") + 1)) if "--csv" in args else ""
    args = [a for a in args if a != "--csv"] or list(TESTS) + ["flight"]
    out = os.path.join(tempfile.gettempdir(), f"ssf_desk_{os.getpid()}")
    os.makedirs(out, exist_ok=True)
    if csv:
        os.makedirs(csv, exist_ok=True)
    inc = f'/I "{TOOLS}\\jet_desk" /I "{SRC}"'
    bat = os.path.join(out, "build.bat")
    flags = "/nologo /std:c++20 /O2 /EHsc /MP /D_CRT_SECURE_NO_WARNINGS"
    with open(bat, "w") as f:
        f.write(f'@call "{vcvars()}" >nul\n@cd /d "{out}"\n')
        f.write(f"@cl {flags} /c {inc} " + " ".join(f'"{SRC}\\{m}.cpp"' for m in MODELS) + " || exit /b 1\n")
        for a in args:
            if a == "flight":
                f.write(f'@mkdir flight\n@cl {flags} /Foflight\\ /Fe{a}.exe /I "{TOOLS}\\headless\\ue_shim" /I "{SRC}" "{TOOLS}\\headless\\run_tests.cpp" '
                        + " ".join(f'"{SRC}\\{m}.cpp"' for m in FLIGHT) + " || exit /b 1\n")
                continue
            f.write(f'@cl {flags} {inc} "{os.path.join(TOOLS, TESTS[a])}" /Fo{a}_test.obj /Fe{a}.exe ' + " ".join(m + ".obj" for m in MODELS) + " || exit /b 1\n")
    b = subprocess.run(["cmd", "/c", bat], capture_output=True, text=True, errors="replace")
    if b.returncode:
        print(b.stdout[-6000:], b.stderr[-2000:])
        return 1
    bad = 0
    for a in args:
        print(f"--- {a}", flush=True)
        bad += subprocess.run([os.path.join(out, a + ".exe")] + ([csv] if csv and a == "physics" else [])).returncode != 0
    return bad


if __name__ == "__main__":
    sys.exit(main())

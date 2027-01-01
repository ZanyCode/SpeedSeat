"""Lets the computer player (PlayBot.h) play scripts of Tools/play and sums up what it noticed.

    python Tools/dev/playtest.py eis bohnen --gfx 0 --dx11 --out Saved/Motion/play [--limit 1500] [-- <game arguments>]

Writes <out>/<script>/log.txt ("Bot:", "Campaign:", warnings, errors) and the pictures, and prints the steps, results and oddities.
"""
import argparse
import collections
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = os.path.join(HERE, "..", "play")
KNOWN = re.compile(r"LogStreaming: Warning: .*(Collections|Cook)|LogAudio.*device")


def main():
    argv, game = sys.argv[1:], []
    if "--" in argv:
        argv, game = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scripts", nargs="+")
    p.add_argument("--gfx", default="0")
    p.add_argument("--dx11", action="store_true")
    p.add_argument("--pkg")
    p.add_argument("--alone", action="store_true", help="nothing else runs meanwhile: frame times that count")
    p.add_argument("--out", required=True)
    p.add_argument("--limit", default="1500")
    a = p.parse_args(argv)
    for name in a.scripts:
        script = os.path.abspath(os.path.join(PLAY, name + ".txt"))
        out = os.path.abspath(os.path.join(a.out, name))
        os.makedirs(out, exist_ok=True)
        cmd = [os.environ.get("SSF_PYTHON", "python"), os.path.join(HERE, "ssf.py"), "run", "--gfx", a.gfx, "--limit", a.limit] + (["--dx11"] if a.dx11 else []) + (["--pkg", a.pkg] if a.pkg else []) + (["--alone"] if a.alone else [])
        rc = subprocess.run(cmd + ["--", f"-playbot={script}", f"-playbotout={out}", "-nomenu", f"-hitchlog={os.path.join(out, 'hitches.txt')}"] + game).returncode
        log = os.path.join(HERE, "..", "..", "Saved", "Overhaul", f"run_{os.environ.get('SSF_AGENT', 'lead')}.log")
        if a.pkg:      # the shipped game writes no log
            print(f"==== {name}: exit {rc}", flush=True)
            continue
        shutil.copy2(log, os.path.join(out, "game.log"))
        report(name, out, rc)


def report(name, out, rc):
    lines = open(os.path.join(out, "game.log"), encoding="utf-8", errors="replace").read().splitlines()
    keep, problems = [], collections.Counter()
    for ln in lines:
        body = re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", ln)
        if re.match(r"LogTemp: Display: (Bot|Campaign|Crash|FootFight)", body):
            keep.append(body[18:])
        elif re.search(r": (Warning|Error|Fatal): |Ensure|Assert|Unhandled", body) and not KNOWN.search(body):
            keep.append(body)
            problems[re.sub(r"[-\d.]+", "#", body)[:220]] += 1
    open(os.path.join(out, "log.txt"), "w", encoding="utf-8").write("\n".join(keep))
    print(f"==== {name}: exit {rc}, {len(lines)} lines")
    for ln in keep:
        if re.search(r"Bot: [\d.]+ (STEP|RESULT|FAILED|CRASH|STUCK|ODD|ERROR|way NOT|>)", ln):
            print("  " + ln[:330])
    for what, n in problems.most_common(25):
        print(f"  {n:5d} x {what}")
    sys.stdout.flush()


if __name__ == "__main__":
    main()

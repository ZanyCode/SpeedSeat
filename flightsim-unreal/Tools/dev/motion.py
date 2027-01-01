"""Films scenes frame by frame and lets motion_check.py look for flicker, boiling grain, pop-in and ghosting.

    python Tools/dev/motion.py Tools/shots/motion/trial.txt --gfx 0 --dx11 --out Saved/Motion/trial_low [--only palmen] [-- <game arguments>]
    python Tools/dev/motion.py --live 300 --gfx 0 --dx11 --out Saved/Motion/tour_low -- -tour -motionevery=20
    python Tools/dev/motion.py --check Saved/Motion/trial_low        # only look at the pictures again

Needs opencv-python, numpy. A clip of 90 frames takes about 400 MB; --tidy keeps an mp4 of each clip and removes the pictures of those
without a finding.
"""
import argparse
import concurrent.futures
import glob
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SSF_PYTHON = os.environ.get("SSF_PYTHON", "python")


def film(a, game):
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    extra = [f"-motiondir={out}"]
    if a.live:
        extra += [f"-motionfor={a.live}", "-nomenu"]
    else:
        lines = [ln for ln in open(a.scenes, encoding="utf-8") if ln.strip() and not ln.startswith("#")]
        if a.only:
            lines = [ln for ln in lines if re.search(a.only, ln.split(",")[0])]
        path = os.path.join(out, "scenes.txt")
        open(path, "w", encoding="utf-8").writelines(lines)
        extra.append(f"-shotlist={path}")
    cmd = [SSF_PYTHON, os.path.join(HERE, "ssf.py"), "run", "--gfx", str(a.gfx), "--limit", str(a.limit)] + (["--dx11"] if a.dx11 else []) + (["--pkg", a.pkg] if a.pkg else [])
    rc = subprocess.run(cmd + ["--"] + extra + game).returncode
    log = os.path.join(HERE, "..", "..", "Saved", "Overhaul", f"run_{os.environ.get('SSF_AGENT', 'lead')}.log")
    if os.path.exists(log):
        shutil.copy2(log, os.path.join(out, "game.log"))
    return rc


def still(clip):
    """did the camera stand? from frames.csv"""
    rows = [ln.split(",") for ln in open(os.path.join(clip, "frames.csv")).read().splitlines()[1:]]
    poses = [[float(v) for v in r[4:11]] for r in rows]
    return all(abs(x - y) < 2e-3 for p in poses for x, y in zip(p, poses[0]))


def look(clip, report):
    import cv2
    import motion_check
    cv2.setNumThreads(3)
    r = motion_check.check(clip, os.path.join(report, os.path.basename(clip)), still(clip))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "60", "-i", os.path.join(clip, "%04d.png"), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                    os.path.join(report, os.path.basename(clip) + ".mp4")])
    return r


def main():
    argv, game = sys.argv[1:], []
    if "--" in argv:
        argv, game = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scenes", nargs="?")
    p.add_argument("--live", type=float, help="no scenes: clips out of a running game, which ends after this many seconds")
    p.add_argument("--check", metavar="FOLDER")
    p.add_argument("--out")
    p.add_argument("--only")
    p.add_argument("--gfx", type=int, default=0)
    p.add_argument("--dx11", action="store_true")
    p.add_argument("--pkg")
    p.add_argument("--limit", type=int, default=1800)
    p.add_argument("--jobs", type=int, default=5)
    p.add_argument("--film", action="store_true", help="only film, look later with --check")
    p.add_argument("--tidy", action="store_true")
    a = p.parse_args(argv)
    rc = 0
    if a.check:
        a.out = a.check
    else:
        rc = film(a, game)
        if a.film:
            sys.exit(rc)
    import motion_check
    clips = sorted(os.path.dirname(f) for f in glob.glob(os.path.join(a.out, "*", "frames.csv")))
    if a.only:
        clips = [c for c in clips if re.search(a.only, os.path.basename(c))]
    report = os.path.join(a.out, "report")
    os.makedirs(report, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(a.jobs) as pool:
        rs = list(pool.map(look, clips, [report] * len(clips)))
    for c, r in zip(clips, rs):
        motion_check.say(r)
        if a.tidy and not (r["spots"] or r["flashes"] or r["pops"]):
            for f in glob.glob(os.path.join(c, "*.png")):
                os.remove(f)
    json.dump(rs, open(os.path.join(report, "all.json"), "w"), indent=1)
    print(f"{len(clips)} clips, report: {report}")
    sys.exit(rc)


if __name__ == "__main__":
    main()

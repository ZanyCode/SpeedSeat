"""Where the time goes, per scene of the benchmark and per thread, from an Unreal Insights trace. Without a window.

    python Tools/dev/ssf.py bench --only dorf+jeep -- -trace=cpu,gpu,frame,region,bookmark -tracefile=<x.utrace>
    python Tools/dev/trace_stats.py <x.utrace> [--region "Niedrig Dorf"] [--top 40] [--thread RenderThread]
"""
import argparse
import csv
import glob
import os
import subprocess
import sys

import ssf

THREADS = {"game": "GameThread", "render": "RenderThread*,Render Thread*", "rhi": "RHIThread*", "gpu": "GPU*"}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("trace")
    p.add_argument("--region", default="*")
    p.add_argument("--top", type=int, default=40)
    p.add_argument("--thread", choices=list(THREADS), action="append")
    a = p.parse_args()
    trace = os.path.abspath(a.trace)
    d = trace + "_stats"
    os.makedirs(d, exist_ok=True)
    for f in glob.glob(os.path.join(d, "*.csv")):
        os.remove(f)
    rsp = os.path.join(d, "commands.txt")
    with open(rsp, "w") as f:
        for t in a.thread or THREADS:
            f.write(f'TimingInsights.ExportTimerStatistics "{d}/{t}_{{region}}.csv" -threads="{THREADS[t]}" -region="{a.region}" -columns="*" -maxTimerCount=400 -sortBy=TotalExclusiveTime -sortOrder=Descending\n')
    subprocess.run([os.path.join(ssf.UE, r"Engine\Binaries\Win64\UnrealInsights.exe"), f"-OpenTraceFile={trace}", "-AutoQuit", "-NoUI", f"-ABSLOG={d}/insights.log",
                    f"-ExecOnAnalysisCompleteCmd=@={rsp}"], creationflags=ssf.NOWIN, timeout=1200)
    files = sorted(glob.glob(os.path.join(d, "*.csv")))
    if not files:
        sys.exit("nothing exported, see " + d + "/insights.log")
    for f in files:
        rows = list(csv.DictReader(open(f, encoding="utf-8-sig", errors="replace")))
        frames = max([int(r["Count"]) for r in rows if r["Name"] in ("FEngineLoop::Tick", "Frame", "FSceneRenderer_RenderThread", "RenderScene", "SceneRender - ViewFamilies")] or [0])
        print(f"\n== {os.path.basename(f)[:-4]}   ({frames} frames)")
        for r in rows[:a.top]:
            n = int(r["Count"])
            ex, inc = float(r["Excl"]) * 1000, float(r["Incl"]) * 1000
            k = max(frames, 1)
            print(f"  {r['Name'][:70]:70s} n/frame {n / k:7.1f}  own {ex / k:7.3f} ms  with children {inc / k:7.3f} ms")


main()

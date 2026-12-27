"""Where the time goes, per scene of the benchmark and per thread, from an Unreal Insights trace. Without a window.

    python Tools/dev/ssf.py bench --only dorf+jeep -- -trace=cpu,gpu,frame,region,bookmark -tracefile=<x.utrace>
    python Tools/dev/trace_stats.py <x.utrace> [--region "Niedrig Dorf"] [--top 40] [--thread RenderThread]
"""
import argparse
import csv
import ctypes
import ctypes.wintypes as wt
import glob
import os
import subprocess
import sys

import ssf

THREADS = {"game": "GameThread", "render": "RenderThread*,Render Thread*", "rhi": "RHIThread*", "gpu": "GPU*"}


class StartupInfo(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("reserved", wt.LPWSTR), ("desktop", wt.LPWSTR), ("title", wt.LPWSTR)] + [(n, wt.DWORD) for n in ("x", "y", "w", "h", "cw", "ch", "fill", "flags")] + [
        ("show", wt.WORD), ("n2", wt.WORD), ("r2", ctypes.c_void_p), ("i", wt.HANDLE), ("o", wt.HANDLE), ("e", wt.HANDLE)]


class ProcessInfo(ctypes.Structure):
    _fields_ = [("process", wt.HANDLE), ("thread", wt.HANDLE), ("pid", wt.DWORD), ("tid", wt.DWORD)]


def run_out_of_sight(cmd):
    """Insights opens a window even with -NoUI: on a desktop of its own it doesn't get in the way of the person at the PC"""
    u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    u.CreateDesktopW.restype = wt.HANDLE
    desk = u.CreateDesktopW("ssf_trace", None, None, 0, 0x10000000, None)
    if not desk:
        raise ctypes.WinError(ctypes.get_last_error())
    si, pi = StartupInfo(desktop="ssf_trace"), ProcessInfo()
    si.cb = ctypes.sizeof(si)
    if not k.CreateProcessW(None, ctypes.create_unicode_buffer(subprocess.list2cmdline(cmd)), None, None, False, 0, None, None, ctypes.byref(si), ctypes.byref(pi)):
        raise ctypes.WinError(ctypes.get_last_error())
    code = wt.DWORD(1)
    if k.WaitForSingleObject(pi.process, 900000):
        k.TerminateProcess(pi.process, 1)
    k.GetExitCodeProcess(pi.process, ctypes.byref(code))
    k.CloseHandle(pi.process)
    k.CloseHandle(pi.thread)
    u.CloseDesktop(wt.HANDLE(desk))
    return code.value


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("trace")
    p.add_argument("--region", default="*")
    p.add_argument("--top", type=int, default=40)
    p.add_argument("--under", help="who calls this timer? prints the chains of timers above it, e.g. RHIThreadLock_Wait (0.5 s of the region's start; needs --at)")
    p.add_argument("--at", type=float, help="seconds since the start of the trace, for --under")
    p.add_argument("--thread", choices=list(THREADS), action="append")
    a = p.parse_args()
    trace = os.path.abspath(a.trace)
    d = (trace + "_stats").replace("\\", "/")      # Insights takes backslashes for escapes
    os.makedirs(d, exist_ok=True)
    for f in glob.glob(os.path.join(d, "events.csv" if a.under else "*.csv")):
        os.remove(f)
    rsp = os.path.join(d, "commands.txt")
    with open(rsp, "w") as f:
        if a.under:
            f.write(f'TimingInsights.ExportTimingEvents "{d}/events.csv" -columns=ThreadId,ThreadName,TimerName,StartTime,EndTime,Depth -threads="{THREADS[(a.thread or ["render"])[0]]}" -startTime={a.at} -endTime={a.at + 0.5}\n')
        for t in [] if a.under else a.thread or THREADS:
            f.write(f'TimingInsights.ExportTimerStatistics "{d}/{t}_{{region}}.csv" -threads="{THREADS[t]}" -region="{a.region}" -columns="*" -maxTimerCount=3000 -sortBy=TotalInclusiveTime -sortOrder=Descending\n')
    cmd = [os.path.join(ssf.UE, r"Engine\Binaries\Win64\UnrealInsights.exe"), f"-OpenTraceFile={trace}", "-AutoQuit", "-NoUI", f"-ABSLOG={d}/insights.log", f"-ExecOnAnalysisCompleteCmd=@={rsp}"]
    if ssf.job("trace " + os.path.basename(trace), "trace", lambda: run_out_of_sight(cmd)):
        sys.exit("Unreal Insights ended with an error, see " + d + "/insights.log")
    files = sorted(glob.glob(os.path.join(d, "events.csv" if a.under else "*.csv")))
    if not files:
        sys.exit("nothing exported, see " + d + "/insights.log")
    if a.under:
        stack, found = {}, {}
        for r in csv.DictReader(open(files[0], encoding="utf-8-sig", errors="replace")):
            k, depth = r["ThreadId"], int(r["Depth"])
            stack[k] = stack.get(k, [])[:depth] + [r["TimerName"]]
            if a.under in r["TimerName"]:
                c = found.setdefault(" > ".join(stack[k]), [0, 0.0])
                c[0] += 1
                c[1] += (float(r["EndTime"]) - float(r["StartTime"])) * 1000
        for k, (n, ms) in sorted(found.items(), key=lambda kv: -kv[1][1]):
            print(f"{n:5d} times {ms:8.2f} ms   {k}")
        return
    for f in files:
        rows = list(csv.DictReader(open(f, encoding="utf-8-sig", errors="replace")))
        frames = min([int(r["Count"]) for r in rows if r["Name"] in ("Frame", "FEngineLoop::Tick")] or [0])
        rows.sort(key=lambda r: -float(r["Excl"]))
        print(f"\n== {os.path.basename(f)[:-4]}   ({frames} frames)")
        for r in rows[:a.top]:
            n = int(r["Count"])
            ex, inc = float(r["Excl"]) * 1000, float(r["Incl"]) * 1000
            k = max(frames, 1)
            print(f"  {r['Name'][:70]:70s} n/frame {n / k:7.1f}  own {ex / k:7.3f} ms  with children {inc / k:7.3f} ms")


main()

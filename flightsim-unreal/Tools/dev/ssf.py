"""One command for everything that needs Unreal while working on the flight simulator. Several agents can use it at once.

    python Tools/dev/ssf.py stage Tools/dev/stages/rocks.py --out Saved/Overhaul/rocks/r1     # test scene of one asset class
    python Tools/dev/ssf.py shots 03_rocks --out Saved/Overhaul/rocks/r1 [--gfx 3] [--dx11]    # fixed review views on the island (-- <game arguments>)
    python Tools/dev/ssf.py py Content/Python/build_level.py SSF_STAGE=vegetation             # any editor script
    python Tools/dev/ssf.py level sky,scatter                                                 # stages of the island's map
    python Tools/dev/ssf.py fort nature                                                       # stages of the military island's map (build_fort.py)
    python Tools/dev/ssf.py compile                                                           # C++ (editor target)
    python Tools/dev/ssf.py run -- <game arguments>                                           # the game from the editor build
    python Tools/dev/ssf.py perf --gfx 0 --dx11                                               # frame times, alone on the PC
    python Tools/dev/ssf.py bench [--pkg Build/PackageBench/Windows] [--only jeep]            # the laptop's benchmark (Benchmark.bat)
    python Tools/dev/ssf.py budget [SM_Palm] [--bad]                                          # triangles, materials, textures against the laptop's budget
    python Tools/dev/ssf.py package | sheet <folder> | status | stop | timings

Set SSF_AGENT=<name> (or --agent) so that the timings show who waited for what.

Limit the time with --time-limit <seconds>, never with `timeout` or `kill` of Git Bash: those make Unreal call ExitProcess on
itself, and it then waits for ever for its own log writer, which is already gone. It keeps its memory and one core, and not even
taskkill ends it (ten of them on 31.12.2026: 68 GB). Such a start is refused. When the limit is reached the exit code is 124;
a game or a studio job is ended, a compile or a package only gives up waiting for its turn.

Who may run at the same time: up to SLOTS programs that draw; a package and a frame time measurement run alone;
a compile only keeps others from starting for its minute.
`stage`, `py` and `level` go to a studio: an Unreal editor without a window that stays open between calls, so only the first
call pays for its start. `py`/`level` and `stage` need different editors, but the next one takes over the place in the queue
as long as less than 20 s lie between them: chain them (py ... && stage ...). A studio closes itself when somebody waits for a package or a measurement, or after 15 idle minutes. The game always
runs with -telemetryport=20999 (the motion seat never moves) and its own settings folder.
"""
import argparse
import contextlib
import csv
import ctypes
import glob
import json
import msvcrt
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
UPROJECT = os.path.join(PROJECT, "SpeedSeatFlight.uproject")
WORK = os.path.join(PROJECT, "Saved", "Overhaul")
QUEUE = os.environ.get("SSF_QUEUE") or os.path.join(WORK, "queue")  # a second copy of the repository on this PC takes its turn in the queue of the first
TIMINGS = os.path.join(WORK, "timings.csv")
SLOTS = int(os.environ.get("SSF_SLOTS", "2"))
HEAVY = 1           # games on Hoch or Episch at a time: alone a picture takes 5 to 12 s, two at once 15 to 36 s each (8 GB of graphics memory), so one after the other is faster for both
PATIENCE = 45 * 60     # s a job that needs the PC alone lets others pass, before the places are kept empty for it
AGENT = os.environ.get("SSF_AGENT", "lead")
UE = os.environ.get("UE_ROOT") or next(
    (p for p in (r"D:\unrealengine\UE_5.9", r"E:\Epic Games\UE_5.9", r"C:\Program Files\Epic Games\UE_5.9") if os.path.isdir(p)), "")
EDITOR = os.path.join(UE, r"Engine\Binaries\Win64\UnrealEditor.exe")
NOWIN = 0x08000000
# Unreal keeps the files of loaded assets open, and nobody else could save them. With this an open file can be replaced (the
# one who has it open goes on reading the old one). Every editor and game has to be started with it.
SHARE = "-ini:Engine:[ConsoleVariables]:file.allowdeleteopenfiles=1"
ASSET_STAGES = ("cessna", "eurofighter", "modelplane", "rccar", "apache", "vegetation")      # of build_level.py: they only import


# ---------------------------------------------------------------- time limit

DEADLINE = None     # time.time() at which this call gives up, see --time-limit


def left():
    """seconds until the time limit, never below 0; None without a limit"""
    return None if DEADLINE is None else max(0.0, DEADLINE - time.time())


def give_up_when_late(doing):
    if left() == 0:
        print(f"[ssf] time limit reached while {doing}", flush=True)
        sys.exit(124)


def end_tree(p):
    """ends an Unreal that is still healthy, with everything it started. TerminateProcess, so none of its own code runs any more."""
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    with contextlib.suppress(subprocess.TimeoutExpired):
        p.wait(30)
    if p.poll() is None:
        print(f"[ssf] process {p.pid} could not be ended", flush=True)


def under_timeout():
    """was this started by `timeout` of Git Bash, directly or through other programs?"""
    class Entry(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("usage", ctypes.c_ulong), ("pid", ctypes.c_ulong), ("heap", ctypes.c_size_t), ("module", ctypes.c_ulong),
                    ("threads", ctypes.c_ulong), ("parent", ctypes.c_ulong), ("priority", ctypes.c_long), ("flags", ctypes.c_ulong), ("exe", ctypes.c_wchar * 260)]
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(Entry)]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    snap = k.CreateToolhelp32Snapshot(2, 0)
    e, all_ = Entry(), {}
    e.size = ctypes.sizeof(e)
    more = k.Process32FirstW(snap, ctypes.byref(e))
    while more:
        all_[e.pid] = (e.parent, e.exe.lower())
        more = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap)
    pid, seen = os.getpid(), set()
    while pid in all_ and pid not in seen:
        seen.add(pid)
        pid, exe = all_[pid]
        if exe == "timeout.exe":
            return True
    # Git Bash starts its programs through helpers that end at once, so Windows loses the way up at every bash; its own ps knows it
    try:
        text = subprocess.run([shutil.which("ps") or "ps", "-l"], capture_output=True, text=True, errors="replace", creationflags=NOWIN, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    rows = {int(m[1]): (int(m[2]), int(m[3]), m[4]) for m in re.finditer(r"^\s*[A-Z]?\s*(\d+)\s+(\d+)\s+\d+\s+(\d+)\s.*?(\S+)\s*$", text, re.M)}
    todo, done = [p for p, row in rows.items() if row[1] in seen], set()
    while todo:
        p = todo.pop()
        if p in rows and p not in done:
            done.add(p)
            if os.path.basename(rows[p][2]) in ("timeout", "timeout.exe"):
                return True
            todo.append(rows[p][0])
    return False


# ---------------------------------------------------------------- who runs when

SHARES_ASSETS = ("village", "terrain", "landmarks", "water", "people")      # their scenes import what build_level.py imports


def alive(pid):
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return code.value == 259


@contextlib.contextmanager
def state():
    """the shared list of running and waiting jobs, one process at a time"""
    os.makedirs(QUEUE, exist_ok=True)
    guard = open(os.path.join(QUEUE, "guard"), "a+")
    while True:
        try:
            guard.seek(0)
            msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            time.sleep(0.05)
    path = os.path.join(QUEUE, "state.json")
    try:
        try:
            s = json.load(open(path))
        except (OSError, ValueError):
            s = {"running": [], "waiting": []}
        for k in s:
            s[k] = [j for j in s[k] if alive(j["pid"])]
        yield s
        tmp = path + f".{os.getpid()}"
        json.dump(s, open(tmp, "w"), indent=1)
        for i in range(600):        # virus scanners and people looking at the file hold it for moments
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if i == 599:
                    raise
                time.sleep(0.05)
    finally:
        guard.seek(0)
        msvcrt.locking(guard.fileno(), msvcrt.LK_UNLCK, 1)
        guard.close()


def note(kind, what, waited, ran, ok):
    new = not os.path.exists(TIMINGS)
    os.makedirs(WORK, exist_ok=True)
    with open(TIMINGS, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "agent", "kind", "what", "waited_s", "ran_s", "ok"])
        w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), AGENT, kind, what, round(waited), round(ran), int(bool(ok))])


def free_memory():
    """GB of real memory that is free (swapping makes everybody slow). Counts also what Windows can still promise
    (real memory + page file): on 28.12. that ran out with 9 GB of real memory free, and compilers and editors hung."""
    m = (ctypes.c_ulonglong * 8)()
    ctypes.cast(m, ctypes.POINTER(ctypes.c_ulong))[0] = 64
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    real, promised = m[2] / 2**30, m[4] / 2**30
    return real if promised > 5 else 0       # below that Windows first has to enlarge the page file


def heavy(what):
    return what.startswith(("shots", "run")) and "nullrhi" not in what and not re.search(r"gfx[01]\b", what)


def starving(what, running, before):
    """Games fit into one place more than studios. While a studio has been waiting for minutes, new games therefore leave
    places free for it: otherwise game followed game, and studios waited 12 times as long as games."""
    game = lambda w: w.startswith(("shots", "run"))
    return game(what) and sum(game(r["what"]) for r in running) >= 2 and any(w["what"] == "studio" and time.time() - w["since"] > 120 for w in before)


def room(what, running):
    """is there a place for one more editor or game? Games are short and mostly use the graphics card, so one may run on top"""
    if heavy(what) and sum(heavy(r["what"]) for r in running) >= HEAVY:
        return False
    n = len([r for r in running if not r["what"].startswith("compile")])
    game = what.startswith(("shots", "run"))
    fresh = sum(time.time() - r.get("began", 0) < 90 for r in running)      # these have not taken their memory yet: on 28.12. five editors started within a minute into 20 GB
    return n == 0 or n < SLOTS + 1 + game and free_memory() > (9 if game else 14) + 9 * fresh


def map_is_being_saved():
    """build_level.py waits for the map file, which every running game holds open"""
    try:
        return time.time() - os.path.getmtime(os.path.join(QUEUE, "saving")) < 60
    except OSError:
        return False


def acquire(what, alone=False):
    """wait for a place; a job that needs the PC alone gets it after PATIENCE at the latest"""
    me = {"pid": os.getpid(), "agent": AGENT, "what": what, "alone": alone, "since": time.time() - (3600 if AGENT == "lead" else 0)}
    t0, said = time.time(), 0
    while True:
        if left() == 0:
            with state() as s:
                s["waiting"] = [w for w in s["waiting"] if w["pid"] != me["pid"]]
            give_up_when_late("waiting for a place")
        with state() as s:
            if not any(w["pid"] == me["pid"] for w in s["waiting"]):
                s["waiting"].append(me)
            running = s["running"]
            before = [w for w in s["waiting"] if w["since"] < me["since"] and w["pid"] != me["pid"]]
            compiling = any(r["what"] == "compile" for r in running)      # nothing starts while the modules are being linked
            due = any(w["alone"] and time.time() - w["since"] > PATIENCE for w in before)      # somebody has waited long enough for the PC alone: nothing newer starts, compiles neither
            if alone:
                free = not running and not due
            elif what.startswith("compile"):
                free = not due and not any(r["what"].startswith("compile") or r["alone"] for r in running)
            else:
                free = room(what, running) and not compiling and not any(r["alone"] for r in running) and not due and not any(w["what"] == "compile" or not w["alone"] and not w["what"].startswith("compile") and room(w["what"], running) for w in before)      # first come, first served
            if free and starving(what, running, before):
                free = False
            if what.startswith(("shots", "run", "bench")) and map_is_being_saved():
                free = False
            if free:
                s["waiting"] = [w for w in s["waiting"] if w["pid"] != me["pid"]]
                me["began"] = time.time()
                s["running"].append(me)
                return time.time() - t0
            busy = ", ".join(f"{r['agent']}: {r['what']}" for r in running)
        if time.time() - said > 60:
            print(f"[ssf] waiting for: {busy}", flush=True)
            said = time.time()
        time.sleep(1)


def release():
    with state() as s:
        s["running"] = [r for r in s["running"] if r["pid"] != os.getpid()]


def job(what, kind, fn, alone=False):
    waited = acquire(what, alone)
    t0, ok = time.time(), False
    try:
        r = fn()
        ok = r in (0, None, True)
        return r
    finally:
        release()
        note(kind, what, waited, time.time() - t0, ok)


# ---------------------------------------------------------------- pictures

def sheet(folder, names=None, columns=2, width=960, out=None):
    from PIL import Image, ImageDraw, ImageFont
    files = [os.path.join(folder, n + ".png") for n in names] if names else sorted(glob.glob(os.path.join(folder, "*.png")))
    files = [f for f in files if os.path.exists(f)]
    if not files:
        return None
    h = width * 9 // 16
    rows = (len(files) + columns - 1) // columns
    im = Image.new("RGB", (columns * width, rows * h))
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype("arial.ttf", 22)
    for i, f in enumerate(files):
        p = Image.open(f).convert("RGB").resize((width, h), Image.LANCZOS)
        x, y = i % columns * width, i // columns * h
        im.paste(p, (x, y))
        d.text((x + 10, y + 8), os.path.splitext(os.path.basename(f))[0], font=font, fill="white", stroke_width=2, stroke_fill="black")
    out = out or os.path.join(folder, "sheet.jpg")
    im.save(out, quality=88)
    return out


# ---------------------------------------------------------------- the game

def game_args(a, extra):
    user = os.path.join(WORK, "user", AGENT)
    os.makedirs(user, exist_ok=True)
    args = [f"-userdir={user}\\", "-telemetryport=20999", "-nonet", "-nosound", f"-resx={a.res[0]}", f"-resy={a.res[1]}", "-windowed", "-unattended", "-nosplash"]
    if a.gfx is not None:
        args.append(f"-gfx={a.gfx}")
    if a.dx11:
        args.append("-dx11")
    if not a.window:
        args.append("-RenderOffscreen")
    return args + extra


def own_temp(**more):
    """environment with a temp folder of its own. Every editor and every game from the editor runs Unreal's Build.bat while it starts,
    and Build.bat runs once per temp folder: with the common one each start waited until all compiles were through, up to minutes."""
    d = os.path.join(WORK, "tmp", f"{AGENT}_{os.getpid()}")
    for old in glob.glob(os.path.join(WORK, "tmp", "*_*")):
        pid = old.rsplit("_", 1)[1]
        if pid.isdigit() and not alive(int(pid)):
            shutil.rmtree(old, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    return dict(os.environ, TMP=d, TEMP=d, **more)


def start_game(a, extra, log, limit=1500):
    if a.pkg:
        exe = sorted(glob.glob(os.path.join(a.pkg, "SpeedSeatFlight", "Binaries", "Win64", "SpeedSeatFlight*.exe")))[-1]
        cmd = [exe]
    else:
        cmd = [EDITOR, UPROJECT, "/Game/Maps/Island", "-game", SHARE]
    cmd += game_args(a, extra) + [f"-abslog={log}"]
    p = subprocess.Popen(cmd, creationflags=NOWIN, env=None if a.pkg else own_temp())
    t0, late = time.time(), left() is not None and left() < limit
    try:
        return p.wait(left() if late else limit)
    except subprocess.TimeoutExpired:
        end_tree(p)
        print(f"[ssf] stopped after {time.time() - t0:.0f} s")
        return 124 if late else 1


def perf_lines(log):
    r = {}
    for line in open(log, encoding="utf-8", errors="replace"):
        m = re.search(r"ShotPerf (\S+) frame=([\d.]+) ms game=([\d.]+) ms render=([\d.]+) ms gpu=([\d.]+) ms .*worst=([\d.]+)", line)
        if m:
            r[m[1]] = dict(zip(("frame", "game", "render", "gpu", "worst"), map(float, m.groups()[1:])))
    return r


def cmd_shots(a, alone=False):
    lists = []
    for n in a.lists:
        lists += sorted(glob.glob(os.path.join(PROJECT, "Tools", "shots", "review", n if n.endswith(".txt") else n + "*.txt"))) if not os.path.exists(n) else [os.path.abspath(n)]
    if not lists:
        sys.exit("no such list; see Tools/shots/review")
    groups = {}      # one start of the game per set of extra arguments
    for f in lists:
        text = open(f, encoding="utf-8").read()
        m = re.search(r"^# args: (.*)$", text, re.M)
        groups.setdefault(m[1].strip() if m else "", []).append(text)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    perf, names, bad = {}, [], 0
    for i, (extra, texts) in enumerate(groups.items()):
        lf = os.path.join(out, f"views{i}.txt")
        lines = [ln for t in texts for ln in t.splitlines() if ln.strip() and not ln.startswith("#")]
        if a.only:
            lines = [ln for ln in lines if re.search(a.only, ln.split(",")[0])]
        if not lines:
            continue
        open(lf, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        names += [ln.split(",")[0].split("@")[0].strip() for ln in lines]
        log = os.path.join(out, f"game{i}.log")
        ex = [f"-shotlist={lf}", f"-shotdir={out}", f"-shotsettle={a.settle}"] + extra.split() + a.extra
        bad |= job(f"shots {len(lines)} views gfx{a.gfx}{' dx11' if a.dx11 else ''}", "perf" if alone else "shots", lambda: start_game(a, ex, log), alone)
        if os.path.exists(log):
            perf.update(perf_lines(log))
            err = {ln.split("] ", 1)[-1].strip()[:200] for ln in open(log, encoding="utf-8", errors="replace") if "Error:" in ln or "Fatal" in ln}
            for e in sorted(err)[:8]:
                print("[ssf]", e)
    missing = [n for n in names if not os.path.exists(os.path.join(out, n + ".png"))]
    if missing:
        print("[ssf] MISSING pictures:", ", ".join(missing))
    if perf:
        json.dump(perf, open(os.path.join(out, "perf.json"), "w"), indent=1)
        print(f"{'view':28s} frame   game render    gpu  worst (ms)")
        for n, v in perf.items():
            print(f"{n:28s} {v['frame']:5.1f}  {v['game']:5.1f}  {v['render']:5.1f}  {v['gpu']:5.1f}  {v['worst']:5.1f}")
    s = sheet(out, names)
    print("sheet:", s)
    return 1 if missing or bad else 0


# ---------------------------------------------------------------- the studio (editor that stays open)

def studio_dir():
    return os.path.join(WORK, "studio", AGENT)


def studio_info():
    try:
        return json.load(open(os.path.join(studio_dir(), "alive.json")))
    except (OSError, ValueError):
        return {}


def studio_alive():
    pid = studio_info().get("pid")
    return bool(pid) and alive(pid) and not os.path.exists(os.path.join(studio_dir(), "stop"))


def put(name, text=""):
    """a message file in the studio's folder, never seen half written"""
    path = os.path.join(studio_dir(), name)
    with open(path + f".{os.getpid()}", "w") as f:
        f.write(text)
    for i in range(100):
        try:
            return os.replace(path + f".{os.getpid()}", path)
        except PermissionError:
            time.sleep(0.05)


def take(name):
    """reads and removes a message file; None when there is none"""
    path = os.path.join(studio_dir(), name)
    for i in range(100):
        try:
            text = open(path).read()
            os.remove(path)
            return text
        except FileNotFoundError:
            return None
        except PermissionError:
            time.sleep(0.05)


def studio_host():
    """runs detached: holds the place in the queue as long as the studio's editor is open. Import and test scene need
    different editors (see `lean`); the next one takes over the place, so that `py` and then `stage` queue only once."""
    d = studio_dir()
    has = lambda name: os.path.exists(os.path.join(d, name))
    os.makedirs(os.path.join(d, "in"), exist_ok=True)
    for f in glob.glob(os.path.join(d, "in", "*.json")) + [os.path.join(d, x) for x in ("stop", "alive.json", "ready", "switch", "quit", "renew", "busy")]:
        with contextlib.suppress(OSError):
            os.remove(f)

    def announce(mode):
        put("alive.json", json.dumps({"pid": os.getpid(), "mode": mode, "switch": 1}))

    def wanted_by_others(idle):
        with state() as s:
            return any(w["alone"] and time.time() - w["since"] > PATIENCE for w in s["waiting"]) or (len(s["waiting"]) > 0 and time.time() - idle > 20)

    def editor(mode):
        """one editor from start to end; returns the mode of the next one, or None when the studio closes"""
        # Every change of a mesh property rebuilds its distance field and Lumen cards, minutes per import. An editor that only
        # imports or places things leaves them out; the next one that draws builds them once, from the finished mesh.
        lean = ["-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=False"] if mode == "import" else []
        t0, after = time.time(), None
        env = own_temp(SSF_STUDIO=d, SSF_AGENT=AGENT, SSF_HOST=str(os.getpid()))
        p = subprocess.Popen([EDITOR, UPROJECT, "/Engine/Maps/Entry", "-RenderOffscreen", "-unattended", "-nosplash", "-nosound", "-NoLiveCoding", SHARE,
                              "-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False", f"-abslog={os.path.join(d, 'studio.log')}",
                              "-ExecCmds=py " + os.path.join(HERE, "studio_server.py").replace("\\", "/")] + lean, creationflags=NOWIN, env=env)
        idle = time.time()
        while p.poll() is None:
            time.sleep(1)
            busy = glob.glob(os.path.join(d, "in", "*.json")) or has("busy")
            if has("stop"):
                break
            if has("switch") and not busy:
                after = take("switch")
                if after != mode:
                    break
                after = None
            if not has("ready"):
                if time.time() - t0 > 900:
                    break
                idle = time.time()      # loading is not idling
                continue
            if busy:
                idle = time.time()
                continue
            if wanted_by_others(idle) or time.time() - idle > 900:
                break
        t1 = time.time()
        while has("renew") and not after and not has("stop") and time.time() - t1 < 20:      # the editor had grown too large; does anybody want a fresh one?
            after = take("switch")
            time.sleep(0.5)
        # the studio quits by itself; only when it does not is it ended from outside
        put("quit" if after else "stop")
        with contextlib.suppress(subprocess.TimeoutExpired):
            p.wait(45)
        if p.poll() is None:
            end_tree(p)
        return after

    def go():
        mode = take("switch") or first
        while mode and not has("stop"):
            for x in ("ready", "quit", "renew", "busy"):
                take(x)
            announce(mode)
            mode = editor(mode)

    first = os.environ.get("SSF_MODE", "stage")
    announce(first)
    try:
        job("studio", "studio", go)
    finally:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(d, "alive.json"))


def open_studio(mode, t0):
    """waits until this agent's studio is ready for jobs of this mode; starts or switches it when needed"""
    d = studio_dir()
    is_ready = lambda: studio_alive() and studio_info().get("mode") == mode and os.path.exists(os.path.join(d, "ready"))
    said, asked = time.time(), 0
    while not is_ready():
        give_up_when_late("waiting for the studio, which stays open for the next call")
        if time.time() - t0 > 5400:
            sys.exit("the studio did not start, see " + os.path.join(d, "studio.log"))
        if not studio_alive():
            with contextlib.suppress(TypeError, KeyError):      # the last one may still be closing: never two at once
                while alive(studio_info()["pid"]):
                    give_up_when_late("waiting for the last studio to close")
                    time.sleep(1)
            asked += 1
            if asked > 3:
                sys.exit("the studio's editor ended while starting, see " + os.path.join(d, "studio.log"))
            with contextlib.suppress(OSError):
                os.remove(os.path.join(d, "ready"))
            subprocess.Popen([sys.executable, os.path.abspath(__file__), "_studio"], creationflags=NOWIN | 0x00000200, env=dict(os.environ, SSF_AGENT=AGENT, SSF_MODE=mode),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
            for i in range(60):
                if studio_alive():
                    break
                time.sleep(0.5)
            continue
        info = studio_info()
        if not info.get("switch"):              # a studio of an older version of this file
            if info and info.get("mode") != mode:
                put("stop")
        elif info.get("mode") != mode or os.path.exists(os.path.join(d, "renew")):
            put("switch", mode)
        if time.time() - said > 60:
            with state() as s:
                print("[ssf] waiting for the studio;", "running: " + ", ".join(f"{r['agent']}: {r['what']}" for r in s["running"]), flush=True)
            said = time.time()
        time.sleep(0.5)


def island_is_built():
    """another agent is building the island, which imports the assets of these areas too"""
    try:
        pid = int(open(os.path.join(QUEUE, "island")).read() or 0)
    except (OSError, ValueError):
        return False
    return pid != os.getpid() and alive(pid)


def studio_job(what, payload, limit=3600, mode="stage"):
    """send one job to this agent's studio (started when needed) and print what it logs"""
    d = studio_dir()
    os.makedirs(os.path.join(d, "in"), exist_ok=True)
    t0 = time.time()
    while AGENT in SHARES_ASSETS and island_is_built():     # two editors that import the same asset at once crash
        give_up_when_late("another agent builds the island")
        time.sleep(2)
    open_studio(mode, t0)       # another mode is another editor: a test scene never shows assets from before an import
    waited = time.time() - t0
    jid = f"{int(time.time() * 1000)}"
    res = os.path.join(d, f"out_{jid}.json")
    tmp = os.path.join(d, jid + ".tmp")
    json.dump(payload, open(tmp, "w"))
    os.replace(tmp, os.path.join(d, "in", jid + ".json"))
    t1 = time.time()
    while not os.path.exists(res):
        time.sleep(0.25)
        if not studio_alive() and not os.path.exists(res):      # an editor that has grown too large closes after its last answer
            note("studio job", what, waited, time.time() - t1, False)
            print("".join(open(os.path.join(d, "studio.log"), encoding="utf-8", errors="replace").readlines()[-40:]))
            sys.exit("[ssf] the studio's editor ended during the job (crash?)")
        if left() == 0:
            open(os.path.join(d, "stop"), "w").close()
            note("studio job", what, waited, time.time() - t1, False)
            give_up_when_late("the studio was working, it is being closed")
        if time.time() - t1 > limit:
            open(os.path.join(d, "stop"), "w").close()
            sys.exit(f"[ssf] no answer after {limit} s, studio stopped")
    time.sleep(0.1)
    r = json.load(open(res))
    os.remove(res)
    note("studio job", what, waited, time.time() - t1, r["ok"])
    print("\n".join(r["log"]))
    print(f"[ssf] {what}: {'ok' if r['ok'] else 'FAILED'}, {time.time() - t1:.0f} s (waited {waited:.0f} s)")
    return r


def cmd_stage(a):
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    r = studio_job("stage " + os.path.basename(a.scene), {"kind": "stage", "scene": os.path.abspath(a.scene), "out": out, "only": a.only, "gfx": a.gfx,
                                                            "res": a.res, "settle": a.settle, "env": dict(e.split("=", 1) for e in a.extra)})
    if r.get("views"):
        print("sheet:", sheet(out, r["views"]))
    return 0 if r["ok"] else 1


def cmd_py(a):
    """scripts that import or place things; a script that takes pictures itself needs SSF_DRAW=1 behind it"""
    env = dict(e.split("=", 1) for e in a.extra)
    env.pop("SSF_RHI", None)
    mode = "stage" if env.pop("SSF_DRAW", "") else "import"
    r = studio_job("py " + os.path.basename(a.script) + " " + " ".join(a.extra), {"kind": "py", "script": os.path.abspath(a.script), "env": env}, mode=mode)
    return 0 if r["ok"] else 1


@contextlib.contextmanager
def island_lock(name="island"):
    """only one job at a time changes Content/Maps/Island (name "fort": Content/Maps/Tormenta)"""
    path = os.path.join(QUEUE, name)
    os.makedirs(QUEUE, exist_ok=True)
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            with contextlib.suppress(OSError, ValueError):
                if not alive(int(open(path).read() or 0)):
                    os.remove(path)
            give_up_when_late("waiting for the map, which another job is changing")
            time.sleep(1)
    try:
        yield
    finally:
        os.remove(path)


def cmd_level(a):
    assets = a.stages != "all" and all(x in ASSET_STAGES for x in a.stages.split(","))      # they don't touch the map
    with contextlib.nullcontext() if assets else island_lock():
        a.script = os.path.join(PROJECT, "Content", "Python", "build_level.py")
        a.extra = ([] if a.stages == "all" else ["SSF_STAGE=" + a.stages]) + a.extra
        return cmd_py(a)


def cmd_fort(a):
    """stages of the military island's map, a lock of its own: the main island can be built at the same time"""
    with island_lock("fort"):
        a.script = os.path.join(PROJECT, "Content", "Python", "build_fort.py")
        a.extra = ["SSF_STAGE=" + a.stages] + a.extra
        return cmd_py(a)


# ---------------------------------------------------------------- build

def build_cpu(p):
    """CPU seconds of the build and everything it started, None when nobody can tell"""
    try:
        import psutil
        me = psutil.Process(p.pid)
        return sum(sum(c.cpu_times()[:2]) for c in [me] + me.children(recursive=True) if c.is_running())
    except Exception:
        return None


def ubt(target, config):
    """When the memory ran out during a compile, the compiler can hang for good without using the processor: seen on
    28.12., seven agents waited 25 minutes behind it. Such a build is stopped and started again."""
    log = os.path.join(WORK, f"compile_{target}.log")
    os.makedirs(WORK, exist_ok=True)      # not there yet in a fresh copy of the repository
    for attempt in range(3):
        with open(log, "w") as f:
            p = subprocess.Popen([os.path.join(UE, r"Engine\Build\BatchFiles\Build.bat"), target, "Win64", config, f"-Project={UPROJECT}", "-WaitMutex", "-NoHotReloadFromIDE"], stdout=f, stderr=f, creationflags=NOWIN)
            still, last, hung = 0, build_cpu(p), False
            while p.poll() is None:
                with contextlib.suppress(subprocess.TimeoutExpired):
                    p.wait(20)
                    break
                now = build_cpu(p)
                still = still + 1 if None not in (now, last) and abs(now - last) < 0.5 else 0
                last = now
                if still >= 9:              # three minutes without work
                    hung = True
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
                    p.wait(60)
                    break
            rc = p.returncode
        if not hung:
            break
        print("[ssf] the compile hung (often after the memory ran out), starting it again", flush=True)
    text = open(log, encoding="utf-8", errors="replace").read()
    for ln in text.splitlines():
        if re.search(r"error( [A-Z]+\d+)?:|warning C\d+", ln):
            print(ln.strip()[:300])
    print("\n".join(text.splitlines()[-3:]) if rc else "[ssf] compiled")
    return rc


def cmd_compile(a):
    """Editors may stay open: Windows lets a loaded DLL be renamed, so the linker can write the new one next to it."""
    def go():
        for f in glob.glob(os.path.join(PROJECT, "Binaries", "Win64", "*.old*")):
            with contextlib.suppress(OSError):
                os.remove(f)
        for f in glob.glob(os.path.join(PROJECT, "Binaries", "Win64", "UnrealEditor-SpeedSeatFlight*.*")):
            if f.endswith((".dll", ".pdb")):
                shutil.copy2(f, f + ".new")
                try:
                    os.replace(f, f"{f}.old{int(time.time())}")
                    os.replace(f + ".new", f)       # same content and time stamp, but nobody has it open
                except OSError:
                    os.remove(f + ".new")
        for i in range(3):
            t0 = time.time()
            rc = ubt("SpeedSeatFlightEditor", "Development")
            # A header saved while its users were compiling is older than their object files, so the build tool would take
            # them for current: some files know the old class, others the new one, and the game crashes at the start.
            late = [f for f in glob.glob(os.path.join(PROJECT, "Source", "**", "*.*"), recursive=True) if f.endswith((".h", ".inl")) and os.path.getmtime(f) > t0]
            for f in late:
                os.utime(f)
            if not late:
                break
            print("[ssf] changed during the compile, once more:", ", ".join(map(os.path.basename, late)), flush=True)
        return rc
    rc = job("compile", "compile", go)
    if not rc:
        print("[ssf] a studio that is already open keeps the old code; `ssf.py stop` closes yours if it needs the new one")
    if not rc and getattr(a, "game", False):        # code that uses editor-only parts of Unreal compiles for the editor alone
        rc = job("compile game", "compile", lambda: ubt("SpeedSeatFlight", "Shipping"))
        print("[ssf] packaged game:", "FAILED, it cannot be packaged like this" if rc else "compiles")
    return rc


def cmd_package(a):
    out = os.path.abspath(a.out or os.path.join(PROJECT, "Build", "PackageOverhaul"))

    def go():
        # where the plants stand is worked out here once instead of at every start of the game (IslandScatter.cpp)
        baked = os.path.join(PROJECT, "Content", "Data", "scatter.bin")
        with contextlib.suppress(OSError):
            os.remove(baked)
        subprocess.run([EDITOR, UPROJECT, "/Game/Maps/Island", "-game", "-bakescatter", "-nullrhi", "-nosound", "-nonet", "-nomenu", "-telemetryport=20999", "-unattended", "-nosplash",
                        f"-userdir={os.path.join(WORK, 'user', AGENT)}\\", f"-abslog={os.path.join(WORK, 'bakescatter.log')}"], creationflags=NOWIN, timeout=1500, env=own_temp())
        print("[ssf] plants", f"baked, {os.path.getsize(baked) / 1e6:.0f} MB" if os.path.exists(baked) else "NOT baked (the game places them at the start), see bakescatter.log")
        log = os.path.join(WORK, "package.log")
        with open(log, "w") as f:
            rc = subprocess.run([os.path.join(UE, r"Engine\Build\BatchFiles\RunUAT.bat"), "BuildCookRun", f"-project={UPROJECT}", "-noP4", "-unattended", "-utf8output", "-platform=Win64",
                                 f"-clientconfig={a.config}", "-skipbuild", "-cook", "-stage", "-pak", "-iostore", "-archive", f"-archivedirectory={out}",
                                 "-applocaldirectory=" + os.path.join(UE, r"Engine\Binaries\ThirdParty\AppLocalDependencies")] + (["-iterate"] if a.iterate else []),
                                stdout=f, stderr=f, creationflags=NOWIN, env=own_temp()).returncode
        print("[ssf] package", "ok" if rc == 0 else "FAILED, see " + log)
        if rc == 0:      # what belongs next to SpeedSeatFlight.exe
            for name in ("Start-FlightSim.bat", "Benchmark.bat", "CREDITS.md"):
                shutil.copy2(os.path.join(PROJECT, name), os.path.join(out, "Windows"))
            theirs, ours = os.path.join(out, "Windows", "NOTICES.txt"), open(os.path.join(PROJECT, "NOTICES.txt"), encoding="utf-8").read()
            text = open(theirs, encoding="utf-8").read() if os.path.exists(theirs) else ""      # Unreal's own part
            if ours not in text:
                open(theirs, "w", encoding="utf-8").write(text + ours)
            for f in glob.glob(os.path.join(out, "Windows", "**", "*.pdb"), recursive=True) + glob.glob(os.path.join(out, "Windows", "Manifest_*.txt")):
                os.remove(f)
            # what the code loads by name and the cook did not see is missing only in the package, without a message
            rc = subprocess.run([sys.executable, os.path.join(PROJECT, "Tools", "dev", "check_package.py"), out]).returncode
            print("[ssf] package", "complete" if rc == 0 else "INCOMPLETE: add the folders to DirectoriesToAlwaysCook in Config/DefaultGame.ini", flush=True)
        return rc
    # compile first, while the others go on, and again when somebody is just in the middle of changing the code
    for i in range(10):
        if not cmd_compile(a) and not job("compile game", "compile", lambda: ubt("SpeedSeatFlight", a.config)):
            return job("package", "package", go, alone=True)
        print("[ssf] the code does not compile, next try in 2 minutes", flush=True)
        time.sleep(120)
    print("[ssf] not packaged, the code does not compile")
    return 1


def cmd_run(a):
    log = os.path.join(WORK, f"run_{AGENT}.log")
    words = sorted(a.extra, key=lambda w: w != "-nullrhi")      # what decides about the place comes first, the rest is cut
    rc = job(f"run gfx{a.gfx} " + " ".join(words)[:60], "run", lambda: start_game(a, a.extra, log, a.limit), a.alone)
    print("[ssf] exit", rc, "log:", log)
    return rc


def gpu_clocks(path):
    """what the graphics card really did meanwhile: load, clock, temperature, twice a second (stop with .terminate())"""
    try:
        return subprocess.Popen(["nvidia-smi", "--query-gpu=timestamp,utilization.gpu,clocks.gr,clocks.mem,pstate,power.draw,temperature.gpu", "--format=csv", "-lms", "500", "-f", path], creationflags=NOWIN)
    except OSError:
        return None


def cmd_bench(a):
    """what Benchmark.bat does on the laptop, here without a window"""
    if a.vars and not a.only:
        sys.exit("[ssf] --vars measures every view again for each variable, over 20 minutes in which nobody else can work: add --only <view>, e.g. --only Lagune")
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    result = os.path.join(out, "Benchmark-Ergebnis.txt")
    with contextlib.suppress(OSError):
        os.remove(result)
    a.dx11 = not a.dx12
    extra = ["-bench", f"-benchfile={result}"] + ([f"-benchonly={a.only}", "-benchonepass"] if a.only else []) + ([f"-benchvars={a.vars}"] if a.vars else []) + a.extra

    def go():
        smi = gpu_clocks(os.path.join(out, "gpu.csv"))
        try:
            return start_game(a, extra, os.path.join(out, "bench.log"), 1200)
        finally:
            if smi:
                smi.terminate()
    rc = job(f"bench gfx{a.gfx}{' ' + a.only if a.only else ''}", "perf", go, True)
    print(open(result, encoding="utf-8-sig").read() if os.path.exists(result) else "[ssf] no result")
    return rc


# what an asset may cost before `budget` points at it (README, "Minimum hardware")
LIMITS = {"tris_no_lod": 500, "tris_scattered": 12000, "tris_single": 60000, "last_lod": 0.35, "sections": 4, "texture": 2048, "texture_mb": 6.0, "ps_opaque": 400, "ps_masked": 250, "samples": 14}


def judge(d):
    """reasons per mesh, material and texture"""
    bad = {}
    for p, m in d["meshes"].items():
        t, w = m["tris"], []
        if len(t) == 1 and t[0] > LIMITS["tris_no_lod"]:
            w.append("no LODs" + (" (DirectX 11 draws the Nanite fallback at every distance)" if m["nanite"] else ""))
        if m["scattered"] and t[0] > LIMITS["tris_scattered"]:
            w.append(f"more than {LIMITS['tris_scattered']} triangles, but scattered in numbers")
        elif t[0] > LIMITS["tris_single"]:
            w.append(f"more than {LIMITS['tris_single']} triangles")
        if len(t) > 1 and t[-1] > LIMITS["tris_no_lod"] and t[-1] > t[0] * LIMITS["last_lod"]:
            w.append(f"last LOD still has {t[-1] / t[0]:.0%} of the triangles")
        if m["sections"] > LIMITS["sections"]:
            w.append(f"{m['sections']} materials = draw calls each time")
        bad[p] = w
    for p, m in d["materials"].items():
        limit = LIMITS["ps_opaque" if m["blend"] == "OPAQUE" else "ps_masked"]
        bad[p] = ([f"more than {limit} instructions ({m['blend'].lower()})"] if m.get("ps", 0) > limit else []) + ([f"{m['samples']} texture reads"] if m.get("samples", 0) > LIMITS["samples"] else [])
    for p, t in d["textures"].items():
        bad[p] = []
        if "w" in t and p.startswith("/Game/"):
            if max(t["w"], t["h"]) > LIMITS["texture"]:
                bad[p].append(f"larger than {LIMITS['texture']}")
            if not t["mips"]:
                bad[p].append("no mips")
            if t["mb"] > LIMITS["texture_mb"]:
                bad[p].append(f"{t['mb']:.0f} MB")
    return bad


def cmd_budget(a):
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    res = os.path.join(out, "budget.json")
    env = {"BUDGET_OUT": res, "BUDGET_FILTER": a.filter or "", "BUDGET_MAP": int(a.map or not a.filter), "BUDGET_LEVEL": "/Game/Maps/Tormenta" if a.fort else "/Game/Maps/Island"}
    r = studio_job("budget " + (a.filter or "island"), {"kind": "py", "script": os.path.join(HERE, "budget.py"), "env": env})
    if not r["ok"]:
        return 1
    d = json.load(open(res))
    bad = judge(d)
    names = [p.split(".")[-1] for g in ("meshes", "materials", "textures") for p in d[g]]
    short = lambda p: p.split(".")[-1] if names.count(p.split(".")[-1]) < 2 else p.split("/")[-2] + "/" + p.split(".")[-1]
    lines = []
    M = sorted(d["meshes"].items(), key=lambda kv: -kv[1]["tris"][0] * max(1, (kv[1]["use"] or [0, 1])[1]))
    lines.append(f"{'mesh':34s} {'triangles per LOD':34s} {'size m':>6s} mats  parts instances(Niedrig) shadow  what breaks the budget")
    for p, m in M:
        if a.bad and not bad[p]:
            continue
        u = m["use"] or ["-", "-", "-"]
        lines.append(f"{short(p)[:34]:34s} {' / '.join(map(str, m['tris'])) + (' N' if m['nanite'] else ''):34s} {m['radius'] * 2:6.1f} {m['sections']:4d} {u[0]:>6} {u[1]:>10} {u[2]:>8}         {'!! ' + '; '.join(bad[p]) if bad[p] else ''}")
    lines.append(f"\n{'material':34s} {'blend':12s} pixel vertex reads textures")
    for p, m in sorted(d["materials"].items(), key=lambda kv: -kv[1].get("ps", 0)):
        if a.bad and not bad[p]:
            continue
        lines.append(f"{short(p)[:34]:34s} {m['blend']:12s} {m.get('ps', -1):5d} {m.get('vs', -1):6d} {m.get('samples', -1):5d} {len(m['textures']):5d}   {'!! ' + '; '.join(bad[p]) if bad[p] else ''}")
    lines.append(f"\n{'texture':34s} size         format            MB")
    for p, t in sorted(d["textures"].items(), key=lambda kv: -kv[1].get("mb", 0)):
        if "w" in t and not (a.bad and not bad[p]):
            size = f"{t['w']}x{t['h']}"
            lines.append(f"{short(p)[:34]:34s} {size:12s} {t['comp']:15s} {t['mb']:5.1f}   {'!! ' + '; '.join(bad[p]) if bad[p] else ''}")
    lines.append(f"\n{len(d['meshes'])} meshes, {sum(m['tris'][0] for m in d['meshes'].values()) / 1e6:.1f} M triangles once each; {len(d['materials'])} materials; {len(d['textures'])} textures, "
                 f"{sum(t.get('mb', 0) for t in d['textures'].values()):.0f} MB in full size; {sum(bool(v) for v in bad.values())} above the budget (!!)")
    text = "\n".join(lines)
    open(os.path.join(out, "budget.txt"), "w", encoding="utf-8").write(text + "\n")
    print(text)
    print("report:", os.path.join(out, "budget.txt"))
    return 0


def cmd_status(a):
    with state() as s:
        for k in ("running", "waiting"):
            for j in s[k]:
                print(f"{k}: {j['agent']}: {j['what']}{' (alone)' if j['alone'] else ''}, {time.time() - j['since']:.0f} s")


def cmd_timings(a):
    rows = list(csv.DictReader(open(TIMINGS, encoding="utf-8")))[-a.last:]
    tot = {}
    for r in rows:
        k = (r["agent"], r["kind"])
        t = tot.setdefault(k, [0, 0, 0, 0])
        t[0] += 1
        t[1] += int(r["waited_s"])
        t[2] += int(r["ran_s"])
        t[3] += r["ok"] == "0"
    print(f"{'agent':14s} {'kind':12s} jobs  waited    ran  failed (s)")
    for (ag, k), t in sorted(tot.items()):
        print(f"{ag:14s} {k:12s} {t[0]:4d} {t[1]:7d} {t[2]:6d} {t[3]:6d}")


def main():
    global AGENT, DEADLINE
    if len(sys.argv) > 1 and sys.argv[1] == "_studio":
        return studio_host()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--agent")
    p.add_argument("--time-limit", type=float, metavar="S", help="give up after this many seconds, waiting included (instead of `timeout` of Git Bash)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, game=False):
        q = sub.add_parser(name)
        q.add_argument("--agent", default=argparse.SUPPRESS)
        q.add_argument("--time-limit", type=float, metavar="S", default=argparse.SUPPRESS)
        q.set_defaults(fn=fn)
        if game:
            q.add_argument("--gfx", type=int, default=3)
            q.add_argument("--dx11", action="store_true")
            q.add_argument("--pkg", help="folder of a packaged game (…/Windows) instead of the editor build")
            q.add_argument("--window", action="store_true")
        q.add_argument("--res", type=lambda s: [int(v) for v in s.split("x")], default=[1920, 1080])
        return q
    for nm, al in (("shots", False), ("perf", True)):
        q = add(nm, lambda a, al=al: cmd_shots(a, al), True)
        q.add_argument("lists", nargs="*" if al else "+", default=["perf10"] if al else None)
        q.add_argument("--out", default=os.path.join(WORK, "perf") if al else None, required=not al)
        q.add_argument("--only", help="regular expression for the names of the views")
        q.add_argument("--settle", type=float, default=4.0 if al else 2.5)
    q = add("run", cmd_run, True)
    q.add_argument("--alone", action="store_true")
    q.add_argument("--limit", type=int, default=900)
    q = add("bench", cmd_bench, True)
    q.set_defaults(gfx=0)
    q.add_argument("--dx12", action="store_true")
    q.add_argument("--only", help="parts of scene names, joined with +: jeep+dorf")
    q.add_argument("--vars", help="try console variables in the same run, one at a time: r.Shadow.CSM.MaxCascades=0,r.Fog=0")
    q.add_argument("--out", default=os.path.join(WORK, "perf", "bench"))
    q = add("budget", cmd_budget)
    q.add_argument("filter", nargs="?", help="regular expression for mesh paths, e.g. Megascans/3D or SM_Palm; without it: everything on the island")
    q.add_argument("--map", action="store_true", help="with a filter: also load the map and count what is placed")
    q.add_argument("--fort", action="store_true", help="the military island instead of the main one")
    q.add_argument("--bad", action="store_true", help="only what is above the budget")
    q.add_argument("--out", default=os.path.join(WORK, "perf", "budget"))
    q = add("stage", cmd_stage)
    q.add_argument("scene")
    q.add_argument("extra", nargs="*", help="NAME=value for the scene script")
    q.add_argument("--out", required=True)
    q.add_argument("--only")
    q.add_argument("--gfx", type=int, default=3)
    q.add_argument("--settle", type=float, default=2.0)
    q = add("py", cmd_py)
    q.add_argument("script")
    q.add_argument("extra", nargs="*")
    q = add("level", cmd_level)
    q.add_argument("stages")
    q.add_argument("extra", nargs="*")
    q = add("fort", cmd_fort)
    q.add_argument("stages", help="landscape, landmaterial, nature, roads, buildings, vehicles, people, life or all (Content/Python/build_fort.py)")
    q.add_argument("extra", nargs="*")
    add("compile", cmd_compile).add_argument("--game", action="store_true", help="also the packaged game (Shipping), which has no editor parts; do this before a push")
    q = add("package", cmd_package)
    q.add_argument("--out")
    q.add_argument("--config", default="Shipping")
    q.add_argument("--iterate", action="store_true")
    q = add("sheet", lambda a: print(sheet(a.folder, columns=a.columns)))
    q.add_argument("folder")
    q.add_argument("--columns", type=int, default=2)
    add("status", cmd_status)
    add("stop", lambda a: open(os.path.join(studio_dir(), "stop"), "w").close())
    q = add("timings", cmd_timings)
    q.add_argument("--last", type=int, default=100000)
    argv, game = sys.argv[1:], []
    if "--" in argv:                      # everything behind -- goes to the game
        argv, game = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    a = p.parse_args(argv)
    if a.cmd in ("shots", "perf", "run", "bench"):
        a.extra = game
    AGENT = getattr(a, "agent", None) or AGENT
    os.environ["SSF_AGENT"] = AGENT
    if a.cmd not in ("status", "stop", "timings", "sheet") and under_timeout():
        sys.exit("[ssf] not started: `timeout` of Git Bash leaves Unreal hanging until the PC is restarted. Leave it out and use: ssf.py " + a.cmd + " ... --time-limit <seconds>")
    if a.time_limit is not None:
        DEADLINE = time.time() + a.time_limit
    r = a.fn(a)
    sys.exit(r if isinstance(r, int) else 0)


if __name__ == "__main__":
    main()

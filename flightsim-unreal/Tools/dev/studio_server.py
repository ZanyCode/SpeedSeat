"""Runs inside the studio's editor (Tools/dev/ssf.py): takes jobs from <SSF_STUDIO>/in, one at a time, until it is closed."""
import glob
import json
import os
import sys
import time
import traceback

import unreal

D = os.environ["SSF_STUDIO"]
PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path[:0] = [os.path.join(PROJ, "Tools", "dev"), os.path.join(PROJ, "Content", "Python")]
job = None            # the running job: a generator that yields while it waits for frames
LINES = []
BASE_ENV = dict(os.environ)


def collect(kind, text):
    if kind == unreal.PythonLogOutputType.ERROR or "[build_level]" in text or "[stage]" in text:
        LINES.append(text.rstrip())


def run_file(path, env):
    for k in [k for k in os.environ if k.startswith("SSF_") and k not in BASE_ENV]:
        os.environ.pop(k)
    os.environ.update({k: str(v) for k, v in env.items()})
    os.environ.pop("SSF_QUIT", None)
    for m in ("stage", "build_level", "places"):       # always the current version of the shared modules
        sys.modules.pop(m, None)
    g = {"__name__": "__main__", "__file__": path}
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), g)
    return g


def shaders_busy():
    try:
        return unreal.IslandBuilderLibrary.shaders_compiling() > 0
    except Exception:  # noqa: BLE001
        return False


def work(j):
    import re
    if j["kind"] == "py":
        run_file(j["script"], j.get("env", {}))
        return []
    run_file(j["scene"], dict(j.get("env", {}), SSF_OUT=j["out"]))
    import stage
    views = [v for v in stage.VIEWS if not j.get("only") or re.search(j["only"], v["name"])]
    stage.apply_quality(j.get("gfx", 3))
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.editor_set_game_view(True)
    done = []
    for i, v in enumerate(views):
        stage.look(v)
        t0 = time.time()
        while time.time() - t0 < (j.get("settle", 2.0) + (2.0 if i == 0 else 0.0)) or shaders_busy():
            if time.time() - t0 > 900:
                LINES.append("[stage] shaders still compiling after 15 minutes")
                break
            if shaders_busy():
                t0 = max(t0, time.time() - j.get("settle", 2.0) + 1.0)      # settle again after the last shader
            yield
        f = os.path.join(j["out"], v["name"] + ".png")
        if os.path.exists(f):
            os.remove(f)
        task = unreal.AutomationLibrary.take_high_res_screenshot(j["res"][0], j["res"][1], f, camera=v["actor"])
        t1 = time.time()
        while not (task and task.is_task_done() and os.path.exists(f)):
            if time.time() - t1 > 60:
                LINES.append(f"[stage] no picture of {v['name']}")
                break
            yield
        done.append(v["name"])
    stage.apply_quality(3)
    return done


def finish(jid, ok, views):
    tmp = os.path.join(D, "result.tmp")
    json.dump({"ok": ok, "log": LINES[-200:], "views": views}, open(tmp, "w"))
    os.replace(tmp, os.path.join(D, f"out_{jid}.json"))
    if os.path.exists(os.path.join(D, "busy")):
        os.remove(os.path.join(D, "busy"))


def tick(_):
    global job
    if job is None:
        files = sorted(glob.glob(os.path.join(D, "in", "*.json")))
        if not files:
            time.sleep(0.05)
            return
        jid = os.path.splitext(os.path.basename(files[0]))[0]
        open(os.path.join(D, "busy"), "w").close()
        j = json.load(open(files[0]))
        os.remove(files[0])
        LINES.clear()
        job = (jid, work(j))
    jid, gen = job
    try:
        r = next(gen) if hasattr(gen, "__next__") else None
        del r
    except StopIteration as e:
        job = None
        finish(jid, not any("FAILED" in ln for ln in LINES), e.value or [])
    except BaseException:  # noqa: BLE001  (SystemExit of a script must not end the studio)
        job = None
        LINES.append("FAILED " + traceback.format_exc())
        finish(jid, False, [])


try:       # not exposed as a class, but the object answers
    unreal.load_object(None, "/Script/UnrealEd.Default__EditorPerformanceSettings").set_editor_property("bThrottleCPUWhenNotForeground", False)
except Exception as e:  # noqa: BLE001
    unreal.log(f"studio: throttle setting: {e}")
unreal.register_slate_post_tick_callback(tick)
_log = unreal.log_warning


def _warn(m):
    LINES.append(str(m))
    _log(m)


unreal.log_warning = _warn
_err = unreal.log_error


def _error(m):
    LINES.append(str(m))
    _err(m)


unreal.log_error = _error
open(os.path.join(D, "ready"), "w").close()

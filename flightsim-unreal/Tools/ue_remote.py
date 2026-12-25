"""Run Python in an already open Unreal Editor (Python remote execution, loopback only).

Needs in Config/DefaultEngine.ini:
    [/Script/PythonScriptPlugin.PythonScriptPluginSettings]
    bRemoteExecution=True
    RemoteExecutionMulticastBindAddress=127.0.0.1

Usage:
    python Tools/ue_remote.py file Content/Python/build_level.py [ENV=VALUE ...]   # runs the file in the editor
    python Tools/ue_remote.py exec "print(unreal.SystemLibrary.get_engine_version())"
    python Tools/ue_remote.py ping
The editor keeps running, so a level stage costs only the Python time (no editor start, no shader warm-up).
"""
import os
import sys
import time

# engine folder: UE_ROOT, else the usual install locations
UE = os.environ.get("UE_ROOT") or next(
    (p for p in (r"E:\Epic Games\UE_5.9", r"C:\Program Files\Epic Games\UE_5.9") if os.path.isdir(p)),
    r"C:\Program Files\Epic Games\UE_5.9")
sys.path.insert(0, os.path.join(UE, r"Engine\Plugins\Experimental\PythonScriptPlugin\Content\Python"))
import remote_execution as rex  # noqa: E402


def connect(timeout=20.0):
    cfg = rex.RemoteExecutionConfig()
    cfg.multicast_bind_address = "127.0.0.1"
    r = rex.RemoteExecution(cfg)
    r.start()
    t0 = time.time()
    while time.time() - t0 < timeout:
        if r.remote_nodes:
            r.open_command_connection(r.remote_nodes[0]["node_id"])
            return r
        time.sleep(0.25)
    r.stop()
    raise SystemExit("no Unreal Editor with remote execution found")


def run(code, mode=rex.MODE_EXEC_FILE):
    r = connect()
    try:
        res = r.run_command(code, unattended=True, exec_mode=mode)
        for line in res.get("output", []):
            print(line.get("output", "").rstrip())
        if not res.get("success", False):
            print("FAILED:", res.get("result"))
            return 1
        return 0
    finally:
        r.stop()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ping"
    if cmd == "ping":
        r = connect()
        print("connected:", r.remote_nodes[0])
        r.stop()
    elif cmd == "exec":
        sys.exit(run(sys.argv[2], rex.MODE_EXEC_STATEMENT))
    elif cmd == "file":
        path = os.path.abspath(sys.argv[2])
        env = [a.split("=", 1) for a in sys.argv[3:] if "=" in a]
        # environment for the stage, set inside the editor process before the file runs
        pre = "import os\nfor _k in [k for k in os.environ if k.startswith(\"SSF_\")]:\n    os.environ.pop(_k)\n" + "".join(f"os.environ[{k!r}] = {v!r}\n" for k, v in env)
        pre += "os.environ.pop('SSF_QUIT', None)\n"
        code = pre + f"exec(compile(open({path!r}, encoding='utf-8').read(), {path!r}, 'exec'), {{'__name__': '__main__', '__file__': {path!r}}})\n"
        tmp = os.path.join(os.path.dirname(path), "..", "..", "Saved", "ue_remote_stage.py")
        tmp = os.path.abspath(tmp)
        open(tmp, "w", encoding="utf-8").write(code)
        sys.exit(run(tmp, rex.MODE_EXEC_FILE))

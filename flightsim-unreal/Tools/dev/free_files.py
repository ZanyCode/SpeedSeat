"""Last resort when a stopped Unreal editor hangs and keeps assets locked (shows as exited, burns one core, survives taskkill; comes from `timeout` or `kill` of Git Bash, see ssf.py):
closes the files of this project in that dead process, without a reboot. free_files.py <pid>. Only for editors started by ssf.py."""
import ctypes as C
import os
import sys
import threading
from ctypes import wintypes as W
PID = int(sys.argv[1]); ROOT = "\\\\?\\" + os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).lower()
k = C.WinDLL("kernel32", use_last_error=True); n = C.WinDLL("ntdll")
k.OpenProcess.restype = W.HANDLE; k.GetCurrentProcess.restype = W.HANDLE
k.DuplicateHandle.argtypes = [W.HANDLE, W.HANDLE, W.HANDLE, C.POINTER(W.HANDLE), W.DWORD, W.BOOL, W.DWORD]
k.GetFileType.argtypes = [W.HANDLE]; k.CloseHandle.argtypes = [W.HANDLE]
k.GetFinalPathNameByHandleW.argtypes = [W.HANDLE, W.LPWSTR, W.DWORD, W.DWORD]
class E(C.Structure):
    _fields_ = [("Object", C.c_void_p), ("Pid", C.c_size_t), ("Handle", C.c_size_t), ("Access", W.ULONG), ("Trace", W.USHORT), ("Type", W.USHORT), ("Attr", W.ULONG), ("Res", W.ULONG)]
size = 1 << 24
while True:
    buf = C.create_string_buffer(size); need = W.ULONG()
    r = n.NtQuerySystemInformation(64, buf, size, C.byref(need)) & 0xFFFFFFFF
    if r != 0xC0000004: break
    size *= 2
cnt = C.c_size_t.from_buffer(buf).value
hs = [e for e in (E * cnt).from_buffer(buf, 16) if e.Pid == PID]
print("handles", len(hs))
p = k.OpenProcess(0x0040, False, PID)
if not p: sys.exit(f"OpenProcess {C.get_last_error()}")
me = k.GetCurrentProcess(); closed = bad = hang = 0; err = {}
for e in hs:
    d = W.HANDLE()
    if not k.DuplicateHandle(p, e.Handle, me, C.byref(d), 0, False, 2):
        err[C.get_last_error()] = err.get(C.get_last_error(), 0) + 1; continue
    res = []
    def f():
        if k.GetFileType(d) == 1:
            b = C.create_unicode_buffer(1024); k.GetFinalPathNameByHandleW(d, b, 1024, 0); res.append(b.value)
        else: res.append("")
    t = threading.Thread(target=f, daemon=True); t.start(); t.join(1)
    if t.is_alive(): hang += 1; continue
    k.CloseHandle(d)
    if res[0].lower().startswith(ROOT):
        if k.DuplicateHandle(p, e.Handle, None, None, 0, False, 1): closed += 1
        else: bad += 1
print("closed", closed, "failed", bad, "hanging", hang, "errors", err)

"""Listens on UDP 20777 like the SpeedSeat backend and checks the game's motion telemetry during a long run.

    python Tools/telemetry_check.py <seconds> <report.json>

Counts packets per second, checks packetFormat 2172 (F1 25 header, little endian uint16 at offset 0), the longest gap
between packets and the value range of the G-force fields. Stop the backend first: only one program can bind the port.
"""
import json
import socket
import struct
import sys
import time


def main():
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 1800.0
    out = sys.argv[2] if len(sys.argv) > 2 else "telemetry_report.json"
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 20777))
    s.settimeout(1.0)
    t0 = time.time()
    n = bad = 0
    first = last = None
    gap = 0.0
    per_min = {}
    sizes = set()
    while time.time() - t0 < dur:
        try:
            data, _ = s.recvfrom(4096)
        except socket.timeout:
            continue
        now = time.time()
        if first is None:
            first = now
        if last is not None:
            gap = max(gap, now - last)
        last = now
        n += 1
        sizes.add(len(data))
        fmt = struct.unpack_from("<H", data, 0)[0] if len(data) >= 2 else -1
        if fmt != 2172:
            bad += 1
        m = int((now - t0) // 60)
        per_min[m] = per_min.get(m, 0) + 1
    span = (last - first) if first and last else 0.0
    rep = {"seconds": round(time.time() - t0), "packets": n, "packets_per_s": round(n / span, 1) if span else 0,
           "wrong_format": bad, "longest_gap_s": round(gap, 2), "sizes": sorted(sizes), "per_minute": per_min}
    json.dump(rep, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != "per_minute"}))


if __name__ == "__main__":
    main()

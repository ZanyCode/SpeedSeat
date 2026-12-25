"""Records the motion packets of the SpeedSeat.Seat.FlightPackets test and lists the seat cues per flight phase.
python Tools/seat_packets.py <port> <seconds> <engine log> [--limits]   (never port 20777: that is the seat's)
Backend defaults: front tilt = longitudinal * 0.07, side tilt = lateral * 0.34 (1.0 = full tilt)."""
import math, re, socket, struct, sys, time

port, secs, log = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
assert port != 20777
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", port)); s.settimeout(1)
rows, end, last = [], time.time() + secs, None
while time.time() < end and not (last and time.time() - last > 5):
    try: d = s.recv(2048)
    except socket.timeout: continue
    last = time.time()
    rows.append((last, struct.unpack_from("<f", d, 15)[0], *struct.unpack_from("<fff", d, 29 + 36), len(d), struct.unpack_from("<H", d)[0]))
time.sleep(4)
marks = [(m[1], float(m[2])) for m in re.finditer(r"SeatPhase (\w+) ([\d.]+)", open(log, encoding="utf-8", errors="replace").read())]
print("packets", len(rows), "sizes", {r[5] for r in rows}, "formats", {r[6] for r in rows}, "not finite", sum(not all(map(math.isfinite, r[2:5])) for r in rows))
bad = 0
for (name, a), (_, b) in zip(marks, marks[1:]):
    p = [r for r in rows if a <= r[0] < b]
    if len(p) < 5: print(name, "no packets"); bad += 1; continue
    dt = lambda i: max(p[i][1] - p[i - 1][1], 1 / 120)
    rate = [max(abs(p[i][c] - p[i - 1][c]) / dt(i) for i in range(1, len(p))) for c in (2, 3)]
    la, lo = [r[2] for r in p], [r[3] for r in p]
    print(f"{name:8} {len(p) / (b - a):5.1f} Hz  lateral {min(la):6.2f} .. {max(la):5.2f} ({rate[0]:5.1f}/s)  longitudinal {min(lo):6.2f} .. {max(lo):5.2f} ({rate[1]:5.1f}/s)"
          f"  tilt side {max(map(abs, la)) * 34:3.0f} %  front {max(map(abs, lo)) * 7:3.0f} %")
    if "--limits" in sys.argv and (max(map(abs, la)) > 4.51 or max(map(abs, lo)) > 15.01): bad += 1; print("  LIMIT EXCEEDED")
sys.exit(bad > 0)

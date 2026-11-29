#!/usr/bin/env python3
"""Replays a seat-cue CSV (run_physics_tests.sh --csv) to the SpeedSeat backend as F1 25 motion packets,
exactly the layout FSpeedSeatTelemetry sends (29-byte header + 22 x 60-byte car motion, little endian, UDP 20777).

Usage: python3 replay_telemetry.py trace.csv [--host 127.0.0.1] [--port 20777] [--speed 1.0]
Only the cue fields (gForceLateral / gForceLongitudinal) and roll/pitch are filled; positions stay 0.
"""
import argparse
import csv
import math
import socket
import struct
import time

HEADER = 29
CAR = 60
CARS = 22
PACKET_FORMAT = 2172  # "Cessna 172": >= 2023 -> F1 25 layout in the backend


def packet(frame, session_time, lateral, longitudinal, roll_deg, pitch_deg):
    p = bytearray(HEADER + CAR * CARS)
    struct.pack_into('<HBBBBBQfIIBB', p, 0, PACKET_FORMAT, 25, 1, 0, 1, 0, 0x5EA7, session_time, frame, frame, 0, 255)
    o = HEADER
    struct.pack_into('<fff', p, o + 36, lateral, longitudinal, 1.0)
    struct.pack_into('<fff', p, o + 48, 0.0, math.radians(pitch_deg), math.radians(roll_deg))
    return bytes(p)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('csv')
    a.add_argument('--host', default='127.0.0.1')
    a.add_argument('--port', type=int, default=20777)
    a.add_argument('--speed', type=float, default=1.0, help='playback speed factor')
    args = a.parse_args()
    with open(args.csv, newline='') as f:
        rows = list(csv.DictReader(f))
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    t0 = time.perf_counter()
    for i, r in enumerate(rows):
        t = float(r['t'])
        wait = t0 + t / args.speed - time.perf_counter()
        if wait > 0:
            time.sleep(wait)
        sock.sendto(packet(i + 1, t, float(r['lateral']), float(r['longitudinal']), float(r['roll']), float(r['pitch'])),
                    (args.host, args.port))
        if i % 600 == 0:
            print(f"t={t:6.1f} s  {r['phase']:8s} lateral {float(r['lateral']):+.2f} longitudinal {float(r['longitudinal']):+.2f}")
    print(f"sent {len(rows)} packets")


if __name__ == '__main__':
    main()

"""Lanes, parking places and turning loops for the vehicles of Isla Tormenta, and the places where its people live and work.

    python Tools/make_fort_life.py          after a change of Tools/fort_layout.json, Tools/out/fort_meta.json or PLACES below

Reads the layout (and the heights and carved roads of Tools/out/fort_meta.json, if it exists) and writes
  Content/Data/fort_life.txt   for the game (FortLifeSim.cpp; the format is described there)
  Tools/out/fort_life.json     what has to stay free, for whoever puts up buildings
  Tools/out/fort_life.png      a plan to look at
Metres, local to the centre of the island: x = north, y = east. People drive on the right.

Everything about lanes is worked out here, so that the game only has to follow lines: which stretches touch each other
("zones", one vehicle at a time), and how fast each metre may be driven.
"""
import json
import math
import os
import struct
import zlib

import fort_life_places
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))
META = os.path.join(HERE, "out", "fort_meta.json")
META = json.load(open(META, encoding="utf-8")) if os.path.exists(META) else {}
OUT = os.environ.get("FORT_LIFE_OUT") or os.path.join(os.path.dirname(HERE), "Content", "Data", "fort_life.txt")      # the other file: to try something

LANE = 1.8              # m from the centre line
STEP = 1.0              # m between the points of a lane
NEAR = 3.0              # two lanes nearer than this cannot be used at the same time
TRIM = 28.0             # m a junction takes from each of its roads
LAT, BRAKE = 2.0, 1.4   # m/s2 in curves, before curves
TOP = 13.0

# Turning places at the end of a road: road, which end, name, (m the far side of the loop lies beyond the end of the road)
LOOPS = [("command", 1, "bunker", 24), ("west", 1, "westkap", 4), ("mole", 1, "mole", 4), ("summit", 1, "radar", 4), ("north", 1, "nordkap", 4), ("east", 1, "ostkueste", 4), ("south", 1, "suedost", 4)]
# Places beside a lane: name, road, near this point, +1 = lane in the direction of the road, m to the side, m to get there, who, 1 = under a roof or trees, s to stay
BAYS = [
    ("lager_kueche", "ring", (-322, 315), 1, 3.8, 17, "all", 0, 22, 50),
    ("hof_1", "ring", (-392, 545), 1, 22, 36, "all", 1, 28, 77),
    ("hof_2", "ring", (-392, 545), 1, 27, 38, "all", 1, 28, 77),
    ("hof_3", "ring", (-392, 545), 1, 32, 40, "all", 1, 28, 77),
    ("kai_kran", "mole", (-248, -320), 1, 3.8, 17, "lorry", 0, 33, 61),
    ("kai_nord", "mole", (-215, -460), 1, 3.8, 17, "all", 0, 22, 44),
    ("kai_sued", "mole", (-275, -272), -1, 3.8, 17, "all", 0, 22, 44),
    ("vorfeld_tank", "ring", (-713, 200), -1, 15, 30, "fuel", 0, 33, 66),
    ("vorfeld_last", "ring", (-703, 340), -1, 15, 30, "all", 0, 22, 50),
    ("bunker_wache", "command", (310, 385), 1, 3.8, 17, "all", 0, 22, 55),
    ("tanklager", "ring", (-600, 645), 1, 3.8, 17, "all", 1, 28, 55),
    ("shelter", "south", (-618, 822), 1, 3.8, 17, "all", 0, 22, 44),
    ("westtor", "west", (-662, -390), -1, 3.8, 17, "all", 1, 16, 33),
    ("kueste", "east", (-60, 870), -1, 3.8, 17, "all", 1, 16, 33),
    ("gipfelstellung", "silo", (1035, 350), 1, 3.8, 17, "all", 0, 16, 33),
    ("bergwerk", "summit", (600, 1035), -1, 3.8, 17, "all", 1, 16, 28),
    ("silo_platz", "north", (850, -45), 1, 3.8, 17, "lorry", 0, 22, 44),
    ("serpentine", "summit", (262, 850), 1, 3.8, 17, "all", 1, 16, 28),
]
# Longer side ways: from the lane of the ring near the first point, along the others, back to the lane near the last
DETOURS = [("piste", "ring", 1, (-727, 150), [(-752, 78), (-800, 60), (-880, 60), (-899, 110), (-899, 575), (-870, 603), (-740, 603), (-690, 604)], -1, (-641, 624), "car", 4, 9),
           # right through the yard: in beside the row of lorries, along in front of the three that are being repaired and loaded, out beside the open shed
           ("werkhof", "ring", 1, (-349, 468), [(-366, 494), (-384, 498), (-400, 498), (-412, 494.5), (-424, 489), (-434, 494), (-434, 508), (-430, 520), (-430, 570), (-428, 590), (-412, 612)], 1, (-414, 643), "all", 6, 16),
           # through the gate of the camp, past canteen and tents to the headquarters, round the parade ground and out again
           ("stab", "ring", 1, (-295.5, 160), [(-318, 197), (-335, 198.4), (-441, 198.4), (-467, 189), (-477, 160), (-480, 110), (-480, 17), (-411, 17), (-410.5, 100), (-416, 142), (-435.8, 168.9), (-459.7, 201.8), (-332, 201.8), (-318, 203)], 1, (-297.5, 240), "car", 25, 55, 
            [("stab_kantine", (-480, 112), 12, 28), ("stab_zelte", (-480, 84), 8, 18), ("stab", (-441, 17), 12, 28), ("stab_appell", (-410.7, 72), 8, 18)], ((-432, 164), (-479, 150)))]
# Barriers: name, road, near this point, +1 / -1 / 0 = both lanes
BARRIERS = [("schranke_west", "west", (-640, -300), 0), ("schranke_hafen", "mole", (-352, -178), 0), ("schranke_bunker", "command", (250, 440), 0)]
# Stop lines at the ends of the runway, red while somebody lands or takes off: name, road, in front of this point, lane
LIGHTS = [("ampel_a", "south", (-845, 978), 1), ("ampel_b", "south", (-955, 990), -1), ("ampel_c", "west", (-700, -590), 1), ("ampel_d", "west", (-775, -900), -1)]


# ---------------------------------------------------------------- lines

def resample(p, step=STEP):
    p = np.asarray(p, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]
    keep = np.r_[True, np.diff(d) > 1e-6]
    p, d = p[keep], d[keep]
    n = max(int(round(d[-1] / step)), 1)
    s = np.linspace(0, d[-1], n + 1)
    return np.stack([np.interp(s, d, p[:, k]) for k in range(p.shape[1])], 1)


def rounded(points, radius, closed=False):
    """a polyline with its corners replaced by arcs"""
    P = [np.array(p[:2], float) for p in points]
    if closed and np.linalg.norm(P[0] - P[-1]) < 1e-6:
        P = P[:-1]
    n, out = len(P), []
    for i in range(n):
        if not closed and i in (0, n - 1):
            out.append(P[i])
            continue
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        ang = math.acos(np.clip(u @ v, -1, 1))              # between the two legs
        if math.pi - ang < math.radians(1):
            out.append(b)
            continue
        r = radius
        t = r / math.tan(ang / 2)
        most = .45 * min(np.linalg.norm(a - b), np.linalg.norm(c - b))
        if t > most:
            r, t = r * most / t, most
        m = b + (u + v) / np.linalg.norm(u + v) * r / math.sin(ang / 2)
        s, e = b + u * t, b + v * t
        a0, turn = math.atan2(*(s - m)[::-1]), math.pi - ang
        sign = 1 if (s - b)[0] * (e - b)[1] - (s - b)[1] * (e - b)[0] < 0 else -1
        for k in range(13):
            w = a0 + sign * turn * k / 12
            out.append(m + r * np.array([math.cos(w), math.sin(w)]))
    if closed:
        out.append(out[0])
    return np.array(out)


def tangents(p):
    t = np.gradient(p[:, :2], axis=0)
    return t / np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]


def beside(p, off):
    """a line moved to the right (north x east: right of (dx, dy) is (-dy, dx))"""
    t = tangents(p)
    o = np.asarray(off)[..., None] if np.ndim(off) else off
    return p[:, :2] + np.stack([-t[:, 1], t[:, 0]], 1) * o


def bezier(a, da, b, db, k):
    u = np.linspace(0, 1, 60)[:, None]
    p1, p2 = a + da * k, b - db * k
    return (1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * p1 + 3 * (1 - u) * u ** 2 * p2 + u ** 3 * b


def curvature(p):
    d = np.gradient(p[:, :2], axis=0)
    dd = np.gradient(d, axis=0)
    return np.abs(d[:, 0] * dd[:, 1] - d[:, 1] * dd[:, 0]) / np.maximum(np.linalg.norm(d, axis=1), 1e-6) ** 3


def connect(a, da, b, db):
    """the softest curve from one lane end into another lane"""
    d = np.linalg.norm(b - a)
    return min((bezier(a, da, b, db, d * k) for k in np.linspace(.25, .75, 11)), key=lambda c: curvature(resample(c))[1:-1].max())


# ---------------------------------------------------------------- the ground

def make_height():
    pads = [(np.array(p["pos"]), np.array(p["size"]) / 2, p["z"]) for p in LAYOUT["pads"].values()]
    r = LAYOUT["runway"]
    pads.append((np.array(r["centre"]), np.array([r["width"], r["length"]]) / 2, r["elevation"]))
    grid = os.path.join(HERE, "out", "fort_fields.npz")
    if os.path.exists(grid):
        H = np.load(grid)["h"]
        n, sp = H.shape[0], LAYOUT["landscape"]["spacing_m"]

        def h(xy):
            f = np.asarray(xy) / sp + (n - 1) / 2
            i = np.clip(np.floor(f).astype(int), 0, n - 2)
            u = np.clip(f - i, 0, 1)
            a, b = H[i[..., 0], i[..., 1]], H[i[..., 0] + 1, i[..., 1]]
            c, d = H[i[..., 0], i[..., 1] + 1], H[i[..., 0] + 1, i[..., 1] + 1]
            return (a * (1 - u[..., 0]) + b * u[..., 0]) * (1 - u[..., 1]) + (c * (1 - u[..., 0]) + d * u[..., 0]) * u[..., 1]
        return h

    def h(xy):
        xy = np.atleast_2d(np.asarray(xy, float))
        w = np.zeros(len(xy))
        z = np.zeros(len(xy))
        for c, half, hz in pads:
            d = np.linalg.norm(np.maximum(np.abs(xy - c) - half, 0), axis=1)
            k = 1 / (d + 1) ** 3
            w, z = w + k, z + k * hz
        return z / w
    return h


height = make_height()


# ---------------------------------------------------------------- the network

class Seg:
    def __init__(self, name, p, kind="lane"):
        self.name, self.p, self.kind, self.next, self.zones = name, resample(p), kind, [], []
        self.id = -1

    @property
    def length(self):
        return len(self.p) - 1


segs, stops, barriers = [], [], []


def add(name, p, kind="lane"):
    s = Seg(name, p, kind)
    s.id = len(segs)
    segs.append(s)
    return s


def catmull(pts, closed=False, step=2.0):
    """the line make_fort.py lays through the points of a road (there: smooth_line)"""
    P = [np.array(p, float) for p in pts]
    if closed and np.linalg.norm(P[0] - P[-1]) < 1:
        P = P[:-1]
    n, res = len(P), []
    for k in range(n if closed else n - 1):
        p1, p2 = P[k], P[(k + 1) % n]
        p0 = P[(k - 1) % n] if closed or k > 0 else 2 * p1 - p2
        p3 = P[(k + 2) % n] if closed or k < n - 2 else 2 * p2 - p1
        t1 = np.linalg.norm(p1 - p0) ** .5
        t2 = t1 + np.linalg.norm(p2 - p1) ** .5
        t3 = t2 + np.linalg.norm(p3 - p2) ** .5
        for t in np.linspace(t1, t2, max(3, int(np.linalg.norm(p2 - p1))), endpoint=False):
            a1, a2, a3 = (t1 - t) / t1 * p0 + t / t1 * p1, (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2, (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1, b2 = (t2 - t) / t2 * a1 + t / t2 * a2, (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            res.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    res.append(res[0] if closed else P[-1])
    return resample(res, step)


def centre_lines():
    from scipy.interpolate import CubicSpline
    roads, done = {}, []
    for n, p in LAYOUT["roads"].items():
        closed = np.linalg.norm(np.array(p[0]) - np.array(p[-1])) < 1
        if n in META.get("roads", {}):
            q = np.array(META["roads"][n], float)[:, :2] - np.array(LAYOUT["centre"])
            if closed:
                q[-1] = q[0]
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
            keep = np.r_[True, np.diff(d) > .5]
            d, q = d[keep], q[keep]
            q = CubicSpline(d, q, bc_type="periodic" if closed else "not-a-knot")(np.arange(0, d[-1], .5).tolist() + [d[-1]])
        else:
            q = catmull(p, closed)
            if done and not closed:
                other = np.concatenate(done)
                for e in (0, -1):
                    dd = np.linalg.norm(other - q[e], axis=1)
                    if dd.min() < 60:
                        w = np.linspace(1, 0, min(len(q), 30))[:, None]
                        part = q[:len(w)] if e == 0 else q[::-1][:len(w)]
                        part += w * (other[dd.argmin()] - part[0])
            done.append(q.copy())
        roads[n] = resample(q)
    return roads


def nearest(line, q):
    d = np.linalg.norm(line - np.asarray(q, float), axis=1)
    return int(d.argmin()), float(d.min())


def build():
    roads = centre_lines()
    closed = {n for n, p in roads.items() if np.linalg.norm(p[0] - p[-1]) < 1.5}
    # ---- junctions: every road end lies on another road or on another end
    nodes = []          # [position, {road: index}]

    def node_at(q, road, i):
        for n in nodes:
            if np.linalg.norm(n[0] - q) < 22:
                n[1][road] = i
                return
        nodes.append([np.array(q), {road: i}])
    ends = [(n, i) for n in roads if n not in closed for i in (0, len(roads[n]) - 1)]
    for n, i in ends:
        q = roads[n][i]
        for m, line in roads.items():
            if m == n:
                continue
            j, d = nearest(line, q)
            if d < 48:
                node_at(line[j], m, j)
                node_at(line[j], n, i)
                break
    # ---- arms: the stretches of road between the junctions
    lanes = {}          # (road, first index) -> (lane there, lane back)
    arms = [[] for _ in nodes]          # per junction: (lane that comes in, lane that goes out)
    where = {}          # road -> [(from, to, lane +1, lane -1)] in indices of its centre line
    for n, line in roads.items():
        cuts = sorted((c[1][n], k) for k, c in enumerate(nodes) if n in c[1])
        N = len(line) - 1
        if n in closed:
            pieces = [(cuts[k][0], cuts[(k + 1) % len(cuts)][0] + (N if k + 1 == len(cuts) else 0), cuts[k][1], cuts[(k + 1) % len(cuts)][1]) for k in range(len(cuts))]
            line = np.r_[line[:-1], line]
        else:
            marks = list(cuts)
            if not marks or marks[0][0] > 40:
                marks.insert(0, (0, None))
            if marks[-1][0] < N - 40:
                marks.append((N, None))
            pieces = [(marks[k][0], marks[k + 1][0], marks[k][1], marks[k + 1][1]) for k in range(len(marks) - 1)]
        where[n] = []
        for a, b, ka, kb in pieces:
            i0, i1 = a + (int(TRIM) if ka is not None else 0), b - (int(TRIM) if kb is not None else 0)
            c = line[i0:i1 + 1]
            there, back = add(f"{n}{i0}+", beside(c, LANE)), add(f"{n}{i0}-", beside(c[::-1], LANE))
            where[n].append([c, there, back])
            if ka is not None:
                arms[ka].append((back, there))
            if kb is not None:
                arms[kb].append((there, back))
            for k, lane_in, lane_out, e in ((ka, back, there, 0), (kb, there, back, 1)):
                if k is None:
                    loop(n, e, lane_in, lane_out)
    for k, a in enumerate(arms):
        for i, (cin, _) in enumerate(a):
            for j, (_, out) in enumerate(a):
                if i != j:
                    c = resample(connect(cin.p[-1], tangents(cin.p)[-1], out.p[0], tangents(out.p)[0]))
                    if curvature(c)[1:-1].max() > 1 / 7:        # nobody turns back at a sharp corner, there are other ways round
                        continue
                    c = add(f"kreuz{k}", connect(cin.p[-1], tangents(cin.p)[-1], out.p[0], tangents(out.p)[0]), "cross")
                    cin.next.append(c.id)
                    c.next.append(out.id)
    for b in BAYS:
        bay(where, *b)
    for d in DETOURS:
        detour(where, *d)
    return nodes, where


def loop(road, end, lane_in, lane_out):
    """a turning place: out to the right, round to the left, back"""
    name, beyond = next(((n, b) for r, e, n, b in LOOPS if r == road and e == end), (None, 0))
    if name is None:
        raise SystemExit(f"road {road} ends in nothing (end {end})")
    R, r = 9.0, 13.0
    back = math.sqrt((R + r) ** 2 - (LANE + r) ** 2)
    far = beyond + 0.0
    keep = int(round(back + R - far))                    # the lanes end that much before the end of the road
    lane_in.p, lane_out.p = lane_in.p[:-keep], lane_out.p[keep:]
    e, d = lane_in.p[-1], tangents(lane_in.p)[-1]
    right = np.array([-d[1], d[0]])
    m = e - right * LANE + d * back                      # centre of the round part
    pts = []
    c1 = e + right * r
    a1 = math.asin(back / (R + r))
    for w in np.linspace(0, a1, 12):
        pts.append(c1 - right * r * math.cos(w) + d * r * math.sin(w))
    a0 = math.pi / 2 - a1                                # angle on the round part, counted from its right side towards the back
    for w in np.linspace(-(math.pi / 2 - a0), math.pi + (math.pi / 2 - a0), 48):
        pts.append(m + right * R * math.cos(w) + d * R * math.sin(w))
    c2 = e - right * (2 * LANE + r)
    for w in np.linspace(a1, 0, 12):
        pts.append(c2 + right * r * math.cos(w) + d * r * math.sin(w))
    s = add("schleife_" + name, pts, "bay")
    # the way out is the mirror of the way in, but the road may bend: meet the lane exactly
    j = nearest(lane_out.p, s.p[-1])[0]
    lane_out.p = lane_out.p[j:]
    s.p[-1] = lane_out.p[0]
    lane_in.next.append(s.id)
    s.next.append(lane_out.id)
    stops.append((name, s, s.length * .42, "all", 0, 30, 70))


def cut(lane, i):
    """splits a lane at a point; returns the second half"""
    b = add(lane.name + "'", lane.p[i:])
    b.p = lane.p[i:].copy()
    b.next, lane.next = lane.next, [b.id]
    lane.p = lane.p[:i + 1].copy()
    return b


def lane_near(where, road, q, way):
    """the lane of a road that passes nearest to a point, and where"""
    best = None
    for s in segs:
        if s.kind == "lane" and s.name.startswith(road) and s.name.rstrip("'")[-1] == ("+" if way > 0 else "-") and s.name[len(road)].isdigit():
            i, d = nearest(s.p, q)
            if best is None or d < best[2]:
                best = (s, i, d)
    return best


def bay(where, name, road, q, way, off, taper, who, cover, lo, hi):
    a = lane_near(where, road, q, way)
    straight = 5
    half = taper + straight
    s, i, _ = a
    line = s.p
    # Bays that share their entrance have cut the lane before: follow it through the pieces
    chain, k = [s], i
    while k - half < 2:
        prev = next((x for x in segs if x.kind == "lane" and s.id in x.next), None)
        if prev is None:
            raise SystemExit(f"{name}: not enough road before it")
        chain.insert(0, prev)
        k += prev.length
        s = prev
    while sum(c.length for c in chain) - k - half < 2:
        nxt = next((segs[x] for x in chain[-1].next if segs[x].kind == "lane"), None)
        if nxt is None:
            raise SystemExit(f"{name}: not enough road after it ({sum(c.length for c in chain) - k:.0f} m)")
        chain.append(nxt)
    line = np.concatenate([c.p if j == 0 else c.p[1:] for j, c in enumerate(chain)])
    i0, i1 = k - half, k + half
    part = line[i0:i1 + 1]
    x = np.arange(len(part), dtype=float)
    u = np.clip(np.minimum(x, len(part) - 1 - x) / taper, 0, 1)
    p = beside(part, off * (u ** 3 * (10 - 15 * u + 6 * u * u)))
    split(chain, i0, i1, name, p, who, cover, lo, hi, .5)


def split(chain, i0, i1, name, p, who, cover, lo, hi, at):
    """hangs a side way between two points of a chain of lanes"""
    def cut_at(i):
        k = 0
        for j, c in enumerate(chain):
            if k <= i <= k + c.length:
                if i - k <= 0:
                    return chain[j - 1], c
                if i - k >= c.length:
                    return c, chain[j + 1]
                b = cut(c, i - k)
                chain.insert(j + 1, b)
                return c, b
            k += c.length
    _, after = cut_at(i1)
    before, _ = cut_at(i0)
    s = add("bucht_" + name, p, "bay")
    before.next.append(s.id)
    s.next.append(after.id)
    stops.append((name, s, s.length * at, who, cover, lo, hi))


def detour(where, name, road, way, q0, pts, way1, q1, who, lo, hi, stands=None, again=None):
    """stands: places to stop in the order of the way (name, point, s to stay) instead of one in the middle; again: from this point back to
    that one, for another round"""
    a, i, _ = lane_near(where, road, q0, way)
    b, j, _ = lane_near(where, road, q1, way1)
    body = rounded([a.p[max(i - 12, 0)]] + pts + [b.p[min(j + 12, b.length)]], 20)
    first = connect(a.p[i], tangents(a.p)[i], np.array(resample(body)[34]), tangents(resample(body))[34])
    body = resample(body)
    last = connect(body[-34], tangents(body)[-34], b.p[j], tangents(b.p)[j])
    p = np.r_[first, body[35:-35], last]
    if a is b:
        i, j = sorted((i, j))
    after = cut(b, j)
    cut(a, i)
    s = add("bucht_" + name, p, "bay")
    a.next.append(s.id)
    s.next.append(after.id)
    if not stands:
        stops.append((name, s, s.length * .5, who, 0, lo, hi))
        return
    k = [nearest(s.p, q)[0] for _, q, *_ in stands]
    cuts = [(a + b) // 2 for a, b in zip(k, k[1:])]          # one place on each piece
    ends = [nearest(s.p, q)[0] for q in again]
    pieces, line = [s], [0] + sorted(cuts + ends)
    for a, b in zip(line, line[1:]):
        pieces.append(cut(pieces[-1], b - a))
        pieces[-1].kind = "bay"
    for (n, _q, lo1, hi1), at in zip(stands, k):
        m = max(x for x in range(len(line)) if line[x] < at)
        stops.append((n, pieces[m], at - line[m], who, 0, lo1, hi1))
    t, u = pieces[line.index(ends[0]) - 1], pieces[line.index(ends[1])]
    r = add("bucht_runde", connect(t.p[-1], tangents(t.p)[-1], u.p[0], tangents(u.p)[0]), "bay")
    t.next.append(r.id)
    r.next.append(u.id)


# ---------------------------------------------------------------- which stretches touch each other

def zones():
    """Points of two different lanes nearer than NEAR belong together, and so do neighbours along a lane that are less than a lorry
    apart: each such cluster is a zone that only one way through it may use at a time."""
    P = np.concatenate([s.p for s in segs])
    own = np.concatenate([np.full(len(s.p), s.id) for s in segs])
    at = np.concatenate([np.arange(len(s.p)) for s in segs])
    first = np.r_[0, np.cumsum([len(s.p) for s in segs])]
    hit = np.zeros(len(P), bool)
    parent = np.arange(len(P))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(i, j):
        parent[find(i)] = find(j)
    follows = {(s.id, n) for s in segs for n in s.next}
    for i, j in cKDTree(P).query_pairs(NEAR):
        a, b = own[i], own[j]
        if a == b:
            continue
        # the end of one and the start of the next are the same way, no crossing
        if (a, b) in follows and segs[a].length - at[i] + at[j] < 8 or (b, a) in follows and segs[b].length - at[j] + at[i] < 8:
            continue
        hit[i] = hit[j] = True
        join(i, j)
    room = 13            # a lorry has to fit between two zones, otherwise they are one
    for s in segs:
        k = np.nonzero(hit[first[s.id]:first[s.id] + len(s.p)])[0]
        for a, b in zip(k, k[1:]):
            if b - a < room:
                join(first[s.id] + a, first[s.id] + b)
        for n in s.next:          # over the end into the next one
            m = np.nonzero(hit[first[n]:first[n] + len(segs[n].p)])[0]
            if len(k) and len(m) and s.length - k[-1] + m[0] < room:
                join(first[s.id] + k[-1], first[n] + m[0])
    names = {}
    for s in segs:
        k = np.nonzero(hit[first[s.id]:first[s.id] + len(s.p)])[0]
        s.zones = []
        for i in k:
            z = names.setdefault(find(first[s.id] + i), len(names))
            if s.zones and s.zones[-1][2] == z:
                s.zones[-1][1] = int(i)
            else:
                s.zones.append([int(i), int(i), z])
        s.zones = [[max(a - 1, 0), min(b + 1, s.length), z] for a, b, z in s.zones]
    return len(names)


def speeds():
    for s in segs:
        k = np.convolve(np.pad(curvature(s.p), 2, "edge"), np.ones(5) / 5, "valid")
        if s.length < 6:
            k[:] = k.min()
        s.v = np.minimum(np.sqrt(LAT / np.maximum(k, 1e-4)), TOP)
        if s.kind == "bay":
            s.v = np.minimum(s.v, 14 if s.name.endswith("piste") else 6)
        if s.kind == "cross":
            s.v = np.minimum(s.v, 7)
    for _ in range(12):                                     # brake in time, over the ends too
        for s in segs:
            v = s.v
            if s.next:
                v[-1] = min(v[-1], max(segs[n].v[0] for n in s.next))
            for i in range(len(v) - 2, -1, -1):
                v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * BRAKE * STEP))





def side_roads(segs):
    """Tools/out/fort_side_roads.json for the terrain: lanes that leave the main roads (bays, crossings, turning loops), a point every 2 m.
    Their ground should rise evenly from the first to the last point of each line, 3 m to both sides"""
    meta = META if isinstance(META, dict) else None
    if not meta:
        return
    road = np.concatenate([np.array(r)[:, :2] for r in meta["roads"].values()]) - np.array(meta["centre"])[:2]
    out = {}
    for s in segs:
        d = np.array([np.hypot(*(road - q).T).min() for q in s.p])
        if s.name.startswith(("bucht", "kreuz", "schleife")) and d.max() > 4.0:
            i = np.unique(np.append(np.arange(0, len(s.p), max(1, round(2.0 / max(np.hypot(*(s.p[1] - s.p[0])), .1)))), len(s.p) - 1))
            out[f"{s.name}_{s.id}"] = [[round(float(a), 2), round(float(b), 2)] for a, b in s.p[i]]
    json.dump({"_": "written by make_fort_life.py; metres local to the centre", "half_width": 3.0, "lines": out}, open(os.path.join(HERE, "out", "fort_side_roads.json"), "w"), indent=0)


def first_walk(height):
    """Content/Data/fort_walk.bin from the bare terrain, until the game has scanned the finished level (-fortbake)"""
    f = os.path.join(os.path.dirname(HERE), "Content", "Data", "fort_walk.bin")
    if os.path.exists(f) and struct.unpack("<4s5i", open(f, "rb").read(24))[5]:
        return
    x0, y0, nx, ny = -960, -500, 1900, 1500
    X, Y = np.meshgrid(np.arange(nx) + x0 + .5, np.arange(ny) + y0 + .5, indexing="ij")
    h = height(np.stack([X.ravel(), Y.ravel()], 1)).reshape(nx, ny)
    gx, gy = np.gradient(h)
    kind = ((h > .4) & (np.hypot(gx, gy) < .55)).astype(np.uint8)
    try:        # the houses, where they are planned
        from fort_buildings_places import HOUSES
        for _, hx, hy, yaw, a, b, _ in HOUSES:
            c, t = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
            u, v = (X - hx) * c + (Y - hy) * t, -(X - hx) * t + (Y - hy) * c
            kind[(abs(u) < a + .3) & (abs(v) < b + .3)] = 0
    except ImportError:
        pass
    raw = kind.tobytes() + (np.clip(h, -300, 320) * 100).astype("<i2").tobytes()
    open(f, "wb").write(struct.pack("<4s5i", b"FWK1", x0, y0, nx, ny, 0) + zlib.compress(raw, 9))


def main():
    nodes, where = build()
    n_zones = zones()
    speeds()
    for name, road, q, way in BARRIERS:
        for w in ((1, -1) if way == 0 else (way,)):
            s, i, d = lane_near(where, road, q, w)
            barriers.append((name, s, i, "barrier"))
    # the gate of the camp has no arm: whoever drives in stops for the guard and his papers
    s, i = min(((s, nearest(s.p, (-372.0, 198.4))) for s in segs if s.name == "bucht_stab" or s.name.startswith("bucht_stab'")), key=lambda k: k[1][1])
    barriers.append(("schranke_lager", s, i[0], "barrier"))
    for name, road, q, w in LIGHTS:
        s, i, d = lane_near(where, road, q, w)
        barriers.append((name, s, i, "light"))
    # ---- checks
    bad = 0
    for s in segs:
        r = 1 / max(curvature(s.p)[1:-1].max(), 1e-6) if s.length > 4 else 99
        if r < 7.0:
            print(f"tight: {s.name} radius {r:.1f} m")
            bad += 1
        for n in s.next:
            gap = np.linalg.norm(s.p[-1] - segs[n].p[0])
            if gap > .3:
                print(f"gap: {s.name} -> {segs[n].name} {gap:.2f} m")
                bad += 1
            turn = math.degrees(math.acos(np.clip(tangents(s.p)[-1] @ tangents(segs[n].p)[0], -1, 1)))
            if turn > 12:
                print(f"kink: {s.name} -> {segs[n].name} {turn:.0f} deg")
                bad += 1
        if not s.next:
            print("dead end:", s.name)
            bad += 1
    for name, s, at, *_ in stops:
        for a, b, z in s.zones:
            if a < at + 4.6 and b > at - 4.6 and not (s.name == "bucht_piste"):
                print(f"{name}: a lorry standing there is in the way of others ({a}..{b}, stands at {at:.0f})")
                bad += 1
    # everything reaches everything
    for s in segs:
        seen, todo = {s.id}, [s.id]
        while todo:
            for n in segs[todo.pop()].next:
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        if len(seen) != len(segs):
            print(f"from {s.name} only {len(seen)} of {len(segs)} can be reached")
            bad += 1
            break
    # ---- write
    L = ["# written by Tools/make_fort_life.py; metres, local to the centre of Isla Tormenta (x north, y east)"]
    for s in segs:
        z = height(s.p)
        # what the wheels feel between two landscape points is not ground but noise
        z = np.convolve(np.pad(z, 1, "edge"), [.25, .5, .25], "valid")
        L.append(f"seg {s.id} {s.kind} {s.name} {len(s.p)} " + " ".join(f"{a:.2f} {b:.2f} {c:.2f} {v:.1f}" for (a, b), c, v in zip(s.p, z, s.v)))
        L.append(f"next {s.id} " + " ".join(map(str, s.next)))
        for a, b, zn in s.zones:
            L.append(f"zone {s.id} {a} {b} {zn}")
    for name, s, at, who, cover, lo, hi in stops:
        L.append(f"stop {name} {s.id} {at:.1f} {who} {cover} {lo} {hi}")
    for name, s, i, kind in barriers:
        L.append(f"{kind} {name} {s.id} {i}")
    L += fort_life_places.lines()
    first_walk(height)
    side_roads(segs)
    # the patrol boats: a round through the mouth of the bay, a point every 5 m
    b = catmull(fort_life_places.BOATS, True, 5.0)
    for x, y in b[::4]:
        for dx, dy in ((0, 0), (9, 0), (-9, 0), (0, 9), (0, -9)):
            if height([[x + dx, y + dy]])[0] > -3.5:
                print(f"boat: only {-height([[x + dx, y + dy]])[0]:.1f} m of water at {x:.0f} {y:.0f}")
                break
    L.append("boat " + " ".join(f"{x:.1f} {y:.1f}" for x, y in b[:-1]))
    # moving parts of the vehicles
    V = {v["name"]: v for v in json.load(open(os.path.join(HERE, "fort_vehicles.json"), encoding="utf-8"))["life"]}
    for n, k in (("lorry", "lorry_tarp"), ("car", "car")):
        for i, w in enumerate(V[k]["wheels"]):
            L.append(f"wheel {n} {V[k]['radius']} " + " ".join(map(str, w)) + f" {int(i in V[k]['steer'])}")
    P = np.concatenate([s.p for s in segs])
    for g, S in fort_life_places.SPOTS.items():
        for x, y, *_ in S:
            if (d := np.linalg.norm(P - (x, y), axis=1).min()) < 2.0:
                print(f"{g}: a place at {x:.0f} {y:.0f} is {d:.1f} m from a lane")
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    keep = {"_": "Must stay free of buildings, for the vehicles (Tools/make_fort_life.py). Metres, local; every line with 3 m to both sides, 6 m high.",
            "lines": {f"{s.id}_{s.name}": [[round(float(a), 1), round(float(b), 1)] for a, b in s.p[::4]] for s in segs},
            "stops": {n: [round(float(v), 1) for v in s.p[int(at)]] for n, s, at, *_ in stops},
            "barriers": {n: [round(float(v), 1) for v in s.p[i]] for n, s, i, _ in barriers}}
    json.dump(keep, open(os.path.join(HERE, "out", "fort_life.json"), "w", encoding="utf-8"), indent=0)
    print(f"{len(segs)} stretches, {sum(s.length for s in segs) / 1000:.1f} km of lanes, {n_zones} zones, {len(stops)} stops, {len(barriers)} barrier lanes, {bad} faults")
    plan()


def plan():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(22, 22))
    for n, p in LAYOUT["pads"].items():
        (x, y), (a, b) = p["pos"], p["size"]
        ax.add_patch(plt.Rectangle((y - b / 2, x - a / 2), b, a, fc="#e6dfcf", ec="#998"))
        ax.text(y, x, n, ha="center", color="#776")
    r = LAYOUT["runway"]
    ax.add_patch(plt.Rectangle((r["centre"][1] - r["length"] / 2, r["centre"][0] - r["width"] / 2), r["length"], r["width"], fc="#ccc"))
    for s in segs:
        ax.plot(s.p[:, 1], s.p[:, 0], lw=1, color={"lane": "k", "cross": "tab:blue", "bay": "tab:green"}[s.kind])
        for a, b, z in s.zones:
            ax.plot(s.p[a:b + 1, 1], s.p[a:b + 1, 0], lw=2.5, alpha=.5, color=plt.cm.tab20(z % 20))
    for n, s, at, *_ in stops:
        q = s.p[int(at)]
        ax.plot(q[1], q[0], "r.")
        ax.text(q[1] + 4, q[0], n, fontsize=7)
    fort_life_places.plan(ax)
    ax.set_aspect("equal")
    ax.set_xlabel("east")
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "out", "fort_life.png"), dpi=70)


if __name__ == "__main__":
    main()

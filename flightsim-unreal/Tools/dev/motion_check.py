"""Finds faults that only show in motion: flicker, grain that boils, pop-in, ghosting. Input: every consecutive frame of a clip.

    python Tools/dev/motion_check.py <clip folder> [...] [--out <dir>] [--still] [--mask x0,y0,x1,y1] [--settle 45]
    python Tools/dev/motion_check.py --compare <clip A> <clip B>      # the same camera path, e.g. feature on / off
    python Tools/dev/motion_check.py --selftest                       # made-up clips with known faults

A clip folder holds 0000.png, 0001.png, ... (lossless, no frame left out) and is best recorded with a fixed time step.
Each clip gives <out>/<clip>/report.json, flicker.png (where), worst_*.png (enlarged consecutive frames, for looking at).

How it works: the picture of the frame before and the frame after are moved onto the middle one (optical flow, none with
--still). What then differs from BOTH in the same direction jumped there and back: flicker. What differs from the frames
before, and stays, is a step: pop-in. Brightness is measured after a little blur as well (coarse), since a whole shadow
that flickers is worse than a pixel; sizes are in steps of 255. Places where the flow does not fit (edges that get
covered or uncovered) are left out and counted as `unsure`, so look at a clip where that is high.
The numbers say where to look. They do not know water, wind and blinking lights: a person or agent has to look at worst_*.png.
Very sharp pictures (Kino) flown past at close range read too high, up to 10 % with nothing flickering: the flow cannot follow
every leaf. To tell: the same clip with the camera still has to fall to 0, and with r.ScreenPercentage=200 real flicker falls
while the misreading rises (Tools/shots/motion/dorf_kino.txt).
"""
import argparse
import glob
import json
import os
import sys

import cv2
import numpy as np

CELL = 40                 # px of a cell of the 1080p picture in which faults are gathered
SEEN = 4.0                # steps of 255: smaller flicker is hardly visible
RESTLESS = 4.0            # standard deviation over time of a place of 18 px, camera at rest
STEP = 10.0               # a change that stays has to be this strong to count as pop-in
LATER = (3,)               # also compared with the frames that far before and after
FLOW_ERROR = 1.0          # px by which there-and-back may miss


def load(folder):
    files = sorted(glob.glob(os.path.join(folder, "[0-9]*.png")))
    if len(files) < 5:
        sys.exit(f"{folder}: needs at least 5 numbered frames, has {len(files)}")
    numbers = [int(os.path.splitext(os.path.basename(f))[0]) for f in files]
    if numbers != list(range(numbers[0], numbers[0] + len(files))):
        sys.exit(f"{folder}: frames are missing, the numbers have gaps")
    return files


def read(path):
    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)      # imread can't open paths with umlauts on Windows
    if im is None:
        sys.exit(f"{path}: not a picture")
    return im


def write(path, im):
    cv2.imencode(".png", im)[1].tofile(path)


def grey(im):
    return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


class Mover:
    """moves a neighbour frame onto the middle one"""
    def __init__(self, shape, still):
        self.still = still
        self.kept = {}
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        h, w = shape
        self.x, self.y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))

    def flow(self, f, a, b):
        """from frame a to frame b in px, worked out at half the size (a quarter of the time) and kept: every pair is needed twice"""
        if (a, b) not in self.kept:
            half = lambda i: cv2.resize(f[i], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            v = self.dis.calc(half(a), half(b), None) * 2
            self.kept[a, b] = cv2.resize(v, f[a].shape[::-1], interpolation=cv2.INTER_LINEAR)
            for k in [k for k in self.kept if min(k) < min(a, b) - 2 * max(LATER) - 1]:
                del self.kept[k]
        return self.kept[a, b]

    def onto(self, f, mid, other):
        """(neighbour as seen from the middle frame, where that can be trusted); the frames are given by their numbers"""
        if self.still:
            return f[other].astype(np.float32), np.ones(f[mid].shape, bool)
        there, back = self.flow(f, mid, other), self.flow(f, other, mid)
        mx, my = self.x + there[..., 0], self.y + there[..., 1]
        moved = cv2.remap(f[other], mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        b = cv2.remap(back, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        h, w = f[mid].shape
        ok = (np.hypot(there[..., 0] + b[..., 0], there[..., 1] + b[..., 1]) < FLOW_ERROR) & (mx > 1) & (my > 1) & (mx < w - 2) & (my < h - 2)
        return moved, cv2.erode(ok.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)


def there_and_back(mid, a, b, blur):
    """how far the middle frame lies outside of its two neighbours"""
    if blur:
        mid, a, b = (cv2.GaussianBlur(v, (0, 0), blur) for v in (mid, a, b))
    up, down = mid - np.maximum(a, b), np.minimum(a, b) - mid
    return np.maximum(np.maximum(up, down), 0)


def cells(v, how):
    h, w = v.shape[0] // CELL * CELL, v.shape[1] // CELL * CELL
    c = v[:h, :w].reshape(h // CELL, CELL, w // CELL, CELL)
    return how(c, axis=(1, 3))


def check(folder, out, still=False, masks=(), settle=45):
    files = load(folder)
    n = len(files)
    frames = [grey(read(f)) for f in files]
    shape = frames[0].shape
    move = Mover(shape, still)
    use = np.ones(shape, bool)
    for x0, y0, x1, y1 in masks:
        use[y0:y1, x0:x1] = False
    share = cells(use.astype(np.float32), np.mean) > 0.5
    fine, coarse, trusted = [], [], []
    steps = []
    for i in range(1, n - 1):
        mid = frames[i].astype(np.float32)
        a, oka = move.onto(frames, i, i - 1)
        b, okb = move.onto(frames, i, i + 1)
        ok = oka & okb & use
        w = np.maximum(cells(ok.astype(np.float32), np.mean), 1e-6)
        enough = w > 0.3
        # a jitter of the camera's samples often holds a wrong state for two or three frames: then only neighbours farther away tell
        far = [(a, b, ok, enough, w)]
        for k in LATER:
            if i - k < 0 or i + k >= n:
                continue
            a2, oka2 = move.onto(frames, i, i - k)
            b2, okb2 = move.onto(frames, i, i + k)
            ok2 = oka2 & okb2 & use
            w2 = np.maximum(cells(ok2.astype(np.float32), np.mean), 1e-6)
            far.append((a2, b2, ok2, w2 > 0.3, w2))
        for store, blur in ((fine, 0), (coarse, 3)):
            best = 0
            for a2, b2, ok2, enough2, w2 in far:
                d = np.where(ok2, there_and_back(mid, a2, b2, blur), 0)
                best = np.maximum(best, np.where(enough2, np.sqrt(cells(d * d, np.mean) / w2), 0))
            store.append(best)
        trusted.append(enough | ~share)
        # a step: a and mid alike, b different over an area (the new state has to last, checked below)
        ab, bb, mb = (cv2.GaussianBlur(v, (0, 0), 3) for v in (a, b, mid))
        jump = np.where(ok, np.abs(bb - mb) - 2 * np.abs(mb - ab), 0)
        steps.append(np.where(enough, cells(np.maximum(jump, 0), np.mean) / w, 0))
    fine, coarse, steps = np.array(fine), np.array(coarse), np.array(steps)

    # flicker is what happens again and again: the mean over time. One single frame is a flash.
    mean_f, mean_c = fine.mean(0), coarse.mean(0)
    flash = coarse.max(0)
    pops = []
    for t, y, x in np.argwhere(steps > STEP):
        before, after = steps[max(0, t - 3):t, y, x], steps[t + 1:t + 4, y, x]
        again = coarse[t + 1:t + 3, y, x].max(initial=0) if t + 1 < len(coarse) else 0
        if max(before.max(initial=0), after.max(initial=0)) < steps[t, y, x] / 2 and again < STEP / 2:      # once, and it stays
            pops.append((float(steps[t, y, x]), int(t) + 2, int(x) * CELL, int(y) * CELL))
    pops.sort(reverse=True)

    score = np.maximum(mean_f, mean_c * 2)       # a whole area that flickers is seen sooner than pixels
    spots = []
    for k in np.argsort(-score, axis=None)[:400]:
        y, x = np.unravel_index(k, score.shape)
        if score[y, x] < SEEN or len(spots) == 8:
            break
        if all(abs(s["x"] - x * CELL) > 3 * CELL or abs(s["y"] - y * CELL) > 3 * CELL for s in spots):
            t = int(np.argmax(np.maximum(fine[:, y, x], coarse[:, y, x] * 2)))
            spots.append({"x": int(x * CELL), "y": int(y * CELL), "fine": round(float(mean_f[y, x]), 2),
                          "coarse": round(float(mean_c[y, x]), 2), "frame": t + 1})
    flashes = []
    for k in np.argsort(-flash, axis=None)[:400]:
        y, x = np.unravel_index(k, flash.shape)
        if flash[y, x] < STEP or len(flashes) == 5:
            break
        if flash[y, x] > 6 * max(float(np.median(coarse[:, y, x])), 0.5) and all(abs(s["x"] - x * CELL) > 3 * CELL or abs(s["y"] - y * CELL) > 3 * CELL for s in flashes):
            flashes.append({"x": int(x * CELL), "y": int(y * CELL), "strength": round(float(flash[y, x]), 1), "frame": int(np.argmax(coarse[:, y, x])) + 1})

    os.makedirs(out, exist_ok=True)
    r = {"clip": os.path.basename(os.path.normpath(folder)), "frames": n, "still": still,
         "flicker_share": round(float((score > SEEN)[share].mean()), 4),      # of the picture
         "fine_p95": round(float(np.percentile(mean_f[share], 95)), 2), "coarse_p95": round(float(np.percentile(mean_c[share], 95)), 2),
         "unsure": round(1 - float(np.mean(trusted)), 4),
         "spots": spots, "flashes": flashes,
         "pops": [{"strength": round(s, 1), "frame": t, "x": x, "y": y} for s, t, x, y in pops[:12]], "pop_cells": len(pops)}
    if still:
        r["trail"] = trail(frames, use, settle)
        # nothing may move in front of a camera that stands: small places that change, whatever their rhythm (wind and water do it too)
        half = np.array([cv2.GaussianBlur(f, (0, 0), 1.5)[::2, ::2] for f in frames[n // 3:]], np.float32)
        sd = np.where(use[::2, ::2], half.std(0), 0)
        del half
        m = cv2.blur(sd, (9, 9))
        r["restless"] = []
        while len(r["restless"]) < 8:
            y, x = np.unravel_index(np.argmax(m), m.shape)
            if m[y, x] < RESTLESS:
                break
            r["restless"].append({"x": int(x * 2), "y": int(y * 2), "strength": round(float(m[y, x]), 1), "frame": n // 2})
            m[max(0, y - 30):y + 30, max(0, x - 30):x + 30] = 0
        r["restless_share"] = round(float((sd > RESTLESS).mean()), 5)
        write(os.path.join(out, "restless.png"), np.clip(sd * 12, 0, 255).astype(np.uint8))

    os.makedirs(out, exist_ok=True)
    json.dump(r, open(os.path.join(out, "report.json"), "w"), indent=1)
    heat = cv2.resize(np.clip(score * 255 / 20, 0, 255).astype(np.uint8), (score.shape[1] * CELL, score.shape[0] * CELL), interpolation=cv2.INTER_NEAREST)
    base = cv2.cvtColor(frames[n // 2], cv2.COLOR_GRAY2BGR)[:heat.shape[0], :heat.shape[1]]
    write(os.path.join(out, "flicker.png"), cv2.addWeighted(base, 0.5, cv2.applyColorMap(heat, cv2.COLORMAP_INFERNO), 0.7, 0))
    for old in glob.glob(os.path.join(out, "worst_*.png")):
        os.remove(old)
    look = [("flicker", s) for s in spots[:4]] + [("flash", s) for s in flashes[:2]] + [("pop", s) for s in r["pops"][:2]] + [("restless", s) for s in r.get("restless", [])[:3]]
    for i, (kind, s) in enumerate(look):
        write(os.path.join(out, f"worst_{i}_{kind}_f{s['frame']:04d}.png"), strip(files, s["frame"], s["x"], s["y"]))
    return r


def trail(frames, use, settle):
    """only for a camera that has just stopped: how long until the picture is the finished one (ghosting)"""
    last = np.mean([f.astype(np.float32) for f in frames[-5:]], 0)
    d = [float(np.percentile(np.abs(cv2.GaussianBlur(f.astype(np.float32) - last, (0, 0), 3))[use], 99)) for f in frames]
    floor = float(np.median(d[-10:-5] or d[-5:])) + 2
    late = [i for i, v in enumerate(d[:-5]) if v > floor]
    return {"first": round(d[0], 1), "frames_until_settled": (late[-1] + 1) if late else 0, "too_long": bool(late and late[-1] + 1 > settle)}


def strip(files, t, x, y, size=160, scale=3):
    """five consecutive frames of one place, and below them ten times the change to the frame before"""
    top, low, prev = [], [], None
    for i in range(t - 3, t + 3):
        if not 0 <= i < len(files):
            continue
        im = read(files[i])
        h, w = im.shape[:2]
        x0, y0 = int(np.clip(x + CELL // 2 - size // 2, 0, max(w - size, 0))), int(np.clip(y + CELL // 2 - size // 2, 0, max(h - size, 0)))
        c = im[y0:y0 + size, x0:x0 + size]
        if prev is not None:
            big = cv2.resize(c, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
            cv2.putText(big, str(i), (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4)
            cv2.putText(big, str(i), (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
            top.append(big)
            d = np.clip(128 + (c.astype(np.int16) - prev) * 10, 0, 255).astype(np.uint8)
            low.append(cv2.resize(d, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST))
        prev = c.astype(np.int16)
    return np.vstack([np.hstack(top), np.hstack(low)])


def say(r):
    print(f"{r['clip']}: {r['flicker_share'] * 100:.1f} % of the picture flickers (fine {r['fine_p95']}, coarse {r['coarse_p95']}), "
          f"{len(r['flashes'])} flashes, {r['pop_cells']} cells pop, unsure {r['unsure'] * 100:.0f} %"
          + (f", settled after {r['trail']['frames_until_settled']} frames" if "trail" in r else ""))
    for s in r["spots"][:4]:
        print(f"    flicker at {s['x']},{s['y']} fine {s['fine']} coarse {s['coarse']}, strongest in frame {s['frame']}")
    for s in r.get("restless", [])[:4]:
        print(f"    restless at {s['x']},{s['y']} strength {s['strength']}")
    for s in r["pops"][:3]:
        print(f"    pop in frame {s['frame']} at {s['x']},{s['y']} strength {s['strength']}")


def selftest(tmp):
    """a made-up landscape with a moving camera; every fault has to be found at its place, the good clips must stay silent"""
    rng = np.random.default_rng(1)
    world = np.zeros((900, 1500), np.float32)
    for s in (2, 5, 20, 60):
        v = cv2.GaussianBlur(rng.standard_normal(world.shape).astype(np.float32), (0, 0), s)
        world += v / v.std() * 14
    world = np.clip(world + 128, 30, 225)
    w, h, n = 960, 560, 40
    place = (slice(200, 320), slice(400, 560))

    def clip(name, speed, fault):
        d = os.path.join(tmp, name)
        os.makedirs(d, exist_ok=True)
        for t in range(n):
            m = np.float32([[1, 0, -40 - speed * t], [0, 1, -60 - speed * 0.37 * t]])
            im = cv2.warpAffine(world, m, (w, h), flags=cv2.INTER_CUBIC)
            if fault == "grain":
                im[place] += rng.normal(0, 12, im[place].shape)
            if fault == "shadow" and t % 4 == 0:
                im[place] -= 15
            if fault == "slow" and t % 14 in (3, 4, 5):
                im[place] -= 20
            if fault == "flash" and t == 20:
                im[place] += 40
            if fault == "pop" and t >= 20:      # fixed in the world, as a real object
                x, y = int(460 - speed * (t - 20)), int(240 - speed * 0.37 * (t - 20))
                im[y:y + 80, x:x + 80] = im[y:y + 80, x:x + 80] * 0.5 + 10
            if fault == "ghost":
                im[place] += 60 * 0.95 ** t
            write(os.path.join(d, f"{t:04d}.png"), cv2.cvtColor(np.clip(im, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR))
        return d

    def near(s):
        return 360 <= s["x"] <= 560 and 160 <= s["y"] <= 320

    bad = []

    def expect(name, good, r):
        print(("ok    " if good else "WRONG ") + name)
        if not good:
            say(r)
            bad.append(name)

    for speed in (0, 3.3):
        for fault in ("none", "grain", "shadow", "slow", "flash", "pop"):
            name = f"{fault}_{'still' if speed == 0 else 'moving'}"
            r = check(clip(name, speed, fault), os.path.join(tmp, "out", name), still=speed == 0)
            quiet = not r["spots"]
            expect(name, {"none": quiet and not r["pops"] and not r["flashes"],
                          "grain": not quiet and all(near(s) for s in r["spots"]) and not r["pops"],
                          "shadow": not quiet and all(near(s) for s in r["spots"]) and not r["pops"],
                          "slow": not quiet and all(near(s) for s in r["spots"]),
                          "flash": bool(r["flashes"]) and all(near(s) and s["frame"] == 20 for s in r["flashes"]) and not r["pops"],
                          "pop": bool(r["pops"]) and all(near(s) and s["frame"] == 20 for s in r["pops"]) and quiet}[fault], r)
    r = check(clip("ghost", 0, "ghost"), os.path.join(tmp, "out", "ghost"), still=True, settle=15)
    expect("ghost", r["trail"]["too_long"], r)
    sys.exit(f"{len(bad)} wrong" if bad else 0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("clips", nargs="*")
    p.add_argument("--out", default="motion_report")
    p.add_argument("--still", action="store_true", help="the camera does not move at all")
    p.add_argument("--mask", action="append", default=[], help="x0,y0,x1,y1 left out, e.g. instruments")
    p.add_argument("--settle", type=int, default=45, help="frames after which ghosting has to be gone")
    p.add_argument("--compare", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            selftest(tmp)
    if not a.clips or a.compare and len(a.clips) != 2:
        p.error("which clip folders?")
    masks = [tuple(int(v) for v in m.split(",")) for m in a.mask]
    rs = []
    for c in a.clips:
        path = os.path.normpath(os.path.abspath(c))
        name = "_".join(path.split(os.sep)[-2:])      # the same clip of two runs must not overwrite the other
        rs.append(check(c, os.path.join(a.out, name), a.still, masks, a.settle))
        say(rs[-1])
    if a.compare:
        for k in ("flicker_share", "fine_p95", "coarse_p95", "pop_cells"):
            print(f"  {k}: {rs[0][k]} -> {rs[1][k]}")


if __name__ == "__main__":
    main()

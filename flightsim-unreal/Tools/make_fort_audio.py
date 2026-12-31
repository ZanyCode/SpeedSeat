"""Sounds of Isla Tormenta, all synthesised here (own work, no recordings): Tools/out/audio/fort_<name>_<n>.wav and, compressed,
Content/Data/audio/fort_<name>_<n>.ssad. Played by FortSound.cpp.

    python Tools/make_fort_audio.py [name ...]        prints length, peak and loudness of every clip

Loops end with their first sample, so the player can run over the end without a click. The tune of the radio is made up here.
"""
import os
import struct
import sys
import wave

import numpy as np
from scipy import signal as sg

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
WAV = os.path.join(HERE, "out", "audio")
os.makedirs(WAV, exist_ok=True)
SR = 48000
CLIPS = {}


def clip(fn):
    CLIPS[fn.__name__] = fn
    return fn


def n_of(s):
    return int(s * SR)


def t_of(s):
    return np.arange(n_of(s)) / SR


def bp(x, lo, hi, order=2):
    return sg.sosfilt(sg.butter(order, [lo, min(hi, SR * 0.49)], "bandpass", fs=SR, output="sos"), x)


def lp(x, f, order=2):
    return sg.sosfilt(sg.butter(order, f, "lowpass", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sg.sosfilt(sg.butter(order, f, "highpass", fs=SR, output="sos"), x)


def pink(r, n):
    f = np.fft.rfft(r.normal(0, 1, n))
    k = np.arange(len(f))
    f *= 1 / np.sqrt(np.maximum(k, 8))
    x = np.fft.irfft(f, n)
    return x / x.std()


def slow(r, n, hz, lo=0.0, hi=1.0):
    """random curve that changes about hz times a second"""
    k = max(int(n / SR * hz) + 4, 4)
    y = sg.resample(np.pad(r.uniform(0, 1, k), 8, mode="edge"), (k + 16) * 40)[320:-320]
    return lo + (hi - lo) * np.interp(np.linspace(0, len(y) - 1, n), np.arange(len(y)), y).clip(0, 1)


def add(x, at, y, gain=1.0):
    i = int(at * SR)
    if i >= len(x):
        return
    e = min(len(x), i + len(y))
    x[i:e] += y[:e - i] * gain


def modes(f, tau, amp, s):
    t = t_of(s)
    return sum(a * np.sin(2 * np.pi * q * t + i) * np.exp(-t / d) for i, (q, d, a) in enumerate(zip(f, tau, amp)))


def fade(x, a=0.004, b=0.05):
    x = x.copy()
    i, j = n_of(a), n_of(b)
    x[:i] *= np.linspace(0, 1, i)
    x[-j:] *= np.linspace(1, 0, j) ** 1.5
    return x


def room(x, s, bright, wet, r, size=0.012):
    """decaying noise as echo; size = gap before it, s"""
    n = n_of(s)
    ir = r.normal(0, 1, n) * np.exp(-np.arange(n) / SR * 6.9 / s)
    ir = lp(ir, bright, 1)
    ir[:n_of(size)] = 0
    ir /= np.sqrt((ir ** 2).sum())
    return np.concatenate([x, np.zeros(n)]) + wet * sg.fftconvolve(np.concatenate([x, np.zeros(1)]), ir)[:len(x) + n]


def loop(x, s, cross=1.0):
    """x must be s + cross long"""
    n, c = n_of(s), n_of(cross)
    y = x[:n].copy()
    w = np.sin(np.linspace(0, np.pi / 2, c))
    y[:c] = x[:c] * w + x[n:n + c] * w[::-1]
    return np.append(y, y[0])


# ------------------------------------------------------------ voices

VOWEL = {"a": (730, 1150, 2450), "e": (520, 1800, 2500), "i": (310, 2150, 2900), "o": (500, 880, 2450), "u": (330, 800, 2300), "@": (520, 1350, 2450)}


def voice(r, plan, f0, size=1.0, effort=0.5):
    """plan: (vowel, seconds, loudness, pitch factor[, consonant]); throat pulses through three sliding formants"""
    total = sum(p[1] for p in plan)
    n = n_of(total)
    F, A, P = np.zeros((3, n)), np.zeros(n), np.zeros(n)
    noise = np.zeros(n)
    i = 0
    for p in plan:
        k = n_of(p[1])
        e = min(i + k, n)
        for j in range(3):
            F[j, i:e] = VOWEL[p[0]][j] * size
        u = np.linspace(0, 1, e - i)
        A[i:e] = p[2] * np.minimum(1, np.minimum(u * 7, (1 - u) * 5 + 0.25))
        P[i:e] = p[3]
        if len(p) > 4 and p[4]:
            c = n_of(0.055)
            b = bp(r.normal(0, 1, c), *((3200, 7000) if p[4] == "s" else (700, 2600))) * np.hanning(c)
            m = min(c, n - i)
            noise[i:i + m] += b[:m] * 0.35 * p[2]
            A[i:i + m] *= np.linspace(0.05, 1, c)[:m]
        i = e
    k = np.hanning(n_of(0.07))
    k /= k.sum()
    F = np.array([np.convolve(np.pad(f, len(k) // 2, mode="edge"), k, "same")[len(k) // 2:len(k) // 2 + n] for f in F])
    A, P = np.convolve(A, np.hanning(n_of(0.02)) / np.hanning(n_of(0.02)).sum(), "same"), np.convolve(np.pad(P, len(k) // 2, mode="edge"), k, "same")[len(k) // 2:len(k) // 2 + n]
    pitch = f0 * P * (1 + 0.025 * (slow(r, n, 9) - 0.5) + 0.05 * (slow(r, n, 2.5) - 0.5))
    ph = np.cumsum(pitch) / SR
    x = ph % 1
    src = np.where(x < 0.6, np.sin(np.pi * x / 0.6) ** 2, 0)          # air that streams through the glottis
    src = np.diff(src, prepend=0) * 60 + r.normal(0, 1, n) * 0.05 * (0.4 + src)
    src = src * A
    out = np.zeros(n)
    B = 64
    for j, (bw, g) in enumerate(((90, 1.0), (120, 0.55 + 0.4 * effort), (190, 0.25 + 0.4 * effort))):
        z = np.zeros(2)
        for s in range(0, n, B):
            f = F[j, s]
            q = np.exp(-np.pi * bw / SR)
            a = [1, -2 * q * np.cos(2 * np.pi * f / SR), q * q]
            y, z = sg.lfilter([(1 - q) * 2.2], a, src[s:s + B], zi=z)
            out[s:s + B] += y * g
    return out + 1.6 * hp(out, 900, 1) + noise


def mumble_plan(r, syll):
    v = "aeiou@@a"
    return [(v[r.integers(0, 8)], r.uniform(0.10, 0.21) * (1.5 if i == syll - 1 else 1), r.uniform(0.6, 1), 1.12 - 0.28 * i / syll + r.uniform(-0.08, 0.08), ["", "s", "k", "k"][r.integers(0, 4)])
            for i in range(syll)]


@clip
def mumble():
    out = []
    for k in range(6):
        r = np.random.default_rng(100 + k)
        x = voice(r, mumble_plan(r, int(r.integers(5, 10))), r.uniform(98, 135), r.uniform(0.96, 1.05), 0.6)
        out.append((lp(hp(room(x, 0.35, 2500, 0.10, r), 110), 5200), 0.5))
    return out


@clip
def cheer():
    out = []
    for k in range(3):
        r = np.random.default_rng(40 + k)
        x = np.zeros(n_of(2.6))
        for i in range(15):
            d = r.uniform(0.7, 1.5)
            v = voice(r, [("e", 0.12, 0.7, 0.9), ("a" if r.random() < 0.6 else "o", d, 1, r.uniform(1.0, 1.35)), ("@", 0.25, 0.5, 0.85)], r.uniform(150, 260), r.uniform(0.94, 1.08), 1.0)
            add(x, abs(r.normal(0, 0.13)), v, r.uniform(0.4, 1))
        for i in range(26):                       # hands
            c = bp(r.normal(0, 1, n_of(0.03)) * np.exp(-t_of(0.03) / 0.006), 700, 3800)
            add(x, r.uniform(0.6, 2.2), c, r.uniform(0.8, 2.2))
        out.append((hp(room(fade(x, 0.01, 0.4), 0.7, 2600, 0.25, r), 130), 0.6))
    return out


# ------------------------------------------------------------ single sounds

@clip
def horn():
    out = []
    for k, parts in enumerate((((0, 0.75),), ((0, 0.20), (0.32, 0.42)))):
        r = np.random.default_rng(k)
        x = np.zeros(n_of(1.0))
        for at, d in parts:
            t = t_of(d)
            y = sum(sum(np.sin(2 * np.pi * f * h * t * (1 + 0.002 * np.sin(t * 31))) / h ** 0.75 for h in range(1, 14)) for f in (233, 294.5))
            y = np.tanh(y * 0.5) * np.minimum(1, t / 0.035) * np.minimum(1, (d - t) / 0.06)
            add(x, at, y)
        x = bp(x, 190, 2600, 1) + 0.02 * bp(r.normal(0, 1, len(x)), 900, 3000) * (np.abs(x) > 0.05)
        out.append((room(x, 0.9, 1800, 0.22, r), 0.6))
    return out


@clip
def whistle():
    out = []
    for k, parts in enumerate((((0, 0.55),), ((0, 0.16), (0.24, 0.16), (0.48, 0.7)))):
        r = np.random.default_rng(60 + k)
        x = np.zeros(n_of(1.35))
        for at, d in parts:
            t = t_of(d)
            trill = 0.5 + 0.5 * np.sin(2 * np.pi * 34 * t + 2 * np.sin(t * 9))
            f = 2350 + 130 * trill
            y = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.45 + 0.55 * trill) + 0.12 * bp(r.normal(0, 1, len(t)), 1900, 3200)
            add(x, at, y * np.minimum(1, t / 0.02) * np.minimum(1, (d - t) / 0.03))
        out.append((room(lp(x, 4200), 0.8, 2600, 0.25, r), 0.42))
    return out


def metal(r, f0, s, bright=1.0):
    k = 9
    f = f0 * np.cumsum(np.concatenate([[1], r.uniform(0.35, 1.3, k - 1)]))
    return modes(f, s * r.uniform(0.25, 1, k) / (1 + np.arange(k) * 0.35), bright ** np.arange(k) * r.uniform(0.4, 1, k), s * 4) + \
        np.pad(hp(r.normal(0, 1, n_of(0.006)), 1500) * 0.8, (0, n_of(s * 4) - n_of(0.006)))


@clip
def clank():
    out = []
    for k in range(4):
        r = np.random.default_rng(200 + k)
        x = metal(r, r.uniform(320, 900), 0.16, 0.8)
        y = np.zeros(n_of(1.1))
        add(y, 0, x)
        if k % 2:
            add(y, r.uniform(0.12, 0.2), x, 0.4)
        out.append((fade(lp(room(y, 0.5, 3000, 0.2, r), 7000)), 0.5))
    return out


@clip
def kick():
    out = []
    for k in range(3):
        r = np.random.default_rng(300 + k)
        t = t_of(0.35)
        f = 78 + 75 * np.exp(-t / 0.018)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.055) + bp(r.normal(0, 1, len(t)), 350, 1500) * np.exp(-t / 0.010) * 0.5
        x += np.sin(2 * np.pi * 262 * t) * np.exp(-t / 0.035) * 0.25                # the air in the ball rings
        out.append((fade(room(x, 0.35, 1500, 0.10, r)), 0.55))
    return out


@clip
def barrier():
    r = np.random.default_rng(9)
    d = 3.4
    t = t_of(d)
    run = np.minimum(1, t / 0.25) * np.minimum(1, np.maximum(0, (d - 0.45 - t)) / 0.15)
    ph = np.cumsum(118 * run + 6 * np.sin(t * 5)) / SR
    x = (sum(np.sin(2 * np.pi * ph * h) / h for h in (1, 2, 3, 6, 11)) * 0.20 + bp(r.normal(0, 1, len(t)), 500, 2400) * 0.10 * (1 + 0.6 * np.sin(2 * np.pi * ph))) * run
    add(x, 0.02, metal(r, 410, 0.05), 0.35)
    add(x, d - 0.55, metal(r, 190, 0.10, 0.7), 0.7)
    return [(fade(lp(room(x, 0.4, 2200, 0.12, r), 5000)), 0.45)]


@clip
def march():
    r = np.random.default_rng(12)
    x = np.zeros(n_of(4.6))
    for i in range(8):
        for _ in range(11):                   # eleven pairs of boots on gravel, almost together
            d = 0.09
            y = bp(r.normal(0, 1, n_of(d)), 300, 2800) * np.exp(-t_of(d) / 0.020) + 1.3 * np.sin(2 * np.pi * 74 * t_of(d)) * np.exp(-t_of(d) / 0.025)
            add(x, 0.06 + i * 0.52 + abs(r.normal(0, 0.017)), y, r.uniform(0.3, 1))
            add(x, 0.13 + i * 0.52 + abs(r.normal(0, 0.03)), bp(r.normal(0, 1, n_of(0.05)), 1200, 5000) * np.hanning(n_of(0.05)), r.uniform(0.05, 0.3))
    return [(fade(room(x, 0.5, 2200, 0.15, r), 0.004, 0.3), 0.5)]


# ------------------------------------------------------------ engines and machines

def diesel(r, s, fire, cyl, knock, body, exhaust=1.0, uneven=0.10):
    """firing after firing: pressure thump in the exhaust, knock of the combustion on the block; every cylinder a little different"""
    n = n_of(s)
    x, y = np.zeros(n + SR), np.zeros(n + SR)
    own = r.uniform(1 - 2 * uneven, 1 + uneven, cyl)
    t, i = 0.0, 0
    m = n_of(0.11)
    tm = np.arange(m) / SR
    puff = np.sin(2 * np.pi * np.minimum(fire * 1.15, 95) * tm) * np.exp(-tm / 0.013)
    while t < s + 0.5:
        g = own[i % cyl] * r.uniform(1 - uneven, 1 + uneven)
        add(x, t, puff, g)
        k = bp(r.normal(0, 1, 900), 900, 4200, 1) * np.exp(-np.arange(900) / 130)
        add(y, t + 0.001, k, g * r.uniform(0.5, 1.2))
        t += (1 + r.normal(0, 0.012)) / fire
        i += 1
    x, y = x[:n], y[:n]
    ex = x * exhaust + 0.5 * bp(x, 120, 400) * exhaust
    air = bp(pink(r, n), 180, 1500, 1) * (0.05 + 0.10 * np.abs(lp(x, 60)))
    ex = lp(hp(ex, 48), body)
    return 0.6 * ex + 0.7 * bp(ex, 130, 900, 1) + y * knock * 2.2 + air * 1.4


@clip
def lorry():
    r = np.random.default_rng(31)
    s = 6.0
    x = diesel(r, s + 1, 34.0, 6, 0.16, 520)
    t = t_of(s + 1)
    x += 0.035 * np.sin(2 * np.pi * 612 * t + 2 * np.sin(2 * np.pi * 1.9 * t)) + 0.02 * bp(r.normal(0, 1, len(t)), 1500, 4000) * slow(r, len(t), 6)
    return [(loop(x, s), 0.5)]


@clip
def car():
    r = np.random.default_rng(32)
    s = 5.0
    return [(loop(diesel(r, s + 1, 46.0, 4, 0.05, 700, 0.8, 0.05), s), 0.45)]


@clip
def boat():
    r = np.random.default_rng(33)
    s = 7.0
    x = diesel(r, s + 1, 27.0, 8, 0.05, 420, 1.0, 0.16)
    n = len(x)
    gurgle = bp(pink(r, n), 160, 900, 1) * slow(r, n, 7) ** 2
    return [(loop(x + 0.22 * gurgle + 0.05 * hp(r.normal(0, 1, n), 1800) * slow(r, n, 3), s), 0.5)]


@clip
def generator():
    r = np.random.default_rng(34)
    s = 9.0
    x = diesel(r, s + 1, 75.0, 6, 0.10, 380, 0.7, 0.05)
    t = t_of(s + 1)
    hum = sum(np.sin(2 * np.pi * 50 * h * t + h) * a for h, a in ((1, 0.10), (2, 0.24), (4, 0.10), (6, 0.05), (12, 0.02)))
    fan = bp(pink(r, len(t)), 250, 2400, 1) * (0.10 + 0.02 * np.sin(2 * np.pi * 25 * t))
    return [(loop(x + hum + fan, s), 0.45)]


@clip
def weld():
    r = np.random.default_rng(35)
    s = 6.0
    n = n_of(s + 1)
    t = np.arange(n) / SR
    buzz = np.abs(np.sin(2 * np.pi * 50 * t)) ** 3
    drops = np.zeros(n)
    for _ in range(520):
        k = r.integers(60, 420)
        add(drops, r.uniform(0, s + 0.95), hp(r.normal(0, 1, 900), 900)[:k] * np.exp(-np.arange(k) / (k / 4)), r.lognormal(-0.6, 0.7))
    x = bp(r.normal(0, 1, n), 700, 6500, 1) * buzz * slow(r, n, 14, 0.25, 1) * 0.30 + drops * 0.35
    x = hp(np.tanh(x / x.std() * 0.45), 150)
    return [(loop(lp(x, 8000), s), 0.42)]


@clip
def fire():
    r = np.random.default_rng(36)
    s = 11.0
    n = n_of(s + 1)
    x = lp(pink(r, n), 260) * 0.16 * slow(r, n, 3, 0.4, 1)
    x += bp(pink(r, n), 400, 1800) * 0.025
    for _ in range(330):
        k = r.integers(40, 260)
        add(x, r.uniform(0, s + 0.98), bp(r.normal(0, 1, 700), 600, 6000)[:k] * np.exp(-np.arange(k) / (k / 5)), r.lognormal(-1.9, 0.9))
    return [(loop(np.clip(x, -1, 1), s), 0.45)]


@clip
def workshop():
    r = np.random.default_rng(37)
    s, more = 26.0, 1.0
    n = n_of(s + more)
    t = np.arange(n) / SR
    x = 0.02 * bp(pink(r, n), 150, 900) + 0.012 * np.sin(2 * np.pi * 100 * t)

    def ratchet(at):
        for turn in range(r.integers(3, 6)):
            for c in range(r.integers(7, 12)):
                add(x, at + turn * 0.52 + c * 0.030, metal(r, 1500, 0.006, 0.7), 0.10)

    def hammer(at, k, f):
        for i in range(k):
            add(x, at + i * 0.47 + r.normal(0, 0.012), metal(np.random.default_rng(int(f)), f, 0.13, 0.8), r.uniform(0.22, 0.34))

    def grinder(at, d):
        u = t_of(d)
        env = np.minimum(1, u / 0.5) * np.minimum(1, (d - u) / 0.7)
        load = slow(r, len(u), 1.4, 0.0, 1.0)
        ph = np.cumsum((285 - 40 * load) * env ** 0.4) / SR
        y = sum(np.sin(2 * np.pi * ph * h) / h for h in (1, 2, 3, 5)) * 0.05 + bp(r.normal(0, 1, len(u)), 1400, 5200) * (0.03 + 0.20 * load)
        add(x, at, y * env, 0.42)

    def gun(at):                 # impact wrench
        for i in range(r.integers(2, 4)):
            for c in range(r.integers(9, 18)):
                add(x, at + i * 0.9 + c * 0.034, bp(r.normal(0, 1, 1200), 500, 3600) * np.exp(-np.arange(1200) / 260), 0.16)
    hammer(1.2, 5, 610)
    ratchet(5.0)
    grinder(8.0, 3.6)
    gun(12.8)
    add(x, 15.6, metal(r, 700, 0.3, 0.9), 0.20)           # a spanner falls
    add(x, 15.82, metal(r, 760, 0.2, 0.9), 0.10)
    hammer(17.2, 4, 455)
    grinder(20.0, 2.6)
    ratchet(23.2)
    y = room(x, 1.1, 2600, 0.42, r)[:n]
    return [(loop(lp(y, 7000), s, more), 0.5)]


@clip
def harbour():
    r = np.random.default_rng(38)
    s = 26.0
    n = n_of(s + 1)
    x = np.zeros(n)
    for _ in range(150):               # water between the quay wall and the hulls
        d = r.uniform(0.12, 0.5)
        f = r.uniform(260, 1100)
        y = bp(pink(r, n_of(d)), f * 0.6, f * 1.6, 1) * np.hanning(n_of(d))
        add(x, r.uniform(0, s + 0.5), y, r.lognormal(-1.9, 0.5))
    for at in (3.1, 9.4, 16.2, 22.0):  # ropes and fenders
        d = r.uniform(0.7, 1.3)
        u = t_of(d)
        f = r.uniform(150, 230) * (1 + 0.25 * u / d + 0.03 * np.sin(u * 60))
        grain = (np.cumsum(f) / SR % 1 < 0.12).astype(float)
        add(x, at, bp(grain, 250, 1900) * np.sin(np.pi * u / d) ** 2, 0.42)
    for at, g in ((6.6, 0.20), (7.25, 0.10), (19.0, 0.16)):          # shackle against a mast
        add(x, at, metal(np.random.default_rng(77), 1180, 0.22, 0.6), g)
    x += lp(pink(r, n), 300) * 0.05 * slow(r, n, 0.5, 0.4, 1)
    return [(loop(lp(room(x, 0.7, 2200, 0.18, r)[:n], 6500), s), 0.45)]


@clip
def pen():
    r = np.random.default_rng(39)
    s = 24.0
    n = n_of(s + 1)
    x = np.zeros(n)
    for _ in range(34):                # drops from the ceiling into the basin
        f = r.uniform(700, 1700)
        u = t_of(0.09)
        add(x, r.uniform(0, s + 0.8), np.sin(2 * np.pi * np.cumsum(f * (1 + 2.2 * u / 0.09 * 0.5)) / SR) * np.exp(-u / 0.020), r.lognormal(-1.6, 0.6))
    for _ in range(46):
        d = r.uniform(0.4, 1.4)
        f = r.uniform(140, 520)
        add(x, r.uniform(0, s), bp(pink(r, n_of(d)), f * 0.6, f * 1.7, 1) * np.hanning(n_of(d)), r.lognormal(-2.1, 0.5))
    x = room(x, 3.4, 2400, 1.0, r, 0.03)[:n]
    t = np.arange(n) / SR
    x += 0.030 * np.sin(2 * np.pi * 55 * t) + 0.018 * np.sin(2 * np.pi * 110 * t + 1) + lp(pink(r, n), 160) * 0.05
    return [(loop(x, s, 1.0), 0.42)]


@clip
def bunker():
    r = np.random.default_rng(41)
    s = 16.0
    n = n_of(s + 1)
    t = np.arange(n) / SR
    x = bp(pink(r, n), 90, 700, 1) * 0.16 + sum(np.sin(2 * np.pi * 50 * h * t + h * 2) * a for h, a in ((2, 0.06), (3, 0.02), (4, 0.03), (8, 0.008)))
    x += bp(r.normal(0, 1, n), 1800, 4200, 1) * 0.008
    for at, f in ((2.2, 880), (2.36, 1175), (7.9, 988), (12.4, 880), (12.56, 880), (12.72, 1319)):      # consoles
        u = t_of(0.09)
        add(x, at, np.sin(2 * np.pi * f * u) * np.hanning(len(u)), 0.045)
    for at in (4.4, 9.7, 14.1):         # relays
        add(x, at, metal(r, 1900, 0.006, 0.6), 0.07)
    return [(loop(room(x, 1.2, 1800, 0.25, r)[:n], s), 0.36)]


@clip
def radio():
    """dance tune in F from a small radio: plucked guitar chords, bass, shaker, a mellow lead; 16 bars of 4/4"""
    r = np.random.default_rng(55)
    beat = 60 / 104
    bars = 16
    s = bars * 4 * beat
    x = np.zeros(n_of(s) + SR * 2)

    def hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    def pluck(m, d, bright=0.5):
        k = int(SR / hz(m))
        buf = lp(r.uniform(-1, 1, k + 200), 1500 + 5000 * bright)[200:]
        n = n_of(d)
        ex = np.concatenate([buf, np.zeros(max(n - k, 0))])[:n]
        a = np.zeros(k + 2)
        a[0], a[k], a[k + 1] = 1, -0.4975, -0.4975
        return sg.lfilter([1], a, ex) * np.minimum(1, (d - t_of(d)) / 0.05)

    def lead(m, d):
        u = t_of(d)
        ph = np.cumsum(hz(m) * (1 + 0.006 * np.sin(2 * np.pi * 5.4 * u) * np.minimum(1, u / 0.25))) / SR
        y = sum(np.sin(2 * np.pi * h * ph) * a for h, a in ((1, 1), (2, 0.55), (3, 0.35), (4, 0.18), (5, 0.10), (6, 0.05)))
        return y * np.minimum(1, u / 0.03) * np.minimum(1, (d - u) / 0.06) * (0.75 + 0.25 * np.exp(-u / 0.2))
    chords = [(53, (57, 60, 65)), (53, (57, 60, 65)), (58, (58, 62, 65)), (58, (58, 62, 65)), (48, (58, 60, 64)), (48, (58, 60, 64)), (53, (57, 60, 65)), (48, (55, 58, 64)),
              (50, (57, 62, 65)), (50, (57, 62, 65)), (58, (58, 62, 65)), (58, (58, 62, 65)), (55, (58, 62, 67)), (48, (58, 60, 64)), (53, (57, 60, 65)), (53, (57, 60, 65))]
    for b, (root, ch) in enumerate(chords):
        at = b * 4 * beat
        for q, m in ((0, root - 12), (1.5, root - 12), (2, root - 5), (3, root - 12)):
            add(x, at + q * beat, lp(pluck(m, 0.42, 0.15), 700), 1.5)
        for q in (0.5, 1.0, 1.75, 2.5, 3.0, 3.5):
            for i, m in enumerate(ch):
                add(x, at + q * beat + i * 0.007, pluck(m, 0.26, 0.6), 0.42)
        for q in np.arange(0, 4, 0.5):
            y = hp(r.normal(0, 1, n_of(0.06)), 3000) * np.exp(-t_of(0.06) / 0.016)
            add(x, at + (q + (0.04 if q % 1 else 0)) * beat, y, 0.05 + 0.05 * (q % 1 > 0))
    tune = [(0, 72, 1), (1, 69, .5), (1.5, 72, .5), (2, 74, 1), (3, 72, 1), (4.5, 69, .5), (5, 65, 1.5), (8, 74, 1), (9, 70, .5), (9.5, 74, .5), (10, 77, 1.5), (11.5, 74, .5), (12, 72, 2.5),
            (16, 70, 1), (17, 67, .5), (17.5, 70, .5), (18, 72, 1), (19, 70, 1), (20.5, 67, .5), (21, 64, 1.5), (24, 69, 1), (25, 72, .5), (25.5, 69, .5), (26, 65, 2), (28, 67, 1), (29, 70, 1), (30, 72, 1.5),
            (32, 77, 1), (33, 74, .5), (33.5, 77, .5), (34, 81, 1.5), (35.5, 77, .5), (36, 74, 2.5), (40, 82, 1), (41, 77, .5), (41.5, 74, .5), (42, 77, 1), (43, 74, 1), (44, 72, 2.5),
            (48, 74, 1), (49, 70, .5), (49.5, 74, .5), (50, 72, 1), (51, 70, 1), (52, 67, 1), (53, 64, 1), (54, 67, 1), (55, 70, .75), (56, 69, 1), (57, 67, .5), (57.5, 69, .5), (58, 65, 3)]
    for q, m, d in tune:
        add(x, q * beat, lead(m - 5 + 5, d * beat * 0.92), 0.30)
    n = n_of(s)
    x[:SR * 2] += x[n:n + SR * 2]
    x = x[:n]
    y = np.concatenate([x[-SR:], x])
    y = np.tanh(bp(y, 330, 3300, 2) * 1.6)[SR:]            # loudspeaker the size of a hand
    y += 0.006 * bp(r.normal(0, 1, n), 600, 3500)
    return [(np.append(y, y[0]), 0.4)]


# ------------------------------------------------------------ the arcade fight: made up for the game, big and easy to tell apart


def soft(x, k=1.6):
    return np.tanh(x / np.abs(x).max() * k)


@clip
def siren():
    """old hand siren on a mast: climbs, holds, falls, never quite stops; 9.6 s in a loop"""
    r = np.random.default_rng(70)
    s = 9.6
    n = n_of(s)
    u = np.arange(n) / n
    f = 300 + 230 * (0.5 - 0.5 * np.cos(2 * np.pi * u)) ** 0.7
    f *= round(f.mean() * s) / (f.mean() * s)             # whole turns: the end meets the beginning
    ph = np.cumsum(f) / SR
    x = sum(np.sin(2 * np.pi * h * ph) * a for h, a in ((1, 1.0), (2, 0.55), (3, 0.42), (4, 0.16), (5, 0.14), (6, 0.05)))
    k = round(f.mean() * 1.2 * s) / (f.mean() * s)        # second ring of holes, a third above
    x += 0.45 * sum(np.sin(2 * np.pi * h * ph * k) * a for h, a in ((1, 1.0), (2, 0.4), (3, 0.2)))
    x *= 0.55 + 0.45 * (f - f.min()) / (f.max() - f.min())
    ir = r.normal(0, 1, n_of(1.6)) * np.exp(-t_of(1.6) / 0.42)      # echo from the slopes, round the loop
    e = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(lp(ir, 1500), n), n)
    x = lp(np.concatenate([x[-SR:], x]) / x.std() + 0.55 * np.concatenate([e[-SR:], e]) / e.std(), 2600)[SR:]
    return [(np.append(x, x[0]), 0.5)]


@clip
def launch():
    """ignition cracks, then a wide roar that climbs away"""
    r = np.random.default_rng(71)
    s = 4.6
    n = n_of(s)
    t = t_of(s)
    roar = bp(pink(r, n), 45, 900) * (0.6 + 0.8 * slow(r, n, 18)) + 0.5 * bp(r.normal(0, 1, n), 900, 5200) * np.exp(-t / 1.1)
    x = roar * np.minimum(1, t / 0.09) * np.exp(-np.maximum(t - 0.5, 0) / 1.15)
    x += 1.6 * lp(r.normal(0, 1, n), 170) * np.exp(-t / 0.35) * np.minimum(1, t / 0.01) * 3
    whoosh = sg.lfilter(*sg.butter(1, 700, "highpass", fs=SR), pink(r, n)) * np.exp(-((t - 0.45) / 0.33) ** 2)
    return [(fade(soft(x + 0.9 * whoosh, 2.2), 0.003, 0.9), 0.75)]


@clip
def rocket():
    """motor of a passing rocket: tearing hiss with a deep flutter"""
    r = np.random.default_rng(72)
    s = 3.2
    n = n_of(s + 1)
    x = bp(pink(r, n), 90, 1500) * (0.55 + 0.9 * slow(r, n, 34)) + 0.35 * bp(r.normal(0, 1, n), 1500, 6500) * (0.5 + slow(r, n, 22))
    return [(loop(soft(x, 1.3), s), 0.55)]


@clip
def bang():
    """close by: crack, chest-deep thump, debris that rains down"""
    out = []
    for q in (73, 74):
        r = np.random.default_rng(q)
        s = 3.6
        n = n_of(s)
        t = t_of(s)
        f = 34 + 85 * np.exp(-t / 0.06)
        x = 2.4 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.30)
        x += 1.5 * lp(r.normal(0, 1, n), 1100) / 0.2 * np.exp(-t / 0.10) * 0.5 + 0.7 * r.normal(0, 1, n) * np.exp(-t / 0.012)
        x += 0.8 * bp(pink(r, n), 40, 520) * np.exp(-t / 0.75) * (0.6 + 0.7 * slow(r, n, 9))
        for _ in range(26):
            d = r.uniform(0.03, 0.12)
            add(x, r.uniform(0.7, 3.2), bp(r.normal(0, 1, n_of(d)), 300, r.uniform(900, 3200)) * np.exp(-t_of(d) / (d * 0.3)), r.uniform(0.05, 0.22))
        out.append((fade(soft(x, 3.0), 0.001, 0.7), 0.85))
    return out


@clip
def boom():
    """the same from far away: a deep roll that comes back from the mountain"""
    out = []
    for q in (75, 76):
        r = np.random.default_rng(q)
        s = 5.5
        n = n_of(s)
        t = t_of(s)
        x = np.zeros(n)
        for at, g in [(0, 1.0)] + [(r.uniform(0.25, 2.8), r.uniform(0.15, 0.5)) for _ in range(7)]:
            u = t_of(1.6)
            add(x, at, (np.sin(2 * np.pi * np.cumsum(30 + 32 * np.exp(-u / 0.15)) / SR) + 1.1 * lp(r.normal(0, 1, len(u)), 190) * 6) * np.minimum(1, u / 0.02) * np.exp(-u / 0.42), g)
        x += lp(pink(r, n), 150) * 0.35 * np.exp(-t / 1.7)
        out.append((fade(soft(x, 1.5), 0.004, 1.4), 0.7))
    return out


@clip
def splash():
    r = np.random.default_rng(77)
    s = 3.4
    n = n_of(s)
    t = t_of(s)
    x = 1.6 * np.sin(2 * np.pi * np.cumsum(42 + 60 * np.exp(-t / 0.07)) / SR) * np.exp(-t / 0.22)
    x += bp(r.normal(0, 1, n), 250, 5200) * (np.minimum(1, t / 0.05) * np.exp(-t / 0.35) + 0.7 * np.exp(-((t - 1.35) / 0.42) ** 2)) * 1.6
    for _ in range(160):
        d = r.uniform(0.01, 0.04)
        f = r.uniform(500, 2600)
        add(x, 0.8 + r.gamma(2.2, 0.4), np.sin(2 * np.pi * f * t_of(d)) * np.hanning(n_of(d)), r.uniform(0.03, 0.12))
    return [(fade(soft(x, 1.8), 0.002, 0.5), 0.7)]


@clip
def pop():
    """a rocket gives up: a firework without the stars"""
    r = np.random.default_rng(78)
    s = 1.5
    n = n_of(s)
    t = t_of(s)
    x = np.sin(2 * np.pi * np.cumsum(90 + 260 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.09) * 1.5 + bp(r.normal(0, 1, n), 300, 4000) * np.exp(-t / 0.06) * 1.5
    for _ in range(34):
        add(x, 0.12 + r.gamma(2, 0.16), r.normal(0, 1, 200) * np.exp(-np.arange(200) / 38), r.uniform(0.04, 0.16))
    x += bp(pink(r, n), 100, 700) * 0.18 * np.exp(-t / 0.4)
    return [(fade(soft(x, 1.8), 0.001, 0.3), 0.7)]


@clip
def flares():
    """a salvo: six soft thumps, each with a hiss"""
    r = np.random.default_rng(79)
    s = 2.6
    x = np.zeros(n_of(s))
    for i in range(6):
        u = t_of(1.2)
        y = np.sin(2 * np.pi * np.cumsum(110 + 190 * np.exp(-u / 0.025)) / SR) * np.exp(-u / 0.05) * 1.3
        y += bp(r.normal(0, 1, len(u)), 1700, 7500) * 0.55 * np.minimum(1, u / 0.03) * np.exp(-u / 0.38) * (0.6 + 0.6 * slow(r, len(u), 25))
        add(x, 0.18 * i, y, 0.9 - 0.07 * i)
    return [(fade(soft(x, 1.4), 0.001, 0.4), 0.55)]


@clip
def missile():
    """the jet's own: a clack of the rail and a hiss that is gone in two seconds"""
    r = np.random.default_rng(80)
    s = 2.8
    n = n_of(s)
    t = t_of(s)
    x = 0.4 * np.pad(metal(r, 420, 0.05, 0.7), (0, n))[:n]
    env = np.minimum(1, np.maximum(t - 0.07, 0) / 0.05) * np.exp(-np.maximum(t - 0.25, 0) / 0.55)
    x += (bp(pink(r, n), 120, 2600) * 1.1 + bp(r.normal(0, 1, n), 1500, 7000) * 0.5 * np.exp(-t / 0.6)) * env * (0.7 + 0.5 * slow(r, n, 30))
    return [(fade(soft(x, 1.6), 0.001, 0.5), 0.65)]


@clip
def cannon():
    """a fast burr, 25 beats a second; loop"""
    r = np.random.default_rng(81)
    s = 1.6
    n = n_of(s)
    x = np.zeros(n + SR)
    for i in range(int(s * 25)):
        u = t_of(0.09)
        y = np.sin(2 * np.pi * np.cumsum(75 + 130 * np.exp(-u / 0.012)) / SR) * np.exp(-u / 0.022) * 1.4 + bp(r.normal(0, 1, len(u)), 250, 3600) * np.exp(-u / 0.013) * 0.9
        add(x, i / 25 + r.uniform(0, 0.0015), y, r.uniform(0.85, 1.0))
    x[:SR] += x[n:n + SR]
    x = soft(x[:n], 1.8)
    return [(np.append(x, x[0]), 0.6)]


@clip
def hit():
    """something struck the aircraft: a dull blow, sheet metal, rattling"""
    out = []
    for q in (82, 83):
        r = np.random.default_rng(q)
        s = 1.9
        n = n_of(s)
        t = t_of(s)
        x = 2.2 * np.sin(2 * np.pi * np.cumsum(38 + 90 * np.exp(-t / 0.04)) / SR) * np.exp(-t / 0.20) + lp(r.normal(0, 1, n), 1600) * 2.2 * np.exp(-t / 0.05)
        x += np.pad(metal(r, 210, 0.22, 0.9), (0, n))[:n] * 0.6
        for _ in range(16):
            add(x, 0.15 + r.gamma(2, 0.17), metal(r, r.uniform(500, 1600), 0.03, 0.7), r.uniform(0.04, 0.16))
        out.append((fade(soft(x, 2.2), 0.001, 0.4), 0.75))
    return out


def beep(f, d, soft_=0.012, h=((1, 1.0), (2, 0.22), (3, 0.10))):
    u = t_of(d)
    return sum(np.sin(2 * np.pi * f * k * u) * a for k, a in h) * np.minimum(1, u / soft_) * np.minimum(1, (d - u) / soft_)


@clip
def seen():
    """first step: two quiet round notes, falling"""
    x = np.zeros(n_of(0.62))
    add(x, 0.0, beep(784, 0.16, 0.03) * np.exp(-t_of(0.16) / 0.2))
    add(x, 0.20, beep(587, 0.34, 0.03) * np.exp(-t_of(0.34) / 0.14))
    return [(x, 0.34)]


@clip
def aimed():
    """second step: one firm note, repeated by the player's aircraft"""
    x = np.zeros(n_of(0.30))
    add(x, 0.0, beep(988, 0.13))
    add(x, 0.15, beep(988, 0.10) * 0.6)
    return [(x, 0.36)]


@clip
def incoming():
    """third step: two notes that alternate, comes faster the nearer the rocket is"""
    x = np.zeros(n_of(0.26))
    add(x, 0.0, beep(1245, 0.105, 0.006))
    add(x, 0.12, beep(1661, 0.115, 0.006))
    return [(x, 0.40)]


def main():
    import compress_audio as ca
    total = 0
    for name in sys.argv[1:] or CLIPS:
        for i, (x, peak) in enumerate(CLIPS[name]()):
            x = x - x.mean()
            x = x / np.abs(x).max() * peak
            f = f"fort_{name}_{i + 1}"
            p = os.path.join(WAV, f + ".wav")
            with wave.open(p, "wb") as w:
                w.setparams((1, 2, SR, 0, "NONE", ""))
                w.writeframes((x * 32767).astype("<i2").tobytes())
            nb, packed = ca.encode((x * 32767).astype(np.int32))
            dst = os.path.join(ca.DIR, f + ".ssad")
            with open(dst, "wb") as w:
                w.write(struct.pack("<4sIIIII", b"SSAD", 1, len(x), SR, ca.B, nb) + packed.tobytes())
            total += os.path.getsize(dst)
            back = ca.decode(packed.tobytes(), len(x)) / 32767.0
            snr = 20 * np.log10(x.std() / max((back - x).std(), 1e-9))
            print(f"{f:20s} {len(x) / SR:5.1f} s  peak {np.abs(x).max():.2f}  rms {20 * np.log10(x.std()):6.1f} dBFS  noise {-snr:.0f} dB")
    print("bytes", total)


if __name__ == "__main__":
    main()

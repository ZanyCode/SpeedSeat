"""Sounds of the arcade fight on foot on Isla Tormenta (Tools/dev/FOOT.md), all synthesised here (own work, no recordings): clips
fort_foot_<name>_<n>, written the same way as those of make_fort_audio.py.

    python Tools/make_foot_audio.py [--wav <folder>] [name ...]      --wav: only wave files into that folder, to listen to

The layers of a hit are separate clips that FootSound.cpp plays together in the frame of the shot: tick (every hit), ding (head),
thump (knock-out), chord (last of a wave), grunt (the enemy). Every one starts at its loudest sample: nothing may come late.
"""
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("FOOT_TOOLS", HERE))
import make_fort_audio as fa
from make_fort_audio import SR, add, bp, fade, hp, lp, metal, modes, n_of, room, soft, t_of, voice

CLIPS = {}


def clip(fn):
    CLIPS["foot_" + fn.__name__] = fn
    return fn


def end(x, b=0.05):
    """fade out only: the attack stays as hard as it is"""
    return fade(np.concatenate([np.zeros(4), x]), 0.0001, b)


def noise(r, s, tau):
    return r.normal(0, 1, n_of(s)) * np.exp(-t_of(s) / tau)


def sweep(s, f0, f1, tau, amp):
    t = t_of(s)
    return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t / tau)) / SR) * np.exp(-t / amp)


# ------------------------------------------------------------ the hit

@clip
def tick():
    """dry, short, bright: wood block and a click; the game raises its pitch with the combo"""
    out = []
    for k in range(4):
        r = np.random.default_rng(1000 + k)
        f = 1750 * r.uniform(0.97, 1.03)
        x = modes([f, f * 1.51, f * 2.74], [0.016, 0.010, 0.006], [1, 0.6, 0.45], 0.12) + hp(noise(r, 0.12, 0.0022), 2500) * 0.9
        x += sweep(0.12, 420, 190, 0.008, 0.018) * 0.7                       # a little body below
        out.append((end(soft(x, 1.8), 0.03), 0.72))
    return out


@clip
def ding():
    """helmet: a clear bell"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1020 + k)
        f = 2093 * [1.0, 1.0, 1.005][k]
        x = modes([f, f * 1.003, f * 2.0, f * 2.76, f * 5.4], [0.30, 0.34, 0.16, 0.10, 0.03], [1, 0.5, 0.35, 0.4, 0.25], 0.9) + np.pad(hp(noise(r, 0.02, 0.002), 3000), (0, n_of(0.9) - n_of(0.02))) * 0.8
        out.append((end(x, 0.3), 0.62))
    return out


@clip
def thump():
    """knock-out: deep and soft, felt more than heard"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1040 + k)
        x = 1.5 * sweep(0.7, 190, 46, 0.030, 0.17) + lp(noise(r, 0.7, 0.03), 500) * 1.6 + sweep(0.7, 330, 95, 0.02, 0.05) * 0.6
        out.append((end(soft(x, 1.9), 0.3), 0.85))
    return out


def brass(f, s, tau):
    t = t_of(s)
    bright = 0.35 + 0.65 * np.exp(-t / 0.25)
    x = sum(np.sin(2 * np.pi * f * h * (1 + 0.0015 * np.sin(2 * np.pi * 5.2 * t + h)) * t) * bright ** (0.45 * h) / h ** 0.7 for h in range(1, 13))
    return x * np.minimum(1, t / 0.018) * np.exp(-t / tau)


@clip
def chord():
    """the last of a wave: two short brass notes and a long one"""
    r = np.random.default_rng(1060)
    x = np.zeros(n_of(1.9))
    for at, notes, s, tau in ((0.0, (196, 294, 392), 0.16, 0.15), (0.15, (220, 330, 440), 0.16, 0.15), (0.30, (262, 392, 523, 659), 1.5, 0.55)):
        for f in notes:
            add(x, at, fade(brass(f, s, tau), 0.0001, 0.04), 1 / len(notes))
    return [(end(room(x, 0.9, 3500, 0.18, r), 0.4), 0.62)]


@clip
def grunt():
    """surprised, comical: Uff! Oh! Aua!"""
    plans = [[("u", 0.13, 1, 1.25, "k"), ("@", 0.08, 0.4, 0.8)], [("o", 0.17, 1, 1.35), ("u", 0.09, 0.4, 0.95)], [("a", 0.14, 1, 1.3), ("u", 0.09, 0.8, 1.15), ("a", 0.13, 0.7, 0.9)],
             [("e", 0.12, 1, 1.4, "k"), ("@", 0.10, 0.5, 0.9)], [("a", 0.19, 1, 1.45, "k"), ("@", 0.07, 0.3, 0.9)], [("o", 0.12, 1, 1.2, "k"), ("o", 0.14, 0.7, 0.85)]]
    out = []
    for k, p in enumerate(plans):
        r = np.random.default_rng(1080 + k)
        out.append((end(hp(voice(r, p, r.uniform(125, 185), r.uniform(0.95, 1.06), 1.0), 130), 0.05), 0.6))
    return out


@clip
def tumble():
    """who is knocked out: a long falling "Ooooh" and the bump"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1100 + k)
        v = voice(r, [("a" if k == 1 else "o", 0.16, 1, 1.5, "k"), ("o", 0.18, 0.9, 1.25), ("u", 0.24, 0.6, 0.9), ("u", 0.12, 0.3, 0.7)], r.uniform(130, 180), 1.0, 1.0)
        x = np.zeros(n_of(1.2))
        add(x, 0, v / np.abs(v).max())
        add(x, 0.62, soft(sweep(0.3, 150, 60, 0.02, 0.06) + lp(noise(r, 0.3, 0.03), 900), 1.5), 0.8)
        out.append((end(hp(x, 60), 0.2), 0.6))
    return out


@clip
def stars():
    """small bells that circle round the head"""
    r = np.random.default_rng(1120)
    x = np.zeros(n_of(1.6))
    for i in range(9):
        f = [1568, 1976, 2349, 2637, 3136][int(r.integers(0, 5))]
        add(x, 0.02 + i * 0.13 + r.uniform(0, 0.03), modes([f, f * 2.7], [0.12, 0.05], [1, 0.3], 0.4), 0.8 - 0.06 * i)
    return [(end(x, 0.3), 0.35)]


# ------------------------------------------------------------ weapons

@clip
def rifle():
    """Knatterbuechse: a dry pop with a mechanical snap, not tiring at ten a second"""
    out = []
    for k in range(5):
        r = np.random.default_rng(1200 + k)
        x = sweep(0.22, 320 * r.uniform(0.95, 1.05), 85, 0.012, 0.035) * 1.5 + bp(noise(r, 0.22, 0.012), 500, 5200) * 1.3 + lp(noise(r, 0.22, 0.045), 1500) * 0.5
        add(x, 0.030, metal(r, 1500, 0.006, 0.7), 0.10)
        out.append((end(soft(x, 2.2), 0.08), 0.62))
    return out


@clip
def blunder():
    """Donnerbuechse: a huge round boom with a tail"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1220 + k)
        x = sweep(0.9, 210, 42, 0.035, 0.19) * 2.2 + lp(noise(r, 0.9, 0.09), 2400) * 1.7 + hp(noise(r, 0.9, 0.012), 1500) * 0.9
        out.append((end(room(soft(x, 2.4), 0.8, 1500, 0.22, r), 0.5), 0.88))
    return out


@clip
def enemy():
    """their slow balls: a hollow "pok", easy to tell from one's own shots"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1240 + k)
        x = sweep(0.2, 760 * r.uniform(0.95, 1.05), 310, 0.03, 0.045) * 1.3 + bp(noise(r, 0.2, 0.012), 900, 3000) * 0.4
        out.append((end(x, 0.08), 0.6))
    return out


@clip
def coco():
    """Knallkokosnuss"""
    out = []
    for k in range(2):
        r = np.random.default_rng(1260 + k)
        x = sweep(1.3, 170, 38, 0.05, 0.28) * 2.2 + lp(noise(r, 1.3, 0.14), 1800) * 2.0 + hp(noise(r, 1.3, 0.02), 1200)
        for _ in range(14):                                                  # pieces of shell come down
            add(x, 0.25 + r.gamma(2, 0.16), modes([r.uniform(600, 1500)], [0.012], [1], 0.06), r.uniform(0.1, 0.3))
        out.append((end(room(soft(x, 2.4), 1.0, 1300, 0.2, r), 0.6), 0.92))
    return out


@clip
def bounce():
    out = []
    for k in range(3):
        r = np.random.default_rng(1280 + k)
        f = r.uniform(520, 640)
        out.append((end(modes([f, f * 1.62, f * 2.5], [0.035, 0.02, 0.01], [1, 0.6, 0.3], 0.2) + bp(noise(r, 0.2, 0.004), 700, 3000) * 0.5, 0.05), 0.5))
    return out


@clip
def clank():
    """the helmet that was knocked off falls on the ground: thin steel, dull inside"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1340 + k)
        f = r.uniform(880, 1060)
        x = modes([f, f * 1.47, f * 2.09, f * 3.31], [0.075, 0.05, 0.035, 0.012], [1, 0.7, 0.5, 0.3], 0.4) + bp(noise(r, 0.4, 0.005), 900, 6000) * 0.6
        out.append((end(soft(x, 1.5), 0.1), 0.55))
    return out


@clip
def throw():
    r = np.random.default_rng(1290)
    t = t_of(0.28)
    return [(fade(bp(r.normal(0, 1, len(t)), 500, 2200) * np.sin(np.pi * t / 0.28) ** 3, 0.01, 0.05), 0.35)]


def clicks(r, s, at):
    x = np.zeros(n_of(s))
    for t, f, g in at:
        add(x, t, metal(r, f, 0.010, 0.75), g)
        add(x, t, lp(noise(r, 0.05, 0.008), 1200), g * 0.8)
    return lp(x, 4500)          # not hissing


@clip
def reload():
    """1.4 s: magazine out, magazine in, bolt"""
    r = np.random.default_rng(1300)
    return [(end(clicks(r, 1.4, ((0.10, 900, 0.7), (0.70, 620, 1.0), (1.08, 1250, 0.7), (1.20, 1000, 0.9))), 0.1), 0.45)]


@clip
def load():
    """2.0 s: six balls rattle into the funnel, the hammer"""
    r = np.random.default_rng(1310)
    return [(end(clicks(r, 2.0, tuple((0.25 + i * 0.19, 700 + 45 * i, 0.7) for i in range(6)) + ((1.72, 480, 1.1),)), 0.1), 0.45)]


@clip
def dry():
    r = np.random.default_rng(1320)
    return [(end(clicks(r, 0.12, ((0.0, 1700, 1.0),)), 0.04), 0.35)]


@clip
def switch():
    r = np.random.default_rng(1330)
    return [(end(clicks(r, 0.35, ((0.02, 800, 0.6), (0.22, 1100, 0.9))), 0.06), 0.38)]


# ------------------------------------------------------------ misses, by material: duller and quieter than any hit

def miss(name, seed, lo, hi, tau, ring=None):
    def make():
        out = []
        for k in range(3):
            r = np.random.default_rng(seed + k)
            x = bp(noise(r, 0.3, tau), lo, hi) + lp(noise(r, 0.3, tau * 0.6), 400) * 0.6
            if ring:
                x += modes([q * r.uniform(0.9, 1.1) for q in ring], [0.05, 0.03, 0.02], [0.5, 0.35, 0.2], 0.3)
            out.append((end(x, 0.1), 0.38))
        return out
    make.__name__ = name
    return clip(make)


miss("sand", 1400, 250, 1800, 0.030)
miss("grass", 1410, 600, 3000, 0.022)
miss("stone", 1420, 900, 5000, 0.010, (1900, 3100, 4600))
miss("wood", 1430, 300, 2200, 0.010, (410, 690, 1130))
miss("metal", 1440, 1200, 6000, 0.008, (830, 1970, 3340))
miss("water", 1450, 400, 2600, 0.060)


# ------------------------------------------------------------ the player

@clip
def hurt():
    """struck by a ball: a rubbery slap"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1500 + k)
        out.append((end(soft(sweep(0.4, 260, 75, 0.03, 0.08) * 1.6 + bp(noise(r, 0.4, 0.02), 300, 1800), 1.8), 0.12), 0.7))
    return out


@clip
def whiz():
    """a ball goes past the ear"""
    out = []
    for k in range(3):
        r = np.random.default_rng(1520 + k)
        t = t_of(0.4)
        f = 900 - 420 * np.tanh((t - 0.17) / 0.05)
        x = (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5 + bp(r.normal(0, 1, len(t)), 700, 2500) * 0.6) * np.exp(-((t - 0.17) / 0.07) ** 2)
        out.append((fade(x, 0.01, 0.05), 0.45))
    return out


@clip
def down():
    """a slide whistle downwards, and lying down softly"""
    r = np.random.default_rng(1540)
    t = t_of(1.5)
    f = 1050 * (330 / 1050) ** np.minimum(t / 0.9, 1) * (1 + 0.012 * np.sin(2 * np.pi * 7 * t))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t / 0.02) * (t < 0.9) * np.minimum(1, np.maximum(0.9 - t, 0) / 0.05) * 0.5
    add(x, 0.95, sweep(0.5, 120, 45, 0.04, 0.12) + lp(noise(r, 0.5, 0.05), 600) * 0.8)
    return [(end(x, 0.2), 0.6)]


@clip
def shout():
    """made-up cheerful language"""
    out = []
    for k in range(6):
        r = np.random.default_rng(1560 + k)
        v = "aeoiu"
        p = [(v[r.integers(0, 5)], r.uniform(0.09, 0.16), 1, 1.15 + 0.12 * i + r.uniform(-0.05, 0.05), "ksk"[r.integers(0, 3)]) for i in range(int(r.integers(2, 4)))]
        p.append(("ao"[k % 2], r.uniform(0.22, 0.36), 1, 1.55, "k"))
        out.append((fade(hp(room(voice(r, p, r.uniform(125, 175), r.uniform(0.95, 1.06), 1.0), 0.4, 2600, 0.10, r), 140), 0.004, 0.2), 0.6))
    return out


def main():
    args = sys.argv[1:]
    if args[:1] != ["--wav"]:
        fa.CLIPS = CLIPS
        sys.argv = sys.argv[:1] + args
        return fa.main()
    os.makedirs(args[1], exist_ok=True)
    for name in args[2:] or CLIPS:
        for i, (x, peak) in enumerate(CLIPS[name]()):
            x = x - x.mean()
            x = x / np.abs(x).max() * peak
            with wave.open(os.path.join(args[1], f"fort_{name}_{i + 1}.wav"), "wb") as w:
                w.setparams((1, 2, SR, 0, "NONE", ""))
                w.writeframes((x * 32767).astype("<i2").tobytes())
            f = np.abs(np.fft.rfft(x)) ** 2
            q = np.fft.rfftfreq(len(x), 1 / SR)
            loud = np.sqrt(np.convolve(x ** 2, np.ones(n_of(0.02)) / n_of(0.02), "valid").max())
            print(f"{name:14s}{i + 1}  {len(x) / SR:4.2f} s  peak at {np.abs(x).argmax() / SR * 1000:6.1f} ms  loudest 20 ms {20 * np.log10(loud):6.1f} dB  middle of the spectrum {(f * q).sum() / f.sum():5.0f} Hz")


if __name__ == "__main__":
    main()

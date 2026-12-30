"""Flames of the camp fire of Isla Tormenta: burning gas in a flat fluid simulation (own work, no outside pictures). 32 pictures in a loop, 8 x 4 cells of 256 x 512.

    python Tools/sim_fort_fire.py        -> Tools/out/fort_fx/T_FortFire.png (red: how hot), fire.jpg to look at

Fuel leaves the logs in six places, burns off at a steady rate while it rises (its age decides how hot it looks, which gives the sharp torn tips),
heat drives it upwards, whirls are kept alive (vorticity confinement), cold air is drawn in between the tongues.
"""
import os

import numpy as np
from PIL import Image
from scipy import ndimage as nd

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "fort_fx")
W, H, CW, CH = 240, 320, 128, 256          # with room at the sides and above; the pictures are twice as fine
PER_M, DT, SUB, N, FADE = 128.0, 1 / 96, 4, 32, 10
r = np.random.default_rng(2026)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)      # y upwards
kx, ky = np.meshgrid(2 * np.pi * np.fft.rfftfreq(W), 2 * np.pi * np.fft.fftfreq(H))
K2 = kx ** 2 + ky ** 2
K2[0, 0] = 1
fuel, heat, u, v = (np.zeros((H, W), np.float32) for _ in range(4))
SRC = [(-0.31, 0.06, 0.8), (-0.18, 0.085, 1.05), (-0.04, 0.11, 1.3), (0.10, 0.10, 1.15), (0.22, 0.08, 0.95), (0.33, 0.05, 0.75)]      # m from the middle, half width, strength
ph = r.uniform(0, 6.28, (len(SRC), 4))


def back(f, px, py, mode="constant"):
    return nd.map_coordinates(f, (py, px), order=1, mode=mode)


def advect(f, px, py, qx, qy):
    """with correction (MacCormack), or the tongues blur"""
    a = back(f, px, py)
    b = back(a, qx, qy)
    c = a + 0.5 * (f - b)
    lo, hi = nd.minimum_filter(f, 3), nd.maximum_filter(f, 3)
    return np.clip(c, back(lo, px, py), back(hi, px, py)).astype(np.float32)


def step(t):
    global fuel, heat, u, v
    base = np.zeros_like(fuel)
    for i, (x, w, s) in enumerate(SRC):
        p = ph[i]
        on = s * (0.72 + 0.30 * np.sin(6.1 * t + p[0]) + 0.22 * np.sin(13.7 * t + p[1]))
        cx = W / 2 + PER_M * (x + 0.03 * np.sin(4.3 * t + p[2]))
        ww = PER_M * w * (0.8 + 0.25 * np.sin(8.9 * t + p[3]))
        cy = 13 + 12 * max(0, 1 - abs(x) / 0.3)           # the logs lean together in the middle
        base = np.maximum(base, np.clip(on, 0, 1.4) * np.exp(-((xx - cx) / ww) ** 2 * 1.4 - ((yy - cy) / 5) ** 2))
    fuel = np.maximum(fuel, np.clip(base * 1.25, 0, 1))
    heat = np.maximum(heat, np.clip(base * 1.25, 0, 1))
    u += (r.standard_normal((H // 16, W // 16)).repeat(16, 0).repeat(16, 1) * 13 * DT * 14 * (heat > 0.05)).astype(np.float32)
    v += 11.0 * PER_M * heat * DT                        # lift
    draft = 1.5 * PER_M * np.exp(-((xx - W / 2) / (0.42 * PER_M)) ** 2) * np.clip(yy / 40, 0, 1)
    v += (draft - v) * np.clip(draft / PER_M, 0, 1) * DT * 5.0      # the draught of the whole fire draws the tongues out and holds them together
    u -= u * DT * 5.0 + (xx - W / 2) * 1.1 * DT * np.clip(yy / 160, 0, 1) * 6
    # whirls
    om = np.gradient(v, axis=1) - np.gradient(u, axis=0)
    gx, gy = np.gradient(np.abs(om), axis=1), np.gradient(np.abs(om), axis=0)
    n = np.sqrt(gx ** 2 + gy ** 2) + 1e-3
    e = 4.0
    u += DT * e * (gy / n) * om * 1.0
    v -= DT * e * (gx / n) * om * 1.0
    # hot gas needs room, then no compression
    Uh, Vh, D = np.fft.rfft2(u), np.fft.rfft2(v), np.fft.rfft2(base * 9.0)
    div = 1j * kx * Uh + 1j * ky * Vh - D
    P = -div / K2
    u, v = np.fft.irfft2(Uh - 1j * kx * P * 1.0, (H, W)).astype(np.float32), np.fft.irfft2(Vh - 1j * ky * P * 1.0, (H, W)).astype(np.float32)
    rim = np.clip(np.minimum(np.minimum(xx, W - 1 - xx) / 30, np.minimum(yy / 12, (H - 1 - yy) / 60)), 0, 1)
    u *= rim * 0.995
    v *= rim * 0.995
    hx, hy = xx - 0.5 * DT * u, yy - 0.5 * DT * v
    mu, mv = back(u, hx, hy), back(v, hx, hy)
    px, py, qx, qy = xx - DT * mu, yy - DT * mv, xx + DT * mu, yy + DT * mv
    fuel, heat, u, v = (advect(f, px, py, qx, qy) for f in (fuel, heat, u, v))
    fuel = np.clip(fuel - DT * 1.75, 0, 1)
    heat = heat * (1 - DT * 1.5)


for i in range(300):
    step(i * DT)
pics = []
for i in range((N + FADE) * SUB):
    if i % SUB == 0:
        f = nd.zoom(fuel[4:4 + CH, (W - CW) // 2:(W + CW) // 2], 2, order=3)
        h = np.clip((f - 0.02) / 0.80, 0, 1)
        foot = 2 * (13 - 4 + 12 * np.clip(1 - np.abs(np.arange(2 * CW) / CW - 1) / 0.6, 0, 1))
        h = h * np.clip((np.arange(2 * CH)[:, None] - foot[None, :] + 4) / 16, 0, 1)      # the logs hide where it starts
        q = np.abs(np.arange(2 * CW) - CW + 0.5) / CW
        h = h * np.clip((1 - q) / 0.12, 0, 1)[None, :] * np.clip((2 * CH - np.arange(2 * CH)) / 40, 0, 1)[:, None]
        pics.append(nd.gaussian_filter(h, 0.6)[::-1])
    step((300 + i) * DT)
CW, CH = CW * 2, CH * 2
sheet = np.zeros((CH * 4, CW * 8))
for i in range(N):
    p = pics[i]
    if i < FADE:                                          # the end runs into the beginning
        k = (i + 0.5) / FADE
        p = p * k + pics[N + i] * (1 - k)
    sheet[i // 8 * CH:(i // 8 + 1) * CH, i % 8 * CW:(i % 8 + 1) * CW] = p
g = np.clip(sheet, 0, 1)
Image.fromarray((g * 255).astype(np.uint8)).convert("RGB").save(os.path.join(OUT, "T_FortFire.png"))
c = np.stack([g * 1.0 + g ** 2 * 1.6, g * 0.17 + g ** 2.2 * 0.75 + g ** 5 * 0.5, g * 0.016 + g ** 3 * 0.12 + g ** 6 * 0.4], -1) * 1.1
c = 1 - np.exp(-c * 1.6)
Image.fromarray((np.clip(c, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).resize((1536, 1536)).save(os.path.join(OUT, "fire.jpg"), quality=90)
print("fire", g.max(), g.mean())

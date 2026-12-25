"""python Tools/detone_insects.py in.wav out.wav  -- removes persistent narrow-band insect tones (cicadas, katydids, crickets) 2-12 kHz.
A bin is lowered to its spectral neighbourhood (+3 dB) only where it stands out as a narrow peak AND does so in more
than 8 % of the surrounding 10 s (4 passes); short calls (birds, frogs, voices) are left alone. mono 16-bit wav in/out."""
import sys, wave
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as sw
def rd(p):
    with wave.open(p, "rb") as w:
        r = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
    return r, x
def wr(p, r, x):
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(r)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
def movavg(a, k, axis):
    c = np.cumsum(np.pad(a, [(k + 1, k) if i == axis else (0, 0) for i in range(a.ndim)], mode="edge"), axis=axis, dtype=np.float64)
    hi = np.take(c, np.arange(2 * k + 1, c.shape[axis]), axis=axis); lo = np.take(c, np.arange(0, c.shape[axis] - 2 * k - 1), axis=axis)
    return ((hi - lo) / (2 * k + 1)).astype(np.float32)
def main(src, dst, persist=0.08, thr=5.0, passes=4):
    """persist/thr/passes: values that make audio_check.py pass the tropical recordings (Werkstatt B, 2026-11-30)."""
    r, x = rd(src)
    N, H = 4096, 1024
    win = np.hanning(N + 1)[:-1].astype(np.float32)
    pad = np.concatenate([np.zeros(N, np.float32), x, np.zeros(N, np.float32)])
    nf = 1 + (len(pad) - N) // H
    f = np.fft.rfftfreq(N, 1 / r)
    sel = np.nonzero((f >= 1800) & (f <= min(12500, r * 0.45)))[0]
    lo, hi = sel[0], sel[-1] + 1
    S = np.empty((nf, N // 2 + 1), np.complex64)
    for i in range(0, nf, 2000):
        j = min(nf, i + 2000)
        idx = np.arange(N)[None, :] + H * np.arange(i, j)[:, None]
        S[i:j] = np.fft.rfft(pad[idx] * win, axis=1)
    for _ in range(passes):
        mag = np.abs(S[:, lo - 30:hi + 30]) + 1e-9
        db = 20 * np.log10(mag)
        # neighbourhood level: median of 11 bins spread over +-25 bins
        offs = np.arange(-25, 26, 5)
        stack = np.stack([np.roll(db, o, axis=1) for o in offs], 0)
        neigh = np.median(stack, axis=0); del stack
        peak = (db - neigh) > thr
        pk = movavg(movavg(peak.astype(np.float32), 4, 1), int(5 * r / H), 0)   # +-4 bins, +-5 s
        cut = (pk > persist) & ((db - neigh) > 3)
        g_db = np.where(cut, -(db - neigh - 3), 0).astype(np.float32)
        g_db = movavg(g_db, 2, 0)                                               # smooth over +-2 frames
        g = (10 ** (g_db / 20)).astype(np.float32)
        S[:, lo:hi] *= g[:, 30:-30]
    y = np.zeros(len(pad), np.float32); wsum = np.zeros(len(pad), np.float32)
    for i in range(0, nf, 2000):
        j = min(nf, i + 2000)
        fr = np.fft.irfft(S[i:j], n=N, axis=1).astype(np.float32) * win
        for k in range(j - i):
            s = H * (i + k); y[s:s + N] += fr[k]; wsum[s:s + N] += win * win
    y = y / np.maximum(wsum, 1e-3)
    wr(dst, r, y[N:N + len(x)])
if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

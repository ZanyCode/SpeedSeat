"""python Tools/deband_insects.py in.wav out.wav  -- turns down insect choruses that sound like one steady broad tone.

detone_insects.py removes narrow tones; a chorus of cicadas or crickets is a band 200-600 Hz wide and stays. This step
uses the measure of audio_check.py ("Insekten-Band"): every 1/6-octave band from 1.4 to 11.5 kHz against the median of
its neighbours (+-0.75 octaves, without the bands directly beside it). Only where a band stays more than LIMIT dB above
them for most of 10 s it is lowered towards LIMIT dB (level over 1 s, gain over 2.5 s, at most MAX_CUT dB). Short calls (birds, frogs, voices) pass.
Mono 16-bit wav in and out."""
import sys

import numpy as np

from detone_insects import movavg, rd, wr

LIMIT = 5.0
MAX_CUT = 20.0      # dB in total per band


def main(src, dst, passes=5):
    r, x = rd(src)
    n, hop = 4096, 1024
    win = np.hanning(n + 1)[:-1].astype(np.float32)
    pad = np.concatenate([np.zeros(n, np.float32), x, np.zeros(n, np.float32)])
    nf = 1 + (len(pad) - n) // hop
    f = np.fft.rfftfreq(n, 1 / r)
    spec = np.empty((nf, n // 2 + 1), np.complex64)
    for i in range(0, nf, 2000):
        j = min(nf, i + 2000)
        idx = np.arange(n)[None, :] + hop * np.arange(i, j)[:, None]
        spec[i:j] = np.fft.rfft(pad[idx] * win, axis=1)

    edges = 400 * 2 ** (np.arange(0, np.log2(min(16000, r / 2 - 1) / 400) * 6 + 1) / 6)
    cen = np.sqrt(edges[:-1] * edges[1:])
    bins = [np.nonzero((f >= a) & (f < b))[0] for a, b in zip(edges[:-1], edges[1:])]
    logf = np.log2(np.maximum(f, 1.0))
    half_s, half_10s = int(0.5 * r / hop), int(5 * r / hop)
    total = np.zeros((nf, len(cen)), np.float32)
    for _ in range(passes):
        power = np.stack([(np.abs(spec[:, b]) ** 2).mean(1) for b in bins], 1) + 1e-12
        level = 10 * np.log10(movavg(power, half_s, 0) + 1e-12)
        cut = np.zeros_like(level)
        for k, c in enumerate(cen):
            if not 1400 <= c <= 11500:
                continue
            nb = [q for q in range(max(0, k - 5), min(len(cen), k + 6)) if abs(q - k) > 1]
            over = level[:, k] - np.median(level[:, nb], axis=1)
            steady = movavg((over > LIMIT).astype(np.float32)[:, None], half_10s, 0)[:, 0] > 0.5
            cut[:, k] = np.where(steady, np.maximum(over - LIMIT, 0), 0)
        if cut.max() < 0.3:
            break
        cut = movavg(cut, int(1.25 * r / hop), 0)          # about 2.5 s: 1 s could be heard pumping (audio critic R6)
        cut = np.minimum(cut, np.maximum(MAX_CUT - total, 0))
        total += cut
        for i in range(0, nf, 2000):
            j = min(nf, i + 2000)
            # smooth bell between the band centres
            pos = np.clip(np.interp(logf, np.log2(cen), np.arange(len(cen))), 0, len(cen) - 1)
            lo = np.floor(pos).astype(int)
            hi = np.minimum(lo + 1, len(cen) - 1)
            w = (pos - lo).astype(np.float32)
            g = cut[i:j][:, lo] * (1 - w) + cut[i:j][:, hi] * w
            spec[i:j] *= 10 ** (-g / 20)

    y = np.zeros(len(pad), np.float32)
    wsum = np.zeros(len(pad), np.float32)
    for i in range(0, nf, 2000):
        j = min(nf, i + 2000)
        fr = np.fft.irfft(spec[i:j], n=n, axis=1).astype(np.float32) * win
        for k in range(j - i):
            s = hop * (i + k)
            y[s:s + n] += fr[k]
            wsum[s:s + n] += win * win
    y /= np.maximum(wsum, 1e-3)
    wr(dst, r, y[n:n + len(x)])
    med = np.median(total, axis=0)
    k = int(med.argmax())
    return float(cen[k]), float(med[k])                    # band with the strongest cut and its median cut in dB


if __name__ == "__main__":
    print("strongest median cut: %.0f Hz, %.1f dB" % main(sys.argv[1], sys.argv[2]))

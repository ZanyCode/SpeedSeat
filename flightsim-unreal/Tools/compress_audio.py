"""Compresses the field recordings for the game: Tools/out/audio/<clip>.wav -> Content/Data/audio/<clip>.ssad (IMA ADPCM, 4:1).

The game memory-maps the recordings and reads them at any position (crossfaded sections, several voices on one clip),
so the format must allow random access: fixed-size blocks that each start from a stored sample and step index.
FlightAudio.cpp (FClip) decodes a block on demand. The WAVs stay the source (prepare_audio.py, audio_check.py); a
package only needs the .ssad files.

File layout (little endian):
    "SSAD"  uint32 version (1)  uint32 samples  uint32 sample rate  uint32 samples per block (B)  uint32 blocks
    blocks: int16 first sample, uint8 step index, uint8 0, (B - 1) / 2 bytes of 4-bit codes (low nibble first)

    python Tools/compress_audio.py            all clips that are new or changed
    python Tools/compress_audio.py --check    decode again and print the signal-to-noise ratio per clip
"""
import os
import struct
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WAV = os.path.join(HERE, "out", "audio")
DIR = os.path.join(HERE, "..", "Content", "Data", "audio")
B = 2049                                   # samples per block: 1 stored + 2048 coded = 1028 bytes
STEPS = np.array([7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
                  107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
                  876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428,
                  4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350,
                  22385, 24623, 27086, 29794, 32767], np.int32)
INDEX = np.array([-1, -1, -1, -1, 2, 4, 6, 8], np.int32)


def read_wav(path):
    with wave.open(path) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, path
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.int32), w.getframerate()


ORDER, GAMMA = 10, float(os.environ.get("SSAD_GAMMA", "0.85"))


def lpc(blocks, p):
    """LPC coefficients a_1..a_p per row (signal ~ 1 / (1 + sum a_k z^-k)), Levinson-Durbin over all rows at once."""
    w = blocks * np.hanning(blocks.shape[1])
    r = np.stack([(w[:, :w.shape[1] - k] * w[:, k:]).sum(axis=1) for k in range(p + 1)], axis=1)
    r[:, 0] = r[:, 0] * 1.0001 + 1e-3                     # a little white noise: stable on silence
    a = np.zeros((len(r), p))
    err = r[:, 0].copy()
    for i in range(p):
        k = -(r[:, i + 1] + (a[:, :i] * r[:, i:0:-1]).sum(axis=1)) / err
        a[:, :i] = a[:, :i] + k[:, None] * a[:, :i][:, ::-1]
        a[:, i] = k
        err = err * (1 - k * k)
    return a


def encode(x):
    """All blocks at once (one numpy step per sample position inside a block)."""
    nb = max(1, -(-(len(x) - 1) // (B - 1)))
    pad = np.zeros(nb * (B - 1) + 1, np.int32)
    pad[:len(x)] = x
    blocks = np.stack([pad[k * (B - 1):k * (B - 1) + B] for k in range(nb)])   # neighbouring blocks share an edge sample
    pred = blocks[:, 0].copy()
    # start index: step about the typical difference at the block start (the encoder adapts within a few samples)
    d0 = np.abs(np.diff(blocks[:, :17], axis=1)).mean(axis=1)
    idx = np.clip(np.searchsorted(STEPS, d0 * 1.5), 0, 88).astype(np.int32)
    idx0 = idx.copy()
    codes = np.zeros((nb, B - 1), np.uint8)
    # noise shaping: plain ADPCM leaves white noise, which was louder than the signal below 800 Hz in the insect beds
    # (their energy sits at 2-10 kHz). Feeding the past errors back through the block's LPC filter A(z/gamma) gives the
    # error the spectrum of the signal: E = Q / A(z/gamma).
    c = -lpc(blocks.astype(np.float64), ORDER) * (GAMMA ** np.arange(1, ORDER + 1))
    ehist = np.zeros((nb, ORDER))
    for t in range(1, B):
        step = STEPS[idx]
        target = np.clip(np.rint(blocks[:, t] + (c * ehist).sum(axis=1)), -32768, 32767).astype(np.int32)
        diff = target - pred
        sign = diff < 0
        diff = np.abs(diff)
        code = np.zeros(nb, np.int32)
        vp = step >> 3
        m = diff >= step
        code |= m * 4; diff = diff - m * step; vp = vp + m * step
        s1 = step >> 1
        m = diff >= s1
        code |= m * 2; diff = diff - m * s1; vp = vp + m * s1
        s2 = step >> 2
        m = diff >= s2
        code |= m * 1; vp = vp + m * s2
        pred = np.clip(np.where(sign, pred - vp, pred + vp), -32768, 32767)
        idx = np.clip(idx + INDEX[code], 0, 88)
        codes[:, t - 1] = code | (sign * 8)
        ehist = np.roll(ehist, 1, axis=1)
        ehist[:, 0] = np.clip(pred - blocks[:, t], -4000, 4000)    # bounded: a runaway feedback must not blow up
    packed = (codes[:, 0::2] | (codes[:, 1::2] << 4)).astype(np.uint8)
    head = np.zeros((nb, 4), np.uint8)
    head[:, 0:2] = blocks[:, 0].astype("<i2").view(np.uint8).reshape(nb, 2)
    head[:, 2] = idx0
    return nb, np.concatenate([head, packed], axis=1)


def decode(data, n):
    nb = len(data) // ((B - 1) // 2 + 4)
    d = np.frombuffer(data, np.uint8).reshape(nb, -1)
    pred = d[:, 0:2].copy().view("<i2").reshape(nb).astype(np.int32)
    idx = d[:, 2].astype(np.int32)
    codes = np.empty((nb, B - 1), np.int32)
    codes[:, 0::2] = d[:, 4:] & 15
    codes[:, 1::2] = d[:, 4:] >> 4
    out = np.empty((nb, B), np.int32)
    out[:, 0] = pred
    for t in range(1, B):
        c = codes[:, t - 1]
        step = STEPS[idx]
        vp = (step >> 3) + (c & 4 > 0) * step + (c & 2 > 0) * (step >> 1) + (c & 1 > 0) * (step >> 2)
        pred = np.clip(np.where(c & 8, pred - vp, pred + vp), -32768, 32767)
        idx = np.clip(idx + INDEX[c & 7], 0, 88)
        out[:, t] = pred
    flat = np.concatenate([out[:, :-1].reshape(-1), out[-1:, -1]])
    return flat[:n]


def main():
    check = "--check" in sys.argv
    tot_in = tot_out = 0
    for f in sorted(os.listdir(WAV)):
        if not f.endswith(".wav"):
            continue
        src, dst = os.path.join(WAV, f), os.path.join(DIR, f[:-4] + ".ssad")
        tot_in += os.path.getsize(src)
        if not check and os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
            tot_out += os.path.getsize(dst)
            continue
        x, sr = read_wav(src)
        if check:
            raw = open(dst, "rb").read()
            n = struct.unpack_from("<I", raw, 8)[0]
            y = decode(raw[24:], n)
            err = x[:n] - y
            snr = 10 * np.log10((x.astype(np.float64) ** 2).mean() / max((err.astype(np.float64) ** 2).mean(), 1e-9))
            print(f"{f[:-4]:20s} {len(x) / sr:7.1f} s  SNR {snr:5.1f} dB  max error {np.abs(err).max()}")
            tot_out += len(raw)
            continue
        nb, blocks = encode(x)
        with open(dst + ".tmp", "wb") as o:
            o.write(b"SSAD" + struct.pack("<5I", 1, len(x), sr, B, nb))
            o.write(blocks.tobytes())
        os.replace(dst + ".tmp", dst)
        tot_out += os.path.getsize(dst)
        print(f"{f[:-4]:20s} {len(x) / sr:7.1f} s -> {os.path.getsize(dst) / 1048576:6.1f} MB")
    print(f"recordings: {tot_in / 1048576:.0f} MB as WAV, {tot_out / 1048576:.0f} MB as SSAD")


if __name__ == "__main__":
    main()

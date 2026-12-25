"""Converts the downloaded free recordings to Tools/out/audio/<clip>.wav, mono, 48 kHz, 16 bit; Tools/compress_audio.py then
makes the Content/Data/audio/<clip>.ssad files that the game loads and the repository versions (Git LFS).
Writes Content/Data/audio/CREDITS-audio.txt.

Two sources:
  1. Tools/audio_sources.tsv (Freesound, fetched by Tools/fetch_freesound_audio.py): one row per clip, a segment
     (start, length) of a recording. Beds are loudness-normalised to -24 LUFS; rows with mode "detone" first go through
     Tools/detone_insects.py (removes cicada / cricket carpets, audio_check.py "Zirp-Teppich"). One-shots (kind "shot")
     are faded and peak-normalised to 0.6.
  2. Downloads/audio/licenses.txt (Wikimedia Commons, Tools/fetch_commons_audio.py): roosters (whole files) and gulls (cut into single calls).

High-pass is a single gentle pole: the former double 2nd-order high-pass made a spectral step that audio_check.py
reports as a "Dauerton" at 70-180 Hz.

Every clip from source 1 passed `audio_check.py` (no X) when it was added; re-check after changing a row:
    python <kritik>/audio/audio_check.py Tools/out/audio/<bed>.wav            (beds: no switch)
    python <kritik>/audio/audio_check.py --allow-tonal Tools/out/audio/<shot>.wav   (bells, dogs: tonal on purpose)

Run:  python Tools/prepare_audio.py
"""
import csv
import os
import shutil
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "Downloads", "audio")
DST = os.path.join(HERE, "out", "audio")
GAME = os.path.join(HERE, "..", "Content", "Data", "audio")
os.makedirs(DST, exist_ok=True)
os.makedirs(GAME, exist_ok=True)
ff = shutil.which("ffmpeg")
if not ff:
    raise SystemExit("ffmpeg not found")
sys.path.insert(0, HERE)
import deband_insects  # noqa: E402
import detone_insects  # noqa: E402

lines = []

# ---------------------------------------------------------------- 1. Freesound segments (audio_sources.tsv)
# beds that can contain insect choruses (Tools/deband_insects.py)
DEBAND = ("jungle_", "village_", "surf_lagoon_")
# clips that stand out against their set although all are normalised to the same LUFS (audio critic R5)
GAIN_DB = {"jungle_day_5": -7}
debanded = []
HP_BY_PREFIX = {"jungle_": 100, "village_": 60, "dog_": 90, "church_strike_": 60}
with open(os.path.join(HERE, "audio_sources.tsv"), encoding="utf-8") as f:
    rows = [r for r in csv.DictReader((l for l in f if not l.startswith("#")), delimiter="\t")]
for r in rows:
    clip = r["clip"]
    src = os.path.join(SRC, "freesound", r["freesound_id"] + ".ogg")
    if not os.path.exists(src):
        print("missing (run fetch_freesound_audio.py):", src)
        continue
    hp = next((v for k, v in HP_BY_PREFIX.items() if clip.startswith(k)), 40)
    out = os.path.join(DST, clip + ".wav")
    raw = out + ".raw.wav"
    cut = [ff, "-y", "-loglevel", "error", "-ss", r["start"], "-t", r["length"], "-i", src, "-ac", "1", "-ar", "48000"]
    if r["kind"] == "shot":
        L = float(r["length"])
        fo = 2.5 if clip.startswith("church_strike_") else 0.3
        af = f"highpass=f={hp}:p=1,afade=t=in:d=0.02,afade=t=out:st={max(L - fo, 0):.2f}:d={fo}"
        subprocess.run(cut + ["-af", af, "-c:a", "pcm_s16le", raw], check=True)
        with wave.open(raw, "rb") as w:
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32)
        x *= 0.6 * 32767 / max(float(np.abs(x).max()), 1.0)          # peak -4.4 dBFS, like the Commons one-shots
        with wave.open(out, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(x.astype("<i2").tobytes())
        os.remove(raw)
    else:
        subprocess.run(cut + ["-af", f"highpass=f={hp}:p=1", "-c:a", "pcm_s16le", raw], check=True)
        if r["mode"] == "detone":
            detone_insects.main(raw, raw + ".dt.wav")
            os.replace(raw + ".dt.wav", raw)
        if clip.startswith(DEBAND):
            band, cut = deband_insects.main(raw, raw + ".db.wav")
            os.replace(raw + ".db.wav", raw)
            print(f"deband {clip}: strongest at {band:.0f} Hz, median {cut:.1f} dB")
            debanded.append(clip)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", raw, "-af",
                        "loudnorm=I=-24:TP=-2:LRA=11" + (f",volume={GAIN_DB[clip]}dB" if clip in GAIN_DB else ""), "-ar", "48000",
                        "-c:a", "pcm_s16le", out], check=True)
        os.remove(raw)
    lic = r["license"] + (f" ({r['license_url']})" if r["license_url"] else "")
    seg = f", {float(r['start']):.0f}-{float(r['start']) + float(r['length']):.0f} s" if r["kind"] == "bed" else ""
    lines.append(f"{clip}.wav: \"{r['title']}\" by {r['author']} (Freesound{seg}), {lic}, {r['page_url']}")
    print("ok", clip)

# ---------------------------------------------------------------- 2. Wikimedia Commons whole files (licenses.txt)
# Only the gulls and roosters are still used, the other Commons recordings were replaced by Freesound clips.
TARGET = {"gull_1": -20, "gull_2": -20, "gull_herring": -20, "rooster_1": -20, "rooster_2": -20}


def write_calls(src_wav, first):
    """Cuts a gull recording into single calls (gull_call_NN.wav), so no call sequence is ever repeated."""
    with wave.open(src_wav, "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32)
    b = 960                                                    # 20 ms
    hi = np.diff(x, prepend=x[:1])                             # emphasises the calls over low rumble
    e = 20 * np.log10(np.sqrt((hi[:len(hi) // b * b].reshape(-1, b) ** 2).mean(1)) + 1e-3)
    lo, top = np.percentile(e, 10), np.percentile(e, 99)
    on = e > lo + 0.4 * (top - lo)
    k, i = first, 0
    while i < len(on):
        if not on[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(on) and on[j + 1:j + 6].any():       # gaps up to 100 ms belong to the call
            j += 1
        if 0.14 <= (j - i + 1) * 0.02 <= 2.5:
            y = x[max(0, i * b - 1440):(j + 1) * b + 2880].copy()
            f0, f1 = min(480, len(y)), min(2400, len(y))
            y[:f0] *= np.linspace(0, 1, f0)
            y[-f1:] *= np.linspace(1, 0, f1)
            y *= 0.6 * 32767 / max(float(np.abs(y).max()), 1.0)
            with wave.open(os.path.join(DST, f"gull_call_{k:02d}.wav"), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(y.astype("<i2").tobytes())
            k += 1
        i = j + 1
    return k


calls = 1
lic_file = os.path.join(SRC, "licenses.txt")
for line in (open(lic_file, encoding="utf-8") if os.path.exists(lic_file) else []):
    parts = line.rstrip("\n").split("\t")
    if len(parts) < 5:
        continue
    fname, title, lic, artist, url = parts[:5]
    name = os.path.splitext(fname)[0]
    src = os.path.join(SRC, fname)
    if name not in TARGET or not os.path.exists(src):
        continue
    gull = name.startswith("gull_")
    out = os.path.join(DST, name + (".raw.wav" if gull else ".wav"))
    # gulls have nothing below 200 Hz, only wind and boat rumble (two poles, the clips are short one-shots)
    hp = "highpass=f=200:p=2" if gull else "highpass=f=40:p=1"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "48000", "-af",
                    f"{hp},loudnorm=I={TARGET[name]}:TP=-2:LRA=11", "-ar", "48000", "-c:a", "pcm_s16le", out], check=True)
    label = name + ".wav"
    if gull:
        n0, calls = calls, write_calls(out, calls)
        os.remove(out)
        if calls == n0:
            print("no calls found in", name)
            continue
        label = f"gull_call_{n0:02d}.wav to gull_call_{calls - 1:02d}.wav"
    lines.append(f"{label}: \"{title[5:]}\" by {artist}, {lic}, {url}")
    print("ok", label)
NOTE = ("Changes: every recording was converted to mono 48 kHz, high-passed and adjusted in volume. Freesound recordings were "
        "also cut to the parts used, the gull recordings to single calls, short one-shot sounds faded in and out. Steady insect tones were reduced in: "
        + ", ".join(r["clip"] for r in rows if r["kind"] == "bed" and r["mode"] == "detone")
        + ". Loud, steady insect choruses were turned down in: " + ", ".join(debanded) + ".")
open(os.path.join(GAME, "CREDITS-audio.txt"), "w", encoding="utf-8").write("\n".join([NOTE, ""] + lines) + "\n")

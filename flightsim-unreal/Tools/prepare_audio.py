"""Converts the downloaded free recordings to what the game loads: Content/Data/audio/<clip>.wav, mono, 48 kHz, 16 bit.
Writes Content/Data/audio/CREDITS-audio.txt.

Two sources:
  1. Tools/audio_sources.tsv (Freesound, fetched by Tools/fetch_freesound_audio.py): one row per clip, a segment
     (start, length) of a recording. Beds are loudness-normalised to -24 LUFS; rows with mode "detone" first go through
     Tools/detone_insects.py (removes cicada / cricket carpets, audio_check.py "Zirp-Teppich"). One-shots (kind "shot")
     are faded and peak-normalised to 0.6.
  2. Downloads/audio/licenses.txt (Wikimedia Commons, Tools/fetch_commons_audio.py): the older clips, whole files.

High-pass is a single gentle pole: the former double 2nd-order high-pass made a spectral step that audio_check.py
reports as a "Dauerton" at 70-180 Hz.

Every clip from source 1 passed `audio_check.py` (no X) when it was added; re-check after changing a row:
    python <kritik>/audio/audio_check.py Content/Data/audio/<bed>.wav            (beds: no switch)
    python <kritik>/audio/audio_check.py --allow-tonal Content/Data/audio/<shot>.wav   (bells, dogs: tonal on purpose)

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
DST = os.path.join(HERE, "..", "Content", "Data", "audio")
os.makedirs(DST, exist_ok=True)
ff = shutil.which("ffmpeg")
if not ff:
    raise SystemExit("ffmpeg not found")
sys.path.insert(0, HERE)
import detone_insects  # noqa: E402

lines = []

# ---------------------------------------------------------------- 1. Freesound segments (audio_sources.tsv)
HP_BY_PREFIX = {"jungle_": 100, "village_": 60, "dog_": 90, "church_bell_": 60}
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
        fo = 1.5 if clip.startswith("church_bell_") else 0.3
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
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", raw, "-af", "loudnorm=I=-24:TP=-2:LRA=11", "-ar", "48000",
                        "-c:a", "pcm_s16le", out], check=True)
        os.remove(raw)
    lic = r["license"] + (f" ({r['license_url']})" if r["license_url"] else "")
    seg = f", {float(r['start']):.0f}-{float(r['start']) + float(r['length']):.0f} s" if r["kind"] == "bed" else ""
    lines.append(f"{clip}.wav: \"{r['title']}\" by {r['author']} (Freesound{seg}), {lic}, {r['page_url']}")
    print("ok", clip)

# ---------------------------------------------------------------- 2. Wikimedia Commons whole files (licenses.txt)
TARGET = {"gull_1": -20, "gull_2": -20, "gull_herring": -20, "rooster_1": -20, "rooster_2": -20}
HP = {"jungle_day": 140, "jungle_dawn": 140, "jungle_walk": 140, "frogs_night_chorus": 140, "pond_night": 140}
lic_file = os.path.join(SRC, "licenses.txt")
for line in (open(lic_file, encoding="utf-8") if os.path.exists(lic_file) else []):
    parts = line.rstrip("\n").split("\t")
    if len(parts) < 5:
        continue
    fname, title, lic, artist, url = parts[:5]
    name = os.path.splitext(fname)[0]
    src = os.path.join(SRC, fname)
    if not os.path.exists(src):
        continue
    out = os.path.join(DST, name + ".wav")
    lufs = TARGET.get(name, -24)
    cmd = [ff, "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", "48000", "-af",
           f"highpass=f={HP.get(name, 40)}:p=1,loudnorm=I={lufs}:TP=-2:LRA=11", "-c:a", "pcm_s16le", out]
    subprocess.run(cmd, check=True)
    lines.append(f"{name}.wav: \"{title[5:]}\" by {artist}, {lic}, {url}")
    print("ok", name)
NOTE = ("Changes: every recording was converted to mono 48 kHz, high-passed and adjusted in volume. Freesound recordings were "
        "also cut to the parts used, short one-shot sounds faded in and out. Steady insect tones were reduced in: "
        + ", ".join(r["clip"] for r in rows if r["kind"] == "bed" and r["mode"] == "detone") + ".")
open(os.path.join(DST, "CREDITS-audio.txt"), "w", encoding="utf-8").write("\n".join([NOTE, ""] + lines) + "\n")

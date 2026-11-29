"""Converts the downloaded free recordings (Downloads/audio, see licenses.txt) to what the game loads:
Content/Data/audio/<name>.wav, mono, 48 kHz, 16 bit, loudness-normalised (ffmpeg loudnorm, -24 LUFS),
plus a high-pass at 40 Hz (rumble of the recorders). Writes Content/Data/audio/CREDITS-audio.txt.

Run:  python Tools/prepare_audio.py
"""
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "Downloads", "audio")
DST = os.path.join(HERE, "..", "Content", "Data", "audio")
os.makedirs(DST, exist_ok=True)
ff = shutil.which("ffmpeg")
if not ff:
    raise SystemExit("ffmpeg not found")
# per clip loudness (one-shots a bit hotter than beds)
TARGET = {"gull_1": -20, "gull_2": -20, "gull_herring": -20, "rooster_1": -20, "rooster_2": -20}
# birds / frogs do not need lows; the forest recordings carry recorder or traffic hum at 50-70 Hz
HP = {"jungle_day": 140, "jungle_dawn": 140, "jungle_walk": 140, "frogs_night_chorus": 140, "pond_night": 140}
lines = []
for line in open(os.path.join(SRC, "licenses.txt"), encoding="utf-8"):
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
           f"highpass=f={HP.get(name, 40)},highpass=f={HP.get(name, 40)},loudnorm=I={lufs}:TP=-2:LRA=11", "-c:a", "pcm_s16le", out]
    subprocess.run(cmd, check=True)
    lines.append(f"{name}.wav: \"{title[5:]}\" by {artist}, {lic}, {url}")
    print("ok", name)
open(os.path.join(DST, "CREDITS-audio.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

"""Downloads the ambience / one-shot recordings listed in Tools/audio_sources.tsv from Freesound (CC0 / CC BY only).

  python Tools/fetch_freesound_audio.py           -> Downloads/audio/freesound/<id>.ogg

Retries on 403 / resets (Freesound throttles fast series). Uses the public high-quality previews (OGG Vorbis ~192 kbit/s, original sample rate), which need no account or API key.
Licence, author and link of every file are in audio_sources.tsv and end up in Content/Data/audio/CREDITS-audio.txt
(see prepare_audio.py). Already downloaded files are skipped.
"""
import csv
import os
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "Downloads", "audio", "freesound")
UA = {"User-Agent": "Mozilla/5.0 SpeedSeatFlight-asset-fetch/1.0 (open-source flight sim)"}


def sources():
    with open(os.path.join(HERE, "audio_sources.tsv"), encoding="utf-8") as f:
        return [r for r in csv.DictReader((l for l in f if not l.startswith("#")), delimiter="\t")]


def main():
    os.makedirs(OUT, exist_ok=True)
    done = set()
    for r in sources():
        sid, url = r["freesound_id"], r["preview_url"]
        dst = os.path.join(OUT, sid + ".ogg")
        if sid in done or os.path.exists(dst):
            done.add(sid)
            continue
        for attempt in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as resp:
                    data = resp.read()
                open(dst + ".part", "wb").write(data)
                os.replace(dst + ".part", dst)
                print("ok", sid, len(data) // 1000, "kB", r["title"][:60])
                time.sleep(2)  # Freesound answers 403 to fast series of requests
                break
            except Exception as e:  # noqa: BLE001
                print("retry", sid, e)
                time.sleep(10 * (attempt + 1))
        else:
            print("FAILED", sid, url)
        done.add(sid)


if __name__ == "__main__":
    main()

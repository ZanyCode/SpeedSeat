"""Find / download freely licensed field recordings from Wikimedia Commons (no login needed).

  python Tools/fetch_commons_audio.py search "<query>" ...      -> candidates with licence, length, size
  python Tools/fetch_commons_audio.py get "<File:...>" <name>   -> Downloads/audio/<name>.<ext> + licence line in Downloads/audio/licenses.txt

Only CC0 / public domain / CC BY / CC BY-SA are accepted (attribution goes to CREDITS.md).
"""
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "SpeedSeatFlight-asset-fetch/1.0 (open-source flight sim; contact via project repository)"}
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "Downloads", "audio")
OK = ("cc0", "public domain", "pd", "cc by", "cc-by")


def call(**params):
    import time
    time.sleep(2.0)
    params["format"] = "json"
    url = API + "?" + urllib.parse.urlencode(params)
    from urllib.error import HTTPError
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(30 * (attempt + 1))
    raise SystemExit("rate limited")


def info(titles):
    r = call(action="query", titles="|".join(titles), prop="imageinfo", iiprop="url|size|extmetadata|mediatype")
    out = []
    for p in r["query"]["pages"].values():
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        lic = em.get("LicenseShortName", {}).get("value", "?")
        art = em.get("Artist", {}).get("value", "?")
        out.append({"title": p["title"], "url": ii.get("url"), "size": ii.get("size", 0), "license": lic,
                    "artist": art, "duration": ii.get("duration", em.get("Duration", {}).get("value"))})
    return out


def search(q):
    r = call(action="query", list="search", srnamespace=6, srlimit=40, srsearch=q + " filetype:audio")
    titles = [s["title"] for s in r["query"]["search"]]
    if not titles:
        return []
    return [i for i in info(titles) if i["license"].lower().startswith(OK)]


def get(title, name):
    i = info([title])[0]
    if not i["license"].lower().startswith(OK):
        raise SystemExit(f"licence not accepted: {i['license']}")
    os.makedirs(OUT, exist_ok=True)
    ext = os.path.splitext(urllib.parse.urlparse(i["url"]).path)[1]
    dst = os.path.join(OUT, name + ext)
    with urllib.request.urlopen(urllib.request.Request(i["url"], headers=UA), timeout=300) as r, open(dst, "wb") as f:
        f.write(r.read())
    import re
    artist = re.sub("<[^>]+>", "", i["artist"]).strip()
    with open(os.path.join(OUT, "licenses.txt"), "a", encoding="utf-8") as f:
        f.write(f"{name}{ext}\t{i['title']}\t{i['license']}\t{artist}\thttps://commons.wikimedia.org/wiki/{urllib.parse.quote(i['title'])}\n")
    print("saved", dst, i["size"], i["license"])


if __name__ == "__main__":
    if sys.argv[1] == "batch":
        for line in open(sys.argv[2], encoding="utf-8-sig"):
            if "|" in line:
                t, n = line.strip().split("|")
                if t.startswith("?"):
                    r = call(action="query", list="search", srnamespace=6, srlimit=1, srsearch=t[1:])
                    t = r["query"]["search"][0]["title"]
                try:
                    get(t, n)
                except BaseException as e:  # noqa: BLE001
                    print("FAILED", t, e)
    elif sys.argv[1] == "search":
        for q in sys.argv[2:]:
            print("==", q)
            for i in search(q):
                print(f"  {i['title'][:70]:70s} {i['size'] / 1e6:6.1f} MB  {i['license']:14s} {i['duration']}")
    else:
        get(sys.argv[2], sys.argv[3])

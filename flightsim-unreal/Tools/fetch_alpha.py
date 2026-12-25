import json, os, urllib.request
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Downloads", "polyhaven")
UA = {"User-Agent": "speedseat-flight-asset-fetch"}
for mid in os.listdir(ROOT):
    try:
        files = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.polyhaven.com/files/{mid}", headers=UA), timeout=60).read())
    except Exception as e:
        continue
    for key, val in files.items():
        if "alpha" in key.lower() and isinstance(val, dict) and "2k" in val:
            fmt = "png" if "png" in val["2k"] else list(val["2k"].keys())[0]
            url = val["2k"][fmt]["url"]
            dst = os.path.join(ROOT, mid, "textures", os.path.basename(url))
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                open(dst, "wb").write(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())
            print(mid, key, os.path.basename(url))

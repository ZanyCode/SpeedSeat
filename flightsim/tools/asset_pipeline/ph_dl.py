import json, sys, os, subprocess
# usage: ph_dl.py outdir res id [id...]
out, res = sys.argv[1], sys.argv[2]
def get(url, path):
    if os.path.exists(path): return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(["curl","-sfL","-o",path+".part",url],check=True); os.rename(path + ".part", path)
for aid in sys.argv[3:]:
    d = json.loads(subprocess.run(["curl","-sf",f"https://api.polyhaven.com/files/{aid}"],capture_output=True,check=True).stdout)
    g = d["gltf"]
    r = res if res in g else sorted(g.keys(), key=lambda k: int(k[:-1]))[0]
    f = g[r]["gltf"]
    base = os.path.join(out, aid)
    get(f["url"], os.path.join(base, os.path.basename(f["url"])))
    for rel, inc in (f.get("include") or {}).items():
        get(inc["url"], os.path.join(base, rel))
    # alpha maps are not in gltf includes: fetch jpg/png alpha separately
    for key in d:
        if key.lower().endswith("alpha"):
            m = d[key].get(r) or d[key].get("1k")
            if m:
                for fmt in ("png", "jpg"):
                    if fmt in m:
                        get(m[fmt]["url"], os.path.join(base, "textures", os.path.basename(m[fmt]["url"]))); break
    print("ok", aid, r, flush=True)

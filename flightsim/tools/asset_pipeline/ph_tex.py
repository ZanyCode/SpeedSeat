import json, sys, os, subprocess
out, res = sys.argv[1], sys.argv[2]
for aid in sys.argv[3:]:
    d = json.loads(subprocess.run(["curl","-sf",f"https://api.polyhaven.com/files/{aid}"],capture_output=True,check=True).stdout)
    for key, name in (("Diffuse","diff"),("nor_gl","nor_gl"),("Rough","rough"),("AO","ao"),("Displacement","disp")):
        if key not in d: continue
        m = d[key].get(res) or d[key]["1k"]
        f = m.get("jpg") or m.get("png")
        p = os.path.join(out, aid, f"{name}.{'jpg' if 'jpg' in m else 'png'}")
        if os.path.exists(p): continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["curl","-sfL","-o",p,f["url"]],check=True)
    print("ok", aid, flush=True)

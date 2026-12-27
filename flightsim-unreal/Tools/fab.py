"""Search Fab (Megascans and everything else free there) and Poly Haven, and bring Fab assets into the project, without a person.

    python Tools/fab.py search "mossy cliff" --type 3d-model --count 12 --sheet cliffs.jpg   # numbered pictures to choose from
    python Tools/fab.py search "tree bark" --type material
    python Tools/fab.py search "coast rock" --source polyhaven      # CC0; downloaded by Tools/fetch_polyhaven.py
    python Tools/fab.py show <listingId>                            # size in metres, texel density, tags, licence, formats
    python Tools/fab.py library ["words"]                           # what the signed-in Epic account owns
    python Tools/fab.py add <listingId> ... [--tier mid]            # download, import, copy into Content/Fab
    python Tools/fab.py restore                                     # everything in Tools/fab_assets.json that is missing here

How it works. Searching uses Fab's public interface for agents (https://www.fab.com/llms.txt), no sign-in. `library` and `add` use
the Fab tools that Epic ships with Unreal 5.9 (plugins Fab + ModelContextProtocol, signed in as the Unreal editor is). They run in a
small project of their own, Downloads/fab/Intake, in a minimised editor that is closed again at the end, so the flight simulator can
be open or building meanwhile. Assets keep their path (/Game/Fab/...), so copying the files into Content/ is all it takes.

While `library` or `add` runs, Unreal's MCP server listens on 127.0.0.1:8137 without a password. That is why the editor is closed at the end.
"""
import argparse
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
MANIFEST = os.path.join(HERE, "fab_assets.json")
API = "https://www.fab.com/p/agents"
UA = {"User-Agent": "asset-search/1.0", "Accept": "application/json"}
QUIXEL = "o-cbf5bbfdb340d6a839b5520cb31328,o-ka9q9jay7xxv6ats7x2j89t7gskfk9"      # Quixel Megascans, Quixel Megaplants
PORT = 8137
SHARED = re.compile(r"Fab/(Materials|MaterialFunctions|MaterialParameterCollection|Textures)/")    # Fab's base materials
TIERS = ("low", "mid", "high", "raw")
FAB_TOOLS = "FabToolset.FabToolset"
PY_TOOLS = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"


def fetch(url):
    for wait in (5, 20, 60, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or not wait:
                raise SystemExit(f"{url}\nHTTP {e.code}: {e.read()[:300].decode(errors='replace')}")
            time.sleep(int(e.headers.get("Retry-After") or 0) or wait)


# ---------------------------------------------------------------- search

def search_fab(a):
    q = {"q": a.words, "is_free": "true", "count": 24}
    if not a.any_seller:
        q["sellers"] = QUIXEL
    if a.type:
        q["listing_types"] = a.type
    if a.tags:
        q["tags"] = a.tags
    found = []
    while len(found) < a.count:
        page = json.loads(fetch(f"{API}/listings/search?{urllib.parse.urlencode(q)}"))
        for r in page["results"]:
            pics = [i for t in r["thumbnails"][:1] for i in t["images"]]
            pic = min(pics, key=lambda i: abs(i["width"] - 320))["url"] if pics else None
            found.append({"id": r["uid"], "title": r["title"], "type": r["listingType"], "seller": r["user"]["sellerName"],
                          "category": (r["category"] or {}).get("name", ""), "tags": [t["slug"] for t in r["tags"]],
                          "url": r["fabUrl"], "picture": pic})
        if not page["cursors"]["next"]:
            break
        q["cursor"] = page["cursors"]["next"]
    return found[:a.count]


def search_polyhaven(a):
    words = a.words.lower().split()
    kinds = {"3d-model": ["models"], "material": ["textures"], "hdri": ["hdris"]}.get(a.type, ["models", "textures"])
    found = []
    for kind in kinds:
        for i, x in json.loads(fetch(f"https://api.polyhaven.com/assets?type={kind}")).items():
            text = " ".join([i, x["name"], *x["tags"], *x["categories"]]).lower()
            hits = sum(w in text for w in words)
            if hits:
                found.append((-hits, -x.get("download_count", 0), {
                    "id": i, "title": x["name"], "type": kind, "seller": "Poly Haven", "category": ", ".join(x["categories"][:3]),
                    "tags": x["tags"], "url": f"https://polyhaven.com/a/{i}",
                    "picture": f"https://cdn.polyhaven.com/asset_img/thumbs/{i}.png?width=320&height=320"}))
    return [x for *_, x in sorted(found, key=lambda f: f[:2])][:a.count]


def contact_sheet(found, path):
    from PIL import Image, ImageDraw
    w, h, cols = 320, 200, 4
    sheet = Image.new("RGB", (cols * w, -(-len(found) // cols) * (h + 22)), "white")
    d = ImageDraw.Draw(sheet)
    for n, r in enumerate(found):
        x, y = n % cols * w, n // cols * (h + 22)
        if r["picture"]:
            im = Image.open(io.BytesIO(fetch(r["picture"]))).convert("RGB")
            im.thumbnail((w - 4, h))
            sheet.paste(im, (x + 2, y))
        d.text((x + 4, y + h + 4), f"{n + 1}  {r['title'][:44]}".encode("latin-1", "replace").decode("latin-1"), fill="black")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet.save(path, quality=88)
    print("pictures:", os.path.abspath(path))


def cmd_search(a):
    found = search_polyhaven(a) if a.source == "polyhaven" else search_fab(a)
    if a.json:
        print(json.dumps(found, indent=1))
    else:
        for n, r in enumerate(found):
            print(f"{n + 1:3}  {r['id']}  {r['title']}  [{r['type']}, {r['category']}]  {' '.join(r['tags'][:8])}")
    if not found:
        print("nothing found")
    elif a.sheet:
        contact_sheet(found, a.sheet)


def details(listing):
    return json.loads(fetch(f"{API}/listings/{urllib.parse.quote(listing, safe='')}"))


def cmd_show(a):
    for listing in a.ids:
        d = details(listing)
        text = re.sub(r"<[^>]+>", " ", (d["description"] or "").replace("</p>", "\n")).split("Create high-quality 3D")[0]
        print(f"{d['title']}  ({d['listingType']}, {d['user']['sellerName']})\n{d['fabUrl']}")
        print("\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())[:1500])
        print("tags:", ", ".join(t["slug"] for t in d["tags"]))
        print("licences:", ", ".join(x["name"] + (" (free)" if x["isFree"] else "") for x in d["licenses"]))
        print("formats:", ", ".join(f["assetFormatType"]["code"] for f in d["assetFormats"]), "\n")


# ---------------------------------------------------------------- Unreal

def engine():
    """Unreal 5.9: UE_ROOT, else what Epic registered, else the usual folders."""
    places = [os.environ.get("UE_ROOT")]
    with contextlib.suppress(ImportError, OSError):
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Epic Games\Unreal Engine\Builds") as k:
            places.append(winreg.QueryValueEx(k, "5.9")[0])
    places += [r"C:\Program Files\Epic Games\UE_5.9", r"E:\Epic Games\UE_5.9"]
    for p in places:
        if p and os.path.isfile(os.path.join(p, r"Engine\Binaries\Win64\UnrealEditor.exe")):
            return p
    raise SystemExit("Unreal Engine 5.9 not found, set UE_ROOT")


class Editor:
    """The Intake project in an editor of its own, driven over Unreal's MCP server."""

    def __init__(self):
        self.root = os.path.join(PROJECT, "Downloads", "fab", "Intake")
        self.log = os.path.join(self.root, "Saved", "Logs", "Intake.log")
        self.session = None
        self.proc = None

    def __enter__(self):
        os.makedirs(os.path.join(self.root, "Content"), exist_ok=True)
        with open(os.path.join(self.root, "Intake.uproject"), "w") as f:
            json.dump({"FileVersion": 3, "EngineAssociation": "5.9", "Plugins": [
                {"Name": n, "Enabled": True} for n in ("PythonScriptPlugin", "ToolsetRegistry", "ModelContextProtocol", "Fab",
                                                  "ProceduralVegetationEditor")]}, f)
        with contextlib.suppress(OSError):
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=2).close()
            raise SystemExit(f"port {PORT} is in use: is another fab.py running?")
        start = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=7)     # minimised, keeps the focus where it is
        self.proc = subprocess.Popen(
            [os.path.join(engine(), r"Engine\Binaries\Win64\UnrealEditor.exe"), os.path.join(self.root, "Intake.uproject"),
             "-ModelContextProtocolStartServer", f"-ModelContextProtocolPort={PORT}", "-nosplash", f"-abslog={self.log}"],
            startupinfo=start)
        print("starting Unreal (Intake project) ...", flush=True)
        try:
            self._wait_ready()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()       # nothing to save: add() has saved, and a normal exit could ask questions
            self.proc.wait(60)

    def _wait_ready(self):
        end = time.time() + 900
        while time.time() < end:
            if self.proc.poll() is not None:
                raise SystemExit(f"Unreal ended by itself, see {self.log}")
            with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
                self.session = None
                self._post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                    "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "fab.py", "version": "1"}}}, 30)
                self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, 30)
                r = self._post({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                    "name": "describe_toolsets", "arguments": {"toolset_names": [FAB_TOOLS, PY_TOOLS]}}}, 60)
                if len(json.loads(r["result"]["content"][0]["text"])["toolsets"]) == 2:
                    return
            time.sleep(3)
        raise SystemExit(f"Unreal did not become ready, see {self.log}")

    def _post(self, msg, timeout):
        head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.session:
            head["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/mcp", json.dumps(msg).encode(), head)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            self.session = r.headers.get("Mcp-Session-Id") or self.session
            body = r.read().decode("utf-8")
        if body.startswith("{"):
            return json.loads(body)
        events = [x[5:] for x in body.splitlines() if x.startswith("data:") and x[5:].strip()]
        return json.loads(events[-1]) if events else None

    def tool(self, toolset, name, **args):
        for _ in range(360):
            r = self._post({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
                "name": "call_tool", "arguments": {"toolset_name": toolset, "tool_name": name, "arguments": args}}}, 1800)
            if "running a slow task" not in json.dumps(r):      # refused without having done anything: try again
                break
            time.sleep(5)
        if "error" in r or r["result"].get("isError"):
            raise RuntimeError(json.dumps(r.get("error") or r["result"]["content"][0]["text"])[:600])
        return r["result"]["structuredContent"]["returnValue"]

    def fab(self, name, **args):
        return json.loads(self.tool(FAB_TOOLS, name, **args))

    def python(self, code):
        out = self.tool(PY_TOOLS, "execute_python", script={"language": "Python", "content": code})
        return json.loads(out) if out else None

    def log_size(self):
        return os.path.getsize(self.log) if os.path.exists(self.log) else 0

    def wait_import(self, listing, since, minutes):
        """The install tool returns when the download starts; the editor log says when the import is through."""
        end = time.time() + minutes * 60
        while time.time() < end:
            if self.proc.poll() is not None:
                raise SystemExit(f"Unreal ended by itself, see {self.log}")
            with open(self.log, "rb") as f:
                f.seek(since)
                new = f.read().decode("utf-8", "replace")
            if f"workflow completed for asset {listing}" in new:
                return
            bad = [x for x in new.splitlines() if "LogFab: Error" in x or re.search(rf"workflow (cancel|fail)\w* for asset {listing}", x)]
            if bad:
                raise RuntimeError(bad[0][:400])
            time.sleep(2)
        raise RuntimeError(f"not finished after {minutes} minutes, see {self.log}")


def files_of(root):
    out = {}
    for d, _, names in os.walk(root):
        for n in names:
            p = os.path.join(d, n)
            out[os.path.relpath(p, root).replace("\\", "/")] = os.path.getmtime(p)
    return out


SAVE_AND_MEASURE = """
import json
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)
out = []
for a in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game", True):
    if str(a.asset_class_path.asset_name) == "StaticMesh" and str(a.package_name) in PACKAGES:
        m = a.get_asset()
        b = m.get_bounding_box()
        size = b.max - b.min
        out.append({"mesh": str(a.package_name), "triangles": m.get_num_triangles(0), "lods": m.get_num_lods(),
                    "nanite": m.get_editor_property("nanite_settings").enabled,
                    "size_m": [round(size.x / 100, 2), round(size.y / 100, 2), round(size.z / 100, 2)]})
json.dumps(out)
"""

# everything under /Game that the packages need: a half-finished earlier import may have left some of it on the disk already
WITH_DEPENDENCIES = """
import json
registry = unreal.AssetRegistryHelpers.get_asset_registry()
seen, todo, plugins = set(), list(PACKAGES), set()
while todo:
    p = todo.pop()
    root = p.split("/")[1]
    if root == "Game" and p not in seen:
        seen.add(p)
        todo += [str(d) for d in registry.get_dependencies(p, unreal.AssetRegistryDependencyOptions()) or []]
    elif root not in ("Game", "Engine", "Script"):
        plugins.add(root)
json.dumps([sorted(seen), sorted(plugins)])
"""

SKELETAL = """
import json
json.dumps(sorted(str(a.package_name)[len("/Game/"):] for a in unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path("/Game", True)
                  if str(a.asset_class_path.asset_name) == "SkeletalMesh" and str(a.package_name) in PACKAGES))
"""

SAVE_ONLY = "unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)"


def pick_option(listing, d):
    """Format and version for the install tool, from the listing's public details."""
    formats = {f["assetFormatType"]["code"]: f["technicalSpecs"] for f in d["assetFormats"]}
    if "gltf" in formats and "unreal-engine" not in formats:
        return {"assetFormat": "gltf"}
    if "unreal-engine" in formats:
        s = formats["unreal-engine"]
        versions = [v for v in s.get("unrealEngineEngineVersions") or [] if tuple(map(int, v[3:].split("."))) <= (5, 9)]
        if s.get("unrealEngineDistributionMethod") == "asset_pack" and versions:
            return {"assetFormat": "unreal-engine", "distributionMethod": "asset_pack",
                    "engineVersion": max(versions, key=lambda v: tuple(map(int, v[3:].split("."))))}
    for f in ("glb", "gltf", "converted-files", "fbx"):
        if f in formats:
            return {"assetFormat": f}
    raise RuntimeError(f"{listing}: no format that can be installed ({', '.join(formats)})")


def install(ed, listing, tier):
    d = details(listing)
    option = pick_option(listing, d)
    content = os.path.join(ed.root, "Content")
    before, since = files_of(content), ed.log_size()
    print(f"{d['title']}: downloading ({option['assetFormat']}) ...", flush=True)
    r = ed.fab("InstallFabListing", listingId=listing, title=d["title"], **option)
    if r["status"] == "choose-file":
        names = {f["fileName"]: f["fileId"] for f in r["files"]}
        # wanted quality, else the nearest lower one, else the first file
        wish = [t for t in reversed(TIERS[:TIERS.index(tier) + 1])] + list(TIERS[TIERS.index(tier) + 1:])
        name = next((n for t in wish for n in names if re.search(rf"_{t}\b", os.path.splitext(n)[0])), next(iter(names)))
        r = ed.fab("InstallFabListing", listingId=listing, title=d["title"], fileId=names[name], **option)
    if r["status"] not in ("handed-to-editor", "already-in-progress"):
        raise RuntimeError(json.dumps(r)[:400])
    if not os.path.isdir(os.path.join(content, "Fab", "Materials")) and option["assetFormat"] == "gltf":
        print("  first Megascan here: Unreal compiles Fab's base materials once, about 10 minutes", flush=True)
    ed.wait_import(listing, since, 60)
    ed.python(SAVE_ONLY)
    new = sorted(f for f, t in files_of(content).items() if before.get(f) != t)
    # the foliage actor is an optional helper for the editor that would tie the project to the Fab plugin
    own = [f for f in new if not SHARED.match(f) and not f.endswith("/BP_GlobalFoliageActor.uasset")]
    if not own:
        raise RuntimeError("imported, but no new files were saved")
    packages = ["/Game/" + os.path.splitext(f)[0] for f in own if f.endswith(".uasset")]
    needed, plugins = ed.python(f"PACKAGES = {packages!r}\n" + WITH_DEPENDENCIES)
    needed = [p[len("/Game/"):] + ".uasset" for p in needed]
    own = sorted(set(own) | {f for f in needed if not SHARED.match(f) and os.path.exists(os.path.join(content, f))})
    skeletal = ed.python(f"PACKAGES = {packages!r}\n" + SKELETAL)
    return {"listing": listing, "title": d["title"], "type": d["listingType"], "url": d["fabUrl"], "tier": tier,
            "seller": d["user"]["sellerName"], "plugins": plugins, "skeletal": skeletal, "files": own, "meshes": ed.python(f"PACKAGES = {packages!r}\n" + SAVE_AND_MEASURE)}


def copy_into_project(ed, entry):
    """New files of the asset, and Fab's base materials where the project lacks them. Existing files stay as they are."""
    src, dst = os.path.join(ed.root, "Content"), os.path.join(PROJECT, "Content")
    shared = [f for f in files_of(src) if SHARED.match(f)]
    for f in shared + entry["files"]:
        target = os.path.join(dst, f)
        if not os.path.exists(target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(os.path.join(src, f), target)


def unignore(entry):
    """Git ignores new folders in Content; .gitattributes then sends the assets to Git LFS."""
    path = os.path.join(PROJECT, ".gitignore")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    new = [x for x in sorted({f"!Content/{f.split('/')[0]}/" for f in entry["files"]}) if x not in text.splitlines()]
    if new:
        # behind the last exception, because the order counts
        at = text.rindex("\n!Content/") + 1
        at = text.index("\n", at) + 1
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text[:at] + "".join(x + "\n" for x in new) + text[at:])


def load_manifest():
    if not os.path.exists(MANIFEST):
        return {}
    with open(MANIFEST, encoding="utf-8") as f:
        return {e["listing"]: e for e in json.load(f)}


def clean_intake(root, listings):
    """Removes earlier imports of these listings from the Intake project: Fab reports an error when nothing is new in an import."""
    ini = os.path.join(root, "Saved", "Config", "WindowsEditor", "EditorPerProjectUserSettings.ini")
    if os.path.exists(ini):
        with open(ini, encoding="utf-8-sig", errors="replace") as f:
            for folder, listing in re.findall(r'\("/Game/(Fab/[\w/-]+)", "([\w-]+)"\)', f.read()):
                if listing in listings:
                    shutil.rmtree(os.path.join(root, "Content", folder), ignore_errors=True)


def add(wanted):
    """wanted: {listing: tier}"""
    manifest, failed, ed = load_manifest(), 0, Editor()
    staged = {i for i, tier in wanted.items() if i in manifest and manifest[i]["tier"] == tier
              and all(os.path.exists(os.path.join(ed.root, "Content", f)) for f in manifest[i]["files"])}
    clean_intake(ed.root, set(wanted) - staged)
    with contextlib.nullcontext() if len(staged) == len(wanted) else ed:
        for listing, tier in wanted.items():
            try:
                entry = manifest[listing] if listing in staged else install(ed, listing, tier)
            except RuntimeError as e:
                print(f"  FAILED {listing}: {e}", flush=True)
                failed += 1
                continue
            copy_into_project(ed, entry)
            unignore(entry)
            manifest[listing] = entry
            with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
                json.dump(sorted(manifest.values(), key=lambda e: e["title"]), f, indent=1, ensure_ascii=False)
                f.write("\n")
            print(f"  in the project: {entry['title']}")
            if entry["plugins"]:
                print("    needs these plugins enabled in SpeedSeatFlight.uproject:", ", ".join(entry["plugins"]))
            for f in entry["skeletal"]:
                print(f"    skeletal mesh: /Game/{f}")
            for m in entry["meshes"]:
                print(f"    {m['mesh']}  {m['triangles']} triangles, {m['lods']} LODs, {'x'.join(map(str, m['size_m']))} m")
            if not entry["meshes"] and not entry["skeletal"]:
                print("   ", "\n    ".join(entry["files"]))
    return 1 if failed else 0


def missing(e):
    return any(not os.path.exists(os.path.join(PROJECT, "Content", f)) for f in e["files"])


def cmd_add(a):
    have = load_manifest()
    todo = {i: a.tier for i in a.ids if i not in have or have[i]["tier"] != a.tier or missing(have[i])}
    for i in set(a.ids) - set(todo):
        print("already there:", have[i]["title"])
    return add(todo) if todo else 0


def cmd_restore(_):
    todo = {i: e["tier"] for i, e in load_manifest().items() if missing(e)}
    print(len(todo), "to download")
    return add(todo) if todo else 0


def cmd_library(a):
    with Editor() as ed:
        cursor, n = "", 0
        while True:
            r = ed.fab("SearchFabMyLibrary", keywords=a.words, count=24, sortBy="newest", cursor=cursor)
            if "results" not in r:
                raise SystemExit(json.dumps(r)[:600])
            for x in r["results"]:
                n += 1
                print(f"{x['listingId']}  {x['title']}  [{x['listingType']}, {x['seller']}]  added {x['addedAt'][:10]}")
            cursor = r.get("nextCursor")
            if not cursor or n >= a.count:
                break
        print(n, "shown" + (", there are more" if cursor else ", that is all"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("words")
    s.add_argument("--type", help="3d-model (also plants), material, decal, hdri")
    s.add_argument("--tags", help="Fab tags that must all match, comma separated: cliff,mossy")
    s.add_argument("--count", type=int, default=12)
    s.add_argument("--any-seller", action="store_true", help="all free listings on Fab, not only Quixel's")
    s.add_argument("--source", choices=("fab", "polyhaven"), default="fab")
    s.add_argument("--sheet", help="write the numbered pictures of the results to this JPG")
    s.add_argument("--json", action="store_true")
    s.set_defaults(run=cmd_search)
    s = sub.add_parser("show")
    s.add_argument("ids", nargs="+")
    s.set_defaults(run=cmd_show)
    s = sub.add_parser("library")
    s.add_argument("words", nargs="?", default="")
    s.add_argument("--count", type=int, default=200)
    s.set_defaults(run=cmd_library)
    s = sub.add_parser("add")
    s.add_argument("ids", nargs="+")
    s.add_argument("--tier", choices=TIERS, default="mid", help="quality of Megascans: mid = 2K textures")
    s.set_defaults(run=cmd_add)
    sub.add_parser("restore").set_defaults(run=cmd_restore)
    a = p.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    return a.run(a) or 0


if __name__ == "__main__":
    sys.exit(main())

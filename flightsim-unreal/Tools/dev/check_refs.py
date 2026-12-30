"""Finds assets that the game needs but that are not in Git: they exist on this PC only, and a clone would show the default
material or nothing. Follows the /Game/ names in the files, starting at the map, the C++ code, the settings and the data files.

    python Tools/dev/check_refs.py            what is needed but untracked or missing; exit code 1 when there is anything
    python Tools/dev/check_refs.py --unused   also: untracked assets that nothing needs, with their size
"""
import bisect, os, re, subprocess, sys

PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NAME = re.compile(rb"/Game/[A-Za-z0-9_\-/]+")


def git(*args):
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=PROJECT, capture_output=True, text=True, encoding="utf-8").stdout.splitlines()


def main():
    files = {}
    for root, _, names in os.walk(os.path.join(PROJECT, "Content")):
        for n in names:
            if n.endswith((".uasset", ".umap")):
                rel = os.path.relpath(os.path.join(root, n), PROJECT).replace("\\", "/")
                files["/Game/" + rel[len("Content/"):].rsplit(".", 1)[0]] = rel
    lower = {k.lower(): k for k in files}
    tracked = set(git("ls-files", "Content"))
    changed = set(git("diff", "HEAD", "--name-only", "--relative", "--", "Content"))

    seeds, folders, missing = {"/Game/Maps/Island": "map", "/Game/Maps/Tormenta": "map"}, set(), {}
    for top, ends in (("Source", (".cpp", ".h")), ("Config", (".ini",)), ("Content/Data", (".csv", ".json", ".txt"))):
        for root, _, names in os.walk(os.path.join(PROJECT, top)):
            for n in names:
                if n.endswith(ends):
                    for m in NAME.findall(open(os.path.join(root, n), "rb").read()):
                        name = m.decode()
                        if name.lower() in lower:
                            seeds.setdefault(name, n)
                        else:       # a name put together at run time: everything that begins like it counts, but not all of /Game/Flight/
                            folders.add((name.lower(), n))
    for k in files:
        for f, n in folders:
            if f.count("/") >= 4 and k.lower().startswith(f):
                seeds.setdefault(k, n)

    names = sorted(lower)
    numbers = {}        # a file stores the number at the end of a name apart from it: tier_2 as "tier" and 2
    for k in files:
        numbers.setdefault(re.sub(r"_\d+$", "", k.lower()), []).append(k)

    def beginning(name):
        """folders"""
        i = bisect.bisect_left(names, name)
        return i < len(names) and names[i].startswith(name)

    seen, todo = {}, [(lower.get(k.lower(), k), v) for k, v in seeds.items() if k.lower() in lower]
    while todo:
        name, why = todo.pop()
        if name in seen:
            continue
        seen[name] = why
        for m in set(NAME.findall(open(os.path.join(PROJECT, files[name]), "rb").read())):
            ref = lower.get(m.decode().lower())
            if ref and ref not in seen:
                todo.append((ref, name))
            numbered = [] if ref else numbers.get(m.decode().lower(), [])
            todo += [(n, name) for n in numbered if n not in seen]
            if not ref and not numbered and m.decode().count("/") > 2 and not beginning(m.decode().lower()):
                missing.setdefault(m.decode(), name)

    size = lambda k: os.path.getsize(os.path.join(PROJECT, files[k])) / 1e6
    bad = sorted(k for k in seen if files[k] not in tracked)
    print(f"{len(seen)} assets needed, {len(bad)} of them not in Git ({sum(map(size, bad)):.0f} MB), {sum(files[k] in changed for k in seen)} changed and not committed")
    for k in sorted(k for k in seen if files[k] in changed):
        print("  changed: " + files[k])
    for k in bad:
        print(f"  {files[k]}   <- {seen[k]}")
    # old names stay in the name table of a file after the reference is gone, so these are hints, not errors
    print(f"{len(missing)} names without a file (leftovers or real gaps):")
    for k, v in sorted(missing.items())[:60]:
        print(f"  {k}   <- {v}")
    if "--unused" in sys.argv:
        rest = sorted(k for k in files if files[k] not in tracked and k not in seen)
        print(f"{len(rest)} untracked assets that nothing needs ({sum(map(size, rest)):.0f} MB):")
        for k in rest:
            print("  " + files[k])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

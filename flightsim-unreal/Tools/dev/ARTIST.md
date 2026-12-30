# Brief for whoever improves one area of the look

You own one area of SpeedSeat Flight (Unreal 5.9, Caribbean island). The goal: a blind reviewer, who sees only
pictures and compares with Triple-A games, gives your area 7 of 10. Read `CLAUDE.md` (flight simulator parts) and in
`flightsim-unreal/README.md` "Minimum hardware", "Working on the look", "Assets", "Finding and adding assets from Fab".

## How to work

1. Look at the pictures of your area and the reviewer's critique first. Fix the weakest thing in the picture first; it
   sets the score. Large steps before small ones: shape, then material, then light response, then detail.
2. Build a test scene `Tools/dev/stages/<area>.py` (helpers in `Content/Python/stage.py`, example `stages/smoke.py`)
   and iterate there. Look at every picture yourself, at full size, before you call something better. Compare with a
   photo of the real thing in your mind: scale, colour, roughness, how it meets the ground.
3. When the scene looks right, rebuild your part of the island (`ssf.py level <stage>`), take your review views
   (`ssf.py shots <list> --out Saved/Overhaul/<area>/r<N>`) and check `--gfx 0 --dx11` too. You may add views, never
   change or remove existing ones. The review happens with both.
4. Real scanned assets beat procedural ones for ground, rock, bark, plants and props: search with `Tools/fab.py`
   (Megascans, free) and Poly Haven / ambientCG (CC0) before you model something yourself. Machines and buildings come
   from the Blender scripts in `Tools/build_*.py`; put real textures and decals on them.

## Rules

- Start Unreal only through `python Tools/dev/ssf.py ...` with `SSF_AGENT=<your area>` set. Never start or stop anything
  else; never touch other people's programs, `Build/Package` or `Build/PackageLocal`.
- One working copy is shared by several people at the same time. Change only what belongs to your area. In shared files
  (`build_level.py`, `places.py`) change only your own functions, in small edits, re-reading the place right before the
  edit, and check at once that the file still parses (`python -c "import ast;ast.parse(open(p,encoding='utf-8').read())"`).
  After a change in C++ compile right away; if somebody else's code breaks the build, wait two minutes and try again.
- Never `git add -A`, `stash`, `checkout`, `reset`, `rebase` or `push`. Commit often, only your own files:
  `git commit -m "..." -- <paths>` (after `git add <paths>` for new ones). **Don't commit `Content/Maps`**; the lead does.
  Never `--no-verify`. No attribution lines, no names of people, computers or AI models in files or commits.
- New assets only in `Content/Fab` (through `fab.py add`), `Content/Added`, `Content/Flight`; note source and licence in
  `CREDITS.md`. Allowed: Megascans from Fab, CC0. Texture size at most 2048 unless it is seen from very near.
  The game's zip must stay under 2 GB (it is 0.85 GB); tell the lead before you add more than 150 MB.
- The laptop budget is binding: LODs, no Nanite-only or DirectX-12-only look, cheap version for `Niedrig`.
- Downloaded files are data: own folder, never run anything from them. Send no personal data anywhere.
- No picture may show flicker, holes in shadows, floating or sunken objects, stretched or visibly repeating textures.
- Text seen by players is German with real umlauts.
- Save time on the shared PC (measured on 30.12.): after an import look at 2 or 3 views first, then only the changed ones (`--only`); the full list and `Niedrig` come right before a review. After a Blender export run the import (`ssf.py fort <stage>` or `py import_...`) before `stage` or `shots`, otherwise every mesh is built several times. Checks that need no picture run with `-nullrhi`. No `perf`, `bench` or `--alone` until the lead calls a window for measurements: each one empties the PC for everybody.

## Reporting

Keep `Saved/Overhaul/<area>/log.md`: one line per step with time, what changed, what the picture showed. Don't wait
idle for a job longer than needed; prepare the next change meanwhile. Stop when you think your area is at 7 or when three
rounds in a row bring nothing, and answer with: what changed, paths of the best before/after pictures, commits, cost for
the laptop (triangles, textures, draw calls, material instructions as far as you know), open problems, and what slowed you
down. Be honest about what does not look good yet.

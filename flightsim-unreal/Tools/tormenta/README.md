# Models of Isla Tormenta made with Blender scripts

Vehicles, buildings and props for the military island, in addition to `build_fort_vehicles.py` and `build_fort_buildings.py`. Nothing is downloaded: surfaces,
markings and shapes are computed, so everything can be made on any PC and in the cloud (`pip install bpy` is enough instead of Blender).

```
python Tools/tormenta/textures.py                                   # once: 20 surfaces, camouflage, markings -> Tools/out/tormenta/tex
blender -b -P Tools/tormenta/build.py -- [name,name...]             # FBX with 3 LODs and collision -> Tools/out/tormenta/mesh
python Tools/tormenta/build.py <name> --pics 35,215 [--close] [--lod 1]      # pictures -> Tools/out/tormenta/pics (python with bpy, or blender -b -P)
python Tools/tormenta/build.py --list | --check [name]                # own options always after "--" when Blender runs it; without "--" all models are built
python Tools/dev/ssf.py py Content/Python/import_tormenta.py        # into Unreal: /Game/Flight/Fort/Models
```

| File | What |
|---|---|
| `textures.py` | `SLICES` (surfaces), `DECALS` (signs, numbers, emblem, dials: names there) |
| `kit.py` | the tools: class `T`, surfaces `CAMO`, `OLIVE`, `STEEL`, `WOOD` ...; read it before modelling |
| `markings_*.py` | signs and lettering of one area, 256 px high strip each; `textures.py decals` after a change (and a new build: places move) |
| `view.py` | preview light and the same surface formula as in Unreal |
| `vehicles_*.py`, `buildings_*.py`, `props_*.py` | the models: functions with `@model(size in metres)`; a new file is found by itself |

## How a model is made
- One function builds all LODs. Bevels, sides of round things, backs of sheets and small parts vanish by themselves; then `thin()` reduces LOD 1 to 25 % and
  LOD 2 to 5.5 % of the triangles. Put rivets, thin bars and other extras into `if t.lod == 0:`. Never leave out something large in one LOD only.
- Axes: +X front, +Y left, +Z up, metres, origin on the ground in the middle. `with t.at(x, y, z, yaw=..)` and `with t.on(origin, x, y)` set a local frame,
  `for s in t.sides():` mirrors (+y written, both sides built; letters stay readable).
- Faces are counter-clockwise seen from outside. `grid(fn)`: outside = du x dv. A surface that looks dark or vanishes in the picture is inside out.
- `t.solid(points)` adds collision shapes. Large boxes and round bodies make their own; without any there is one block around the model (`blocks=False`: none).
- `glass` needs something behind it. Windows of a building without a room: `PANE`.
- `t.decal(name, centre, reading direction, up, width)`: `lift` or the centre must lie outside of raised parts, `bend=True` follows a curved surface.
- Budget of LOD 0: vehicles 15 000 to 45 000 triangles, buildings 5 000 to 30 000, props 300 to 12 000, more only for a piece
  that stands there once.
- Unreal draws only the front of a face. `T._outside()` looks at every model from all sides, turns what was built inside out and gives open sheets a back.
  It does not touch markings made with `t.poly(.., DECAL)`: a marking that reads mirrored is inside out and would be invisible in the game.
- Not tintable (colour is ignored, `shade` works): `wood`, `log`, `endgrain`, `plywood`, `earth`, `brick`. Round wood: `rod` and `tube` turn `WOOD` into `log` from
  4 cm radius on. `cast` is smooth concrete, `CONC` shows the boards of its formwork and looks like wood on small things.
- `view.py` and `Content/Python/import_tormenta.py` contain the same formulas for surface and glass, and `CAMO_M`: change both.

## Review
A model is finished when somebody who sees only pictures (whole from front left and back, two near views, 2 to 10 m away) gives it 7 of 10, after five rounds at the latest.
Reviews of the same model differ by half a point to one point. What cost the most points: box and cylinder kits, cloth like sheet metal, stones and tyres with facets,
stamped dirt with hard ends, signs that are covered or too small, parts that end in the air.

## Into the game
1. `textures.py`, `build.py` (about 2 minutes in four parts at the same time), `import_tormenta.py`. `... import_tormenta.py ONLY=name,name` imports single models.
2. `python Tools/dev/ssf.py` test scene `tormenta`: each model alone (`Tools/dev/stages/tormenta.py`).
3. Places on the island: lists in `Tools/fort_buildings_places.py`. Only what is placed is packaged.
4. Commit the new assets in `Content/Flight/Fort/Models` (they go into Git LFS by themselves).

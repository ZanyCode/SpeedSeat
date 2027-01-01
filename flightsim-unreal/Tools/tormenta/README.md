# Models of Isla Tormenta made with Blender scripts

Vehicles, buildings and props for the military island, in addition to `build_fort_vehicles.py` and `build_fort_buildings.py`. Nothing is downloaded: surfaces,
markings and shapes are computed, so everything can be made on any PC and in the cloud (`pip install bpy` is enough instead of Blender).

```
python Tools/tormenta/textures.py                                   # once: 16 surfaces, camouflage, markings -> Tools/out/tormenta/tex
blender -b -P Tools/tormenta/build.py -- [name,name...]             # FBX with 3 LODs and collision -> Tools/out/tormenta/mesh
python Tools/tormenta/build.py <name> --pics 35,215 [--close] [--lod 1]      # pictures -> Tools/out/tormenta/pics (python with bpy, or blender -b -P)
python Tools/tormenta/build.py --list | --check [name]
python Tools/dev/ssf.py py Content/Python/import_tormenta.py        # into Unreal: /Game/Flight/Fort/Models
```

| File | What |
|---|---|
| `textures.py` | `SLICES` (surfaces), `DECALS` (signs, numbers, emblem, dials: names there) |
| `kit.py` | the tools: class `T`, surfaces `CAMO`, `OLIVE`, `STEEL`, `WOOD` ...; read it before modelling |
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
- Budget of LOD 0: vehicles 15 000 to 45 000 triangles, buildings 5 000 to 30 000, props 300 to 6 000, things that stand there in numbers below 2 500.

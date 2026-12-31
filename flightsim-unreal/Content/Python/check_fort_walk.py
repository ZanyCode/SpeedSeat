"""Can one walk through the buildings of Isla Tormenta? Follows the routes below with the measures of WalkModel.h against the collision of the level
(python Tools/dev/ssf.py py Content/Python/check_fort_walk.py; changes nothing)"""
import math
import os

import unreal

STEP, RADIUS = 0.45, 0.28                        # what a walker climbs, how wide he is (m)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Tormenta")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():          # a freshly opened level still builds its meshes: asking for them waits
    for k in a.get_components_by_class(unreal.StaticMeshComponent):
        if k.static_mesh:
            k.static_mesh.get_num_triangles(0)
CX, CY = 1500.0, 11000.0
A0, B0, TURN = -math.pi / 2 + 0.55, math.pi / 2 + 0.55, 4 + 5 / 24
TURN2 = round((8 + ((-B0) % (2 * math.pi)) / (2 * math.pi)) * 20) / 20
spiral = lambda cx, cy, r, a, t, n: [(cx + r * math.cos(a + 2 * math.pi * t * i / n), cy - r * math.sin(a + 2 * math.pi * t * i / n)) for i in range(n + 1)]      # noqa: E731
END = A0 + 2 * math.pi * TURN
ROUTES = {
    "control room": (60.0, [(455, 330), (474, 330), (500, 330), (524, 330), (524, 326.4), (520.5, 324), (520.5, 320.2)]),
    "dormitory": (60.0, [(505, 330), (511.8, 330), (511.8, 335.5)]),
    "mess": (60.0, [(505, 330), (524.9, 330), (524.9, 333.5)]),
    "office": (60.0, [(505, 330), (535.7, 330), (535.7, 336)]),
    "store": (60.0, [(505, 330), (544.8, 330), (544.8, 336)]),
    "secret hall": (60.0, [(505, 330), (537.4, 330), (537.4, 326.3), (560, 326.3), (567, 326.3), (567, 319)]),
    "tunnel and silo": (60.0, [(505, 330), (558.2, 330), (659, 270), (760, 210), (760, 66.5), *spiral(760, 60, 7.65, A0, TURN, 200), (760 + 11.5 * math.cos(END + 0.14), 60 - 11.5 * math.sin(END + 0.14))]),
    "pen": (2.0, [(515, -347), (560, -347), (596, -347), (607, -347), (607, -313), (597.5, -313), (597.5, -301), *spiral(597.5, -297.5, 3.85, B0, TURN2, 400), (603, -297.5), (608, -297.5), (612, -297.5)]),
    "pen quay north": (2.0, [(515, -313), (590, -313)]),
    "shelter 2": (16.0, [(-760, 716), (-735, 716), (-703, 716)]),
    "radar dome": (262.0, [(824, 640), (833, 640), (838, 640)]),
    "apron": (16.0, [(-900, 250), (-800, 250), (-800, 400)]),
    "camp gate": (22.0, [(-376, 200), (-440, 200), (-480, 160)]),
    "gangway boat 1": (3.4, [(-199, -397.58), (-193.2, -397.58)]),
    "gangway boat 2": (3.4, [(-199, -162.42), (-193.2, -162.42)]),
    "gangway submarine": (2.0, [(548.2, -346), (548.2, -331.5)]),
}
V = lambda x, y, z: unreal.Vector((x + CX) * 100, (y + CY) * 100, z * 100)      # noqa: E731
S, VIS, NONE = unreal.SystemLibrary, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, unreal.DrawDebugTrace.NONE


def hit(h):
    """(height m, name) of a trace or None"""
    if not h:
        return None
    t = h.to_tuple()
    a = next((v for v in t if isinstance(v, unreal.Actor)), None)
    return t[4].z / 100, a.get_actor_label() if a else "?"


# the editor keeps a second ground without holes; the game has the holes (seen with -fortcheck). Where fort_holes.r8 is 255 the landscape does not count here
HOLES = open(os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "fort_holes.r8"), "rb").read()
LAND = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.LandscapeProxy)]
off = lambda x, y: LAND if HOLES[int((y + 2520) // 2.5) * 2017 + int((x + 2520) // 2.5)] == 255 else []      # noqa: E731


out, bad = [], 0
for name, (z, pts) in ROUTES.items():
    trouble, way, last, top = [], 0.0, None, None
    for k, ((ax, ay), (bx, by)) in enumerate([*zip(pts[:-1], pts[1:]), *zip(pts[::-1][:-1], pts[::-1][1:])]):          # there and back
        if k == len(pts) - 1:
            top = z
        L = math.hypot(bx - ax, by - ay)
        n = max(1, math.ceil(L / 0.2))
        for i in range(n):
            x, y = ax + (bx - ax) * (i + 1) / n, ay + (by - ay) * (i + 1) / n
            g = hit(S.line_trace_single(W, V(x, y, z + 0.9), V(x, y, z - 1.6), VIS, False, off(x, y), NONE, True))
            way += L / n
            if not g:
                trouble.append(f"no floor at {x:.1f},{y:.1f},{z:.1f}")
                continue
            if g[0] - z > STEP and last:
                trouble.append(f"step {g[0] - z:.2f} at {x:.1f},{y:.1f},{z:.1f} ({g[1]})")
            z = g[0]
            if last:
                h = hit(S.capsule_trace_single(W, V(*last), V(x, y, z + 1.17), RADIUS * 100, 65.0, VIS, False, off(x, y) or off(last[0], last[1]), NONE, True))
                if h:
                    trouble.append(f"blocked at {x:.1f},{y:.1f},{z:.1f} by {h[1]}")
            last = (x, y, z + 1.17)
    bad += bool(trouble)
    seen = []
    for t in trouble:
        if not seen or t.split(" at")[0] != seen[-1].split(" at")[0]:
            seen.append(t)
    out.append(f"{'FAIL' if trouble else 'ok  '} {name}: {way:.0f} m there and back, ends at z {top:.1f}" + "".join("\n       " + t for t in seen[:6]) + (f"\n       ({len(trouble)} in all)" if trouble else ""))
unreal.log_warning("fort walk\n" + "\n".join(out))
if bad:
    raise RuntimeError(f"{bad} routes are not free:\n" + "\n".join(out))

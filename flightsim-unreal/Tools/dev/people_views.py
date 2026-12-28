"""Writes Tools/shots/review/12_people.txt: every kind of person in the village and on the apron as the player sees them: from 7 metres, three of them from 3.6; noon and evening.

    python Tools/dev/ssf.py py Tools/dev/people_views.py          after every island build that moves people (reads the map only)

The cameras stand where nothing hides the person in the map as it is built, so these views, unlike the others, change with the people.
"""
import math
import os

import unreal

OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "shots", "review", "12_people.txt")
CENTRE = (-2252, -1200)                                        # square of the village, north and east in metres
RUNWAY, HEADING = (-650, -2700), math.radians(30)
CLOSE = ("woman", "sit", "carry")
APRON = (("marshal", -331, -98.5, 150, 7), ("mech_talk", -269.5, -124.75, 95, 7), ("stand_woman", -423.2, -73.0, 110, 7), ("porter", -240, -112, 250, 7), ("walk", -372, -104, 60, 7))
EVENING = ("dorf_sit", "dorf_talk", "dorf_carry", "dorf_shopper", "dorf_walk", "vorfeld_marshal", "vorfeld_mech_talk", "vorfeld_porter")

if not unreal.EditorLevelLibrary.get_editor_world().get_path_name().startswith("/Game/Maps/Island"):
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
world = unreal.EditorLevelLibrary.get_editor_world()
people, plants = [], []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
        if c.static_mesh and c.static_mesh.get_name().startswith("person_"):
            for i in range(c.get_instance_count()):
                t = c.get_instance_transform(i, True)
                people.append((c.static_mesh.get_name()[7:], t.translation.x / 100, t.translation.y / 100, t.translation.z / 100, t.rotation.rotator().yaw))
        elif c.static_mesh and c.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION:      # leaves without a body hide people as well
            b = c.static_mesh.get_bounding_box()
            size = max(b.max.x - b.min.x, b.max.y - b.min.y) / 200
            if b.max.z < 90 or size > 6:
                continue
            for i in range(c.get_instance_count()):
                t = c.get_instance_transform(i, True)
                q = (t.translation.x / 100, t.translation.y / 100, .75 * size * t.scale3d.x)
                if math.hypot(q[0] - CENTRE[0], q[1] - CENTRE[1]) < 420:
                    plants.append(q)


def hidden(c, x, y):
    """another person or a plant stands in the line of sight"""
    L = math.hypot(x - c[0], y - c[1])
    u, v = (x - c[0]) / L, (y - c[1]) / L
    for px, py, r in [(p[1], p[2], .55) for p in people if math.hypot(p[1] - x, p[2] - y) > .05] + plants:
        a = (px - c[0]) * u + (py - c[1]) * v
        if -.4 < a < L - .1 and abs((px - c[0]) * v - (py - c[1]) * u) < r:
            return True
    return False


def free(a, b):
    h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(*[v * 100 for v in a]), unreal.Vector(*[v * 100 for v in b]), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                               unreal.DrawDebugTrace.NONE, True)
    return h is None or not h.to_tuple()[0]


def view(name, x, y, z, yaw, d):
    a = math.radians(yaw)
    c = (x + d * math.cos(a), y + d * math.sin(a), z + 1.6)
    return c, "%s, %.2f, %.2f, %.2f, %.1f, %d, 50" % (name, *c, math.degrees(math.atan2(y - c[1], x - c[0])), -9 if d < 5 else -6)


views = {}
for n, x, y, z, yaw in sorted(people, key=lambda p: math.hypot(p[1] - CENTRE[0], p[2] - CENTRE[1])):
    if "dorf_" + n in views or math.hypot(x - CENTRE[0], y - CENTRE[1]) > 400:
        continue
    small = n.startswith("child")
    for off, d in [(o, d) for d in ((3.6,) if n in CLOSE else (7, 6, 5, 4)) for o in (22, -22, 40, -40, 0, 58, -58)]:
        c, line = view("dorf_" + n, x, y, z, yaw + off, d)
        u, v = math.cos(math.radians(yaw + off)), math.sin(math.radians(yaw + off))
        if hidden(c, x, y):
            continue
        # nothing large beside the line of sight either: a pillar next to the camera fills half the picture
        if not all(free(c, (c[0] - .75 * d * u - s_ * .42 * d * v, c[1] - .75 * d * v + s_ * .42 * d * u, z + h)) for s_ in (-1, -.5, .5, 1) for h in (1.1, 1.6)):
            continue
        if all(free(c, (x + .5 * u - s * v, y + .5 * v + s * u, z + h)) for s, h in (((0, 1.0), (0, .7), (0, .3), (.2, .8), (-.2, .8)) if small else ((0, 1.6), (0, 1.2), (0, .4), (.3, 1.0), (-.3, 1.0)))) and free(c, (c[0] + .8 * u, c[1] + .8 * v, c[2])):
            views["dorf_" + n] = line
            break
f, r = (math.cos(HEADING), math.sin(HEADING)), (-math.sin(HEADING), math.cos(HEADING))
for n, along, lat, yaw, d in APRON:
    views["vorfeld_" + n] = view("vorfeld_" + n, RUNWAY[0] + f[0] * along + r[0] * lat, RUNWAY[1] + f[1] * along + r[1] * lat, 6.0, 30 + yaw, d)[1]
lines = list(views.values()) + [views[n].replace(n, n + "_abend@17.6", 1) for n in EVENING if n in views]
with open(OUT, "w", encoding="utf-8", newline="\n") as o:
    o.write("# people from 7 metres, three from 3.6, noon and evening, written by Tools/dev/people_views.py for the map as built\n" + "\n".join(lines) + "\n")
print("PEOPLE", len(people), "in the map,", len(lines), "views")

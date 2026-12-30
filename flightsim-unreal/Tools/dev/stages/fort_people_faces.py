"""Faces of the garrison: gaze, lids and mouth in some clips, the sailors, skin close up.  SSF_FORT_TRIAL=<folder> shows a trial build without touching the game's figures."""
import importlib

import import_fort_people as F
import stage

importlib.reload(F)
stage.new("fort_people_faces", ground="dirt")
K, J = F.meshes(), F.info()
FIG = J["figures"]
NAVY, BLUE = (.030, .040, .060), (.06, .08, .11)


def put(n, clip, at, yaw, look="", phase=.2, still=False, **o):
    bits = sum(J["gear"][g] for g in look.split("+") if g) | J["clips"][clip]["item"] & sum(J["gear"][g] for g in FIG[n]["gear"])
    d = F.data(clip, bits, phase, J=J, **o)
    F.group(K[n], [(at, yaw, 1, d[:12] + [0.0] + d[13:] if still else d)])


# row 1: everybody bareheaded or with the first look
for i, n in enumerate(FIG):
    put(n, "stand", (0, i * .75, 0), 6 * (i % 3 - 1), FIG[n]["look_names"][0], i * .37 % 1)
# two who talk, one who listens, seen from the side
put("soldier_d", "talk", (10, 0, 0), 0, "", .1)
put("soldier_f", "listen", (11.3, 0, 0), 180, "", .5)
put("soldier_g", "clipboard", (10, 3, 0), 0, "", .3)
put("officer", "welcome", (10, 5, 0), 0, "moustache", .3)
put("sport", "look_up", (10, 7, 0), 0, "", .3)
put("soldier_d", "sunbathe", (10, 9, 0), 90, "", .3)
# the crew: six heads instead of one
S = F.STRIPES
for i, (n, look, clip, top, low) in enumerate((("sailor", "sailor", "stand", None, None), ("soldier_b", "sailor", "pockets", S, NAVY), ("mechanic_f", "sailor", "guard", S, NAVY), ("sport", "sailor+moustache", "stand", S, NAVY),
                                               ("soldier_d", "sailor", "talk", S, NAVY), ("radar", "sailor", "listen", S, NAVY), ("mechanic_m", "", "stand", BLUE, BLUE), ("sailor", "scarf", "pockets", None, (.24, .19, .10)))):
    put(n, clip, (20, i * 1.0, 0), 8 * (i % 3 - 1), look, i * .29 % 1, top=top, low=low)
for i in range(4):
    stage.cam(f"row{i}", (1.25, .75 + i * 3 * .75, 1.62), look=(0, .75 + i * 3 * .75, 1.58), fov=62)
stage.cam("talk", (10.65, -1.5, 1.62), look=(10.65, 0, 1.5), fov=60)
stage.cam("board", (11.1, 3.5, 1.55), look=(10.1, 3, 1.45), fov=50)
stage.cam("officer", (11.4, 5, 1.62), look=(10, 5, 1.45), fov=50)
stage.cam("up", (11.0, 7.3, 1.62), look=(10, 7, 1.55), fov=50)
stage.cam("sun", (11.1, 8.6, 1.2), look=(10, 8.7, .15), fov=60)
stage.cam("crew_a", (22.6, 1.5, 1.6), look=(20, 1.5, 1.05), fov=78)
stage.cam("crew_b", (22.6, 5.5, 1.6), look=(20, 5.5, 1.05), fov=78)

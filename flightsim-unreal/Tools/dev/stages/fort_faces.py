"""The faces of the garrison from talking distance: thirteen heads in a row in the shade and in the sun, hands, seated people. Quick check of the material."""
import importlib

import unreal

import kit
import stage

importlib.reload(kit)
import import_people  # noqa: E402
importlib.reload(import_people)
import import_fort_people as F  # noqa: E402
importlib.reload(F)

stage.new("fort_faces", ground="dirt")
K, J = F.meshes(), F.info()
names = [n for n in J["figures"] if n in K]


def put(n, clip, at, yaw, bits=0, phase=.3):
    F.group(K[n], [(at, yaw, 1, F.data(clip, bits | J["clips"][clip]["item"] & J["figures"][n]["owned"], phase, J=J))])


for i, n in enumerate(names):
    put(n, "stand", (0, i * .62, 0), 0, 0, (i * .37) % 1)                                  # sun behind them, bare heads
    put(n, "stand", (-20, i * .62, 0), 180, J["figures"][n]["looks"][0], (i * .37) % 1)    # sun in the face, as they walk about
for k in range(5):
    y = (k * 3 + 1) * .62
    stage.cam(f"shade{k}", (1.35, y, 1.66), look=(0, y, 1.62), fov=58)
    stage.cam(f"sun{k}", (-21.35, y, 1.66), look=(-20, y, 1.62), fov=58)
for i, clip in enumerate(("listen", "guard", "mug", "stir", "chess", "eat", "cards", "table", "stand", "pockets", "console", "work")):
    n = next((q for q in ("soldier_d", "cook", "sailor", "sport", "radar", "soldier_b") if J["figures"][q]["owned"] & J["clips"][clip]["item"] or not J["clips"][clip]["item"]), "soldier_d")
    put(n, clip, (-20 + 1.7 * (i // 4) * 4, -12 + 1.5 * (i % 4), 0), 180, 0)
for k in range(3):
    x = -20 + 6.8 * k
    stage.cam(f"hands{k}", (x - 2.4, -9.75, 1.35), look=(x, -9.75, 1.0), fov=88)
# everybody in the middle of a sip, seen from both sides: a forearm that swings through the chest is noticed at once with short sleeves
for i, n in enumerate(names):
    for r, turn in enumerate((-35, 60)):
        d = F.data("mug", J["clips"]["mug"]["item"], .56, J=J)
        d[12] = 0.0
        F.group(K[n], [((-45 - 6 * r, i * .9, 0), 180 + turn, 1, d)])
for r in range(2):
    for k in range(3):
        y = (k * 5 + 2) * .9
        stage.cam(f"sip{r}{k}", (-45 - 6 * r - 2.9, y, 1.5), look=(-45 - 6 * r, y, 1.2), fov=76)

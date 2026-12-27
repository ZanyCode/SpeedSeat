"""The building kit: every house with a yard, small things, people and boats; a piece of street with the ground decal needs the island."""
import importlib

import unreal

import stage
import kit

importlib.reload(kit)
stage.new("village", ground="dirt")
K = kit.meshes()


def row(names, x, y0, gap, yaw):
    y = y0
    for n in names:
        s = K[n].get_bounding_box()
        w = (s.max.y - s.min.y) / 100
        stage.put(K[n], (x, y + w / 2, 0.0), yaw)
        y += w + gap


A = ["house_small", "house_cottage", "house_stilt", "house_two", "house_colonial", "house_block", "hut_fisher"]
row(A, 0, -48, 3.5, 180)
row(["shop", "church", "hotel", "market", "school"], 34, -48, 5, 180)
row(["distillery", "warehouse", "gas_station", "beach_bar"], 74, -48, 5, 180)
row(["car", "pickup", "water_tank", "laundry_line", "bin_barrel", "crate_stack", "bench", "well", "tree_ring", "chicken", "boat_dinghy", "boat_fishing", "boat_yacht"], -16, -48, 1.8, 90)
P = ["person_stand", "person_walk", "person_woman", "person_carry", "person_sit", "person_child"]
row(P, -22, -6, 0.9, 180)
for k in range(5):
    stage.put(K["fence_garden"], (-10, -40 + k * 10, 0), 180)
    stage.put(K["wall_garden"], (-10, 12 + k * 10, 0), 180)
for k in range(4):
    stage.put(K["lamp_post"], (-12, -40 + k * 30, 0), 180)
    if k:
        stage.put(K["wire"], (-12, -55 + k * 30, 6.95), 0, (1, 3, 1))
stage.cam("street", (-26, -46, 1.8), look=(0, -20, 2.5), fov=70)
stage.cam("houses_a", (-20, -34, 3), look=(0, -34, 3), fov=70)
stage.cam("houses_b", (-22, -8, 3), look=(0, -4, 3.5), fov=70)
stage.cam("houses_c", (-22, 18, 3), look=(0, 22, 3.5), fov=70)
stage.cam("back", (22, -40, 8), look=(0, -20, 2), fov=70)
stage.cam("props", (-24, -40, 2.2), look=(-16, -30, 0.8), fov=60)
stage.cam("people", (-28, -2.5, 1.6), look=(-22, -2.5, 1.0), fov=50)
stage.cam("large", (10, 20, 16), look=(40, -10, 3), fov=75)
stage.cam("air", (-90, -90, 70), look=(20, 0, 0), fov=60)
stage.cam("night", (-22, -8, 3), look=(0, -4, 3.5), fov=70, hour=18.6)

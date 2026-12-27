"""Smallest scene: checks that the studio works."""
import stage

stage.new("smoke", ground="meadow")
stage.put("/Game/Flight/Vegetation/Plants/SM_Palm_A", (0, 0, 0))
stage.put("/Game/Flight/Vegetation/Plants/SM_RainTree_A", (8, 10, 0))
stage.put("/Game/Flight/Vegetation/Plants/SM_Bush_A", (-3, 3, 0))
stage.person((-4, -1))
stage.cam("front", (-16, -4, 1.8), look=(0, 3, 4), fov=70)
stage.cam("evening", (-16, -4, 1.8), look=(0, 3, 4), fov=70, hour=17.7)

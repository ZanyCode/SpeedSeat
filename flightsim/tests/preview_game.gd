extends Node
## Screenshot helper: runs the real game scene (main.tscn, same user args as main.gd) and
## optionally turns the cockpit head / hides the HUD for visual reviews.
##   --yaw=<deg> --pitch=<deg>   cockpit free-look angles (left / up positive)
##   --nohud                     hide the HUD CanvasLayer

var _main: Node
var _yaw := 0.0
var _pitch := 0.0


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--yaw="):
			_yaw = deg_to_rad(a.substr(6).to_float())
		elif a.begins_with("--pitch="):
			_pitch = deg_to_rad(a.substr(8).to_float())
	_main = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	add_child(_main)


func _process(_delta: float) -> void:
	var rig := _main.get_node_or_null("CameraRig")
	if rig and str(rig.get("view")) == "cockpit":
		rig.set("_look_yaw", _yaw)
		rig.set("_look_pitch", _pitch)
	var hud := _main.get_node_or_null("HUD") as CanvasLayer
	if hud and "--nohud" in OS.get_cmdline_user_args():
		hud.visible = false

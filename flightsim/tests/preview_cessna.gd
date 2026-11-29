extends Node3D
## Preview / screenshot scene for the procedural Cessna model.
##
## User args (after `--`):
##   --view=<name>   hold one camera: front34 | side | top | rear34 | cockpit | cockpit_right |
##                   front | below | close_tail | gear | close_side | close_wing | close_nose
##                   (default: cycle all views)
##   --frames=<n>    frames per view when cycling (default 8)
##   --anim          oscillate the control surfaces
##   --rpm=<value>   engine rpm (default 900)
##   --flaps=<0..1>, --elev=<-1..1>, --ail=<-1..1>, --rud=<-1..1>  static deflections
##   --stats         print triangle / draw-call statistics per view
##   --nomodel, --noshadow   hide the model / disable sun shadows (for draw-call measurements)
##   --fov=<deg>     override the camera FOV (e.g. zoom into the panel in the cockpit views)
##   --look=x,y,z    cockpit look direction in body axes (default 0,-0.1,-1)
##   --sun=<deg>     sun elevation (default 48; low values = dusk, negative = night)
##   --kt, --alt, --hdg, --pitch, --roll, --vs   instrument values

const MODEL := preload("res://scripts/aircraft/cessna_model.gd")

## Minimal stand-in for the Aircraft node: exposes the public state the model reads.
class FakeAircraft extends Node3D:
	var elevator := 0.0
	var aileron := 0.0
	var rudder := 0.0
	var flaps := 0.0
	var throttle := 0.3
	var rpm := 900.0
	var airspeed_kt := 0.0
	var altitude_ft := 0.0
	var vertical_speed_fpm := 0.0
	var heading_deg := 0.0
	var pitch_deg := 0.0
	var roll_deg := 0.0
	var on_ground := true
	var velocity := Vector3.ZERO
	var accel_body_g := Vector3(0, 1, 0)

const VIEWS := {
	"front34": [Vector3(-7.5, 2.6, -8.5), Vector3(0, 1.0, 0.3), 40.0],
	"side": [Vector3(-34.0, 1.5, 1.4), Vector3(0, 1.3, 1.4), 16.0],
	"top": [Vector3(0.01, 40.0, 1.4), Vector3(0, 1.2, 1.4), 18.0],
	"rear34": [Vector3(7.0, 3.4, 10.0), Vector3(0, 1.2, 1.0), 40.0],
	"front": [Vector3(0, 1.4, -30.0), Vector3(0, 1.3, 0), 18.0],
	"below": [Vector3(-6.0, 0.25, -3.0), Vector3(0, 1.6, 0.5), 50.0],
	"close_tail": [Vector3(-3.0, 2.2, 7.5), Vector3(0, 1.4, 5.0), 45.0],
	"gear": [Vector3(-3.5, 0.7, -3.6), Vector3(0, 0.4, -0.6), 45.0],
	"close_side": [Vector3(-4.0, 1.7, -0.6), Vector3(0, 1.4, -0.6), 45.0],
	"close_wing": [Vector3(-3.4, 3.1, 2.4), Vector3(-2.3, 2.15, 0.4), 45.0],
	"close_nose": [Vector3(-1.6, 1.5, -4.2), Vector3(0, 1.1, -2.0), 45.0],
	"cockpit": [Vector3.ZERO, Vector3.ZERO, 75.0],
	"cockpit_right": [Vector3.ZERO, Vector3.ZERO, 75.0],
}

var args := {}
var view_names: Array = []
var cam: Camera3D
var plane: FakeAircraft
var model: Node3D
var frame := 0
var t := 0.0


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--"):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1] if kv.size() > 1 else true
	_build_world()
	plane = FakeAircraft.new()
	plane.name = "Aircraft"
	plane.position = Vector3(0, 1.2, 0)
	plane.rpm = float(args.get("rpm", 900.0))
	plane.flaps = float(args.get("flaps", 0.0))
	plane.elevator = float(args.get("elev", 0.0))
	plane.aileron = float(args.get("ail", 0.0))
	plane.rudder = float(args.get("rud", 0.0))
	plane.airspeed_kt = float(args.get("kt", 0.0))
	plane.altitude_ft = float(args.get("alt", 0.0))
	plane.heading_deg = float(args.get("hdg", 0.0))
	plane.pitch_deg = float(args.get("pitch", 0.0))
	plane.roll_deg = float(args.get("roll", 0.0))
	plane.vertical_speed_fpm = float(args.get("vs", 0.0))
	add_child(plane)
	var t0 := Time.get_ticks_usec()
	model = MODEL.new()
	model.name = "CessnaModel"
	plane.add_child(model)
	if args.has("nomodel"):
		model.visible = false
	if args.has("noshadow"):
		(get_node("Sun") as DirectionalLight3D).shadow_enabled = false
	print("PREVIEW build_ms=%.1f (total incl. add_child %.1f) triangles=%d" % [
		model.get("build_ms"), (Time.get_ticks_usec() - t0) / 1000.0, model.get("triangle_count")])
	cam = Camera3D.new()
	cam.near = 0.03
	cam.far = 2000.0
	add_child(cam)
	if args.has("view"):
		view_names = [str(args["view"])]
	else:
		view_names = VIEWS.keys()
	_apply_view(view_names[0])


func _build_world() -> void:
	var env := Environment.new()
	var sky := Sky.new()
	var psm := ProceduralSkyMaterial.new()
	psm.sky_top_color = Color(0.22, 0.45, 0.82)
	psm.sky_horizon_color = Color(0.66, 0.78, 0.9)
	psm.ground_horizon_color = Color(0.55, 0.6, 0.62)
	psm.ground_bottom_color = Color(0.3, 0.32, 0.3)
	sky.sky_material = psm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 1.0
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.rotation_degrees = Vector3(-48.0, -35.0, 0.0)
	sun.light_energy = 1.25
	if args.has("sun"):
		var el := float(args["sun"])
		sun.rotation_degrees.x = -el
		sun.light_energy = clampf(1.25 * sin(deg_to_rad(maxf(el, 0.0))) / sin(deg_to_rad(48.0)), 0.05, 1.25)
		env.ambient_light_energy = clampf(0.15 + el / 48.0, 0.08, 1.0)
		env.background_energy_multiplier = env.ambient_light_energy
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 60.0
	add_child(sun)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(400, 400)
	ground.mesh = pm
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color(0.30, 0.31, 0.27)
	gm.roughness = 0.95
	ground.material_override = gm
	add_child(ground)


func _apply_view(n: String) -> void:
	var v: Array = VIEWS.get(n, VIEWS["front34"])
	cam.fov = v[2]
	if "show_pilot" in model:
		model.set("show_pilot", not n.begins_with("cockpit") or args.has("pilot"))
	if n.begins_with("cockpit"):
		cam.global_position = (model.get_node("EyePoint") as Node3D).global_position
		if args.has("eyeback"):
			cam.global_position += Vector3(0, 0, float(args["eyeback"]))
		var look := Vector3(0, -0.10, -1.0) if n == "cockpit" else Vector3(0.9, -0.15, -0.6)
		if args.has("look"):
			var lv := str(args["look"]).split(",")
			look = Vector3(float(lv[0]), float(lv[1]), float(lv[2]))
		cam.look_at(cam.global_position + plane.global_transform.basis * look, Vector3.UP)
	else:
		cam.global_position = v[0]
		cam.look_at(v[1], Vector3.UP)
	if args.has("fov"):
		cam.fov = float(args["fov"])
	cam.current = true
	print("CAM ", n, " ", cam.global_position, " fwd ", -cam.global_basis.z)


func _process(delta: float) -> void:
	t += delta
	if args.has("anim"):
		plane.elevator = sin(t * 1.3)
		plane.aileron = sin(t * 1.7)
		plane.rudder = sin(t * 1.1)
		plane.flaps = 0.5 + 0.5 * sin(t * 0.7)
		plane.airspeed_kt = 60.0 + 50.0 * sin(t * 0.3)
		plane.roll_deg = 25.0 * sin(t * 0.5)
		plane.pitch_deg = 8.0 * sin(t * 0.4)
		plane.heading_deg = fmod(t * 20.0, 360.0)
		plane.altitude_ft = 1500.0 + t * 100.0
		plane.vertical_speed_fpm = 700.0 * sin(t * 0.6)
	var per := int(args.get("frames", 8))
	var idx := frame / per
	if not args.has("view") and frame % per == 0 and idx < view_names.size():
		_apply_view(view_names[idx])
	if args.has("stats") and frame % per == per - 1 and idx < view_names.size():
		var rs := RenderingServer
		print("STATS view=%s draw_calls=%d objects=%d primitives=%d" % [view_names[idx],
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	frame += 1

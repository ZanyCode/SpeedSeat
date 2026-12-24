extends Node3D
## Ocean surface: one large plane that follows the active camera (snapped, so the
## world-space shading never swims) with the water shader. The sea-floor heights of the
## island grid are baked into a small half-float texture for depth colour and foam.

const PLANE_SIZE := 44000.0
const SNAP := 500.0

var _plane: MeshInstance3D
var _material: ShaderMaterial


func _ready() -> void:
	Island.ensure_grid()
	_material = ShaderMaterial.new()
	_material.shader = load("res://shaders/water.gdshader")
	_material.set_shader_parameter("floor_tex", _bake_floor_texture())
	_material.set_shader_parameter("floor_rect", Vector4(
		Island.GRID_X0 - Island.CELL * 0.5, Island.GRID_Z0 - Island.CELL * 0.5,
		(Island.NX + 1) * Island.CELL, (Island.NZ + 1) * Island.CELL))
	_material.set_shader_parameter("ripple_tex", WorldNoiseTextures.water_normal_texture())
	_material.set_shader_parameter("noise_tex", WorldNoiseTextures.detail_texture())

	var mesh := PlaneMesh.new()
	mesh.size = Vector2(PLANE_SIZE, PLANE_SIZE)
	mesh.subdivide_width = 31
	mesh.subdivide_depth = 31
	mesh.material = _material
	_plane = MeshInstance3D.new()
	_plane.name = "Ocean"
	_plane.mesh = mesh
	_plane.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Never cull the plane: it always surrounds the camera.
	_plane.extra_cull_margin = 16384.0
	add_child(_plane)


## Texel centres coincide with the island grid vertices (floor_rect is offset by half a cell).
func _bake_floor_texture() -> ImageTexture:
	var heights := Island.grid_heights()
	var img := Image.create_from_data(Island.NX + 1, Island.NZ + 1, false, Image.FORMAT_RF,
		heights.to_byte_array())
	img.convert(Image.FORMAT_RH)
	return ImageTexture.create_from_image(img)


func _process(_delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var p := cam.global_position
	_plane.global_position = Vector3(snappedf(p.x, SNAP), 0.0, snappedf(p.z, SNAP))

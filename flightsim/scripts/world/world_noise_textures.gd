class_name WorldNoiseTextures
## Procedurally generated, cached helper textures shared by the world shaders
## (terrain detail, water ripples, foliage). Everything is built in native code
## (FastNoiseLite / Image) so it costs only a few milliseconds at startup.

static var _detail: ImageTexture
static var _water_normal: ImageTexture


## Tileable RGB noise: R = fine fbm, G = cellular-ish blotches, B = soft large fbm.
static func detail_texture() -> ImageTexture:
	if _detail:
		return _detail
	var size := 256
	var r := _seamless_l8(size, FastNoiseLite.TYPE_SIMPLEX_SMOOTH, 0.04, 4, 11)
	var g := _seamless_l8(size, FastNoiseLite.TYPE_CELLULAR, 0.035, 2, 23)
	var b := _seamless_l8(size, FastNoiseLite.TYPE_SIMPLEX_SMOOTH, 0.012, 3, 37)
	var out := PackedByteArray()
	out.resize(size * size * 3)
	for i in size * size:
		out[i * 3] = r[i]
		out[i * 3 + 1] = g[i]
		out[i * 3 + 2] = b[i]
	var img := Image.create_from_data(size, size, false, Image.FORMAT_RGB8, out)
	img.generate_mipmaps()
	_detail = ImageTexture.create_from_image(img)
	return _detail


## Tileable normal map for small water ripples (normal in RGB, 0.5 = flat).
static func water_normal_texture() -> ImageTexture:
	if _water_normal:
		return _water_normal
	var size := 256
	var n := FastNoiseLite.new()
	n.seed = 5
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 0.03
	n.fractal_type = FastNoiseLite.FRACTAL_FBM
	n.fractal_octaves = 4
	n.fractal_gain = 0.45
	var img: Image = n.get_seamless_image(size, size, false, false, 0.1)
	img.convert(Image.FORMAT_RGBA8)
	img.bump_map_to_normal_map(6.0)
	img.generate_mipmaps()
	_water_normal = ImageTexture.create_from_image(img)
	return _water_normal


static func _seamless_l8(size: int, type: FastNoiseLite.NoiseType, freq: float, octaves: int, seed_value: int) -> PackedByteArray:
	var n := FastNoiseLite.new()
	n.seed = seed_value
	n.noise_type = type
	n.frequency = freq
	n.fractal_type = FastNoiseLite.FRACTAL_FBM
	n.fractal_octaves = octaves
	if type == FastNoiseLite.TYPE_CELLULAR:
		n.cellular_return_type = FastNoiseLite.RETURN_DISTANCE
	var img: Image = n.get_seamless_image(size, size, false, false, 0.1, true)
	img.convert(Image.FORMAT_L8)
	return img.get_data()

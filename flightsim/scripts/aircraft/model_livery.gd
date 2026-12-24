extends RefCounted
## Small procedural texture with the (fictional) registration, drawn from rectangles.

const REGISTRATION := "SS-EAT"
const UNIT := 8          # pixels per font unit; glyphs are 5 x 7 units
const STROKE := 1.15     # stroke width in units

# Glyphs as rectangles [x, y, w, h] in font units (y down).
const GLYPHS := {
	"S": [[0.6, 0, 3.8, 1], [4, 0.6, 1, 1.0], [0, 0.6, 1, 2.6], [0.6, 3, 3.8, 1], [4, 3.8, 1, 2.6],
		[0.6, 6, 3.8, 1], [0, 5.4, 1, 1.0]],
	"E": [[0, 0, 5, 1], [0, 0, 1, 7], [0, 3, 4, 1], [0, 6, 5, 1]],
	# A: two slanted strokes (segments [x0, y0, x1, y1, "/"]) and a cross bar; a flat-topped
	# box A read as "H" on the fuselage.
	"A": [[0.55, 7.0, 2.5, 0.35, "/"], [4.45, 7.0, 2.5, 0.35, "/"], [1.3, 4.1, 2.4, 1]],
	"T": [[0, 0, 5, 1], [2, 0, 1, 7]],
	"D": [[0, 0, 4, 1], [0, 0, 1, 7], [0, 6, 4, 1], [4, 0.7, 1, 5.6]],
	"-": [[0.8, 3, 3.4, 1]],
}


static func registration_texture(text: String = REGISTRATION) -> ImageTexture:
	var adv := 6.4
	var w := int(ceil((float(text.length()) * adv - 1.4 + 1.0) * UNIT))
	var h := int(8 * UNIT)
	var img := Image.create(w, h, false, Image.FORMAT_L8)
	img.fill(Color.BLACK)
	var x0 := 0.5
	for ch in text:
		var rects: Array = GLYPHS.get(ch, [])
		for r in rects:
			if r.size() == 5:
				_stroke(img, Vector2(x0 + float(r[0]), 0.5 + float(r[1])) * UNIT,
					Vector2(x0 + float(r[2]), 0.5 + float(r[3])) * UNIT, 0.5 * STROKE * UNIT)
				continue
			var rx: float = (x0 + float(r[0])) * UNIT
			var ry: float = (0.5 + float(r[1])) * UNIT
			var rw: float = float(r[2]) * UNIT
			var rh: float = float(r[3]) * UNIT
			if rw <= UNIT * 1.01:
				rw *= STROKE
			if rh <= UNIT * 1.01:
				rh *= STROKE
			img.fill_rect(Rect2i(int(rx), int(ry), int(rw), int(rh)), Color.WHITE)
		x0 += adv
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


## Anti-aliased straight stroke of half width hw (pixels) from a to b.
static func _stroke(img: Image, a: Vector2, b: Vector2, hw: float) -> void:
	var x0 := maxi(int(floorf(minf(a.x, b.x) - hw - 1.0)), 0)
	var x1 := mini(int(ceilf(maxf(a.x, b.x) + hw + 1.0)), img.get_width() - 1)
	var y0 := maxi(int(floorf(minf(a.y, b.y) - hw - 1.0)), 0)
	var y1 := mini(int(ceilf(maxf(a.y, b.y) + hw + 1.0)), img.get_height() - 1)
	var ab := b - a
	var l2 := maxf(ab.length_squared(), 1e-6)
	for y in range(y0, y1 + 1):
		for x in range(x0, x1 + 1):
			var p := Vector2(float(x) + 0.5, float(y) + 0.5)
			var t := clampf((p - a).dot(ab) / l2, 0.0, 1.0)
			var d := p.distance_to(a + ab * t)
			var v := clampf(hw + 0.5 - d, 0.0, 1.0)
			if v > img.get_pixel(x, y).r:
				img.set_pixel(x, y, Color(v, v, v))

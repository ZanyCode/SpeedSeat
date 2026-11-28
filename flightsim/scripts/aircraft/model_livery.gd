extends RefCounted
## Small procedural texture with the (fictional) registration, drawn from rectangles.

const REGISTRATION := "SS-EAT"
const UNIT := 8          # pixels per font unit; glyphs are 5 x 7 units
const STROKE := 1.15     # stroke width in units

# Glyphs as rectangles [x, y, w, h] in font units (y down).
const GLYPHS := {
	"S": [[0.6, 0, 4.4, 1], [0, 0.6, 1, 2.6], [0.6, 3, 3.8, 1], [4, 3.8, 1, 2.6], [0, 6, 4.4, 1]],
	"E": [[0, 0, 5, 1], [0, 0, 1, 7], [0, 3, 4, 1], [0, 6, 5, 1]],
	"A": [[0.6, 0, 3.8, 1], [0, 0.6, 1, 6.4], [4, 0.6, 1, 6.4], [0, 3.2, 5, 1]],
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

class_name LifeLayout
extends RefCounted
## Where the living things and the easter eggs of the Life module sit.
##
## Nothing is hard-coded to a terrain height: every site is found at runtime from the
## island contract (Island.grid_height / coast_distance, Island.CAYS / PEAKS,
## AirportLayout), so a reshaped terrain moves the props with it. All searches are
## deterministic. `sites()` is computed once and cached.
##
## Coordinates: +X east, -Z north, metres, sea level y = 0.

const VOLCANO := 0  ## index into Island.PEAKS

## Easter eggs: id -> [title, blurb, site key, discovery radius m, max AGL m, night only].
## Radii / altitudes reward low passes (the owner wants them found flying low); the big
## landmarks can be spotted from higher up and lure the pilot down.
const EGGS := [
	["shipwreck", "Wreck of the 'Santa Maria'", "Ran aground on the reef in 1641. Still waiting for a tow.", "shipwreck", 320.0, 170.0, false],
	["pirates", "Skull Cay Pirate Hideout", "X marks the spot. The crew is on a rum break.", "pirate_cay", 330.0, 180.0, false],
	["speedseat", "The SpeedSeat Monument", "Written in stone on the volcano. Hold on tight!", "letters", 420.0, 260.0, false],
	["throne", "The Throne of Speed", "A 12 m racing seat. Harness not included.", "throne_cay", 300.0, 170.0, false],
	["turtle", "Big Shelly, the Giant Sea Turtle", "120 years old and still faster than the ferry.", "turtle", 320.0, 160.0, false],
	["castaway", "Castaway Cay", "Someone has been waiting a long time for a pilot.", "castaway_cay", 300.0, 170.0, false],
	["bottle", "Message in a Bottle", "\"Wish you were here. P.S. Bring snacks.\"", "bottle", 170.0, 90.0, false],
	["duck", "The Giant Rubber Duck", "Escaped from a very, very large bathtub.", "duck", 280.0, 160.0, false],
	["falls", "Hidden Falls & Rainbow Pool", "A secret jungle pool on the volcano slopes.", "falls", 360.0, 200.0, false],
	["lighthouse", "Punta Este Lighthouse", "Keeping sailors (and pilots) off the rocks since 1887.", "lighthouse", 360.0, 200.0, false],
	["electra", "The Lost Electra", "Last radio call: \"Island ahead, looks lovely.\"", "crash", 300.0, 170.0, false],
	["kraken", "Here Be the Kraken", "It only wanted to borrow the dinghy.", "kraken", 360.0, 200.0, false],
	["ufo", "Close Encounter over the Crater", "They come for the cows. Every night. Since 1962.", "ufo", 420.0, 260.0, true],
]

static var _sites := {}


static func eggs() -> Array:
	return EGGS


## Site table: key -> Dictionary with at least "pos" (Vector3, ground / water level) and
## usually "dir" (Vector2 seaward or downhill direction in XZ).
static func sites() -> Dictionary:
	if not _sites.is_empty():
		return _sites
	Island.ensure_grid()
	var s := {}
	var cays := Island.CAYS
	var peak: Vector4 = Island.PEAKS[VOLCANO]
	var vc := Vector2(peak.x, peak.y)

	# Cays: castaway (SW), throne (SE), pirate (NW). Sorted by position so a reordered
	# constant keeps the roles.
	var cl: Array = []
	for c in cays:
		cl.append(Vector2(c.x, c.y))
	var castaway: Vector2 = _pick(cl, func(p: Vector2) -> float: return -p.x + p.y)
	var pirate: Vector2 = _pick(cl, func(p: Vector2) -> float: return -p.y - p.x * 0.3)
	var throne: Vector2 = _pick(cl, func(p: Vector2) -> float: return p.x + p.y)
	s["castaway_cay"] = _land_site(castaway)
	s["pirate_cay"] = _land_site(pirate)
	s["throne_cay"] = _land_site(throne)
	# The pirate galleon rides at anchor in the channel between the cay and the main
	# island, broadside to pilots coming over from the volcano side.
	var to_main := (vc - pirate).normalized()
	var shp := pirate + to_main * 110.0
	for i in 60:
		if Island.grid_height(shp.x, shp.y) < -1.5:
			break
		shp += to_main * 4.0
	s["pirate_ship"] = {"pos": Vector3(shp.x, 0.0, shp.y), "dir": to_main}

	# Shipwreck: reef crest south of the airport.
	s["shipwreck"] = _reef_site(Vector2(140.0, AirportLayout.RUNWAY_CENTER.z + 300.0), Vector2(0.0, 1.0))

	# SPEEDSEAT letters: south face of the volcano, facing the airport.
	s["letters"] = _letters_site(vc)

	# UFO above the crater.
	s["ufo"] = {"pos": Vector3(vc.x, Island.grid_height(vc.x, vc.y), vc.y), "dir": Vector2(0, 1)}

	# Waterfall: steepest concave (valley) spot on the volcano flanks.
	s["falls"] = _falls_site(vc, peak.z)

	# Lighthouse: eastern-most land point.
	s["lighthouse"] = _extreme_land(Vector2(1.0, 0.05))

	# Crashed Electra: north beach below the volcano.
	s["crash"] = _beach_site(Vector2(vc.x - 150.0, vc.y - 300.0), Vector2(0.0, -1.0), 1.9)

	# Beach bar + Sunset Beach: south shore, east of the runway centre.
	s["beach"] = _beach_site(Vector2(520.0, AirportLayout.RUNWAY_CENTER.z + 120.0), Vector2(0.0, 1.0), 1.0)
	s["beach2"] = _beach_site(Vector2(-260.0, AirportLayout.RUNWAY_CENTER.z + 120.0), Vector2(0.0, 1.0), 1.0)
	s["village_beach"] = _beach_site(Vector2(1300.0, 450.0), Vector2(0.0, 1.0), 1.0)

	# Water sites.
	var cast_dir := _sea_dir(castaway)
	s["bottle"] = _water_site(castaway + cast_dir * 260.0 + Vector2(-cast_dir.y, cast_dir.x) * 60.0, 0.6)
	s["duck"] = _water_site(Vector2(1160.0, _shore_z(1160.0, 300.0) + 230.0), 1.6)
	s["turtle"] = _water_site(Vector2(-700.0, _shore_z(-700.0, 300.0) + 230.0), 1.4)
	s["dolphins"] = _water_site(Vector2(2000.0, _shore_z(2000.0, 200.0) + 260.0), 3.0)
	s["kraken"] = _deep_site(Vector2(-900.0, 600.0), Vector2(-0.55, 0.83), -40.0, 250.0)
	s["whale"] = _deep_site(Vector2(2400.0, 0.0), Vector2(0.6, 0.8), -45.0, 600.0)
	s["fishing"] = _deep_site(Vector2(1500.0, -2000.0), Vector2(0.15, -1.0), -30.0, 150.0)
	_sites = s
	return s


## Areas the Life module builds on, as Vector3(x, z, radius): for vegetation.gd (or any
## scatter) to keep trees out of the beach bar, the castaway's text, the falls pool, ...
static func exclusion_zones() -> Array[Vector3]:
	var s := sites()
	var out: Array[Vector3] = []
	var radii := {"beach": 45.0, "castaway_cay": 70.0, "pirate_cay": 45.0, "throne_cay": 30.0,
		"lighthouse": 25.0, "crash": 40.0}
	for k in radii:
		var p: Vector3 = s[k]["pos"]
		out.append(Vector3(p.x, p.z, radii[k]))
	# Falls: the whole gorge (the module plants its own jungle there from the baked plants).
	var f: Dictionary = s["falls"]
	var fp: Vector3 = f["pos"]
	var fd: Vector2 = f["dir"]
	for k in 3:
		var q := Vector2(fp.x, fp.z) + fd * (10.0 + k * 30.0)
		out.append(Vector3(q.x, q.y, 70.0 - k * 10.0))
	# SPEEDSEAT letters: a chain of circles along the ~210 m line (and its flag).
	var l: Vector3 = s["letters"]["pos"]
	for k in 7:
		out.append(Vector3(l.x - 120.0 + k * 40.0, l.z + 4.0, 42.0))
	return out


## Position of an egg's discovery point (site position).
static func egg_position(egg: Array) -> Vector3:
	var site: Dictionary = sites().get(egg[3], {})
	var p: Vector3 = site.get("pos", Vector3.ZERO)
	if egg[0] == "ufo":
		p += Vector3(35.0, 70.0, 0.0)
	return p


# --------------------------------------------------------------- helpers ---

static func _pick(arr: Array, score: Callable) -> Vector2:
	var best: Vector2 = arr[0]
	var bs := -1.0e20
	for p in arr:
		var v: float = score.call(p)
		if v > bs:
			bs = v
			best = p
	return best


static func _land_site(p: Vector2) -> Dictionary:
	return {"pos": Vector3(p.x, Island.grid_height(p.x, p.y), p.y), "dir": _sea_dir(p)}


## Seaward direction (gradient of the coast distance, pointing to the sea).
static func _sea_dir(p: Vector2) -> Vector2:
	var e := 40.0
	var g := Vector2(Island.coast_distance(p.x + e, p.y) - Island.coast_distance(p.x - e, p.y),
		Island.coast_distance(p.x, p.y + e) - Island.coast_distance(p.x, p.y - e))
	return (-g).normalized() if g.length() > 0.001 else Vector2(0.0, 1.0)


## z of the first point south of (x, z0) where the ground drops below 0.5 m.
static func _shore_z(x: float, z0: float) -> float:
	var z := z0
	for i in 1500:
		if Island.grid_height(x, z) < 0.5:
			return z
		z += 2.0
	return z


## Walks from `from` along `dir` to the waterline, then steps back inland until the
## sand is at `h` m: a dry beach spot. "dir" in the result points to the sea.
static func _beach_site(from: Vector2, dir: Vector2, h: float) -> Dictionary:
	var p := from
	for i in 3000:
		if Island.grid_height(p.x, p.y) < 0.3:
			break
		p += dir * 2.0
	var shore := p
	for i in 100:
		if Island.grid_height(p.x, p.y) >= h:
			break
		p -= dir * 1.0
	var sd := _sea_dir(p)
	return {"pos": Vector3(p.x, Island.grid_height(p.x, p.y), p.y), "dir": sd, "shore": shore}


## Reef crest: walk out from shore along dir; after the lagoon got deeper than 2 m, the
## first point that rises above -1.3 m.
static func _reef_site(from: Vector2, dir: Vector2) -> Dictionary:
	var p := from
	var deep := false
	var best := from + dir * 700.0
	for i in 1500:
		var h := Island.grid_height(p.x, p.y)
		if h < -2.0:
			deep = true
		elif deep and h > -1.3 and h < 0.2:
			best = p
			break
		p += dir * 2.0
	var h2 := Island.grid_height(best.x, best.y)
	return {"pos": Vector3(best.x, h2, best.y), "dir": dir, "floor": h2}


## A water point near `p` with at least `min_depth`; spirals outwards until found.
static func _water_site(p: Vector2, min_depth: float) -> Dictionary:
	var q := p
	for ring in 40:
		var found := false
		for k in 12:
			var a := TAU * k / 12.0
			var c := p + Vector2(cos(a), sin(a)) * ring * 20.0
			if Island.grid_height(c.x, c.y) < -min_depth:
				q = c
				found = true
				break
		if found:
			break
	var h := Island.grid_height(q.x, q.y)
	return {"pos": Vector3(q.x, 0.0, q.y), "dir": _sea_dir(q), "floor": h}


## Deep water: walk from `from` along dir until the floor is below `depth`, then `extra` m on.
static func _deep_site(from: Vector2, dir: Vector2, depth: float, extra: float) -> Dictionary:
	var p := from
	dir = dir.normalized()
	for i in 4000:
		if Island.grid_height(p.x, p.y) < depth:
			break
		p += dir * 2.0
	p += dir * extra
	return {"pos": Vector3(p.x, 0.0, p.y), "dir": dir, "floor": Island.grid_height(p.x, p.y)}


static func _extreme_land(dir: Vector2) -> Dictionary:
	var best := Vector2.ZERO
	var bs := -1.0e20
	var z := Island.GRID_Z0
	while z < Island.GRID_Z0 + Island.NZ * Island.CELL:
		var x := Island.GRID_X0
		while x < Island.GRID_X0 + Island.NX * Island.CELL:
			var h := Island.grid_height(x, z)
			if h > 3.0:
				var sc := Vector2(x, z).dot(dir)
				if sc > bs:
					bs = sc
					best = Vector2(x, z)
			x += 40.0
		z += 40.0
	# Step inland a bit onto solid, flat-ish ground.
	var inland := -dir
	var p := best + inland * 12.0
	return {"pos": Vector3(p.x, Island.grid_height(p.x, p.y), p.y), "dir": dir}


## Smoothest stretch of the volcano's south face (facing the airport) for the
## 250 m x 45 m SPEEDSEAT monument: minimises the summed terrain curvature.
static func _letters_site(vc: Vector2) -> Dictionary:
	var best := vc + Vector2(0.0, 260.0)
	var bs := 1.0e20
	var dz := 160.0
	while dz <= 480.0:
		var dx := -160.0
		while dx <= 160.0:
			var c := vc + Vector2(dx, dz)
			var hc := Island.grid_height(c.x, c.y)
			if hc > 110.0:
				var rough := 0.0
				for i in 9:
					for j in 4:
						var x := c.x - 120.0 + i * 30.0
						var z := c.y - 22.0 + j * 15.0
						var h := Island.grid_height(x, z)
						rough += absf(Island.grid_height(x + 12.0, z) + Island.grid_height(x - 12.0, z)
							+ Island.grid_height(x, z + 12.0) + Island.grid_height(x, z - 12.0) - 4.0 * h)
				rough += absf(dx) * 0.02 + absf(dz - 280.0) * 0.02
				if rough < bs:
					bs = rough
					best = c
			dx += 40.0
		dz += 30.0
	return {"pos": Vector3(best.x, Island.grid_height(best.x, best.y), best.y), "dir": Vector2(0, 1)}


## Waterfall site: on the volcano flanks, ring 350..1000 m from the summit, 110..320 m
## high, maximise slope + valley concavity. "dir" = downhill direction.
static func _falls_site(vc: Vector2, radius: float) -> Dictionary:
	var best := vc + Vector2(500.0, 0.0)
	var bs := -1.0e20
	var step := 20.0
	var r := 350.0
	while r <= minf(1000.0, radius * 0.8):
		for k in 72:
			var a := TAU * k / 72.0
			var p := vc + Vector2(cos(a), sin(a)) * r
			var h := Island.grid_height(p.x, p.y)
			if h < 110.0 or h > 320.0:
				continue
			# Keep the airport side (south) for the letters; prefer east / north-east.
			var gx := (Island.grid_height(p.x + step, p.y) - Island.grid_height(p.x - step, p.y)) / (2.0 * step)
			var gz := (Island.grid_height(p.x, p.y + step) - Island.grid_height(p.x, p.y - step)) / (2.0 * step)
			var slope := Vector2(gx, gz).length()
			var lap := (Island.grid_height(p.x + 40.0, p.y) + Island.grid_height(p.x - 40.0, p.y)
				+ Island.grid_height(p.x, p.y + 40.0) + Island.grid_height(p.x, p.y - 40.0) - 4.0 * h) / 1600.0
			var sc := slope + lap * 30.0 - 0.0005 * absf(r - 600.0)
			if absf(a - PI * 0.5) < 0.6:
				sc -= 1.0  # south face is the monument
			if sc > bs:
				bs = sc
				best = p
		r += 25.0
	var gx2 := Island.grid_height(best.x + step, best.y) - Island.grid_height(best.x - step, best.y)
	var gz2 := Island.grid_height(best.x, best.y + step) - Island.grid_height(best.x, best.y - step)
	var down := -Vector2(gx2, gz2).normalized()
	return {"pos": Vector3(best.x, Island.grid_height(best.x, best.y), best.y), "dir": down}

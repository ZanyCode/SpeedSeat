class_name VillageLayout
extends RefCounted
## Where everything of the harbour village sits (houses, church, rum shop, beach road,
## jetty, boats on the sand, palms, people, dogs ...). Pure data, computed once from the
## island contract (Island.VILLAGE_CENTER, grid_height, coast_distance) and cached, so
## Vegetation can keep its plants off the village before the Village module is built.
##
## Frame: `along` runs parallel to the shore, `to_sea` points into the lagoon; a point is
## vc + along * off + to_sea * s. The beach is wide and gently sloping (water 100-160 m
## seaward of the grass line); the houses stand on the first slope behind the beach road.

const SEED := 31
const ROAD_H := 2.2        ## the beach road follows this height contour (top of the sand)
const ROAD_OFF := 200.0    ## road runs off = -ROAD_OFF .. ROAD_OFF
const ROAD_STEP := 400.0 / 14.0  ## 14 road segments (the terrain shader takes 24 roads in all)
const WATER_Y := 0.0

## Pastel walls, white / contrasting trim, tin roof colours.
const WALLS := [Color(0.97, 0.66, 0.70), Color(0.52, 0.84, 0.82), Color(0.98, 0.88, 0.50),
	Color(0.66, 0.90, 0.70), Color(0.98, 0.74, 0.56), Color(0.62, 0.78, 0.95), Color(0.86, 0.72, 0.92)]
const SHUTTERS := [Color(0.18, 0.55, 0.62), Color(0.96, 0.96, 0.93), Color(0.88, 0.30, 0.40),
	Color(0.20, 0.45, 0.30), Color(0.95, 0.80, 0.30), Color(0.25, 0.38, 0.70)]
const ROOFS := [Color(0.72, 0.20, 0.16), Color(0.22, 0.50, 0.34), Color(0.58, 0.32, 0.20), Color(0.80, 0.28, 0.20),
	Color(0.18, 0.42, 0.40)]

static var _data := {}


## The whole layout (see the keys set in _compute()).
static func data() -> Dictionary:
	if _data.is_empty():
		_data = _compute()
	return _data


## Plant-free circles for Vegetation: Vector3(x, z, radius).
static func exclusion_zones() -> Array[Vector3]:
	var out: Array[Vector3] = []
	out.assign(data()["exclusions"])
	return out


## Footpaths and the beach road as segments (x0, z0, x1, z1), kept clear of plants.
static func path_segments() -> PackedVector4Array:
	var d := data()
	var segs: PackedVector4Array = (d["paths"] as PackedVector4Array).duplicate()
	segs.append_array(d["road_segs"])
	return segs


static func path_box() -> Rect2:
	var segs := path_segments()
	if segs.is_empty():
		return Rect2()
	var r := Rect2(Vector2(segs[0].x, segs[0].y), Vector2.ZERO)
	for sg in segs:
		r = r.expand(Vector2(sg.x, sg.y)).expand(Vector2(sg.z, sg.w))
	return r.grow(4.0)


static func gh(p: Vector2) -> float:
	return Island.grid_height(p.x, p.y)


static func sea_direction(x: float, z: float) -> Vector2:
	var e := 80.0
	var g := Vector2(Island.coast_distance(x + e, z) - Island.coast_distance(x - e, z),
		Island.coast_distance(x, z + e) - Island.coast_distance(x, z - e))
	return (-g).normalized() if g.length() > 0.001 else Vector2(0.0, 1.0)


## Yaw that turns local +Z (a building's front) to the XZ direction `d`.
static func yaw_to(d: Vector2) -> float:
	return atan2(d.x, d.y)


# ----------------------------------------------------------------- compute ---

static func _compute() -> Dictionary:
	Island.ensure_grid()
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED
	var vc := Island.VILLAGE_CENTER
	var ts := sea_direction(vc.x, vc.y)
	var al := Vector2(-ts.y, ts.x)
	var at := func(off: float, s: float) -> Vector2: return vc + al * off + ts * s
	var d := {"vc": vc, "to_sea": ts, "along": al}

	# Contours per offset: top of the sand (road) and the waterline.
	var offs: Array[float] = []
	var road_s: Array[float] = []
	var shore_s: Array[float] = []
	var o := -ROAD_OFF - 50.0
	while o <= ROAD_OFF + 50.0:
		offs.append(o)
		var s := -140.0
		var rs := 999.0
		while s < 260.0:
			var h := gh(at.call(o, s))
			if rs > 900.0 and h < ROAD_H:
				rs = s
			if h < -0.3:
				break
			s += 1.0
		road_s.append(rs if rs < 900.0 else s - 60.0)
		shore_s.append(s)
		o += ROAD_STEP * 0.5
	# Smooth the road line (the contour has small bays) and keep it on the sand side.
	for _pass in 3:
		var sm: Array[float] = road_s.duplicate()
		for i in range(1, road_s.size() - 1):
			sm[i] = (road_s[i - 1] + road_s[i] * 2.0 + road_s[i + 1]) * 0.25
		road_s = sm
	var road_at := func(off: float) -> float:
		var f := clampf((off - offs[0]) / (ROAD_STEP * 0.5), 0.0, offs.size() - 1.001)
		var i := int(f)
		return lerpf(road_s[i], road_s[i + 1], f - i) - 3.0
	var shore_at := func(off: float) -> float:
		var f := clampf((off - offs[0]) / (ROAD_STEP * 0.5), 0.0, offs.size() - 1.001)
		var i := int(f)
		return lerpf(shore_s[i], shore_s[i + 1], f - i)
	d["road_at"] = road_at
	d["shore_at"] = shore_at

	# Beach road polyline.
	var road := PackedVector2Array()
	var road_segs := PackedVector4Array()
	var rof := -ROAD_OFF
	while rof <= ROAD_OFF + 0.1:
		road.append(at.call(rof, road_at.call(rof)))
		rof += ROAD_STEP
	for i in road.size() - 1:
		road_segs.append(Vector4(road[i].x, road[i].y, road[i + 1].x, road[i + 1].y))
	d["road"] = road
	d["road_segs"] = road_segs

	var avoid: Array[Vector3] = []  # x, z, r: things houses must keep clear of
	for z in LifeLayout.exclusion_zones():
		avoid.append(z)
	var lsites := LifeLayout.sites()
	if lsites.has("village_beach"):
		var vb: Vector3 = lsites["village_beach"]["pos"]
		avoid.append(Vector3(vb.x, vb.z, 45.0))
	var exclusions: Array[Vector3] = []
	var near_road := func(p: Vector2, clear: float) -> bool:
		for rd: PackedVector2Array in Island.roads():
			for i in rd.size() - 1:
				if Geometry2D.get_closest_point_to_segment(p, rd[i], rd[i + 1]).distance_to(p) < clear:
					return true
		for i in road.size() - 1:
			if Geometry2D.get_closest_point_to_segment(p, road[i], road[i + 1]).distance_to(p) < clear:
				return true
		return false
	var clashes := func(p: Vector2, r: float) -> bool:
		for e in avoid:
			if Vector2(e.x, e.y).distance_to(p) < e.z + r:
				return true
		return false

	# Road normal (towards the sea) at an offset: houses face the road.
	var face_at := func(off: float) -> Vector2:
		var a: Vector2 = at.call(off - 6.0, road_at.call(off - 6.0))
		var b: Vector2 = at.call(off + 6.0, road_at.call(off + 6.0))
		var t := (b - a).normalized()
		var n := Vector2(t.y, -t.x)
		return n if n.dot(ts) > 0.0 else -n

	# Jetty (from the waterline straight into the lagoon) and the rum shop by its foot.
	var jetty_off := 10.0
	var jstart: Vector2 = at.call(jetty_off, shore_at.call(jetty_off) - 12.0)
	d["jetty"] = {"start": jstart, "dir": ts, "len": 75.0, "deck_y": 1.15}
	avoid.append(Vector3(jstart.x, jstart.y, 8.0))
	exclusions.append(Vector3(jstart.x, jstart.y, 10.0))

	var houses: Array = []
	var doors: Array[Vector2] = []
	var add_house := func(p: Vector2, face: Vector2, w: float, dd: float, kind: String) -> Dictionary:
		var yaw := yaw_to(face)
		var bas := Basis(Vector3.UP, yaw)
		var hmin := INF
		var hmax := -INF
		for c in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1), Vector2(0, 0)]:
			var lc := bas * Vector3(c.x * w * 0.5, 0, c.y * dd * 0.5)
			var hh := gh(p + Vector2(lc.x, lc.z))
			hmin = minf(hmin, hh)
			hmax = maxf(hmax, hh)
		var hs := {"pos": p, "yaw": yaw, "face": face, "w": w, "d": dd, "ground_min": hmin, "ground_max": hmax,
			"kind": kind, "seed": rng.randi()}
		return hs

	# Front row facing the road, second row up the slope; slots with a little jitter.
	var rows := [[-9.0, 17.0, 0.86, 0], [-31.0, 23.0, 0.62, 1]]
	for row: Array in rows:
		var back: float = row[0]
		var step: float = row[1]
		var off := -ROAD_OFF + 8.0 + (step * 0.5 if int(row[3]) == 1 else 0.0)
		while off < ROAD_OFF - 4.0:
			var this_off := off
			off += step + rng.randf_range(-2.0, 3.0)
			if rng.randf() > float(row[2]):
				continue
			var w := rng.randf_range(6.5, 9.0)
			var dd := rng.randf_range(5.5, 7.0)
			var face: Vector2 = face_at.call(this_off)
			var s: float = road_at.call(this_off) + back - dd * 0.5 + rng.randf_range(-2.0, 2.0)
			var p: Vector2 = at.call(this_off + rng.randf_range(-1.5, 1.5), s)
			var r := maxf(w, dd) * 0.62
			if clashes.call(p, r + 3.0) or near_road.call(p, r + 2.5):
				continue
			var hp := gh(p)
			if hp < 1.6 or hp > 40.0:
				continue
			var hs: Dictionary = add_house.call(p, face.rotated(rng.randf_range(-0.12, 0.12)), w, dd, "house")
			if hs["ground_max"] - hs["ground_min"] > 4.0:
				continue
			houses.append(hs)
			avoid.append(Vector3(p.x, p.y, r))

	# Houses along the main roads into the village (facing the road), up to ~230 m inland.
	for rd: PackedVector2Array in Island.roads():
		for i in rd.size() - 1:
			var a: Vector2 = rd[i]
			var c: Vector2 = rd[i + 1]
			var ln := a.distance_to(c)
			var t := (c - a) / ln
			var nrm := Vector2(-t.y, t.x)
			var u := 10.0
			while u < ln - 6.0:
				var q := a + t * u
				u += rng.randf_range(15.0, 21.0)
				if q.distance_to(vc) > 230.0 or q.distance_to(vc) < 30.0:
					continue
				for sd: float in [-1.0, 1.0]:
					if rng.randf() > 0.7:
						continue
					var w := rng.randf_range(6.5, 8.5)
					var dd := rng.randf_range(5.5, 6.8)
					var p := q + nrm * sd * (dd * 0.5 + 6.5 + rng.randf_range(0.0, 2.0))
					var r := maxf(w, dd) * 0.62
					if clashes.call(p, r + 3.0) or near_road.call(p, dd * 0.5 + 4.0):
						continue
					var hp := gh(p)
					if hp < 1.8 or hp > 40.0:
						continue
					var face := (-nrm * sd).rotated(rng.randf_range(-0.1, 0.1))
					var hs: Dictionary = add_house.call(p, face, w, dd, "house")
					if hs["ground_max"] - hs["ground_min"] > 4.0:
						continue
					houses.append(hs)
					avoid.append(Vector3(p.x, p.y, r))

	# Fishermen's houses on stilts at the waterline (both ends of the beach).
	for off: float in [-118.0, -96.0, 92.0, 116.0, 150.0]:
		var sh: float = shore_at.call(off)
		var p: Vector2 = at.call(off + rng.randf_range(-3.0, 3.0), sh - 1.0)
		if clashes.call(p, 9.0):
			continue
		var hs: Dictionary = add_house.call(p, ts.rotated(rng.randf_range(-0.2, 0.2)), rng.randf_range(5.5, 6.8), rng.randf_range(4.8, 5.6), "stilt")
		houses.append(hs)
		avoid.append(Vector3(p.x, p.y, 6.0))
		exclusions.append(Vector3(p.x, p.y, 8.0))

	# Style per house.
	for hs: Dictionary in houses:
		var hr := RandomNumberGenerator.new()
		hr.seed = int(hs["seed"])
		var wall: Color = WALLS[hr.randi() % WALLS.size()]
		var shut: Color = SHUTTERS[hr.randi() % SHUTTERS.size()]
		if absf(shut.r - wall.r) + absf(shut.g - wall.g) + absf(shut.b - wall.b) < 0.4:
			shut = Color(0.96, 0.96, 0.93)
		hs["wall"] = wall
		hs["shutter"] = shut
		hs["roof"] = ROOFS[hr.randi() % ROOFS.size()]
		hs["rust"] = hr.randf_range(0.1, 0.9)
		hs["hip"] = hr.randf() < 0.3
		hs["veranda"] = hs["kind"] == "stilt" or hr.randf() < 0.75
		hs["wall_h"] = hr.randf_range(2.7, 3.1)
		# Floor: a step above the uphill corner; posts below when the drop is large.
		var floor_y: float = hs["ground_max"] + 0.45
		if hs["kind"] == "stilt":
			floor_y = maxf(floor_y + 0.6, 2.0)
		hs["floor_y"] = floor_y
		hs["stilts"] = hs["kind"] == "stilt" or floor_y - float(hs["ground_min"]) > 1.5
		hs["lit"] = hr.randf()
		var hw2: float = float(hs["w"]) * 0.5
		hs["door_x"] = 0.0 if hr.randf() < 0.6 or hs["kind"] == "stilt" else hw2 * 0.42 * (1.0 if hr.randf() < 0.5 else -1.0)
		hs["veranda_d"] = hr.randf_range(2.0, 2.6)

	# Church: up the slope behind the middle of the road, with a small plaza.
	var church := {}
	for coff: float in [-42.0, -60.0, 34.0, -24.0, 60.0]:
		var face: Vector2 = face_at.call(coff)
		var cs: float = road_at.call(coff) - 26.0
		var cp: Vector2 = at.call(coff, cs)
		if clashes.call(cp, 4.0) or near_road.call(cp, 9.0):
			continue
		var hs: Dictionary = add_house.call(cp, face, 8.0, 13.0, "church")
		if hs["ground_max"] - hs["ground_min"] > 3.5:
			continue
		church = hs
		church["floor_y"] = float(hs["ground_max"]) + 0.5
		break
	if not church.is_empty():
		var cp: Vector2 = church["pos"]
		# Houses on the church plot give way.
		for i in range(houses.size() - 1, -1, -1):
			if (houses[i]["pos"] as Vector2).distance_to(cp) < 16.0:
				houses.remove_at(i)
		exclusions.append(Vector3(cp.x, cp.y, 13.0))
		doors.append(cp + (church["face"] as Vector2) * 11.0)
	d["church"] = church

	# Rum shop on the sand near the jetty, facing the sea; tables in front.
	var shop_off := jetty_off - 22.0
	var sp: Vector2 = at.call(shop_off, road_at.call(shop_off) + 16.0)
	var shop: Dictionary = add_house.call(sp, ts, 7.0, 5.0, "shop")
	shop["floor_y"] = float(shop["ground_max"]) + 0.35
	d["shop"] = shop
	exclusions.append(Vector3(sp.x, sp.y, 9.0))
	doors.append(sp + ts * 5.5)

	d["houses"] = houses

	# Plant-free zones hug the houses (footprint + veranda) so gardens can come close;
	# doors (for the footpaths) at the foot of the steps.
	for hs: Dictionary in houses:
		var p: Vector2 = hs["pos"]
		var face: Vector2 = hs["face"]
		var side := Vector2(face.y, -face.x)
		var vd: float = hs["veranda_d"] if hs["veranda"] else 0.8
		var dd: float = hs["d"]
		var c := p + face * vd * 0.5
		exclusions.append(Vector3(c.x, c.y, 0.5 * Vector2(float(hs["w"]) + 0.6, dd + vd + 0.6).length()))
		if hs["kind"] != "stilt":
			doors.append(p + side * float(hs["door_x"]) + face * (dd * 0.5 + vd + 1.2))

	# Gardens: hedges and flowering bushes (Village draws them), banana clumps, fruit trees
	# and flower beds (Vegetation plants them with its own species, inside the yards).
	var on_house := func(q: Vector2, margin: float) -> bool:
		for hs: Dictionary in houses:
			var rel: Vector2 = q - (hs["pos"] as Vector2)
			var fc: Vector2 = hs["face"]
			var lz := rel.dot(fc)
			var lx := rel.dot(Vector2(fc.y, -fc.x))
			var vd: float = hs["veranda_d"] if hs["veranda"] else 0.9
			if absf(lx) < float(hs["w"]) * 0.5 + margin and lz > -float(hs["d"]) * 0.5 - margin \
					and lz < float(hs["d"]) * 0.5 + vd + margin:
				return true
		for b: Dictionary in [church, shop]:
			if not b.is_empty() and (b["pos"] as Vector2).distance_to(q) < maxf(float(b["w"]), float(b["d"])) * 0.6 + 3.0 + margin:
				return true
		return false
	var gardens: Array = []   # [species id, Vector3, scale, bloom]
	var hedges: Array = []    # [Vector3 a, Vector3 b]
	var blooms: Array = []    # [Vector3, radius, Color]
	var plots: Array = []     # [Vector3 centre, Vector2 face, width, depth]
	var bloom_cols := [Color(0.85, 0.15, 0.55), Color(0.95, 0.35, 0.20), Color(0.98, 0.75, 0.20), Color(0.92, 0.20, 0.25)]
	var g_ok := func(q: Vector2, margin: float) -> bool:
		return not on_house.call(q, margin) and not near_road.call(q, 3.4) and gh(q) > 1.2
	for hs: Dictionary in houses:
		if hs["kind"] == "stilt":
			continue
		var gr := RandomNumberGenerator.new()
		gr.seed = int(hs["seed"]) + 101
		var p: Vector2 = hs["pos"]
		var fc: Vector2 = hs["face"]
		var sd := Vector2(fc.y, -fc.x)
		var hw: float = float(hs["w"]) * 0.5
		var hd: float = float(hs["d"]) * 0.5
		var vd: float = hs["veranda_d"] if hs["veranda"] else 0.9
		var loc := func(lx: float, lz: float) -> Vector2: return p + sd * lx + fc * lz
		var put := func(id: String, lx: float, lz: float, sc: float, margin: float, bloom := 0.0) -> void:
			var q: Vector2 = loc.call(lx, lz)
			if g_ok.call(q, margin):
				gardens.append([id, Vector3(q.x, gh(q), q.y), sc, bloom])
		# Bananas at the back corners, a fruit tree behind, flower beds beside the veranda.
		for k in gr.randi_range(1, 3):
			var sx := -1.0 if gr.randf() < 0.5 else 1.0
			put.call("banana", sx * (hw + gr.randf_range(1.2, 3.5)), -hd - gr.randf_range(0.5, 4.0), gr.randf_range(0.8, 1.1), 0.8)
		# Small fenced vegetable plot behind the house (Village draws the fence and the rows).
		var plot_z := 0.0
		if gr.randf() < 0.45:
			var pw := gr.randf_range(3.6, 5.0)
			var pd := gr.randf_range(2.8, 3.6)
			var px := gr.randf_range(-hw * 0.4, hw * 0.4)
			var pz := -hd - 1.4 - pd * 0.5
			var ok := true
			for c2: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1), Vector2.ZERO]:
				if not g_ok.call(loc.call(px + c2.x * pw * 0.5, pz + c2.y * pd * 0.5), 0.3):
					ok = false
					break
			if ok:
				var pc: Vector2 = loc.call(px, pz)
				plots.append([Vector3(pc.x, gh(pc), pc.y), fc, pw, pd])
				exclusions.append(Vector3(pc.x, pc.y, 0.5 * Vector2(pw, pd).length() + 0.3))
				plot_z = pz - pd * 0.5
		# Fruit trees: mango (a small round-crowned canopy tree), breadfruit or a twisted
		# almond behind, sometimes a second one beside the house.
		var fruit := ["canopy", "breadfruit", "twisted"]
		var fsc := {"canopy": [0.48, 0.62], "breadfruit": [0.65, 0.85], "twisted": [0.6, 0.8]}
		if gr.randf() < 0.85:
			var fid: String = fruit[gr.randi() % 3]
			put.call(fid, gr.randf_range(-hw, hw), minf(-hd - gr.randf_range(4.5, 7.5), plot_z - 3.0),
				gr.randf_range(fsc[fid][0], fsc[fid][1]), 2.5)
		if gr.randf() < 0.6:
			var fid: String = fruit[gr.randi() % 3]
			var sx := -1.0 if gr.randf() < 0.5 else 1.0
			put.call(fid, sx * (hw + gr.randf_range(4.0, 6.0)), gr.randf_range(-hd, hd * 0.5),
				gr.randf_range(fsc[fid][0], fsc[fid][1]), 2.5)
		for k in gr.randi_range(2, 4):
			var sx := -1.0 if k % 2 == 0 else 1.0
			put.call("calathea", sx * (hw + gr.randf_range(0.7, 1.4)), gr.randf_range(-hd + 0.5, hd + vd), gr.randf_range(0.9, 1.3), 0.3)
		if gr.randf() < 0.4:
			var sx := -1.0 if gr.randf() < 0.5 else 1.0
			put.call("seagrape", sx * (hw + 3.0), hd + vd + gr.randf_range(0.0, 1.5), gr.randf_range(0.6, 0.8), 1.0)
		# Front hedge with a gate at the steps, set back from the road.
		var hz := hd + vd + 1.7
		for k in 4:
			if not near_road.call(loc.call(0.0, hz), 3.6) and not near_road.call(loc.call(-hw - 1.5, hz), 3.6) \
					and not near_road.call(loc.call(hw + 1.5, hz), 3.6):
				break
			hz -= 0.4
		if hz > hd + vd + 0.5 and gr.randf() < 0.75:
			var gate: float = hs["door_x"]
			for seg: Vector2 in [Vector2(-hw - 1.5, gate - 0.9), Vector2(gate + 0.9, hw + 1.5)]:
				if seg.y - seg.x < 1.0:
					continue
				var a: Vector2 = loc.call(seg.x, hz)
				var b: Vector2 = loc.call(seg.y, hz)
				hedges.append([Vector3(a.x, gh(a), a.y), Vector3(b.x, gh(b), b.y)])
			# Bougainvillea / hibiscus at the hedge ends.
			for sx: float in [-1.0, 1.0]:
				if gr.randf() < 0.6:
					var q: Vector2 = loc.call(sx * (hw + 1.9), hz)
					if g_ok.call(q, 0.2):
						blooms.append([Vector3(q.x, gh(q), q.y), gr.randf_range(0.7, 1.1), bloom_cols[gr.randi() % bloom_cols.size()]])
	# Flamboyant trees in flower on the church plaza and along the beach road.
	if not church.is_empty():
		var cpos: Vector2 = church["pos"]
		var cf: Vector2 = church["face"]
		for sx: float in [-1.0, 1.0]:
			var q := cpos + cf * 12.0 + Vector2(cf.y, -cf.x) * sx * 9.0
			if g_ok.call(q, 3.0):
				gardens.append(["umbrella", Vector3(q.x, gh(q), q.y), 0.75, 1.0])
	for foff: float in [-150.0, -110.0, -75.0, 40.0, 70.0, 110.0, 140.0]:
		var q: Vector2 = at.call(foff, road_at.call(foff) - 14.0)
		if g_ok.call(q, 2.0):
			gardens.append(["umbrella", Vector3(q.x, gh(q), q.y), 0.7, 1.0])
	d["gardens"] = gardens
	d["hedges"] = hedges
	d["blooms"] = blooms
	d["plots"] = plots

	# Footpaths: each door to its nearest point on the road; the jetty and the shop to the road.
	var paths := PackedVector4Array()
	var to_road := func(p: Vector2) -> Vector2:
		var best := p
		var bd := INF
		for i in road.size() - 1:
			var q := Geometry2D.get_closest_point_to_segment(p, road[i], road[i + 1])
			if q.distance_squared_to(p) < bd:
				bd = q.distance_squared_to(p)
				best = q
		return best
	# (Only on grass: across the open sand people just walk.)
	var main_road := func(p: Vector2) -> Vector2:
		var best: Vector2 = to_road.call(p)
		for rd: PackedVector2Array in Island.roads():
			for i in rd.size() - 1:
				var q := Geometry2D.get_closest_point_to_segment(p, rd[i], rd[i + 1])
				if q.distance_squared_to(p) < best.distance_squared_to(p):
					best = q
		return best
	for p in doors:
		if paths.size() >= 32:
			break
		var q: Vector2 = main_road.call(p)
		if q.distance_to(p) > 1.5 and q.distance_to(p) < 40.0 and gh(p) > 1.8:
			paths.append(Vector4(p.x, p.y, q.x, q.y))
	d["paths"] = paths

	# Boats pulled up on the sand (bow inland), nets drying on racks next to them.
	var boats: Array = []
	var racks: Array = []
	var bcols := [Color(0.15, 0.45, 0.75), Color(0.90, 0.30, 0.25), Color(0.20, 0.62, 0.45), Color(0.98, 0.80, 0.25),
		Color(0.95, 0.95, 0.92), Color(0.30, 0.70, 0.85)]
	var k := 0
	for boff: float in [-62.0, -50.0, -36.0, 34.0, 46.0, 60.0, 74.0]:
		var bs: float = shore_at.call(boff) - rng.randf_range(22.0, 30.0)
		var bp: Vector2 = at.call(boff, bs)
		if clashes.call(bp, 3.0):
			continue
		var dir := (-ts).rotated(rng.randf_range(-0.35, 0.35))
		# Bow (local -Z) up the beach.
		boats.append({"pos": bp, "yaw": yaw_to(-dir), "col": bcols[k % bcols.size()], "len": rng.randf_range(5.5, 7.0),
			"net": rng.randf() < 0.6})
		k += 1
	for roff: float in [-44.0, 54.0]:
		var rp: Vector2 = at.call(roff, shore_at.call(roff) - 42.0)
		racks.append({"pos": rp, "yaw": yaw_to(al.rotated(rng.randf_range(-0.2, 0.2)))})
	d["beach_boats"] = boats
	d["racks"] = racks

	# Laundry lines beside some houses (post to post, along the house side).
	var laundry: Array = []
	for hs: Dictionary in houses:
		if laundry.size() >= 8 or rng.randf() > 0.45:
			continue
		var bas := Basis(Vector3.UP, float(hs["yaw"]))
		var side := 1.0 if rng.randf() < 0.5 else -1.0
		var w: float = hs["w"]
		var a3 := bas * Vector3(side * (w * 0.5 + 2.2), 0, -1.8)
		var b3 := bas * Vector3(side * (w * 0.5 + 2.2), 0, 3.2)
		var p: Vector2 = hs["pos"]
		var pa := p + Vector2(a3.x, a3.z)
		var pb := p + Vector2(b3.x, b3.z)
		if near_road.call(pa, 2.0) or near_road.call(pb, 2.0):
			continue
		laundry.append([Vector3(pa.x, gh(pa), pa.y), Vector3(pb.x, gh(pb), pb.y)])
	d["laundry"] = laundry

	# Palms lining the beach road (both sides) plus loose groups on the sand.
	var palms: Array = []
	var poff := -ROAD_OFF + 4.0
	while poff < ROAD_OFF:
		for sd: float in [-1.0, 1.0]:
			if rng.randf() < 0.4:
				continue
			var ps: float = road_at.call(poff) + sd * rng.randf_range(4.5, 6.5)
			if sd > 0.0:
				ps += rng.randf_range(0.0, 3.0)
			var pp: Vector2 = at.call(poff + rng.randf_range(-3.0, 3.0), ps)
			if clashes.call(pp, 1.5) or (jstart.distance_to(pp) < 6.0):
				continue
			palms.append(_palm(rng, pp, ts))
		poff += rng.randf_range(13.0, 19.0)
	for g in 7:
		var goff := rng.randf_range(-ROAD_OFF, ROAD_OFF)
		var gs: float = lerpf(road_at.call(goff), shore_at.call(goff), rng.randf_range(0.3, 0.6))
		for _j in rng.randi_range(2, 3):
			var pp: Vector2 = at.call(goff + rng.randf_range(-8.0, 8.0), gs + rng.randf_range(-6.0, 6.0))
			if clashes.call(pp, 2.0) or jstart.distance_to(pp) < 8.0:
				continue
			palms.append(_palm(rng, pp, ts))
	# A few old palms on the land side lean right across the road (own RNG, so the rest
	# of the layout stays put).
	var lr := RandomNumberGenerator.new()
	lr.seed = SEED + 77
	var poff2 := -ROAD_OFF + 30.0
	while poff2 < ROAD_OFF - 20.0:
		var lpp: Vector2 = at.call(poff2, road_at.call(poff2) - lr.randf_range(3.3, 3.8))
		if not clashes.call(lpp, 1.5) and jstart.distance_to(lpp) > 10.0:
			palms.append(_palm(lr, lpp, ts, lr.randf_range(0.26, 0.34), true))
		poff2 += lr.randf_range(45.0, 70.0)
	d["palms"] = palms

	# Street lamps along the road (glow at dusk).
	var lamps: Array = []
	var loff := -ROAD_OFF + 20.0
	while loff < ROAD_OFF:
		var lp: Vector2 = at.call(loff, road_at.call(loff) + 3.2)
		lamps.append(Vector3(lp.x, gh(lp), lp.y))
		loff += 30.0
	d["lamps"] = lamps

	# People (Life draws them with its crowd shader): verandas, road, boats, rum shop, church.
	var people: Array = []
	var dogs: Array = []
	var add_p := func(p2: Vector2, y: float, yaw: float, pose: int) -> void:
		people.append([Vector3(p2.x, y, p2.y), yaw, pose])
	var ci := 0
	for hs: Dictionary in houses:
		ci += 1
		if not hs["veranda"] or ci % 3 != 0:
			continue
		var bas := Basis(Vector3.UP, float(hs["yaw"]))
		var lp := bas * Vector3(rng.randf_range(-1.5, 1.5), 0, float(hs["d"]) * 0.5 + 1.0)
		add_p.call(hs["pos"] + Vector2(lp.x, lp.z), float(hs["floor_y"]) + 0.15, float(hs["yaw"]) + PI, 3 if rng.randf() < 0.6 else 0)
	for i in 6:
		var off := rng.randf_range(-150.0, 150.0)
		var pp: Vector2 = at.call(off, road_at.call(off) + rng.randf_range(-1.0, 1.0))
		add_p.call(pp, gh(pp), rng.randf() * TAU, 0)
	for bt: Dictionary in boats:
		if rng.randf() < 0.5:
			var pp: Vector2 = (bt["pos"] as Vector2) + al * rng.randf_range(1.6, 2.2) * (1.0 if rng.randf() < 0.5 else -1.0)
			add_p.call(pp, gh(pp), float(bt["yaw"]) + PI * 0.5, 0)
	var shop_face: Vector2 = ts
	for i in 4:
		var pp := sp + shop_face * rng.randf_range(4.0, 8.0) + al * rng.randf_range(-4.0, 4.0)
		add_p.call(pp, gh(pp), yaw_to(-shop_face) + rng.randf_range(-0.8, 0.8), 3 if i % 2 == 0 else 0)
	if not church.is_empty():
		for i in 3:
			var pp: Vector2 = (church["pos"] as Vector2) + (church["face"] as Vector2) * rng.randf_range(9.0, 12.0) + al * rng.randf_range(-3.0, 3.0)
			add_p.call(pp, gh(pp), rng.randf() * TAU, 0)
	d["people"] = people
	for i in 6:
		var off := rng.randf_range(-120.0, 120.0)
		var ds: float = road_at.call(off) + rng.randf_range(-2.0, 25.0)
		var dp: Vector2 = at.call(off, ds)
		dogs.append([Vector3(dp.x, gh(dp), dp.y), rng.randf() * TAU, rng.randi() % 3])
	d["dogs"] = dogs

	# Yachts at anchor in the lagoon and a dinghy at the jetty.
	var tee := jstart + ts * 75.0
	var lagoon: Array = []
	var spots := [[tee + ts * 70.0 + al * 60.0, "sloop"], [tee + ts * 130.0 - al * 90.0, "sloop"],
		[tee + ts * 200.0 + al * 160.0, "catamaran"], [tee + al * 9.0 - ts * 4.0, "fishing"]]
	for sp2: Array in spots:
		var bp: Vector2 = sp2[0]
		if Island.grid_height(bp.x, bp.y) > -1.2:
			continue
		# Bows (local -Z) point east into the trade wind.
		lagoon.append([bp, rng.randf_range(-0.25, 0.25) - PI * 0.5, sp2[1]])
	d["lagoon_boats"] = lagoon
	d["exclusions"] = exclusions
	return d


static func _palm(rng: RandomNumberGenerator, p: Vector2, ts: Vector2, lean_rad := -1.0, force_tall := false) -> Array:
	var tall := rng.randf() < 0.6 or force_tall
	var sc := rng.randf_range(0.85, 1.15) * (1.0 if tall else 1.2)
	# Lean towards the sea (palms reach for the light over the beach).
	var lean := Basis(Vector3(ts.y, 0, -ts.x), rng.randf_range(0.0, 0.16) if lean_rad < 0.0 else lean_rad)
	var xf := Transform3D(lean * Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * sc), Vector3(p.x, gh(p) - 0.2, p.y))
	return [xf, "palm_a" if tall else "palm_c"]

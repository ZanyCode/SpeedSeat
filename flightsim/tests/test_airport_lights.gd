extends RefCounted
## PAPI colour logic: two white / two red on a 3° glide path, all white when high, all red
## when low, for both runway ends; boxes on the pilot's left.


## Eye on a `deg` approach path to the PAPI of runway end `dir`, `dist` metres out.
func _eye(dir: float, deg: float, dist: float) -> Vector3:
	var boxes := AirportLights.papi_boxes(dir)
	var mid := (boxes[0] + boxes[3]) * 0.5
	var rc := AirportLayout.RUNWAY_CENTER
	return Vector3(mid.x - dir * dist, mid.y + dist * tan(deg_to_rad(deg)), rc.z)


func test_papi_on_slope_high_and_low() -> String:
	for dir in [1.0, -1.0]:
		for dist in [600.0, 1800.0, 4000.0]:
			var on := AirportLights.papi_white_count(_eye(dir, 3.0, dist), dir)
			if on != 2:
				return "dir %d at %d m on 3.0 deg: %d white (want 2)" % [dir, dist, on]
			var high := AirportLights.papi_white_count(_eye(dir, 3.8, dist), dir)
			if high != 4:
				return "dir %d at %d m on 3.8 deg: %d white (want 4)" % [dir, dist, high]
			var low := AirportLights.papi_white_count(_eye(dir, 2.2, dist), dir)
			if low != 0:
				return "dir %d at %d m on 2.2 deg: %d white (want 0)" % [dir, dist, low]
			var slightly_high := AirportLights.papi_white_count(_eye(dir, 3.33, dist), dir)
			if slightly_high != 3:
				return "dir %d at %d m on 3.33 deg: %d white (want 3)" % [dir, dist, slightly_high]
			var slightly_low := AirportLights.papi_white_count(_eye(dir, 2.67, dist), dir)
			if slightly_low != 1:
				return "dir %d at %d m on 2.67 deg: %d white (want 1)" % [dir, dist, slightly_low]
	return ""


func test_papi_is_left_of_runway() -> String:
	var rc := AirportLayout.RUNWAY_CENTER
	var half_w := AirportLayout.RUNWAY_WIDTH * 0.5
	# Runway 09 lands east: left is north (-Z). Runway 27 lands west: left is south (+Z).
	for b in AirportLights.papi_boxes(1.0):
		if b.z > rc.z - half_w:
			return "runway 09 PAPI box not north of the runway: %s" % b
	for b in AirportLights.papi_boxes(-1.0):
		if b.z < rc.z + half_w:
			return "runway 27 PAPI box not south of the runway: %s" % b
	# Inner box first, highest setting first.
	var s := AirportLights.PAPI_SETTINGS
	if not (s[0] > s[1] and s[1] > s[2] and s[2] > s[3]):
		return "PAPI settings not decreasing outwards"
	return ""


func test_night_factor() -> String:
	if AirportLights.night_factor(12.0) > 0.01:
		return "lights on at noon"
	if AirportLights.night_factor(22.0) < 0.99:
		return "lights not full at 22:00"
	var dusk := AirportLights.night_factor(18.0)
	if dusk < 0.3 or dusk > 0.99:
		return "dusk factor %f" % dusk
	return ""

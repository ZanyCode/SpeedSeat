class_name LifePath
extends RefCounted
## Closed polyline with arc-length lookup for things that cruise along routes (boats, cars,
## the apron tug). `sample(s)` is allocation free and O(1) amortised for steadily
## increasing s (it walks from the last segment).

var points := PackedVector3Array()
var cum := PackedFloat32Array()   ## cumulative length at each point (cum[0] = 0)
var length := 0.0
var _seg := 0

## Results of the last sample() call.
var pos := Vector3.ZERO
var tangent := Vector3.FORWARD


func _init(pts: PackedVector3Array = PackedVector3Array()) -> void:
	if pts.size() >= 2:
		set_points(pts)


func set_points(pts: PackedVector3Array) -> void:
	points = pts.duplicate()
	if points[0].distance_to(points[points.size() - 1]) > 0.01:
		points.append(points[0])  # close the loop
	cum.resize(points.size())
	cum[0] = 0.0
	for i in range(1, points.size()):
		cum[i] = cum[i - 1] + points[i].distance_to(points[i - 1])
	length = cum[cum.size() - 1]
	_seg = 0


## Position / tangent at arc length s (wrapped). Fills `pos` and `tangent`.
func sample(s: float) -> void:
	if length <= 0.0:
		return
	s = fposmod(s, length)
	var n := points.size()
	if s < cum[_seg] or s > cum[mini(_seg + 1, n - 1)]:
		if s < cum[_seg]:
			_seg = 0
		while _seg < n - 2 and cum[_seg + 1] < s:
			_seg += 1
	var a := points[_seg]
	var b := points[_seg + 1]
	var l := cum[_seg + 1] - cum[_seg]
	var t := (s - cum[_seg]) / l if l > 0.0 else 0.0
	pos = a.lerp(b, t)
	# Blend the tangent towards the next segment near the end (smooth turns).
	var d0 := (b - a).normalized()
	var c := points[(_seg + 2) % n] if _seg + 2 < n else points[1]
	var d1 := (c - b).normalized()
	tangent = d0.lerp(d1, smoothstep(0.5, 1.0, t)).normalized()


## Chaikin smoothing of a closed loop (returns a new array).
static func smooth_loop(pts: PackedVector3Array, passes: int) -> PackedVector3Array:
	var cur := pts
	for _p in passes:
		var nxt := PackedVector3Array()
		var n := cur.size()
		for i in n:
			var a := cur[i]
			var b := cur[(i + 1) % n]
			nxt.append(a.lerp(b, 0.25))
			nxt.append(a.lerp(b, 0.75))
		cur = nxt
	return cur

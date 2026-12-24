class_name LifeDiscovery
extends RefCounted
## Easter-egg discovery bookkeeping (pure logic, no nodes: unit-tested in tests/test_life.gd).
##
## An egg is discovered when the aircraft is within its horizontal radius AND below its
## maximum height above ground (AGL; over water AGL is above sea level) - low passes are
## rewarded. Night-only eggs count only at night. Discoveries persist in
## user://settings.cfg, section [discoveries] (id = unix time); the file is read, modified
## and written back so other sections ([graphics], [telemetry], ...) are never touched.

const SECTION := "discoveries"
const DEFAULT_PATH := "user://settings.cfg"

## Each egg: {id, title, blurb, pos: Vector3, radius, max_agl, night_only}
var eggs: Array[Dictionary] = []
var found := {}   ## id -> unix time
var path := DEFAULT_PATH


func add_egg(id: String, title: String, blurb: String, pos: Vector3, radius: float, max_agl: float, night_only := false) -> void:
	eggs.append({"id": id, "title": title, "blurb": blurb, "pos": pos, "radius": radius,
		"max_agl": max_agl, "night_only": night_only})


func total() -> int:
	return eggs.size()


func count() -> int:
	var n := 0
	for e in eggs:
		if found.has(e["id"]):
			n += 1
	return n


func is_found(id: String) -> bool:
	return found.has(id)


## Checks the aircraft position. `ground_h` = terrain height under the aircraft (negative
## over water is fine, it is clamped to sea level). Returns the newly discovered egg
## (Dictionary) or an empty Dictionary. At most one egg per call.
func check(p: Vector3, ground_h: float, night: bool) -> Dictionary:
	var agl := p.y - maxf(ground_h, 0.0)
	for e in eggs:
		if found.has(e["id"]):
			continue
		if e["night_only"] and not night:
			continue
		if agl > float(e["max_agl"]):
			continue
		var ep: Vector3 = e["pos"]
		var dx := p.x - ep.x
		var dz := p.z - ep.z
		var r: float = e["radius"]
		if dx * dx + dz * dz <= r * r:
			found[e["id"]] = int(Time.get_unix_time_from_system())
			return e
	return {}


## Loads discoveries from `path` (missing file = nothing found yet).
func load_state() -> void:
	found.clear()
	var cfg := ConfigFile.new()
	if cfg.load(path) != OK:
		return
	if not cfg.has_section(SECTION):
		return
	for k in cfg.get_section_keys(SECTION):
		found[k] = int(cfg.get_value(SECTION, k, 0))


## Read-modify-write of `path`: only the [discoveries] section changes. Returns OK or the
## error (an unreadable existing file is never overwritten).
func save_state() -> int:
	var cfg := ConfigFile.new()
	var err := cfg.load(path)
	if err != OK and err != ERR_FILE_NOT_FOUND and FileAccess.file_exists(path):
		push_warning("LifeDiscovery: %s unreadable (%s), not saving" % [path, error_string(err)])
		return err
	for id in found:
		cfg.set_value(SECTION, id, found[id])
	return cfg.save(path)


## Forget all discoveries (also on disk).
func reset() -> void:
	found.clear()
	var cfg := ConfigFile.new()
	if cfg.load(path) == OK and cfg.has_section(SECTION):
		cfg.erase_section(SECTION)
		cfg.save(path)

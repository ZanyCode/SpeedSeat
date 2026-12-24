extends SceneTree
## Headless test runner:  godot --headless --path flightsim -s tests/run_tests.gd
##
## Loads every tests/test_*.gd. Each file extends RefCounted (or Node if it needs the tree;
## it is then added to the root before its tests run). Every method whose name starts with
## `test_` is called with no arguments and returns a String: "" = pass, otherwise the failure
## message. Methods may `await` (they are awaited). Exit code 1 if anything fails.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var failures := 0
	var passes := 0
	var dir := DirAccess.open("res://tests")
	var files: Array[String] = []
	for f in dir.get_files():
		if f.begins_with("test_") and f.ends_with(".gd"):
			files.append(f)
	files.sort()
	for f in files:
		var script: GDScript = load("res://tests/" + f)
		var inst: Object = script.new()
		if inst is Node:
			root.add_child(inst)
		for m in inst.get_method_list():
			var mname: String = m["name"]
			if not mname.begins_with("test_"):
				continue
			var result: Variant = await inst.call(mname)
			if result is String and result == "":
				passes += 1
				print("PASS %s::%s" % [f, mname])
			else:
				failures += 1
				print("FAIL %s::%s -> %s" % [f, mname, str(result)])
		if inst is Node:
			inst.queue_free()
	print("\n%d passed, %d failed" % [passes, failures])
	quit(1 if failures > 0 else 0)

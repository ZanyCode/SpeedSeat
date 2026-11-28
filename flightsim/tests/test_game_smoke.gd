extends Node
## Loads the real main scene and drives it through the input system like a player:
## keyboard throttle, HUD toggle, camera cycle, Esc pause / resume, R reset. Checks that
## telemetry keeps streaming at ~60 Hz (also while paused) to a local test port.

func _key(kc: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.keycode = kc
	e.physical_keycode = kc
	e.pressed = down
	Input.parse_input_event(e)


func _tap(kc: Key) -> void:
	_key(kc, true)
	await get_tree().physics_frame
	await get_tree().physics_frame
	_key(kc, false)
	await get_tree().process_frame
	await get_tree().process_frame


func _secs(s: float) -> void:
	await get_tree().create_timer(s, true, true).timeout


func _drain(rx: PacketPeerUDP) -> Array[PackedByteArray]:
	var out: Array[PackedByteArray] = []
	while rx.get_available_packet_count() > 0:
		out.append(rx.get_packet())
	return out


func test_play_session() -> String:
	var tree := get_tree()
	var tel := get_node("/root/Telemetry")
	var ctl := get_node("/root/Controls")
	var rx := PacketPeerUDP.new()
	var port := 0
	for p in range(43000, 43100):
		if rx.bind(p, "127.0.0.1") == OK:
			port = p
			break
	if port == 0:
		return "could not bind a UDP port"
	tel._udp.set_dest_address("127.0.0.1", port)
	var was_enabled: bool = tel.enabled
	tel.enabled = true
	var main: Node3D = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	tree.root.add_child(main)
	var err := await _session(main, tel, ctl, rx)
	tree.paused = false
	main.queue_free()
	await tree.process_frame
	ctl.set_throttle(0.0)
	tel.enabled = was_enabled
	tel._udp.set_dest_address(tel.host, tel.port)
	rx.close()
	return err


func _session(main: Node3D, tel: Node, ctl: Node, rx: PacketPeerUDP) -> String:
	var tree := get_tree()
	var ac: Aircraft = main.get_node("Aircraft")
	var hud: CanvasLayer = main.get_node("HUD")
	var rig: Node3D = main.get_node("CameraRig")
	await _secs(0.3)
	_drain(rx)
	await _secs(1.0)
	var pk := _drain(rx)
	if pk.size() < 45 or pk.size() > 75:
		return "telemetry rate: %d packets in 1 s" % pk.size()
	for p in pk:
		if p.size() != 1349 or p.decode_u16(0) != 2172:
			return "bad packet: size %d format %d" % [p.size(), p.decode_u16(0)]
	if not ac.on_ground or ac.crashed:
		return "aircraft should start on the runway"
	# throttle with Shift
	_key(KEY_SHIFT, true)
	await _secs(0.5)
	_key(KEY_SHIFT, false)
	await _secs(0.3)
	if ac.throttle < 0.12:
		return "Shift did not open the throttle (%.2f)" % ac.throttle
	# HUD toggle
	var vis: bool = hud._root.visible
	await _tap(KEY_H)
	if hud._root.visible == vis:
		return "H did not toggle the HUD"
	await _tap(KEY_H)
	# camera cycle
	var v0 := str(rig.view)
	await _tap(KEY_C)
	if str(rig.view) == v0:
		return "C did not change the camera"
	# pause: physics frozen, telemetry keeps streaming
	await _tap(KEY_ESCAPE)
	if not tree.paused:
		return "Esc did not pause"
	var pos := ac.global_position
	_drain(rx)
	await _secs(0.5)
	var paused_pk := _drain(rx)
	if paused_pk.size() < 20:
		return "telemetry stopped while paused (%d packets in 0.5 s)" % paused_pk.size()
	if ac.global_position != pos:
		return "aircraft moved while paused"
	await _tap(KEY_ESCAPE)
	if tree.paused:
		return "Esc did not resume"
	# reset
	await _secs(1.0)
	await _tap(KEY_R)
	await _secs(0.2)
	if ac.throttle > 0.05 or ac.ground_speed_kt > 1.0:
		return "R did not reset (throttle %.2f, %.1f kt)" % [ac.throttle, ac.ground_speed_kt]
	return ""

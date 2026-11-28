extends Node
## Checks the SpeedSeat telemetry packet: size, F1 25 header fields and cue values, by
## receiving it on a local UDP port exactly like the backend does.

const Telem := preload("res://scripts/telemetry/speedseat_telemetry.gd")


class FakeAircraft extends Node3D:
	var accel_body_g := Vector3(0.0, 1.0, -0.2)   # accelerating forward 0.2 g
	var velocity := Vector3(50.0, 0.0, 0.0)
	var heading_deg := 90.0
	var pitch_deg := 10.0
	var roll_deg := 20.0                          # right wing down
	var crashed := false


func _make_telemetry(port: int) -> Node:
	var t: Node = Telem.new()
	t.enabled = false        # no autonomous sending; we call send_motion() ourselves
	add_child(t)
	t.port = port
	t._udp.set_dest_address("127.0.0.1", port)
	return t


func test_packet_layout_and_values() -> String:
	var rx := PacketPeerUDP.new()
	var port := 0
	for p in range(42000, 42100):
		if rx.bind(p, "127.0.0.1") == OK:
			port = p
			break
	if port == 0:
		return "could not bind a UDP port"
	var t := _make_telemetry(port)
	var ac := FakeAircraft.new()
	add_child(ac)
	ac.global_position = Vector3(1, 2, 3)
	t.send_motion(ac)
	await get_tree().process_frame
	await get_tree().process_frame
	if rx.get_available_packet_count() < 1:
		return "no packet received"
	var p := rx.get_packet()
	t.queue_free(); ac.queue_free(); rx.close()
	if p.size() != 29 + 22 * 60:
		return "size %d != 1349" % p.size()
	if p.decode_u16(0) != Telem.FLIGHT_PACKET_FORMAT:
		return "packetFormat %d" % p.decode_u16(0)
	if p.decode_u8(6) != 0:
		return "packetId must be MOTION (0)"
	if p.decode_u8(27) != 0:
		return "playerCarIndex must be 0"
	var o := 29
	if not is_equal_approx(p.decode_float(o), 1.0):
		return "worldPositionX wrong"
	var lat := p.decode_float(o + 36)
	var lon := p.decode_float(o + 40)
	# nose up + forward acceleration -> positive longitudinal (like an accelerating car)
	if lon <= 0.0:
		return "longitudinal should be > 0 for nose-up, got %f" % lon
	# right bank -> negative lateral (car-equivalent of a left turn)
	if lat >= 0.0:
		return "lateral should be < 0 for right bank, got %f" % lat
	return ""


func test_crashed_sends_neutral() -> String:
	var t := _make_telemetry(42199)
	var ac := FakeAircraft.new()
	ac.crashed = true
	var cues: Vector2 = t.compute_cues(ac)
	t.queue_free(); ac.free()
	return "" if cues == Vector2.ZERO else "crashed aircraft must send neutral cues"

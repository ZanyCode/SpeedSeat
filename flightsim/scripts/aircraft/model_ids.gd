extends RefCounted
## Shared indices for the procedural Cessna model: material surfaces and skeleton bones.

# Material surfaces (one draw call each).
const S_PAINT := 0
const S_GLASS := 1
const S_INTERIOR := 2
const S_METAL := 3
const S_GAUGES := 4
const S_LIGHTS := 5
const S_DISC := 6

# Skeleton bones (bind index == bone index).
const B_ROOT := 0
const B_AILERON_L := 1
const B_AILERON_R := 2
const B_FLAP_L := 3
const B_FLAP_R := 4
const B_ELEVATOR := 5
const B_RUDDER := 6
const B_PROP := 7
const B_DISC := 8
const B_NOSE_STEER := 9
const B_NOSE_WHEEL := 10
const B_WHEEL_L := 11
const B_WHEEL_R := 12
const B_YOKE_L := 13
const B_YOKE_R := 14
const B_THROTTLE := 15
const B_GEAR_L := 16
const B_GEAR_R := 17
const BONE_COUNT := 18

const BONE_NAMES: PackedStringArray = [
	"root", "aileron_l", "aileron_r", "flap_l", "flap_r", "elevator", "rudder", "prop",
	"prop_disc", "nose_steer", "nose_wheel", "wheel_l", "wheel_r", "yoke_l", "yoke_r", "throttle", "gear_l",
	"gear_r"]
const BONE_PARENTS: PackedInt32Array = [-1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 9, 16, 17, 0, 0, 0, 0, 0]

# Livery flags (UV2.x) understood by aircraft_paint.gdshader.
const L_NONE := 0.0
const L_FUSELAGE := 1.0
const L_FIN := 2.0
const L_WING := 3.0       # wing skins (rib / spar rivet lines)
const L_STAB := 4.0       # horizontal tail
const L_SPAT := 5.0       # wheel fairings (dirt from the wheels)

# Key dimensions shared with the cockpit builder / flight model (body axes, metres).
const PROP_CENTER := Vector3(0.0, -0.02, -2.36)
const PROP_RADIUS := 0.965
const EYE_POINT := Vector3(-0.28, 0.43, -0.42)
const LANDING_LIGHT := Vector3(-0.17, -0.17, -2.224)   # lens centre in the cowling front

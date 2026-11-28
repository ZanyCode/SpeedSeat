class_name AirportLayout
## Single source of truth for where the airport sits on the island.
## World axes: +X east, +Y up, -Z north. Units: metres. Godot "forward" is -Z.
## Island terrain MUST be flat at RUNWAY_ELEVATION inside the runway + apron area
## (see FLAT_AREA_*), the aircraft spawns on the runway threshold.

const RUNWAY_ELEVATION := 4.0          ## m above sea level (sea level is y = 0)
const RUNWAY_CENTER := Vector3(0.0, RUNWAY_ELEVATION, 500.0)
const RUNWAY_HEADING_DEG := 90.0       ## runway 09/27, aligned with the X axis
const RUNWAY_LENGTH := 1100.0
const RUNWAY_WIDTH := 24.0

## Apron / hangars area north of the runway middle.
const APRON_CENTER := Vector3(0.0, RUNWAY_ELEVATION, 430.0)
const APRON_SIZE := Vector2(220.0, 80.0)  ## x, z

## Everything inside this rectangle (centre, half extents x/z) is flat at RUNWAY_ELEVATION;
## outside it the terrain may blend smoothly into the island shape over FLAT_BLEND metres.
const FLAT_AREA_CENTER := Vector3(0.0, RUNWAY_ELEVATION, 480.0)
const FLAT_AREA_HALF := Vector2(640.0, 110.0)
const FLAT_BLEND := 150.0

## Spawn: western threshold of runway 09, facing east, wheels on the ground.
static func spawn_position() -> Vector3:
	return RUNWAY_CENTER + Vector3(-RUNWAY_LENGTH * 0.5 + 40.0, 0.0, 0.0)

static func spawn_basis() -> Basis:
	# Heading 90° (east = +X). Godot forward is -Z, so rotate -90° about Y.
	return Basis(Vector3.UP, deg_to_rad(-RUNWAY_HEADING_DEG))

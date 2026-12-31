#pragma once

#include "CoreMinimal.h"

/**
 * Cessna 172S flight model: 6-DOF rigid body with classic stability derivatives.
 *
 * Frames (all SI units, right-handed):
 *  - world: NED, x = north (= UE +X), y = east (= UE +Y), z = down (= UE -Z)
 *  - body:  x = forward, y = right wing, z = down
 * p/q/r = roll right / pitch up / yaw right.
 * Engine-independent so it can be unit tested; the pawn converts to UE units.
 */
struct FFlightControls
{
	float Elevator = 0.f;  // -1..1, + = nose up (stick back)
	float Aileron = 0.f;   // -1..1, + = roll right
	float Rudder = 0.f;    // -1..1, + = yaw right
	float Throttle = 0.f;  // 0..1
	float Brake = 0.f;     // 0..1, both main wheels
	float BrakeLeft = 0.f;  // 0..1, toe brake left main wheel (adds to Brake: the stronger one wins)
	float BrakeRight = 0.f; // 0..1, toe brake right main wheel
	float Trim = 0.f;      // -1..1, + = nose up
	float Flaps = 0.f;     // 0..1 (0, 10, 20, 30 deg)
	bool bParkingBrake = false;
	/** Wheel (aileron input) also steers the nose wheel and the rudder while the nose wheel is on the ground
	 *  (fades out over ~0.4 s when the nose lifts at rotation). Henry's default: on. */
	bool bWheelSteersGround = true;
	/** Old coupling: in the air the rudder coordinates the turn from the wheel (sideslip, roll rate).
	 *  Default off: in the air the rudder comes only from Rudder (D-pad / buttons / pedals). */
	bool bWheelRudderAir = false;
};

/**
 * "Hold throttle" mode for a throttle pedal (settings: throttle_mode = latch), so a 30-minute flight does not need
 * the foot on the pedal: pressing the pedal further only raises the held throttle; releasing it keeps the value.
 * Lowering: throttle_down (key/button) ramps the held value down, never below the pedal; throttle_reset drops it
 * to the pedal position at once. Engine-free so it is unit tested with the flight model; FlightControls wires it.
 */
/** Limits for the seat: the hardest touchdown the gear survived until 2026-12-24 (4.3 m/s, 6.5 g). Since then the gear
 *  takes three times as much, but the real seat must not be hit harder than before. */
struct FSeatLimit
{
	static constexpr float MaxG = 6.5f;
	static constexpr float MaxSink = 4.3f;
	static FVector Force(const FVector& G)
	{
		const float S = float(G.Size());
		return S > MaxG ? G * (MaxG / S) : G;
	}
	static float Sink(float V) { return FMath::Clamp(V, 0.f, MaxSink); }
};

/** Pedal with range = auto: learns whether it rests at +1 or -1. LiveTime = seconds since the device delivers data;
 *  it starts again after every reconnect, and so does the learning (the wheel may be switched on after the game). */
struct FPedalRange
{
	bool bLearned = false;
	float RestSign = 0.f;
	float SeenLiveTime = 0.f;

	/** Raw axis -1..1 to pedal travel 0..1; 0 until the rest position is known. */
	float Update(float V, float LiveTime, float Delay = 0.5f)
	{
		if (LiveTime < SeenLiveTime) bLearned = false;
		SeenLiveTime = LiveTime;
		if (!bLearned && LiveTime > Delay && FMath::Abs(V) > 0.5f)
		{
			RestSign = V > 0.f ? 1.f : -1.f;
			bLearned = true;
		}
		// a pedal that rests at 0 (combined mode, some drivers) never shows an end: use 0..1
		if (!bLearned && LiveTime > Delay + 2.5f)
		{
			RestSign = 0.f;
			bLearned = true;
		}
		if (!bLearned) return 0.f;
		return RestSign > 0.f ? (1.f - V) * 0.5f : (RestSign < 0.f ? (V + 1.f) * 0.5f : FMath::Max(V, 0.f));
	}
};

struct FThrottleLatch
{
	float Held = 0.f;
	float LowerRate = 0.4f;  // 1/s, like key_throttle_rate

	float Update(float Pedal, float Dt, bool bLower, bool bReset)
	{
		Pedal = FMath::Clamp(Pedal, 0.f, 1.f);
		if (bReset)
		{
			Held = Pedal;
		}
		else if (bLower)
		{
			Held = FMath::Max(Held - LowerRate * Dt, Pedal);
		}
		Held = FMath::Clamp(FMath::Max(Held, Pedal), 0.f, 1.f);
		return Held;
	}
	void Reset() { Held = 0.f; }
};

struct FGroundSample
{
	float GroundDown = 0.f;  // world z (NED, m) of the surface below the point
	bool bWater = false;
	bool bRunway = false;    // paved: less rolling friction
	bool bLoose = false;     // the packed earth of the jeep course (bRunway is set too: aircraft roll on it like on a runway)
	float WaterDown = 0.f;   // world z of the water surface (bWater): the sea, or a lake
	bool bSolid = false;     // a building, ship or rock, not the terrain: from the side it is a wall, not ground
	FVector Normal = FVector(0, 0, -1);  // surface normal, NED (up = -Z)
};

/** Parts of the Cessna that take damage. The wings break in two steps: the tip, then everything outside the strut. */
enum class EAirPart : uint8
{
	GearNose, GearLeft, GearRight, Propeller, Engine, Fuselage,
	TipLeft, TipRight, OuterLeft, OuterRight, WingLeft, WingRight,
	StabLeft, StabRight, Fin, Count
};

struct FAirframeDamage
{
	float Level[int32(EAirPart::Count)] = {};   // 0 = whole, 1 = wrecked
	bool Lost[int32(EAirPart::Count)] = {};     // broken off
	bool bFlooded = false;                      // water in the engine
	int32 Changes = 0;                          // counts up with every visible change
	float Of(EAirPart P) const { return Level[int32(P)]; }
	bool IsLost(EAirPart P) const { return Lost[int32(P)]; }
	bool Any() const { return Changes > 0; }
	bool EngineDead() const { return bFlooded || Of(EAirPart::Propeller) >= 1.f || Of(EAirPart::Engine) >= 0.8f; }
};

/** Contact of a part of the aircraft with a tree, building, ship or rock (world NED). */
struct FObstacleHit
{
	FVector Point = FVector::ZeroVector;
	FVector Normal = FVector(0, 0, -1);   // away from the obstacle
	float MaxImpulse = 1e9f;              // N s it can take before it gives way (thin trunks, fences, cars)
	float Depth = 0.f;                    // m the ball is inside the obstacle (FToyModel::BallQuery)
	uint64 Id = 0;
};

class FFlightModel
{
public:
	virtual ~FFlightModel() = default;

	/** Ground query at a world NED point (x, y used). */
	TFunction<FGroundSample(const FVector& WorldNed)> GroundQuery;

	/** Does the part between A and B (world NED, moving with V) touch an obstacle? Only asked while bObstaclesNear. */
	TFunction<bool(const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit)> ObstacleQuery;
	/** Density of leaves and twigs (0..1) at a world NED point. Only asked while bObstaclesNear. */
	TFunction<float(const FVector& P)> FoliageQuery;
	bool bObstaclesNear = false;

	// --- damage (Cessna): the flight never ends by itself, the aircraft only gets worse. A reset repairs it. ---
	FAirframeDamage Damage;
	/** Impacts for the sound and the seat, at most one per 0.35 s; speed in m/s. */
	int32 ImpactCount = 0;
	float LastImpactSpeed = 0.f;
	/** Share of the engine power that is left after hits in the arcade fight (FortCombat.h), 1 = all; it alone sets it. */
	float PowerLeft = 1.f;
	/** Something hits this part with this speed (m/s). Returns the largest impulse (N s) the part passes on. */
	float StrikePart(EAirPart Part, float Speed);

	// --- state ---
	FVector PosNed = FVector::ZeroVector;    // CG position, m
	FVector VelBody = FVector::ZeroVector;   // u, v, w, m/s
	FQuat Attitude = FQuat::Identity;        // body -> world (NED)
	FVector Omega = FVector::ZeroVector;     // p, q, r rad/s
	float EngineRpm = 0.f;
	float FlapsActual = 0.f;                 // smoothed flap position 0..1
	bool bCrashed = false;
	bool bOnGround = true;
	FString CrashReason;

	// --- outputs (last step) ---
	FVector SpecificForceBody = FVector(0, 0, -1); // felt acceleration in g (body, NED axes; level = (0,0,-1))
	/** SpecificForceBody averaged over the sub-steps of the last Step() (for telemetry, no aliasing). */
	FVector SpecificForceAvg = FVector(0, 0, -1);
	/** Throttle after the engine's response lag (0.35 s). */
	float ThrottleActual = 0.f;
	/** Vertical speed (m/s, + = down) of the last touchdown that exceeded 1.5 m/s, for the HUD / seat bump. */
	float LastTouchdownSink = 0.f;
	int32 TouchdownCount = 0;
	float AlphaDeg = 0.f, BetaDeg = 0.f, AirspeedMs = 0.f;
	/** Indicated airspeed (true airspeed corrected for density), m/s. */
	float IasMs = 0.f;
	bool bStalled = false;
	float NoseWheelLoadN = 0.f;
	float StallWarning = 0.f;  // 0..1

	FFlightControls Controls;

	/** Weather: steady wind (NED, m/s, the direction the air moves to) and gust strength (m/s rms). */
	FVector WindNed = FVector(0.f, -4.1f, 0.f);   // 8 kt trade wind from the east
	float GustStrength = 0.7f;
	FVector GustNed = FVector::ZeroVector;

	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg);
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs);

	/** Advance by Dt (at most 0.1 s) in equal sub-steps of at most SubStep. */
	void Step(float Dt);

	FVector VelWorld() const { return Attitude.RotateVector(VelBody); }
	void GetEulerDeg(float& RollDeg, float& PitchDeg, float& HeadingDeg) const;

	// --- constants (public for tests / HUD) ---
	static constexpr float Mass = 1043.f;
	static constexpr float G = 9.80665f;
	static constexpr float WingArea = 16.2f;
	static constexpr float WingSpan = 11.0f;
	static constexpr float Chord = 1.49f;
	static constexpr float SubStep = 1.f / 240.f;

	/** Gear contact points in body coordinates (NED body, m, relative to CG). */
	static const FVector GearNose, GearLeft, GearRight, TailSkid;

protected:
	FVector LastVelWorld = FVector::ZeroVector;
	FVector SfAccum = FVector::ZeroVector;
	int32 SfCount = 0;
	bool bWasOnGround = true;
	bool WheelTouching[4] = { true, true, true, true };
	float AirTime = 0.f;          // s since the last ground contact
	float AutoRudderAirBlend = 0.f;
	float GroundYawBlend = 1.f;   // 1 = on the wheels (adverse yaw as on the ground), 0 = in the air
	float NoseSteerBlend = 1.f;   // 1 = nose wheel on the ground (wheel steers), fades to 0 after the nose lifts
	float PendingTouchdownSink = 0.f;
	float LastGroundDown = 0.f;   // ground below the aircraft (for the wind profile)
	FRandomStream GustRng = FRandomStream(1492);
	FVector AirVelBody() const;
	virtual void SubStepOnce(float H);
	void ComputeForces(FVector& ForceBody, FVector& MomentBody, float& OutNoseLoad);
	void GearForce(int32 Wheel, const FVector& PointBody, float Spring, float Damp, float SteerRad, bool bBraked,
		FVector& ForceBody, FVector& MomentBody, float& OutLoad, bool& bTouch, bool& bWaterHit);
	static const FVector InertiaDiag;        // Ixx, Iyy, Izz (kg m^2)
	static constexpr float EnginePowerLoss = 0.75f;
	FRandomStream DamageRng = FRandomStream(172);
	TMap<uint64, float> ImpulseTaken;        // per obstacle: what it has already taken
	TArray<bool> HullTouching;
	bool bHullContact = false;
	float SinceImpact = 1.f;
	FVector FeltImpulse = FVector::ZeroVector;   // N s, world, from the structure's contacts in this sub-step
	void AddImpulse(const FVector& Pb, const FVector& JWorld);
	void ResetDamage();
	void SetLevel(EAirPart Part, float Level);
	void BreakPart(EAirPart Part);
	void NoteImpact(float Speed);
	FVector PointVelWorld(const FVector& Pb) const { return Attitude.RotateVector(VelBody + FVector::CrossProduct(Omega, Pb)); }
	/** Stops the closing speed of a body point along the normal, with friction; returns the impulse (N s) used. */
	float ContactImpulse(const FVector& Pb, const FVector& NrmWorld, float Push, float MaxImpulse, float Mu);
	/** Ground, water, obstacles and leaves against the structure (everything but the wheels). */
	void HandleContacts(float H);
	void HandleObstacles(float H);
};

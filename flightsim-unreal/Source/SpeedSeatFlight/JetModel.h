#pragma once

#include "FlightModel.h"

/**
 * Eurofighter: 6-DOF like the Cessna (same state, frames and controls), but flown through a simplified fly-by-wire:
 *  - stick back / forward asks for load factor (+8 / -2.5 g); hands off holds the flight path, also in turns up to 60 deg bank;
 *  - the angle of attack is limited to 24 deg, so the jet cannot be stalled by pulling: it just mushes and sinks;
 *  - aileron asks for a roll rate, the rudder for a small sideslip angle.
 * Throttle: 0..80 % dry thrust, above that the afterburner lights. In the air the wheel brake is the airbrake.
 */
class FJetModel : public FFlightModel
{
public:
	/** Gear lever (the flap keys work it: the flaperons need no pilot). */
	bool bGearDown = true;
	float GearActual = 1.f;        // 0 = up and locked .. 1 = down
	float AirbrakeActual = 0.f;    // 0..1
	float Spool = 0.f;             // 0 = idle .. 1 = full dry thrust
	float Afterburner = 0.f;       // 0..1
	float LoadFactor = 1.f;        // g, + = pilot pressed into the seat
	float Mach = 0.f;
	/** Commands of the flight control computer, for the control surfaces of the 3D model (-1..1). */
	float SurfacePitch = 0.f, SurfaceRoll = 0.f, SurfaceYaw = 0.f;

	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg) override;
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs) override;

	static constexpr float JetMass = 13500.f;     // empty + pilot + ~2 t fuel, clean
	static constexpr float JetWingArea = 51.2f;
	static constexpr float JetSpan = 10.95f;
	static constexpr float JetChord = 5.3f;
	static constexpr float DryThrust = 120000.f;  // N, both engines
	static constexpr float WetThrust = 180000.f;
	static constexpr float ReheatFrom = 0.80f;    // throttle travel where the afterburner lights
	static constexpr float MaxG = 8.f, MinG = -2.5f;
	static constexpr float MaxAlphaDeg = 24.f;
	static constexpr float MaxRollRateDeg = 180.f;
	/** Wheel contact points, body NED (Tools/build_eurofighter.py: nose px 1212/405, mains px 1478/390). */
	static const FVector JetNose, JetLeft, JetRight;

protected:
	virtual void SubStepOnce(float H) override;

private:
	bool JetTouch[3] = { true, true, true };
	bool bHoldPath = false;        // hands off: keep the climb angle PathRef (rad)
	float PathRef = 0.f;
	void Forces(FVector& F, FVector& M);
	void Wheel(int32 I, const FVector& P, float Spring, float Damp, float Steer, FVector& F, FVector& M, bool& bTouch);
	void CheckJetCrash();
	/** Trees, houses, masts, ships: hitting one ends the flight like hitting the ground. Light things (fences, crates) give way. */
	void CheckJetObstacles();
	static constexpr float GivesWay = 8000.f;     // N s, FObstacleHit::MaxImpulse
};

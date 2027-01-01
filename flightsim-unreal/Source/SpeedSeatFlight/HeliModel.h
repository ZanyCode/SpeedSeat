#pragma once

#include "RcCarModel.h"

/**
 * AH-64 Apache, made to be easy: the computer hovers, the player only says where to go.
 *  - stick forward / back tilts the nose and so changes the speed; hands off it keeps the speed it has (below 25 km/h: stands still in the air);
 *  - Aileron (the wheel) turns the nose at every speed, with the bank the curve needs; Rudder slides sideways without turning;
 *  - Throttle climbs, Brake sinks, with neither it holds its height. It slows down by itself above the ground and stops above water,
 *    and it climbs over a slope it would otherwise fly into;
 *  - a wheel on the ground and no throttle = landed: the lift goes, stick and wheel roll it along slowly;
 *  - a light bump into a wall or a tree pushes it away. A harder one costs the tail rotor: it spins down and can still be set down softly
 *    with the throttle. A fast one is a crash.
 * Same state and frames as the other models. SurfacePitch / SurfaceRoll / SurfaceYaw: what the pilot asks for, for the stick of the 3D model.
 */
class FHeliModel : public FRcCarModel
{
public:
	float RotorSpeed = 0.f;          // 1 = flying speed
	float RotorAngle = 0.f;          // rad, main rotor (counter-clockwise from above); the tail rotor turns TailGear times as fast
	float Torque = 0.f;              // 0..1, how hard the engines pull (sound, instruments)
	float DiscPitch = 0.f, DiscRoll = 0.f;   // rad, the disc against the fuselage: + = tilted forward / right
	float Coning = 0.f;              // 0 = the blades droop .. 1 = they carry 2 g
	bool bTailLost = false;          // no tail rotor: spins
	bool bHeliLanded = true;
	/** The computer pulls up in front of rising ground. */
	bool bTerrainHelp = false;

	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg) override;
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs) override;
	/** Hit by something from outside (a rocket): breaks the tail rotor, a second hit ends the flight. */
	void HeliHit();

	static constexpr float HeliMass = 8000.f;
	static constexpr float RotorRadius = 7.315f;
	static constexpr float RotorRate = 30.3f;        // rad/s at full speed (289 rpm)
	static constexpr float TailGear = 4.86f;
	static constexpr float HeliStand = 1.95f;        // centre of gravity above the ground when it stands
	static constexpr float HeliTopSpeed = 82.f;      // m/s, 295 km/h
	static constexpr float MaxTiltDeg = 34.f, MaxHeliBankDeg = 55.f;
	static constexpr float ClimbRate = 12.f, SinkRate = 11.f;
	static constexpr float TurnRateDeg = 62.f;       // in the hover
	static constexpr float SlideSpeed = 14.f;
	/** Wheels and hub, body NED, m from the centre of gravity (Tools/build_apache.py uses the same numbers). */
	static const FVector HeliWheels[3];              // left, right, tail
	static const FVector HeliHub, HeliTailHub;

protected:
	virtual void SubStepOnce(float H) override;

private:
	float SpeedRef = 0.f, HeightRef = 0.f, YawWish = 0.f, LowAhead = 0.f, Flap = 0.f;
	bool bHoldSpeed = false, bHoldHeight = false, bBraked = false;
	int32 LookTick = 0;
	float SinceBump = 1.f;
	float WheelPress[3] = {};
	FVector StandOn = FVector(0, 0, -1);      // normal of the ground under the main wheels
	void ResetHeli();
	void HeliWheel(int32 I, FVector& FWorld, FVector& MBody, bool& bTouch);
	void HeliHull(FVector& FWorld, FVector& MBody);
	void HeliObstacles();
	void HeliBump(float Speed);
	void HeliCrash(const TCHAR* Why);
};

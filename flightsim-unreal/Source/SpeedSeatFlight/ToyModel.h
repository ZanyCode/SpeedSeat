#pragma once

#include "JetModel.h"

/**
 * Model plane, 30 cm wing span, 20 g: a small electric foam RC plane.
 *  - thrust, lift, drag and gravity are the only forces: without the motor it trades speed for height, stalls, or glides
 *    down (about 1 m for 7 m of distance). Level flight needs about half throttle, it stalls at about 14 km/h;
 *  - like a trainer with a stabiliser the wheel asks for a bank angle and the stick for a climb angle. The stabiliser only
 *    moves the surfaces: hands off it keeps out of the stall, with the stick well back it does not;
 *  - in the stall the lift breaks down, a wing and the nose drop; stick forward and speed end it;
 *  - it takes off like a plane: a few metres of run, then stick back (or, hands off, more speed);
 *  - it bounces off everything and is never damaged: after a bump the nose swings along the obstacle, so it does not
 *    stay stuck in front of a trunk.
 * No wind: 8 kt of trade wind would be nearly as fast as the plane itself.
 */
class FToyModel : public FJetModel
{
public:
	/** Contact of the plane (a ball with this radius, moving with V) with anything solid; Hit.Depth = how far inside. */
	TFunction<bool(const FVector& P, const FVector& V, float Radius, FObstacleHit& Hit)> BallQuery;
	static constexpr float Radius = 0.12f;        // a bit less than the half span: the foam wing tips give way
	static constexpr float WheelHeight = 0.052f;  // CG above the ground when it stands
	static constexpr float MaxBankDeg = 45.f, MaxClimbDeg = 35.f;
	/** What the flight is made of (all per mass), also for the tests. */
	static constexpr float LiftK = 0.55f;                              // rho S / 2m, 1/m
	static constexpr float CL0 = 0.35f, CLAlpha = 4.5f;                // per rad
	static constexpr float CD0 = 0.05f, CDInduced = 0.085f;
	static constexpr float ThrustG = 0.46f, PitchSpeed = 28.f;         // standing thrust / weight, speed where the propeller gives none
	static constexpr float StallDeg = 14.f, SafeAlphaDeg = 9.f;        // hands off the stabiliser stays below SafeAlphaDeg
	/** 0 = clean flow, 1 = fully stalled. */
	float Separation() const { return Sep; }

	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg) override;
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs) override;
	/** Steps of equal length that fill the frame exactly: the camera is only 1 m away, left-over time would show as judder. */
	void StepWhole(float Dt);

protected:
	virtual void SubStepOnce(float H) override;

private:
	float Sep = 0.f, DropSide = 1.f;                        // stall: separated flow, wing that drops
	float SwingTo = 0.f, SwingTime = 0.f;                   // after a bump: heading (rad) to swing to
	float PushPitch = 0.f, PushTime = 0.f;                  // after a floor or a ceiling: climb angle (rad)
	float Clock = 0.f;
	float Leaves = 0.f;                                     // density of the crown it is in
	FVector SlopeN = FVector(0, 0, -1);
	void ResetToy();
	/** Takes the speed into the surface away and bounces; returns the closing speed. */
	float Bounce(FVector& V, const FVector& N);
	void Collide(FVector& V);
};

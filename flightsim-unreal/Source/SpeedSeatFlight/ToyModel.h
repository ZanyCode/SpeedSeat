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
 *  - it bounces off everything; after a light bump the nose swings along the obstacle, so it does not stay stuck in front
 *    of a trunk. Harder hits bend and tear off the part that was hit (FAirframeDamage: Propeller, TipLeft / TipRight = the
 *    outer wings, StabLeft = the whole tailplane, Fin, GearLeft = the undercarriage), and it flies the way it then would.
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
	static constexpr float ThrustG = 0.621f, PitchSpeed = 28.f;         // standing thrust / weight, speed where the propeller gives none
	static constexpr float StallDeg = 14.f, SafeAlphaDeg = 9.f;        // hands off the stabiliser stays below SafeAlphaDeg
	/** 0 = clean flow, 1 = fully stalled. */
	float Separation() const { return Sep; }
	/** Something is missing that it cannot take off without. */
	bool IsWreck() const;
	/** Seconds the wreck has been lying on the ground (or hanging in a tree). */
	float WreckTime = 0.f;
	/** Where it flew undamaged a few seconds ago: a free place to go on from. Each place is given out once; false = none. */
	bool TakeLastGoodPlace(FVector& Pos, float& HeadingDeg);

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
	struct FPlace { FVector Pos = FVector::ZeroVector; float HeadingDeg = 0.f, Time = 0.f; };
	static constexpr int32 MaxTrail = 16;
	FPlace Trail[MaxTrail];                                 // every half second, oldest first
	int32 NumTrail = 0;
	float Time = 0.f;
	void KeepPlace(float HeadingDeg);
	/** Damage from a hit with this closing speed; N points from the obstacle to the plane. */
	void Strike(float Closing, const FVector& N, bool bGround);
	void Hurt(EAirPart Part, float Speed, float From, float Break);
	void ResetToy();
	/** Takes the speed into the surface away and bounces; returns the closing speed. */
	float Bounce(FVector& V, const FVector& N);
	void Collide(FVector& V);
};

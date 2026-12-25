#pragma once

#include "JetModel.h"

/**
 * Model plane, 30 cm wing span, 3 to 14 m/s: made for flying between trees with a steering wheel, not for realism.
 *  - the wheel sets the bank angle, the stick the climb angle; hands off it flies straight and level by itself;
 *  - it turns within one to two metres and cannot stall or tumble;
 *  - it bounces off everything and is never damaged: after a bump the nose swings along the obstacle, so it does not
 *    stay stuck in front of a trunk; on the ground it lifts off again as soon as there is throttle.
 * No wind: 8 kt of trade wind would be faster than the plane itself.
 */
class FToyModel : public FJetModel
{
public:
	/** Contact of the plane (a ball with this radius, moving with V) with anything solid; Hit.Depth = how far inside. */
	TFunction<bool(const FVector& P, const FVector& V, float Radius, FObstacleHit& Hit)> BallQuery;
	static constexpr float Radius = 0.12f;        // a bit less than the half span: the foam wing tips give way
	static constexpr float WheelHeight = 0.052f;  // CG above the ground when it stands
	static constexpr float MinSpeed = 3.f, MaxSpeed = 14.f;
	static constexpr float MaxBankDeg = 68.f, MaxClimbDeg = 50.f;

	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg) override;
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs) override;
	/** Steps of equal length that fill the frame exactly: the camera is only 1 m away, left-over time would show as judder. */
	void StepWhole(float Dt);

protected:
	virtual void SubStepOnce(float H) override;

private:
	float RollRate = 0.f, PitchRate = 0.f, YawRate = 0.f;   // rad/s of the Euler angles
	float SwingTo = 0.f, SwingTime = 0.f;                   // after a bump: heading (rad) to swing to
	float PushPitch = 0.f, PushTime = 0.f;                  // after a floor or a ceiling: climb angle (rad)
	float Clock = 0.f;
	float Leaves = 0.f;                                     // density of the crown it is in
	bool bClimbOut = false;                                 // just left the ground: climbs to 1 m by itself
	FVector SlopeN = FVector(0, 0, -1);
	void ResetToy();
	/** Takes the speed into the surface away and bounces; returns the closing speed. */
	float Bounce(FVector& V, const FVector& N);
	void Collide(FVector& V);
};

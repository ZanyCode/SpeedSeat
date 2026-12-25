#pragma once

#include "JeepModel.h"

/** What the person wants to do. The pawn fills it from the keys and the mouse. */
struct FWalkInput
{
	float Forward = 0.f, Right = 0.f;   // -1..1
	bool bRun = false;
	float HeadingDeg = 0.f;             // where the person looks
};

/**
 * A person on foot, seen through its own eyes: walks, runs, jumps, wades and swims. It uses the state and the ground and obstacle
 * queries of the other models: PosNed is the middle of the body, Attitude only turns with the view, and the felt acceleration
 * stays at rest so that the seat does not move. Falls do no harm.
 */
class FWalkModel : public FJeepModel
{
public:
	FWalkInput Walk;
	float Mud = 0.f;              // 0..1, swamp under the feet: slower, lower jumps (set by the pawn)
	bool bSwimming = false;
	int32 StepCount = 0;          // counts up with every footstep or swimming stroke, for the sound
	float StepSpeed = 0.f;        // m/s at the last one
	/** The jump key was pressed. */
	void Jump() { JumpWish = 0.15f; }
	/** Eyes above PosNed and to the right of it, m, with the bobbing of the steps. */
	float EyeUp() const;
	float EyeRight() const;

	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg) override;
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs) override;

	static constexpr float BodyCentre = 0.9f;     // PosNed above the soles
	static constexpr float EyeHeight = 1.7f;
	static constexpr float StepUp = 0.45f;        // climbs this without jumping
	static constexpr float WalkSpeed = 2.2f, RunSpeed = 6.5f;
	static constexpr float SwimFrom = 1.25f;      // m of water
	/** The body for collisions: balls above each other; what is lower than StepUp is a step. */
	struct FBall { float Up, R; };
	static constexpr FBall Balls[3] = { { 0.75f, 0.28f }, { 1.2f, 0.28f }, { 1.55f, 0.22f } };

protected:
	virtual void SubStepOnce(float H) override;

private:
	FVector Move = FVector(0, 0, 0);              // velocity, world NED
	FGroundSample Under;
	float SlopeX = 0.f, SlopeY = 0.f, SlopeTimer = 0.f;   // how much deeper the ground gets per metre north / east
	float JumpWish = 0.f, SinceDown = 0.f;
	float Phase = 0.f, BobSize = 0.f, StepLag = 0.f, Dip = 0.f;
	FVector SafePos = FVector(0, 0, 0);
	float SafeTimer = 0.f;
	bool bDown = true;
	FGroundSample GroundAt(const FVector& Feet) const;
	void FeelSlope(const FVector& Feet);
	void Collide(FVector& Feet, float H);
};

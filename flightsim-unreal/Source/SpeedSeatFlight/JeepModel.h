#pragma once

#include "ToyModel.h"

/** Forward / reverse from the pedals and keys. Engine-free: tested with the driving model. */
struct FJeepShifter
{
	bool bReverse = false;
	float BackHeld = 0.f;   // s the brake key is held while standing

	/**
	 * Gas / Brake: pedals (0..1). bKeyGas / bKeyBack: W and S (S brakes, and drives backwards from a standstill).
	 * bForward / bBack: the paddles of the wheel, each selects its direction. Speed: forward speed in m/s.
	 */
	void Update(float Dt, float Speed, float Gas, float Brake, bool bKeyGas, bool bKeyBack, bool bForward, bool bBack, float& OutGas, float& OutBrake)
	{
		if (bForward) bReverse = false;
		if (bBack) bReverse = true;
		if (Gas > 0.05f || Brake > 0.05f) BackHeld = 0.f;
		if (bKeyBack && !bKeyGas && !bReverse)
		{
			BackHeld = FMath::Abs(Speed) < 0.6f ? BackHeld + Dt : 0.f;
			if (BackHeld > 0.25f) { bReverse = true; bByKey = true; }
		}
		else BackHeld = 0.f;
		if (bBack) bByKey = false;
		OutGas = Gas;
		OutBrake = Brake;
		if (bReverse && bByKey)
		{
			// keyboard: S drives backwards, W brakes and then drives forward again
			if (bKeyBack) OutGas = 1.f;
			else if (bKeyGas && Speed < -0.6f) OutBrake = 1.f;
			else if (bKeyGas || Gas > 0.05f) { bReverse = bByKey = false; OutGas = FMath::Max(Gas, bKeyGas ? 1.f : 0.f); }
		}
		else
		{
			if (bKeyGas) OutGas = 1.f;
			if (bKeyBack) OutBrake = 1.f;
		}
	}
	void Reset() { bReverse = bByKey = false; BackHeld = 0.f; }

private:
	bool bByKey = false;
};

/**
 * Off-road jeep: rigid body on four sprung wheels with friction tyres and four-wheel drive. It uses the state, frames and
 * controls of the flight model (Aileron = steering wheel, Throttle, Brake, bParkingBrake = handbrake), so telemetry, camera and
 * sound treat it like the aircraft. It takes no damage: it bounces off, rolls over and can be put back on its wheels.
 */
class FJeepModel : public FToyModel
{
public:
	/** Contact of a ball inside the body with something that stops the jeep (rocks, houses), like FToyModel::BallQuery. */
	TFunction<bool(const FVector& P, const FVector& V, float Radius, FObstacleHit& Hit)> CoreQuery;
	/** Nothing solid (rock, house, trunk, earth) within Radius of P, nor P inside of it; bOpenSky: nothing above it either. Missing: all is free. */
	TFunction<bool(const FVector& P, float Radius, bool bOpenSky)> FreeQuery;
	/** After every time it was set down anew: why, where it was before, how far it had to look (m; -1 = no free place near, back to the last good one). */
	TFunction<void(const TCHAR* Why, const FVector& From, float Away)> OnSetDown;
	bool bReverse = false;
	int32 Gear = 1;                   // -1 = reverse, 1..5
	float SteerDeg = 0.f;             // front wheels, + = right
	float WheelSpin[4] = {};          // rolled angle, rad, for the 3D model
	float WheelDrop[4] = {};          // m below the fully compressed position, 0..Travel
	bool WheelDown[4] = {};           // touches the ground
	float SlipAmount = 0.f;           // 0..1, how hard the tyres slide (sound, dust)
	float Tipped = 0.f;               // s lying on the side or the roof without moving
	float Hanging = 0.f;              // s it leans on something and does not get away although the player gives throttle
	float WaterDepth = 0.f;           // m the wheels are under water
	int32 RescueCount = 0;            // put back by itself (deep water, lying on the roof, hanging on a rock, lost below the world)

	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg) override;
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs) override;
	/** Back on the wheels in the same direction, here or at the nearest free place. */
	void PutUpright();
	float SpeedKmh() const { return float(VelBody.X) * 3.6f; }

	static constexpr float JeepMass = 1500.f;
	static constexpr float WheelR = 0.38f;
	static constexpr float RestHeight = 0.68f;     // centre of gravity above the ground when it stands
	static constexpr float AxleX = 1.22f, TrackY = 0.78f;
	static constexpr float HubTop = 0.10f;         // body z of the hub at full compression
	static constexpr float Travel = 0.31f;         // to full droop
	static constexpr float MaxSteerDeg = 32.f;
	// hanging: put down anew after HangSeconds. Without throttle never: who parked on a slope or looks at the view stays there.
	static constexpr float HangLeanDeg = 40.f;     // leans more than this
	static constexpr float HangSpeed = 0.5f;       // m/s, and is slower than this
	static constexpr float HangSeconds = 4.f;
	static constexpr float HangThrottle = 0.1f;    // forwards or backwards
	static constexpr float HangPause = 1.5f;       // s without throttle after which the player has given up trying
	static constexpr float JamSeconds = 3.f;       // s of throttle forwards and as many backwards without getting JamReach away: wedged between trunks, upright
	static constexpr float JamReach = 1.2f;        // m
	static constexpr float HangWayAhead = 3.5f;    // m in front of the centre that should be free where it is put down

protected:
	virtual void SubStepOnce(float H) override;

private:
	struct FWheel { FVector Grip = FVector(0, 0, 0); float Spin = 0.f, Press = -1.f; };   // Grip: tyre deflection (x along, y across), m; Press: spring travel of the last step, -1 = just set down
	FWheel Wheels[4];
	float BodyIn[14] = {};            // m, how deep the corners of the body were in the ground in the last step
	float Load[4] = {}, LoadShare[4] = { 0.25f, 0.25f, 0.25f, 0.25f };   // N on each wheel, share of the drive force
	FVector DryPos = FVector(0, 0, 0);
	FVector JamAt = FVector(0, 0, 0);
	float JamTried[2] = {};           // s, forwards and backwards
	float DryHeading = 0.f, DeepTime = 0.f, DryTimer = 0.f, SinceThrottle = 100.f;
	float EngineLoad = 0.f, JeepAirTime = 0.f, Sink = 0.f;
	float Swung = 0.f;                // -1..1, how far it slid a moment ago, + = to the right of its nose
	bool bJeepWasDown = true;
	void WheelForce(int32 I, float H, FVector& FWorld, FVector& MBody);
	void BodyForces(float H, FVector& FWorld, FVector& MBody);
	void HitObstacles();
	void KeepOutOfRock();
	void Rescue(float H);
	void SetDown(FVector Near, float HeadingDeg, const TCHAR* Why, bool bDriveOn = false);
	bool WayAhead(float HeadingDeg) const;
	bool FitsHere(bool bOpenSky) const;
	void PlaceOn(const FVector& Ground, float HeadingDeg, float Clear);
	FVector JeepPointVel(const FVector& P) const { return Attitude.RotateVector(VelBody + FVector::CrossProduct(Omega, P)); }
};

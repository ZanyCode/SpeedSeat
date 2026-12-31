#pragma once

#include "WalkModel.h"

/**
 * Radio-controlled buggy, 1:10: 42 cm long, 1.8 kg, four-wheel drive, about 45 km/h. Its own small rigid body on four sprung wheels;
 * it only shares the visible state of the jeep (SteerDeg, WheelSpin, WheelDrop, WheelDown, SlipAmount, WaterDepth, bReverse), so that
 * network, sound and seat treat it like that one.
 *  - the tyres keep most of their grip while they slide, and like a real one it has a gyro on the steering that turns the front wheels
 *    into a slide: drifts are easy to start and to hold;
 *  - the held handbrake locks the rear wheels: turns on the spot;
 *  - in the air it straightens itself, the brake lowers the nose. On its roof it flips back by itself;
 *  - it takes no damage. In deep water it goes back to the last dry place.
 */
class FRcCarModel : public FWalkModel
{
public:
	bool bHandbrake = false;              // held
	/** Put back on its wheels, here. */
	void FlipOver();
	virtual void ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg) override;
	virtual void ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs) override;

	static constexpr float CarMass = 1.8f;
	static constexpr float CarWheelR = 0.045f;
	static constexpr float CarRest = 0.075f;                         // centre of gravity above the ground when it stands
	static constexpr float CarAxleX = 0.150f, CarTrackY = 0.105f;    // half wheelbase, half track
	static constexpr float CarHubTop = 0.005f, CarTravel = 0.040f;   // like FJeepModel::HubTop, Travel
	static constexpr float CarTopSpeed = 13.f, CarTopReverse = 5.f;  // m/s
	static constexpr float CarMaxSteer = 30.f;

protected:
	virtual void SubStepOnce(float H) override;

private:
	struct FTyre { float Press = -1.f, Spin = 0.f, Load = 0.f; };    // Press: spring travel of the last step, -1 = just set down
	FTyre Tyres[4];
	FVector Dry[2];                                                  // the last two dry places, a second apart (on the ground)
	float DryHeadingDeg[2] = {};
	float DryClock = 0.f, WetTime = 0.f, RoofTime = 0.f, AirTime2 = 0.f, SinkSeen = 0.f;
	void Stand(const FVector& OnGround, float HeadingDeg);
	void TyreForce(int32 I, float H, FVector& F, FVector& M);
	void ShellForces(float H, FVector& F, FVector& M);
	void HitThings();
	void ComeBack(float H);
	FVector VelAt(const FVector& P) const { return Attitude.RotateVector(VelBody + FVector::CrossProduct(Omega, P)); }
};

// The campaign puts the player somewhere, in whatever the mission needs. Part of ACessnaPawn.
#include "CessnaPawn.h"
#include "CessnaDamage.h"
#include "ToyRig.h"

void ACessnaPawn::PlaceForCampaign(ECraft What, const FVector& Ned, float HeadingDeg, bool bAir)
{
	StopTour();
	// both small models start from a person who throws them or puts them down
	const bool bModel = What == ECraft::Toy || What == ECraft::RcCar, bFoot = bModel || What == ECraft::Walker;
	SetCraft(bFoot ? ECraft::Walker : What, false);
	LookYaw = LookPitch = 0.f;
	Shifter.Reset();
	AltitudeAglM = 0.f;
	if (bFoot)
	{
		FindLakes();
		FVector Feet = Ned;
		Feet.Z = QueryWalkGround(Ned - FVector(0, 0, 1.0)).GroundDown;      // from a little above: also right inside a tunnel
		StandAt(Feet, HeadingDeg);
		Model.Controls = FFlightControls();
		Input.ResetForRespawn();
		if (What == ECraft::Toy) LaunchToy();
		else if (What == ECraft::RcCar) LaunchCar();
		return;
	}
	if (bAir) Model.ResetAirborne(Ned, HeadingDeg, Model.bJet ? 155.f : 50.f);
	else
	{
		FVector P = Ned;
		P.Z = QueryGround(Ned - FVector(0, 0, 1.0)).GroundDown;
		Model.ResetOnRunway(P, HeadingDeg);
	}
	DamageRig->Repair();
	Toy->Repair();
	Model.Controls = FFlightControls();
	Input.ResetForRespawn();
	if (bAir)
	{
		// as in ResetAirborne: flies on by itself until the player takes over
		Model.Controls.Throttle = Model.bJet ? 0.4f : 0.62f;
		Model.Controls.Trim = Model.bJet ? 0.f : 0.1f;
		if (Model.bJet) Model.bGearDown = false;
		Input.SetKeyThrottle(Model.Controls.Throttle);
	}
	FlapNotch = 0;
	CrashTimer = 0.f;
	WreckVel = FVector::ZeroVector;
	bChaseInit = false;
	PrevVelWorld = Model.VelWorld();
	bFreshStart = false;
	SyncTransform();
}

// The Apache's part of ACessnaPawn: controls, autopilot, camera, gun direction and what other players see of it.
#include "CessnaPawn.h"

#include "Camera/CameraTypes.h"
#include "FlightDayNight.h"
#include "FlightNetState.h"
#include "FortState.h"
#include "HeliRig.h"

/** UE axes, world: where gun, rockets and seeker point. */
FVector ACessnaPawn::HeliAimDir() const
{
	const FVector D = HeliAim.Dir(Model.Attitude);
	return FVector(D.X, D.Y, -D.Z);
}

/** End of the barrel, cm, UE body axes. */
FVector ACessnaPawn::HeliMuzzle() const
{
	float Yaw, Pitch;
	HeliAim.Turret(Model.Attitude, Yaw, Pitch);
	return UHeliRig::Muzzle(Yaw, Pitch);
}

/** Gas = climb, brake = sink, with neither it holds its height. */
void ACessnaPawn::DriveHeli()
{
	Model.Controls.Elevator = Input.Pitch;
	Model.Controls.Aileron = Input.Roll;
	Model.Controls.Rudder = Input.Yaw;
	Model.Controls.Throttle = Input.Throttle > 0.04f ? Input.Throttle : 0.f;      // a pedal that does not come back to zero
	Model.Controls.Brake = FMath::Max(Input.Brake, Input.IsHeld("throttle_down") ? 1.f : 0.f);
	Model.Controls.Trim = 0.f;
}

/** Same route as the others, lower than the Cessna would dare; it goes round and over what is in the way by itself. */
void ACessnaPawn::UpdateHeliAutopilot(const FVector2D& Want, float WantAlt, float Heading)
{
	const float Err = FRotator::NormalizeAxis(FMath::RadiansToDegrees(float(FMath::Atan2(Want.Y, Want.X))) - Heading);
	Model.Controls.Aileron = FMath::Clamp(Err / 35.f, -0.8f, 0.8f);
	const float WantSpeed = FMath::Abs(Err) > 60.f ? 25.f : 48.f;
	Model.Controls.Elevator = FMath::Clamp((float(Model.VelBody.X) - WantSpeed) * 0.05f, -0.8f, 0.6f);
	const float Climb = FMath::Max(WantAlt - 60.f + float(Model.PosNed.Z), 45.f - AltitudeAglM);
	Model.Controls.Throttle = FMath::Clamp(Climb * 0.05f, 0.f, 1.f);
	Model.Controls.Brake = FMath::Clamp(-Climb * 0.03f, 0.f, 0.5f);
	Model.Controls.Rudder = Model.Controls.Trim = 0.f;
}

void ACessnaPawn::AnimateHeli(float Dt)
{
	const bool bEyes = CameraMode == EFlightCamera::Cockpit;
	if (!bRemote) HeliAim.Step(Dt, Model.Attitude, bEyes ? LookYaw : 0.f, bEyes ? -LookPitch : 0.f);
	// the others do not know how many missiles are left: they see all of them
	const UFortState* Fort = bRemote ? nullptr : UFortState::Get(this);
	const bool bCounted = Fort && Fort->Arms.bShown && Fort->Arms.RocketsFull > 0;
	Apache->Animate(Dt, Model, HeliAim, InCockpitView(), AFlightDayNight::NightFactor, bCounted ? Fort->Arms.Missiles : 8);
}

/** Behind and above, so high that the gun sight is free above the rotor; swings round slowly in the hover and stays out of hills and sea. */
void ACessnaPawn::HeliChaseCamera(const FTransform& T, float DeltaTime, FMinimalViewInfo& Out)
{
	const FVector Loc = T.GetLocation(), Fwd = T.GetRotation().GetForwardVector();
	const float Dt = FMath::Min(DeltaTime, 1.f / 30.f);
	const FVector Flat = FVector(Fwd.X, Fwd.Y, 0).GetSafeNormal();
	const FVector Last = -ChaseLoc.GetSafeNormal2D();
	const FVector Behind = Model.bCrashed && bChaseInit && !Last.IsZero() ? Last : Flat;      // a wreck that tumbles does not turn the picture
	const float Aim = FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(-HeliAim.Pitch, 0.f, 30.f)));
	const FVector Want = Behind * -1950.f + FVector(0, 0, 650.f + 1950.f * Aim);
	if (!bChaseInit) { ChaseLoc = Want; bChaseInit = true; }
	ChaseLoc = FMath::VInterpTo(ChaseLoc, Want, Dt, 3.2f);
	Out.Location = Loc + ChaseLoc;
	const float Floor = -QueryGround(UeToNed(Out.Location + FVector(0, 0, 400.f))).GroundDown * 100.f + 150.f;
	Out.Location.Z = FMath::Max(Out.Location.Z, double(Floor));
	// looks over it to where the gun points: the helicopter stays in the lower third, the aim above its radar
	Out.Rotation = (Loc + Behind * 900.f - Out.Location).Rotation();
	Out.Rotation.Pitch = -4.f - 0.75f * FMath::RadiansToDegrees(FMath::Atan(FMath::Max(0.f, float(ChaseLoc.Z) - 650.f) / 1950.f));
	Out.FOV = 70.f;
}

/** The fields of the jeep carry what only the Apache has: the packet stays as long as it is. */
void ACessnaPawn::FillHeliState(FNetState& S) const
{
	S.Steer = HeliAim.Yaw;
	S.Slip = HeliAim.Pitch;
	S.Water = Model.bTailLost ? 1.f : 0.f;
	S.WheelDrop[0] = Model.DiscPitch;
	S.WheelDrop[1] = Model.DiscRoll;
	S.WheelDrop[2] = Model.Coning;
	S.WheelDrop[3] = Model.Torque;
}

void ACessnaPawn::ShowHeliState(const FNetState& S)
{
	HeliAim.Yaw = FMath::Clamp(S.Steer, -90.f, 90.f);
	HeliAim.Pitch = FMath::Clamp(S.Slip, -90.f, 90.f);
	Model.bTailLost = S.Water > 0.5f;
	Model.DiscPitch = FMath::Clamp(S.WheelDrop[0], -0.6f, 0.6f);
	Model.DiscRoll = FMath::Clamp(S.WheelDrop[1], -0.6f, 0.6f);
	Model.Coning = FMath::Clamp(S.WheelDrop[2], 0.f, 1.5f);
	Model.Torque = FMath::Clamp(S.WheelDrop[3], 0.f, 1.2f);
	Model.RotorSpeed = FMath::Clamp(S.Rpm * 0.01f, 0.f, 1.2f);
	Model.WaterDepth = Model.SlipAmount = 0.f;
}

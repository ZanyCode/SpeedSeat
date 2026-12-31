// Pictures of vehicles that stand or drive (-shotlist, Tools/shots/review/10_jeep.txt and 10b_modelplane.txt).
// Words in the name of a picture:
//   _rel     the camera's three numbers are metres in front of, right of and above the vehicle, its yaw counts from the heading
//   _course  drives round the jeep's course, _go straight ahead, for the seconds given as "plane pitch"; always the same way,
//            whatever the frame rate
//   _wood    the place's north and east are metres ahead and right of the model plane's start at the edge of a wood, height above ground
//   _stand   on the ground, engine off
#include "CessnaPawn.h"
#include "Camera/CameraTypes.h"

namespace
{
	constexpr float DriveStep = 1.f / 60.f;
	bool Has(const FString& Name, const TCHAR* Word) { return Name.Contains(Word); }
}

float ACessnaPawn::ShotDriveTime(const FShot& S) const
{
	return Model.IsDriven() && S.bPlane && (Has(S.Name, TEXT("_course")) || Has(S.Name, TEXT("_go"))) ? S.PlanePitch : 0.f;
}

void ACessnaPawn::PlaceShotVehicle(const FShot& S)
{
	ShotDriven = 0;
	ApTime = 0.f;
	if (!S.bPlane || !(Model.IsToy() || Model.IsDriven())) return;
	FVector At = S.PlaneNed;
	float Heading = S.PlaneHeading;
	if (Has(S.Name, TEXT("_wood")))
	{
		FindToyStart();
		const float A = FMath::DegreesToRadians(ToyStartHeading);
		At = ToyStart + FVector(FMath::Cos(A) * S.PlaneNed.X - FMath::Sin(A) * S.PlaneNed.Y, FMath::Sin(A) * S.PlaneNed.X + FMath::Cos(A) * S.PlaneNed.Y, 0.f);
		At.Z = QueryGround(At - FVector(0, 0, 1.0)).GroundDown + S.PlaneNed.Z;
		Heading += ToyStartHeading;
		UE_LOG(LogTemp, Display, TEXT("Shot %s: model at %.1f %.1f %.1f heading %.0f"), *S.Name, At.X, At.Y, -At.Z, Heading);
	}
	if (Model.IsDriven() || Has(S.Name, TEXT("_stand")))
	{
		At.Z = QueryGround(FVector(At.X, At.Y, Model.IsJeep() || (Model.IsRcCar() && !Has(S.Name, TEXT("_wood"))) ? -500.0 : At.Z - 0.3)).GroundDown;
		Model.ResetOnRunway(At, Heading);
		Shifter.Reset();
		if (Model.IsToy()) Model.EngineRpm = Model.AirspeedMs = 0.f;
		return;
	}
	Model.ResetAirborne(At, Heading, 8.f);
	Model.Attitude = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(Heading)) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(S.PlanePitch)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(S.PlaneBank));
	Model.EngineRpm = 9000.f;
	Model.Controls.Aileron = FMath::Clamp(S.PlaneBank / 40.f, -1.f, 1.f);
}

void ACessnaPawn::RunShotVehicle(const FShot& S, float ToPicture)
{
	if (S.bPlane) UpdateGrass(nullptr);        // the clearing and the pressed grass go to where the vehicle has been put
	if (!Model.IsDriven() || !S.bPlane) return;
	const float Drive = ShotDriveTime(S);
	const int32 Want = FMath::RoundToInt32(Drive / DriveStep) - FMath::Max(FMath::FloorToInt32(ToPicture / DriveStep), 0);
	// before the drive the jeep settles on its springs
	const int32 First = ShotDriven == 0 ? 60 : 0;
	for (int32 i = 0; i < First; ++i)
	{
		Model.Controls = FFlightControls();
		Model.Controls.Brake = 1.f;
		Model.Step(DriveStep);
		ShotDriven = -1;
	}
	for (int32 Done = FMath::Max(ShotDriven, 0); Done < Want; ++Done)
	{
		if (Has(S.Name, TEXT("_course"))) UpdateJeepAutopilot(DriveStep);
		else
		{
			Model.Controls.Aileron = 0.12f * FMath::Sin(Done * DriveStep * 1.3f);
			Model.Controls.Brake = 0.f;
			Model.Controls.Throttle = Model.SpeedKmh() > (Model.IsRcCar() ? 22.f : 32.f) ? 0.f : 0.7f;
		}
		Model.Step(DriveStep);
		ShotDriven = Done + 1;
		// the dust and the tracks see every step, not only the ones that are drawn
		SyncTransform(false);
		AnimateParts(DriveStep);
	}
	SyncTransform(false);
}

bool ACessnaPawn::ShotCamera(FMinimalViewInfo& Out) const
{
	if (!Shots.IsValidIndex(ShotIndex) || !Has(Shots[ShotIndex].Name, TEXT("_rel"))) return false;
	const FShot& S = Shots[ShotIndex];
	const FRotator Heading(0.f, GetActorRotation().Yaw, 0.f);
	Out.Location = GetActorLocation() + Heading.RotateVector(S.CamUe);
	Out.Rotation = FRotator(S.CamRot.Pitch, Heading.Yaw + S.CamRot.Yaw, 0.f);
	Out.FOV = S.Fov;
	Out.PerspectiveNearClipPlane = Model.IsModel() ? 1.f : 5.f;
	return true;
}

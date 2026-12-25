// Test drive without a player: SpeedSeatFlight -game -aircraft=jeep -nomenu -jeepcheck -telemetryport=20999
#include "CessnaPawn.h"
#include "Engine/World.h"
#include "HAL/PlatformMisc.h"
#include "JeepCourseShape.h"
#include "Misc/Paths.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"

void ACessnaPawn::UpdateJeepCheck(float Dt)
{
	// Steps: 0 a lap by the autopilot, 1 steer right, 2 steer left, 3 upside down, 4 put upright, 5.. drives across the island, then straight up steep hills.
	static const FVector2D Places[] = { { 600, -1300 }, { 300, -1900 }, { 1100, -1640 }, { 150, -300 }, { -600, 300 }, { 1200, 400 }, { -1200, -600 }, { 1500, -900 } };
	static const float Seconds[] = { 95.f, 5.f, 5.f, 4.f, 4.f };
	// foot of the hill, north and east, and the heading straight up: 50 m at 32 deg on average, up to 43 deg, no forest
	static const FVector Hills[] = { { -2310, 1600, 345 }, { -2290, 1780, 345 }, { -190, 560, 330 }, { -280, 650, 30 } };
	constexpr int32 First = 5, FirstHill = First + UE_ARRAY_COUNT(Places);
	const int32 Last = FirstHill + UE_ARRAY_COUNT(Hills);
	static float StartHeading = 0.f, MaxTilt = 0.f, MaxAgl = 0.f, MinAgl = 0.f, Path = 0.f;
	static int32 Rescues = 0;
	auto Shot = [this](const TCHAR* Name)
	{
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), Name), false, false);
	};
	float Roll, Pitch, Heading;
	Model.GetEulerDeg(Roll, Pitch, Heading);

	if (CheckStep < 0)
	{
		CheckTime += Dt;
#if WITH_EDITOR
		if (GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0) CheckTime = 0.f;
#endif
		if (CheckTime < 5.f) return;
		CheckStep = 0;
		CheckTime = 0.f;
		CameraMode = EFlightCamera::Chase;
	}
	else
	{
		const float Before = CheckTime;
		CheckTime += Dt;
		const float Limit = CheckStep < First ? Seconds[CheckStep] : CheckStep < FirstHill ? 25.f : 12.f;
		const float Up = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(-float(Model.Attitude.RotateVector(FVector(0, 0, -1)).Z), -1.f, 1.f)));
		MaxTilt = FMath::Max(MaxTilt, Up);
		MaxAgl = FMath::Max(MaxAgl, AltitudeAglM);
		MinAgl = FMath::Min(MinAgl, AltitudeAglM);
		Path += float(Model.VelBody.Size()) * Dt;
		auto Passed = [&](float T) { return Before < T && CheckTime >= T; };
		if (CheckStep == 0)
		{
			for (int32 i = 0; i < 6; ++i) if (Passed(4.f + i * 9.f)) Shot(*FString::Printf(TEXT("jeep_course_%d.png"), i));
			if (Passed(60.f)) CameraMode = EFlightCamera::Cockpit;
			if (Passed(64.f)) Shot(TEXT("jeep_cockpit.png"));
			if (Passed(66.f)) CameraMode = EFlightCamera::Chase;
		}
		if (CheckStep >= First && CheckStep < FirstHill && Passed(12.f)) Shot(*FString::Printf(TEXT("jeep_place_%d.png"), CheckStep - First));
		if (CheckStep >= FirstHill && Passed(4.f)) Shot(*FString::Printf(TEXT("jeep_hill_%d.png"), CheckStep - FirstHill));
		if (CheckTime >= Limit)
		{
			UE_LOG(LogTemp, Display, TEXT("JeepCheck: step %d heading %+.0f, %.0f m driven, now %.0f km/h roll %.0f pitch %.0f, tilt up to %.0f, above ground %.2f to %.2f m, rescues %d, at %.0f %.0f %.1f"), CheckStep,
				FMath::UnwindDegrees(Heading - StartHeading), Path, Model.SpeedKmh(), Roll, Pitch, MaxTilt, MinAgl, MaxAgl, Model.RescueCount - Rescues, Model.PosNed.X, Model.PosNed.Y, -Model.PosNed.Z);
			++CheckStep;
			CheckTime = 0.f;
			if (CheckStep >= Last)
			{
				UE_LOG(LogTemp, Display, TEXT("JeepCheck: finished"));
				FPlatformMisc::RequestExit(false);
				bJeepCheck = false;
				return;
			}
		}
	}

	if (CheckTime == 0.f)
	{
		if (CheckStep <= 3) ResetToRunway();
		if (CheckStep == 3)
		{
			Model.PosNed.Z -= 1.5;
			Model.Attitude = Model.Attitude * FQuat(FVector(1, 0, 0), PI);
		}
		if (CheckStep == 4) Model.PutUpright();
		if (CheckStep >= First)
		{
			const bool bHill = CheckStep >= FirstHill;
			const FVector2D P = bHill ? FVector2D(Hills[CheckStep - FirstHill].X, Hills[CheckStep - FirstHill].Y) : Places[CheckStep - First];
			FVector Ned(P.X, P.Y, -500.0);
			const FGroundSample G = QueryGround(Ned);
			Ned.Z = G.GroundDown;
			UE_LOG(LogTemp, Display, TEXT("JeepCheck: place %.0f %.0f ground %.1f m water %d"), P.X, P.Y, -G.GroundDown, G.bWater ? 1 : 0);
			Model.ResetOnRunway(Ned, bHill ? float(Hills[CheckStep - FirstHill].Z) : CheckStep * 77.f);
			Shifter.Reset();
			bChaseInit = false;
		}
		Model.GetEulerDeg(Roll, Pitch, Heading);
		StartHeading = Heading;
		MaxTilt = MaxAgl = MinAgl = Path = 0.f;
		Rescues = Model.RescueCount;
	}
	if (CheckStep == 0) { UpdateJeepAutopilot(Dt); return; }
	// from here on the same way as a player: what the wheel and the pedals deliver goes through DriveJeep
	const bool bDrive = CheckStep != 3 && CheckStep != 4;
	const bool bUp = CheckStep >= FirstHill;
	Input.Throttle = bUp ? 1.f : !bDrive || Model.SpeedKmh() > 45.f ? 0.f : 0.6f;
	Input.Brake = Input.BrakeLeft = Input.BrakeRight = 0.f;
	Input.Roll = CheckStep == 1 ? 0.4f : CheckStep == 2 ? -0.4f : bDrive && !bUp ? 0.35f * FMath::Sin(CheckTime * 0.9f) : 0.f;
	DriveJeep(Dt);
}

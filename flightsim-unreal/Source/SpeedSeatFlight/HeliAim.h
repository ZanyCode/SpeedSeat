#pragma once

#include "FlightModel.h"

/** Where the Apache shoots: the gunner keeps the gun level while the nose goes up and down, and it follows the pilot's eyes. Engine-free. */
struct FHeliAim
{
	static constexpr float DownDeg = 7.f;                       // he looks a little down, over the nose
	static constexpr float MostDown = -42.f, MostUp = 12.f;     // degrees against the horizon without looking round
	static constexpr float SideDeg = 85.f;
	static constexpr float SlewDeg = 110.f;                     // per s

	float Yaw = 0.f, Pitch = -DownDeg;      // degrees, heading against the nose and height against the horizon

	/** Look*: the eyes against the fuselage, degrees (right and up = +), 0 in the outside views. */
	void Step(float Dt, const FQuat& Attitude, float LookYaw, float LookPitch)
	{
		const FVector F = Attitude.RotateVector(FVector(1, 0, 0));
		const float Nose = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(float(-F.Z), -1.f, 1.f)));
		const float WantYaw = FMath::Clamp(LookYaw, -SideDeg, SideDeg);
		// looked round: where he looks. Straight ahead the nose counts only half, so that flying fast does not mean shooting at the own feet
		const float Round = FMath::Clamp(FMath::Max(FMath::Abs(LookYaw), FMath::Abs(LookPitch)) / 15.f, 0.f, 1.f);
		const float WantPitch = FMath::Clamp(Nose * FMath::Lerp(0.5f, 1.f, Round) * FMath::Cos(FMath::DegreesToRadians(WantYaw)) - DownDeg + LookPitch, MostDown, MostUp);
		const float Most = SlewDeg * Dt;
		Yaw += FMath::Clamp(WantYaw - Yaw, -Most, Most);
		Pitch += FMath::Clamp(WantPitch - Pitch, -Most, Most);
	}

	/** NED, length 1. */
	FVector Dir(const FQuat& Attitude) const
	{
		const FVector F = Attitude.RotateVector(FVector(1, 0, 0));
		const float H = FMath::Atan2(float(F.Y), float(F.X)) + FMath::DegreesToRadians(Yaw), P = FMath::DegreesToRadians(Pitch);
		return FVector(FMath::Cos(P) * FMath::Cos(H), FMath::Cos(P) * FMath::Sin(H), -FMath::Sin(P));
	}

	/** The same in the body axes (NED) as yaw and pitch of the turret, degrees. */
	void Turret(const FQuat& Attitude, float& OutYaw, float& OutPitch) const
	{
		const FVector B = Attitude.UnrotateVector(Dir(Attitude));
		OutYaw = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(float(B.Y), float(B.X))), -100.f, 100.f);
		OutPitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(float(-B.Z), FMath::Sqrt(float(B.X * B.X + B.Y * B.Y)))), -60.f, 12.f);
	}
};

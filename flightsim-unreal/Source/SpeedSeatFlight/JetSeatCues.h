#pragma once

#include "JetModel.h"

/**
 * Seat cues for the jet, in the same units as FSpeedSeatTelemetry's (x = lateral, y = longitudinal, F1 g-forces before
 * the backend's multipliers 0.34 / 0.07). A real seat with motors hangs on this: whatever the jet does (rolls, 8 g, loops, a
 * hard landing), the output never leaves +-MaxLat / +-MaxLong and never changes faster than RateLat / RateLong.
 *  - acceleration (afterburner, brakes) and pitch tilt the seat, pitch only up to ~20 deg so loops don't swing it over;
 *  - bank tilts it sideways, but fades out while the jet rolls fast: no left-right swinging in a barrel roll;
 *  - pulling g presses the seat back a little.
 */
struct FJetSeatCues
{
	static constexpr float MaxLat = 1.4f, MaxLong = 7.f;      // backend: 0.48 / 0.49 of full tilt at the default multipliers
	static constexpr float RateLat = 2.2f, RateLong = 10.f;   // per second
	FVector2D Out = FVector2D(0, 0);
	float RollFade = 1.f;

	void Reset() { Out = FVector2D(0, 0); RollFade = 1.f; }

	static float Soft(float X, float Max)
	{
		// straight up to half the limit, then bends towards it
		const float A = FMath::Abs(X), H = 0.5f * Max;
		return A <= H ? X : FMath::Sign(X) * (H + H * (1.f - FMath::Exp(-(A - H) / H)));
	}

	/** For the damaged Cessna: a tumbling wreck swings the seat no further and no faster than the jet may. */
	static FVector2D Bounded(float Dt, const FVector2D& Before, const FVector2D& Target)
	{
		return FVector2D(Before.X + FMath::Clamp(Soft(float(Target.X), MaxLat) - float(Before.X), -RateLat * Dt, RateLat * Dt),
			Before.Y + FMath::Clamp(Soft(float(Target.Y), MaxLong) - float(Before.Y), -RateLong * Dt, RateLong * Dt));
	}

	/** Force: filtered specific force in g (body NED). Bump: touchdown jolt. */
	FVector2D Update(float Dt, const FJetModel& M, const FVector& Force, float Bump, float Strength)
	{
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		const float RollRate = FMath::Abs(FMath::RadiansToDegrees(float(M.Omega.X)));
		const float Want = 1.f - FMath::SmoothStep(35.f, 100.f, RollRate);
		RollFade += (Want - RollFade) * FMath::Clamp(Dt * (Want < RollFade ? 6.f : 1.5f), 0.f, 1.f);
		const float Upright = FMath::Clamp(FMath::Cos(FMath::DegreesToRadians(Roll)) * 2.f, 0.f, 1.f);   // upside down: neutral
		const float Pull = FMath::Clamp(float(-Force.Z) - 1.f, -2.f, 7.f);
		const float Long = float(Force.X) * 4.f + FMath::Sin(FMath::DegreesToRadians(FMath::Clamp(Pitch, -20.f, 20.f))) * 12.f * Upright + Pull * 0.45f - Bump;
		const float Lat = -float(Force.Y) * 2.f * (0.3f + 0.7f * RollFade) + FMath::Sin(FMath::DegreesToRadians(Roll)) * 1.3f * Upright * RollFade;
		const float K = FMath::Clamp(Strength, 0.f, 1.f);         // the menu can only make it weaker than this, not stronger
		const float TLat = Soft(Lat, MaxLat) * K, TLong = Soft(Long, MaxLong) * K;
		Out.X += FMath::Clamp(TLat - float(Out.X), -RateLat * Dt, RateLat * Dt);
		Out.Y += FMath::Clamp(TLong - float(Out.Y), -RateLong * Dt, RateLong * Dt);
		return Out;
	}
};

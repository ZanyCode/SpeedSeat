#pragma once

#include "FlightModel.h"

/** How strongly attitude and felt acceleration move the seat ([telemetry] in settings.ini), the same for both aircraft. */
struct FSeatGains
{
	float Pitch = 25.f, Roll = 3.f, Longitudinal = 5.f, Lateral = 3.f;
};

/**
 * Seat cues in the units of FSpeedSeatTelemetry (x = lateral, y = longitudinal, F1 g-forces before the backend's
 * multipliers 0.34 / 0.07, where 1 is full tilt).
 * The Eurofighter moves the seat like the Cessna (Henry 2026-12-25: "genauso wie bei der Cessna"): Attitude() is the one
 * formula for both, bank left = seat left, nose up = seat back. The jet rolls much faster and flies loops, so its cues
 * also pass Limited(): full tilt is allowed, but no jumps.
 */
struct FJetSeatCues
{
	// the jet: beyond full tilt at the default multipliers (2.9 / 14.3), full tilt from level takes 0.5 s / 0.6 s
	static constexpr float JetMaxLat = 4.5f, JetMaxLong = 15.f;
	static constexpr float JetRateLat = 6.f, JetRateLong = 25.f;   // per second
	// the damaged Cessna: half tilt at most and slow
	static constexpr float MaxLat = 1.4f, MaxLong = 7.f;
	static constexpr float RateLat = 2.2f, RateLong = 10.f;

	/** Force: filtered specific force in g (body NED). bAerobatic: straight up and down the bank angle flips from one side
	 *  to the other, so the bank counts less the steeper the nose points; in level flight there is no difference. */
	static FVector2D Attitude(const FFlightModel& M, const FVector& Force, const FSeatGains& G, bool bAerobatic)
	{
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		const float Level = bAerobatic ? FMath::Cos(FMath::DegreesToRadians(Pitch)) : 1.f;
		// lateral with the F1 sign convention (as the Godot version since 2026-11-29), so the backend's side-tilt
		// setting that is right for F1 ("Reverse") is right here too
		return FVector2D(-float(Force.Y) * G.Lateral + FMath::Sin(FMath::DegreesToRadians(Roll)) * G.Roll * Level,
			float(Force.X) * G.Longitudinal + FMath::Sin(FMath::DegreesToRadians(Pitch)) * G.Pitch);
	}

	/** The model plane leans the seat this much further to the side (Henry 2026-12-26: "ungefähr 50% mehr Ausschlag"). Its
	 *  largest bank of 45 degrees was 79 % of full tilt at the default multiplier; now full tilt is reached at about 37 degrees. */
	static constexpr float ToySide = 1.5f;

	/**
	 * For cars, something else than for aircraft (Henry 2026-12-25): an aircraft's seat shows its position, a car's seat the
	 * forces. Right-hand curve = pushed to the left = seat left; gas = seat back; brakes = seat forward. Nothing is added
	 * from the attitude: the felt force contains gravity, so a jeep that stands leaning to the left tilts the seat left,
	 * and a banked curve taken at the right speed leaves it level.
	 * Full tilt (2.9 / 14.3) at 0.8 g sideways and 1.1 g along, with the default gains.
	 */
	static constexpr float CarSide = 1.2f, CarAlong = 2.6f;
	static FVector2D Car(const FVector& Force, const FSeatGains& G)
	{
		return FVector2D(-float(Force.Y) * G.Lateral * CarSide, float(Force.X) * G.Longitudinal * CarAlong);
	}

	/** For the jet: follows the target within the jet's size and speed limits. */
	static FVector2D Limited(float Dt, const FVector2D& Before, const FVector2D& Target)
	{
		const float X = FMath::Clamp(float(Target.X), -JetMaxLat, JetMaxLat), Y = FMath::Clamp(float(Target.Y), -JetMaxLong, JetMaxLong);
		return FVector2D(Before.X + FMath::Clamp(X - float(Before.X), -JetRateLat * Dt, JetRateLat * Dt),
			Before.Y + FMath::Clamp(Y - float(Before.Y), -JetRateLong * Dt, JetRateLong * Dt));
	}

	static float Soft(float X, float Max)
	{
		// straight up to half the limit, then bends towards it
		const float A = FMath::Abs(X), H = 0.5f * Max;
		return A <= H ? X : FMath::Sign(X) * (H + H * (1.f - FMath::Exp(-(A - H) / H)));
	}

	/** For the damaged Cessna: a tumbling wreck swings the seat only half way and slowly. */
	static FVector2D Bounded(float Dt, const FVector2D& Before, const FVector2D& Target)
	{
		return FVector2D(Before.X + FMath::Clamp(Soft(float(Target.X), MaxLat) - float(Before.X), -RateLat * Dt, RateLat * Dt),
			Before.Y + FMath::Clamp(Soft(float(Target.Y), MaxLong) - float(Before.Y), -RateLong * Dt, RateLong * Dt));
	}
};

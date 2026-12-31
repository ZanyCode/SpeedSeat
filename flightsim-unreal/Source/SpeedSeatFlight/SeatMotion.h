#pragma once

#include "JetModel.h"
#include "JetSeatCues.h"

/**
 * From the motion of whatever is flown or driven to the two seat cues of a frame (x = lateral, y = longitudinal, F1 g-forces before
 * the backend's multipliers). Engine-free, so that every change-over (start, pause, reset, another vehicle, touchdown, crash) is
 * tested without a renderer (PhysicsScenarios.h); FSpeedSeatTelemetry adds the packet and the network.
 */
class FSeatMotion
{
public:
	bool bEnabled = true;
	float PitchGain = 25.f;
	float RollGain = 3.f;
	float LongitudinalForceGain = 5.f;
	float LateralForceGain = 3.f;
	float PitchSign = 1.f;
	/** Extra cues (0 = off): touchdown bump per m/s sink rate, stall buffet amplitude. */
	float TouchdownGain = 1.0f;   // backend scales the front cue by 0.07: 3 m/s -> ~20 % pitch pulse
	float BuffetGain = 0.6f;
	float RollSign = 1.f;
	/** Overall seat motion in the pause menu (0..1.5, 1 = as configured): scales every cue (critic R23: no setting in the game). */
	float Strength = 1.f;
	/** Set while the Eurofighter is flown: the same cues as in the Cessna, but without jumps (FJetSeatCues::Limited). */
	const FJetModel* Jet = nullptr;
	/** Set while the jeep is driven: the seat shows the forces, not the position. No jumps either. */
	bool bJeep = false;
	/** Set while the model plane is flown: leans further to the side (FJetSeatCues::ToySide). */
	bool bToy = false;

	float LastLateral = 0.f;
	float LastLongitudinal = 0.f;

	static constexpr float FadeTime = 1.f;
	/** A touchdown bump builds up at this rate (cue units per s): 40 ms for a firm landing instead of one single packet. */
	static constexpr float BumpRise = 60.f;
	/** Undamaged Cessna: only a hard touchdown reaches this (full tilt from level in 0.25 s / 0.2 s); the others have lower limits. */
	static constexpr float SafeRateLat = 12.f, SafeRateLong = 70.f;

	/** The next frame starts at neutral and fades in: after a pause (the seat went to the middle meanwhile) and at the start. */
	void StartFromNeutral() { bFromNeutral = true; }
	/** Fades from where the seat is now to the new motion: after a pause too short for the seat to go to the middle. */
	void FadeAgain() { From = Out; Fade = 0.f; }

	/** One frame. bLive = false: fade to neutral (crashed, on foot). PosUe in cm. False = nothing to send (switched off). */
	bool Advance(float Dt, const FFlightModel& Model, bool bLive, const FVector& PosUe)
	{
		if (bFromNeutral)
		{
			bFromNeutral = false;
			From = Out = FVector2D(0, 0);
			Fade = 0.f;
			bLiveState = bLive;
		}
		if (!bEnabled)
		{
			// "Sitz: aus" fades the seat to neutral over the fade time, then stops sending (P3)
			if (OffTime > FadeTime + 0.2f) return false;
			OffTime += Dt;
			bLive = false;
		}
		else if (OffTime > 0.f)
		{
			// switched on again: start the filters fresh and fade in
			OffTime = 0.f;
			Lp1 = Lp2 = FVector(0, 0, -1);
			From = FVector2D(0, 0);
			Fade = 0.f;
			bLiveState = !bLive;
		}
		// filter the felt acceleration (Godot: 2 x 10 Hz)
		const float Alpha = Dt / (Dt + 1.f / (2.f * PI * 10.f));
		Lp1 += (FSeatLimit::Force(Model.SpecificForceAvg) - Lp1) * Alpha;
		Lp2 += (Lp1 - Lp2) * Alpha;
		if (Model.TouchdownCount != LastTouchdowns)
		{
			LastTouchdowns = Model.TouchdownCount;
			BumpGoal = FMath::Max(BumpGoal, TouchdownGain * FSeatLimit::Sink(Model.LastTouchdownSink));
		}
		if (Model.ImpactCount != LastImpacts)
		{
			// hitting something: the same jolt as a hard landing, never more
			LastImpacts = Model.ImpactCount;
			BumpGoal = FMath::Max(BumpGoal, TouchdownGain * FSeatLimit::Sink(Model.LastImpactSpeed));
			HitTime = 2.f;
		}
		// from the first damage until the seat has faded in again after the reset
		BoundedTime = !Jet && Model.Damage.Any() ? 2.f : FMath::Max(BoundedTime - Dt, 0.f);
		HitTime = FMath::Max(HitTime - Dt, 0.f);
		if (BumpGoal > Bump) Bump = FMath::Min(Bump + BumpRise * Dt, BumpGoal);
		else { Bump *= FMath::Exp(-6.f * Dt); BumpGoal = 0.f; }
		BuffetPhase += Dt * 2.f * PI * 8.f;
		// a reset or another vehicle: further than it can have moved (50 m used to count, so a reset beside the start did not),
		// or something else is steered now
		const float SpeedNow = float(Model.VelBody.Size());
		const int32 KindNow = (Jet ? 1 : 0) | (bJeep ? 2 : 0) | (bToy ? 4 : 0);
		const bool bJumped = !bHavePos || KindNow != Kind || (PosUe - LastPos).Size() > 300.f + 200.f * FMath::Max(Speed, SpeedNow) * Dt;
		LastPos = PosUe;
		Speed = SpeedNow;
		Kind = KindNow;
		bHavePos = true;
		if (bJumped || bLive != bLiveState)
		{
			From = Out;
			Fade = 0.f;
			bLiveState = bLive;
		}
		Fade = FMath::Min(Fade + Dt / FadeTime, 1.f);

		FVector2D Target(0, 0);
		if (bLiveState) Target = LiveCues(Model);
		const FVector2D Before = Out;
		const float T = FMath::SmoothStep(0.f, 1.f, Fade);
		Out = FVector2D(FMath::Lerp(float(From.X), float(Target.X), T), FMath::Lerp(float(From.Y), float(Target.Y), T));
		if (BoundedTime > 0.f && !Jet) Out = FJetSeatCues::Bounded(Dt, Before, Out);
		if (HitTime > 0.f)
		{
			// a hit without damage (a rocket of the arcade fight): slower, but as far as ever, so that nothing jumps when the time is over
			Out.X = Before.X + FMath::Clamp(float(Out.X - Before.X), -FJetSeatCues::JetRateLat * Dt, FJetSeatCues::JetRateLat * Dt);
			Out.Y = Before.Y + FMath::Clamp(float(Out.Y - Before.Y), -FJetSeatCues::JetRateLong * Dt, FJetSeatCues::JetRateLong * Dt);
		}
		if (Jet || bJeep) Out = FJetSeatCues::Limited(Dt, Before, Out);   // also while fading and after changing from the Cessna
		Out.X = Before.X + FMath::Clamp(float(Out.X - Before.X), -SafeRateLat * Dt, SafeRateLat * Dt);
		Out.Y = Before.Y + FMath::Clamp(float(Out.Y - Before.Y), -SafeRateLong * Dt, SafeRateLong * Dt);
		LastLateral = float(Out.X);
		LastLongitudinal = float(Out.Y);
		return true;
	}

	FVector2D Cues() const { return Out; }

private:
	float Fade = 1.f;
	FVector2D From = FVector2D(0, 0);
	FVector2D Out = FVector2D(0, 0);
	bool bLiveState = true, bFromNeutral = false, bHavePos = false;
	FVector LastPos = FVector(0, 0, 0);
	// 2-pole 10 Hz low-pass on the specific force (sub-step average in, no aliasing of gear springs)
	FVector Lp1 = FVector(0, 0, -1), Lp2 = FVector(0, 0, -1);
	int32 LastTouchdowns = 0;
	int32 LastImpacts = 0;
	float BoundedTime = 0.f;      // s left with the limits of the damaged aircraft
	float HitTime = 0.f;          // s left with slower movements after hitting something
	float Bump = 0.f, BumpGoal = 0.f;
	float Speed = 0.f;            // m/s in the last frame
	int32 Kind = 0;               // what was steered in the last frame
	float BuffetPhase = 0.f;
	float OffTime = 0.f;          // seconds since "Sitz: aus": fade to neutral first, then stop

	FVector2D LiveCues(const FFlightModel& M) const
	{
		// Lp2: filtered specific force, g, body NED (x fwd, y right, z down)
		const FSeatGains Gains = { PitchGain, RollGain, LongitudinalForceGain, LateralForceGain };
		const FVector2D Flight = bJeep ? FJetSeatCues::Car(Lp2, Gains) : FJetSeatCues::Attitude(M, Lp2, Gains, Jet != nullptr);
		const float Longitudinal = float(Flight.Y) * PitchSign, Lateral = float(Flight.X) * RollSign * (bToy ? FJetSeatCues::ToySide : 1.f);
		// touchdown bump (nose-down jolt) and stall buffet on top
		const float Buffet = M.StallWarning > 0.3f && !M.bOnGround ? BuffetGain * M.StallWarning * FMath::Sin(BuffetPhase) : 0.f;
		return FVector2D(Lateral + Buffet * 0.7f, Longitudinal - Bump + Buffet) * Strength;
	}
};

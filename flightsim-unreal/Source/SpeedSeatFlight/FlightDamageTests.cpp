// Collisions and damage of the Cessna, without a level: synthetic ground, trunk and wall.

#include "Misc/AutomationTest.h"
#include "FlightModel.h"
#include "JetSeatCues.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	constexpr float Dt = 1.f / 60.f;

	void Setup(FFlightModel& M, float HeightM, float SpeedMs, bool bWater = false)
	{
		M.WindNed = FVector::ZeroVector;
		M.GustStrength = 0.f;
		M.GroundQuery = [bWater](const FVector&) { FGroundSample S; S.bRunway = !bWater; S.bWater = bWater; return S; };
		M.ResetAirborne(FVector(0, 0, -HeightM), 0.f, SpeedMs);
		M.Controls = FFlightControls();
		M.Controls.Throttle = 0.65f;
		M.Controls.Trim = 0.1f;
	}

	/** Upright trunk (or a round tower) at X, Y. */
	void Trunk(FFlightModel& M, float X, float Y, float R, float MaxImpulse)
	{
		M.bObstaclesNear = true;
		M.ObstacleQuery = [=](const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit)
		{
			FVector P, Q;
			FMath::SegmentDistToSegmentSafe(A, B, FVector(X, Y, 0), FVector(X, Y, -200), P, Q);
			const FVector D = P - Q;
			if (D.Size() > R + Radius) return false;
			Hit.Point = P;
			Hit.Normal = D.GetSafeNormal();
			Hit.MaxImpulse = MaxImpulse;
			Hit.Id = 1;
			return true;
		};
	}

	struct FWatch { float MaxG = 0.f, MaxOmega = 0.f, Lowest = -1e9f; bool bFinite = true; };
	FWatch Run(FFlightModel& M, float Seconds, TFunctionRef<void()> Per)
	{
		FWatch W;
		for (float T = 0.f; T < Seconds; T += Dt)
		{
			Per();
			M.Step(Dt);
			W.MaxG = FMath::Max(W.MaxG, float(FSeatLimit::Force(M.SpecificForceAvg).Size()));
			W.MaxOmega = FMath::Max(W.MaxOmega, float(M.Omega.Size()));
			W.Lowest = FMath::Max(W.Lowest, float(M.PosNed.Z));
			W.bFinite &= !M.PosNed.ContainsNaN() && !M.VelBody.ContainsNaN() && !M.Omega.ContainsNaN() && !M.Attitude.ContainsNaN();
		}
		return W;
	}

	FString Broken(const FFlightModel& M)
	{
		static const TCHAR* Names[] = { TEXT("nose gear"), TEXT("left gear"), TEXT("right gear"), TEXT("propeller"), TEXT("engine"), TEXT("fuselage"), TEXT("left tip"), TEXT("right tip"),
			TEXT("left outer"), TEXT("right outer"), TEXT("left wing"), TEXT("right wing"), TEXT("left stab"), TEXT("right stab"), TEXT("fin") };
		FString S;
		for (int32 i = 0; i < int32(EAirPart::Count); ++i)
		{
			if (M.Damage.Lost[i]) S += FString::Printf(TEXT(" %s LOST"), Names[i]);
			else if (M.Damage.Level[i] > 0.f) S += FString::Printf(TEXT(" %s %.2f"), Names[i], M.Damage.Level[i]);
		}
		return S;
	}
	void Log(const FString& S) { UE_LOG(LogTemp, Display, TEXT("MEASURE damage: %s"), *S); }
}

#define DAMAGE_TEST(Class, Name) IMPLEMENT_SIMPLE_AUTOMATION_TEST(Class, "SpeedSeat.Flight.Damage." Name, EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter) \
	bool Class::RunTest(const FString&)

DAMAGE_TEST(FDamageGear, "GearBreaks")
{
	FFlightModel M;
	Setup(M, 1.3f, 30.f);
	M.VelBody = FVector(30.f, 0.f, 17.f);
	M.Controls.Throttle = 0.f;
	const FWatch W = Run(M, 25.f, [] {});
	float Roll, Pitch, Hdg;
	M.GetEulerDeg(Roll, Pitch, Hdg);
	Log(FString::Printf(TEXT("17 m/s touchdown:%s; at rest %.2f m/s, roll %.0f pitch %.0f, height %.2f m, felt max %.1f g"), *Broken(M), M.VelBody.Size(), Roll, Pitch, -M.PosNed.Z, W.MaxG));
	TestTrue(TEXT("a main wheel is gone"), M.Damage.IsLost(EAirPart::GearLeft) && M.Damage.IsLost(EAirPart::GearRight));
	TestTrue(TEXT("propeller strike stops the engine"), M.Damage.EngineDead() && M.EngineRpm < 50.f);
	TestFalse(TEXT("flight not ended"), M.bCrashed);
	TestTrue(TEXT("finite, at rest"), W.bFinite && M.VelBody.Size() < 0.5f);
	TestTrue(TEXT("lies on the ground, not in it"), -M.PosNed.Z > 0.2f && -M.PosNed.Z < 1.6f);
	M.ResetOnRunway(FVector::ZeroVector, 0.f);
	TestFalse(TEXT("reset repairs"), M.Damage.Any());
	Run(M, 3.f, [] {});
	TestFalse(TEXT("whole after the reset"), M.Damage.Any());
	return true;
}

DAMAGE_TEST(FDamagePalm, "WingHitsPalm")
{
	FFlightModel M;
	Setup(M, 60.f, 50.f);
	Trunk(M, 60.f, 5.f, 0.25f, 20000.f);   // in the way of the right wing tip
	float MaxRoll = 0.f;
	const FWatch W = Run(M, 2.5f, [&] { float R, P, H; M.GetEulerDeg(R, P, H); MaxRoll = FMath::Max(MaxRoll, R); });
	TestTrue(TEXT("not thrown around"), W.MaxOmega < 4.f);
	Log(FString::Printf(TEXT("palm at the right tip, 50 m/s:%s; max roll %.0f, speed %.0f m/s, turn rate max %.1f rad/s"), *Broken(M), MaxRoll, M.VelBody.Size(), W.MaxOmega));
	TestTrue(TEXT("right tip gone"), M.Damage.IsLost(EAirPart::TipRight));
	TestFalse(TEXT("left wing whole"), M.Damage.IsLost(EAirPart::TipLeft));
	TestFalse(TEXT("engine runs"), M.Damage.EngineDead());
	TestTrue(TEXT("rolls to the broken side"), MaxRoll > 10.f);
	TestTrue(TEXT("finite"), W.bFinite);
	return true;
}

DAMAGE_TEST(FDamageTipFlight, "FliesWithoutTip")
{
	// one wing tip lost: hard to fly, but it can be held level in cruise
	FFlightModel M;
	Setup(M, 600.f, 55.f);
	M.StrikePart(EAirPart::TipLeft, 20.f);
	float SumAil = 0.f, MaxRoll = 0.f, T = 0.f;
	int32 N = 0;
	Run(M, 30.f, [&]
	{
		float R, P, H;
		M.GetEulerDeg(R, P, H);
		M.Controls.Aileron = FMath::Clamp(-0.05f * R - 0.2f * float(M.Omega.X), -1.f, 1.f);
		M.Controls.Elevator = FMath::Clamp((1.f - P) * 0.05f - float(M.Omega.Y), -1.f, 1.f);
		if ((T += Dt) > 10.f) { SumAil += M.Controls.Aileron; ++N; MaxRoll = FMath::Max(MaxRoll, FMath::Abs(R)); }
	});
	Log(FString::Printf(TEXT("left tip lost, held level: aileron %.2f, roll up to %.0f, %.0f kt"), SumAil / N, MaxRoll, M.IasMs * 1.944f));
	TestTrue(TEXT("needs right aileron"), SumAil / N > 0.1f);
	TestTrue(TEXT("controllable"), MaxRoll < 25.f);
	return true;
}

DAMAGE_TEST(FDamageWall, "HitsWall")
{
	FFlightModel M;
	Setup(M, 30.f, 55.f);
	Trunk(M, 80.f, 0.f, 6.f, 1e9f);        // a tower
	float MaxX = 0.f;
	const FWatch W = Run(M, 20.f, [&] { MaxX = FMath::Max(MaxX, float(M.PosNed.X)); });
	Log(FString::Printf(TEXT("tower at 55 m/s:%s; furthest x %.1f m, felt max %.1f g, turn rate max %.1f, height at the end %.2f m, %.2f m/s"), *Broken(M), MaxX, W.MaxG, W.MaxOmega, -M.PosNed.Z, M.VelBody.Size()));
	TestTrue(TEXT("engine dead"), M.Damage.EngineDead());
	TestTrue(TEXT("does not fly through"), MaxX < 76.f);
	TestTrue(TEXT("finite and bounded"), W.bFinite && W.MaxG < 6.51f && W.MaxOmega < 7.1f);
	TestTrue(TEXT("falls and stays on the ground"), -M.PosNed.Z > 0.1f && -M.PosNed.Z < 3.f && M.VelBody.Size() < 1.f);
	return true;
}

DAMAGE_TEST(FDamageWater, "Ditching")
{
	FFlightModel M;
	Setup(M, 2.f, 30.f, true);
	M.Controls.Throttle = 0.f;
	const FWatch W = Run(M, 25.f, [] {});
	Log(FString::Printf(TEXT("ditching at 30 m/s:%s flooded %d; %.2f m/s at the end, height %.2f m, felt max %.1f g"), *Broken(M), M.Damage.bFlooded ? 1 : 0, M.VelBody.Size(), -M.PosNed.Z, W.MaxG));
	TestTrue(TEXT("engine stops"), M.Damage.EngineDead());
	TestTrue(TEXT("floats"), -M.PosNed.Z > -1.5f && -M.PosNed.Z < 1.5f && M.VelBody.Size() < 1.f);
	TestTrue(TEXT("finite"), W.bFinite && !M.bCrashed);
	return true;
}

DAMAGE_TEST(FDamageSeat, "SeatStaysBounded")
{
	// the wildest swings a wreck could ask for: never beyond the limits, never faster
	FRandomStream R(5);
	FVector2D Out(0, 0);
	bool bOk = true;
	for (int32 i = 0; i < 6000; ++i)
	{
		const FVector2D Was = Out;
		Out = FJetSeatCues::Bounded(Dt, Out, FVector2D(R.FRandRange(-60.f, 60.f), R.FRandRange(-60.f, 60.f)));
		bOk &= FMath::Abs(Out.X) <= FJetSeatCues::MaxLat + 1e-4f && FMath::Abs(Out.Y) <= FJetSeatCues::MaxLong + 1e-4f
			&& FMath::Abs(Out.X - Was.X) <= FJetSeatCues::RateLat * Dt * 1.01f && FMath::Abs(Out.Y - Was.Y) <= FJetSeatCues::RateLong * Dt * 1.01f;
	}
	TestTrue(TEXT("seat bounded"), bOk);
	return true;
}

#endif

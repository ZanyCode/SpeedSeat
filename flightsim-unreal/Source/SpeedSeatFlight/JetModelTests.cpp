#include "PlayerModel.h"
#include "JetSeatCues.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Eurofighter in the engine build; the full set (climb, landing, stall, sound) runs without the engine in Tools/jet_desk.

namespace
{
	constexpr EAutomationTestFlags JetFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter;

	FPlayerModel MakePlayer(bool bJet)
	{
		FPlayerModel M;
		M.bJet = bJet;
		M.WindNed = FVector::ZeroVector;
		M.GustStrength = 0.f;
		M.GroundQuery = [](const FVector&) { FGroundSample G; G.bRunway = true; return G; };
		return M;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJetTakeoffTest, "SpeedSeat.Jet.Takeoff", JetFlags)
bool FJetTakeoffTest::RunTest(const FString&)
{
	FPlayerModel M = MakePlayer(true);
	M.ResetOnRunway(FVector::ZeroVector, 0.f);
	M.Controls = FFlightControls();
	M.Controls.Throttle = 1.f;
	float Lift = 0.f;
	for (int32 i = 0; i < 60 * 25 && !M.bCrashed; ++i)
	{
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		M.Controls.Elevator = M.IasMs > 65.f && Pitch < 10.f ? 0.6f : 0.f;
		M.Step(1.f / 60.f);
		if (Lift == 0.f && !M.bOnGround) Lift = M.PosNed.X;
	}
	AddInfo(FString::Printf(TEXT("lift-off after %.0f m, %.0f m high after 25 s"), Lift, -M.PosNed.Z));
	TestFalse(TEXT("crashed"), M.bCrashed);
	TestTrue(TEXT("airborne within 700 m"), Lift > 50.f && Lift < 700.f);
	TestTrue(TEXT("climbs away"), -M.PosNed.Z > 100.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJetSeatTest, "SpeedSeat.Jet.SeatLimits", JetFlags)
bool FJetSeatTest::RunTest(const FString&)
{
	// wild flying: full rolls, full pull and push, afterburner on and off
	FPlayerModel M = MakePlayer(true);
	M.ResetAirborne(FVector(0, 0, -4000.f), 0.f, 200.f);
	FRandomStream R(7);
	FVector2D Last(0, 0), MaxOut(0, 0), MaxRate(0, 0);
	const float Dt = 1.f / 60.f;
	for (int32 i = 0; i < 60 * 60; ++i)
	{
		if (i % 45 == 0)
		{
			M.Controls.Aileron = R.FRandRange(-1.f, 1.f);
			M.Controls.Elevator = R.FRandRange(-1.f, 1.f);
			M.Controls.Rudder = R.FRandRange(-1.f, 1.f);
			M.Controls.Throttle = R.FRand();
		}
		if (-M.PosNed.Z < 1500.f) M.PosNed.Z = -4000.f;
		M.Step(Dt);
		const FVector2D O = FJetSeatCues::Limited(Dt, Last, FJetSeatCues::Attitude(M, M.SpecificForceAvg, FSeatGains(), true) * 1.5f);
		MaxOut = FVector2D(FMath::Max(MaxOut.X, FMath::Abs(O.X)), FMath::Max(MaxOut.Y, FMath::Abs(O.Y)));
		MaxRate = FVector2D(FMath::Max(MaxRate.X, FMath::Abs(O.X - Last.X) / Dt), FMath::Max(MaxRate.Y, FMath::Abs(O.Y - Last.Y) / Dt));
		Last = O;
	}
	AddInfo(FString::Printf(TEXT("seat cues: lateral %.2f (%.1f/s), longitudinal %.2f (%.1f/s)"), MaxOut.X, MaxRate.X, MaxOut.Y, MaxRate.Y));
	TestTrue(TEXT("size"), MaxOut.X <= FJetSeatCues::JetMaxLat + 0.01f && MaxOut.Y <= FJetSeatCues::JetMaxLong + 0.01f);
	TestTrue(TEXT("speed"), MaxRate.X <= FJetSeatCues::JetRateLat + 0.05f && MaxRate.Y <= FJetSeatCues::JetRateLong + 0.05f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJetCessnaSameTest, "SpeedSeat.Jet.CessnaUnchanged", JetFlags)
bool FJetCessnaSameTest::RunTest(const FString&)
{
	// after flying the jet, the player's Cessna must fly exactly like a plain FFlightModel
	FPlayerModel P = MakePlayer(true);
	P.ResetAirborne(FVector(0, 0, -500.f), 0.f, 150.f);
	for (int32 i = 0; i < 300; ++i) P.Step(1.f / 60.f);
	P.bJet = false;
	FFlightModel C;
	C.WindNed = FVector::ZeroVector;
	C.GustStrength = 0.f;
	C.GroundQuery = P.GroundQuery;
	for (FFlightModel* M : { static_cast<FFlightModel*>(&P), &C })
	{
		M->ResetOnRunway(FVector::ZeroVector, 30.f);
		M->Controls = FFlightControls();
		M->Controls.Throttle = 1.f;
		for (int32 i = 0; i < 60 * 40; ++i) { M->Controls.Elevator = i > 900 ? 0.3f : 0.f; M->Step(1.f / 60.f); }
	}
	AddInfo(FString::Printf(TEXT("after 40 s: %.3f m apart, height %.0f m"), FVector::Dist(P.PosNed, C.PosNed), -C.PosNed.Z));
	TestTrue(TEXT("same flight"), FVector::Dist(P.PosNed, C.PosNed) < 0.5);
	return true;
}

#endif

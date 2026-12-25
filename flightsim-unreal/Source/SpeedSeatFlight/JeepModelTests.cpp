#include "PlayerModel.h"
#include "JeepCourseShape.h"
#include "JeepSound.h"
#include "JetSeatCues.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// The jeep in the engine build; the full set (jumps, slopes, rolling over, walls, water) runs without the engine in Tools/jeep_desk.

namespace
{
	constexpr EAutomationTestFlags JeepFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJeepLapTest, "SpeedSeat.Jeep.CourseLap", JeepFlags)
bool FJeepLapTest::RunTest(const FString&)
{
	typedef FJeepCourseShape FShape;
	auto Height = [](float N, float E)
	{
		float U, V;
		FShape::FromWorld(N, E, U, V);
		return 25.f + FMath::Max(FShape::At(U, V).Height, 0.f);
	};
	FPlayerModel M;
	M.SetCraft(ECraft::Jeep);
	M.GroundQuery = [&Height](const FVector& P)
	{
		const float N = float(P.X), E = float(P.Y), D = 0.1f;
		FGroundSample G;
		G.GroundDown = -Height(N, E);
		G.Normal = FVector(-(Height(N + D, E) - Height(N - D, E)) / (2.f * D), -(Height(N, E + D) - Height(N, E - D)) / (2.f * D), -1.f).GetSafeNormal();
		G.bRunway = G.bLoose = true;
		return G;
	};
	float N, E;
	FShape::ToWorld(FShape::StartU, FShape::StartV, N, E);
	M.ResetOnRunway(FVector(N, E, -Height(N, E)), 90.f);
	M.Controls = FFlightControls();

	const float Dt = 1.f / 60.f;
	FVector Lp1(0, 0, -1), Lp2(0, 0, -1);
	FVector2D Seat(0, 0), Most(0, 0);
	float Round = 0.f, LastS = 0.f, WorstOff = 0.f, WorstRoll = 0.f, Time = 0.f;
	for (; Time < 240.f && Round < FShape::Length; Time += Dt)
	{
		float U, V, S, D, Tu, Tv, Du, Dv, Tn, Te, Roll, Pitch, Heading;
		FShape::FromWorld(float(M.PosNed.X), float(M.PosNed.Y), U, V);
		FShape::Along(U, V, S, D);
		if (Time > 0.f) { float Step = S - LastS; if (Step < -0.5f * FShape::Length) Step += FShape::Length; if (Step > 0.5f * FShape::Length) Step -= FShape::Length; Round += Step; }
		LastS = S;
		FShape::Centre(S + 9.f, Tu, Tv, Du, Dv);
		FShape::ToWorld(Tu, Tv, Tn, Te);
		M.GetEulerDeg(Roll, Pitch, Heading);
		const float Err = FMath::UnwindDegrees(FMath::RadiansToDegrees(FMath::Atan2(Te - float(M.PosNed.Y), Tn - float(M.PosNed.X))) - Heading);
		const float Miss = 14.f - float(M.VelBody.X);
		M.Controls.Aileron = FMath::Clamp(Err / 22.f, -1.f, 1.f);
		M.Controls.Throttle = FMath::Clamp(Miss * 0.25f, 0.f, 1.f);
		M.Controls.Brake = FMath::Clamp(-Miss * 0.15f, 0.f, 0.6f);
		M.Step(Dt);
		WorstOff = FMath::Max(WorstOff, FMath::Abs(D));
		WorstRoll = FMath::Max(WorstRoll, FMath::Abs(Roll));
		// as in FSpeedSeatTelemetry
		const float A = Dt / (Dt + 1.f / (2.f * PI * 10.f));
		Lp1 += (FSeatLimit::Force(M.SpecificForceAvg) - Lp1) * A;
		Lp2 += (Lp1 - Lp2) * A;
		const FVector2D Before = Seat;
		Seat = FJetSeatCues::Limited(Dt, Before, FJetSeatCues::Attitude(M, Lp2, { 25.f, 5.f, 9.f, 3.f }, true));
		Most = FVector2D(FMath::Max(Most.X, FMath::Abs(Seat.X)), FMath::Max(Most.Y, FMath::Abs(Seat.Y)));
	}
	AddInfo(FString::Printf(TEXT("lap %.0f of %.0f m in %.0f s, %.1f m off the middle, roll up to %.0f deg, %d jumps, seat side %.2f long %.2f"),
		Round, FShape::Length, Time, WorstOff, WorstRoll, M.TouchdownCount, Most.X, Most.Y));
	TestTrue(TEXT("comes round"), Round >= FShape::Length);
	TestTrue(TEXT("stays on the track"), WorstOff < FShape::HalfWidth);
	TestTrue(TEXT("does not roll over"), WorstRoll < 50.f && M.RescueCount == 0);
	TestTrue(TEXT("the seat moves"), Most.X > 0.5 && Most.Y > 2.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJeepSoundTest, "SpeedSeat.Jeep.Sound", JeepFlags)
bool FJeepSoundTest::RunTest(const FString&)
{
	auto Level = [this](float Rpm, float Load, float Speed, bool bHorn)
	{
		FJeepSoundGen G(48000.f);
		G.P.Rpm = Rpm;
		G.P.Load = Load;
		G.P.GroundSpeedMs = Speed;
		G.J.bHorn = bHorn;
		TArray<float> Out;
		Out.SetNumZeroed(48000 * 2 * 2);
		G.Render(Out.GetData(), 48000 * 2);
		double Sum = 0.0;
		float Peak = 0.f;
		for (int32 i = 48000 * 2; i < Out.Num(); ++i)
		{
			if (!FMath::IsFinite(Out[i])) { AddError(TEXT("not a number")); return 0.f; }
			Sum += double(Out[i]) * Out[i];
			Peak = FMath::Max(Peak, FMath::Abs(Out[i]));
		}
		const float Rms = float(FMath::Sqrt(Sum / (48000 * 2)));
		AddInfo(FString::Printf(TEXT("%.0f rpm load %.1f %.0f m/s horn %d: rms %.3f peak %.3f"), Rpm, Load, Speed, bHorn ? 1 : 0, Rms, Peak));
		TestTrue(TEXT("no clipping"), Peak < 0.99f);
		return Rms;
	};
	const float Idle = Level(800.f, 0.f, 0.f, false), Fast = Level(4200.f, 1.f, 25.f, false), Horn = Level(800.f, 0.f, 0.f, true);
	TestTrue(TEXT("idle can be heard"), Idle > 0.01f);
	TestTrue(TEXT("full power is louder"), Fast > 1.5f * Idle);
	TestTrue(TEXT("horn"), Horn > 1.2f * Idle);
	return true;
}

#endif

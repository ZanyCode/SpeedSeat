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
		Seat = FJetSeatCues::Limited(Dt, Before, FJetSeatCues::Car(Lp2, FSeatGains()));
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

/** Which way the seat goes in every case, up to what the SpeedSeat program makes of the packet, compared with the Cessna. */
// mission 6: between two trunks, one in front and one behind, it stood for two minutes whatever the player did
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJeepWedgedTest, "SpeedSeat.Jeep.WedgedGetsFree", JeepFlags)
bool FJeepWedgedTest::RunTest(const FString&)
{
	for (const bool bBothEnds : { true, false })
	{
		TArray<FVector2D> Trunks = { FVector2D(2.45, 0.0) };
		if (bBothEnds) Trunks.Add(FVector2D(-2.45, 0.0));
		FPlayerModel M;
		M.SetCraft(ECraft::Jeep);
		M.bObstaclesNear = true;
		M.GroundQuery = [](const FVector&) { FGroundSample G; G.GroundDown = -10.f; G.Normal = FVector(0, 0, -1); return G; };
		M.ObstacleQuery = [&Trunks](const FVector& A, const FVector& B, const FVector&, float R, FObstacleHit& Hit)
		{
			for (const FVector2D& T : Trunks)
			{
				const FVector At = FMath::ClosestPointOnSegment(FVector(T, A.Z), FVector(A.X, A.Y, A.Z), FVector(B.X, B.Y, A.Z));
				const FVector2D Off = FVector2D(At) - T;
				if (Off.Size() >= R + 0.25) continue;
				Hit.Normal = FVector(Off.GetSafeNormal(), 0.0);
				Hit.Point = FVector(T + Off.GetSafeNormal() * 0.25, At.Z);
				Hit.Id = 1 + (T.X < 0.0);
				return true;
			}
			return false;
		};
		M.FreeQuery = [&Trunks](const FVector& P, float R, bool) { for (const FVector2D& T : Trunks) if (FVector2D::Distance(FVector2D(P), T) < R + 0.25) return false; return true; };
		M.ResetOnRunway(FVector(0, 0, -10), 0.f);
		M.Controls = FFlightControls();
		const float Dt = 1.f / 60.f;
		for (float Time = 0.f; Time < 14.f; Time += Dt)
		{
			M.Controls.Throttle = 1.f;
			M.bReverse = bBothEnds && FMath::Fmod(Time, 4.f) > 2.f;
			M.Step(Dt);
			if (M.RescueCount > 0) break;
		}
		TestEqual(bBothEnds ? TEXT("wedged: set down beside") : TEXT("pushing against one trunk is left alone"), M.RescueCount, bBothEnds ? 1 : 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJeepSeatTest, "SpeedSeat.Jeep.SeatDirections", JeepFlags)
bool FJeepSeatTest::RunTest(const FString&)
{
	// F12020TelemetryAdaptor.UpdateSeatPosition and Speedseat.UpdateTilt with its default multipliers: motors front left, front right, back
	auto Motors = [](const FVector2D& Cue, bool bReverse)
	{
		const float Front = FMath::Clamp(float(Cue.Y) * 0.07f, -1.f, 1.f), Side = FMath::Clamp(float(Cue.X) * 0.34f, -1.f, 1.f) * (bReverse ? -1.f : 1.f);
		const float Extra = FMath::Min(FMath::Abs(Front) * 0.5f, (1.f - FMath::Abs(Side)) * 0.5f) * (Front < 0.f ? -1.f : 1.f);
		return FVector((Side + 1.f) * 0.5f + Extra, 1.f - (Side + 1.f) * 0.5f + Extra, 1.f - (Front + 1.f) * 0.5f);
	};
	// Slope: rise per metre to the north and to the east; the jeep looks north
	auto Drive = [](const FVector2D& Slope, float Speed, float Steer, float Gas, float Brake, float Seconds)
	{
		FPlayerModel M;
		M.SetCraft(ECraft::Jeep);
		M.GroundQuery = [Slope](const FVector& P)
		{
			FGroundSample G;
			G.GroundDown = -100.f - float(P.X * Slope.X + P.Y * Slope.Y);
			G.Normal = FVector(-Slope.X, -Slope.Y, -1.f).GetSafeNormal();
			G.bRunway = true;
			return G;
		};
		M.ResetOnRunway(FVector(0, 0, -100.f), 0.f);
		M.Controls = FFlightControls();
		M.VelBody.X = Speed;
		FVector Lp(0, 0, -1), Sum(0, 0, 0);
		int32 N = 0;
		for (float T = 0.f; T < Seconds; T += 1.f / 60.f)
		{
			M.Controls.Aileron = Steer;
			M.Controls.Throttle = Gas;
			M.Controls.Brake = Brake;
			M.Step(1.f / 60.f);
			Lp += (M.SpecificForceAvg - Lp) * 0.4f;
			if (T > Seconds * 0.6f) { Sum += Lp; ++N; }
		}
		return FJetSeatCues::Car(Sum / float(FMath::Max(N, 1)), FSeatGains());
	};
	// what Henry calls right: the Cessna in a right bank tilts the seat to the right, nose up tilts it back
	FFlightModel Cessna;
	Cessna.Attitude = FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(8.f)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(20.f));
	const FVector2D Right = FJetSeatCues::Attitude(Cessna, FVector(0, 0, -1), FSeatGains(), false);

	const FVector2D Flat(0, 0);
	struct FCase { const TCHAR* Name; FVector2D Cue; int32 Side, Along; };   // Side: 1 = seat right, Along: 1 = seat back
	const FCase Cases[] = {
		{ TEXT("stands level"), Drive(Flat, 0.f, 0.f, 0.f, 1.f, 3.f), 0, 0 },
		{ TEXT("right-hand curve"), Drive(Flat, 12.f, 0.5f, 0.3f, 0.f, 1.5f), -1, 2 },
		{ TEXT("left-hand curve"), Drive(Flat, 12.f, -0.5f, 0.3f, 0.f, 1.5f), 1, 2 },
		{ TEXT("gas"), Drive(Flat, 3.f, 0.f, 1.f, 0.f, 1.f), 0, 1 },
		{ TEXT("brakes"), Drive(Flat, 25.f, 0.f, 0.f, 0.8f, 1.f), 0, -1 },
		{ TEXT("stands leaning left"), Drive(FVector2D(0.f, 0.3f), 0.f, 0.f, 0.f, 1.f, 3.f), -1, 0 },
		{ TEXT("stands leaning right"), Drive(FVector2D(0.f, -0.3f), 0.f, 0.f, 0.f, 1.f, 3.f), 1, 0 },
		{ TEXT("stands nose up"), Drive(FVector2D(0.3f, 0.f), 0.f, 0.f, 0.f, 1.f, 3.f), 0, 1 },
		{ TEXT("stands nose down"), Drive(FVector2D(-0.3f, 0.f), 0.f, 0.f, 0.f, 1.f, 3.f), 0, -1 },
	};
	for (const FCase& C : Cases)
	{
		AddInfo(FString::Printf(TEXT("%s: side %+.2f along %+.2f"), C.Name, C.Cue.X, C.Cue.Y));
		if (C.Side == 0) TestTrue(FString::Printf(TEXT("%s: level sideways"), C.Name), FMath::Abs(C.Cue.X) < 0.25);
		if (C.Along == 0) TestTrue(FString::Printf(TEXT("%s: level along"), C.Name), FMath::Abs(C.Cue.Y) < 1.0);
		for (const bool bReverse : { false, true })
		{
			const FVector Seat = Motors(C.Cue, bReverse), Ref = Motors(Right, bReverse);
			const float Side = float((Seat.X - Seat.Y) * (Ref.X - Ref.Y)), Back = float((0.5 - Seat.Z) * (0.5 - Ref.Z));
			if (C.Side != 0) TestTrue(FString::Printf(TEXT("%s: side, reverse %d"), C.Name, bReverse ? 1 : 0), Side * C.Side > 0.02f);
			if (FMath::Abs(C.Along) == 1) TestTrue(FString::Printf(TEXT("%s: along, reverse %d"), C.Name, bReverse ? 1 : 0), Back * C.Along > 0.002f);
		}
	}
	return true;
}

/** The same banked right-hand curve (24 deg, radius 50 m): slowly the seat leans right, at the fitting speed not at all, fast left. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FJeepBankTest, "SpeedSeat.Jeep.BankedCurve", JeepFlags)
bool FJeepBankTest::RunTest(const FString&)
{
	constexpr float R = 50.f, Dt = 1.f / 60.f;
	const float K = FMath::Tan(FMath::DegreesToRadians(24.f)), Fair = FMath::Sqrt(R * 9.81f * K);
	float Last = 99.f;
	for (float Speed = 5.f; Speed <= 21.f; Speed += 2.f)
	{
		FPlayerModel M;
		M.SetCraft(ECraft::Jeep);
		M.GroundQuery = [K](const FVector& P)
		{
			const float Out = FMath::Max(float(FVector2D(P.X, P.Y).Size()), 1.f);
			FGroundSample G;
			G.GroundDown = -100.f - Out * K;
			G.Normal = FVector(-K * P.X / Out, -K * P.Y / Out, -1.f).GetSafeNormal();
			G.bRunway = true;
			return G;
		};
		M.ResetOnRunway(FVector(0, -R, -100.f - R * K), 0.f);
		M.Controls = FFlightControls();
		M.VelBody.X = Speed;
		FVector Lp(0, 0, -1), Sum(0, 0, 0);
		float V = 0.f;
		int32 N = 0;
		for (float T = 0.f; T < 14.f; T += Dt)
		{
			float Roll, Pitch, Heading;
			M.GetEulerDeg(Roll, Pitch, Heading);
			const float Out = float(FVector2D(M.PosNed.X, M.PosNed.Y).Size());
			const float Err = FMath::UnwindDegrees(FMath::RadiansToDegrees(FMath::Atan2(float(M.PosNed.X), -float(M.PosNed.Y))) + (Out - R) * 4.f - Heading);
			M.Controls.Aileron = FMath::Clamp((3.f + Err * 0.8f) / 32.f * (1.f + Speed * Speed / 169.f), -1.f, 1.f);
			M.Controls.Throttle = FMath::Clamp((Speed - float(M.VelBody.X)) * 0.5f + 0.08f, 0.f, 1.f);
			M.Step(Dt);
			Lp += (M.SpecificForceAvg - Lp) * 0.4f;
			if (T > 7.f) { Sum += Lp; V += float(M.VelBody.X); ++N; }
		}
		V /= N;
		const float Side = float(FJetSeatCues::Car(Sum / float(N), FSeatGains()).X);
		AddInfo(FString::Printf(TEXT("%.0f km/h (level at %.0f): seat side %+.2f"), V * 3.6f, Fair * 3.6f, Side));
		TestTrue(TEXT("slow = right, fitting = level, fast = left"), V < Fair - 1.5f ? Side > 0.f : V > Fair + 1.5f ? Side < 0.f : FMath::Abs(Side) < 0.5f);
		TestTrue(TEXT("steadily from right to left"), Side < Last);
		Last = Side;
	}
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

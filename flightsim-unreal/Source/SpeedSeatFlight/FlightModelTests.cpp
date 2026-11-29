// Flight model checks against the Cessna 172S POH and the Godot version's tests (tests/test_flight.gd).
// Run:  UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecCmds="Automation RunTests SpeedSeat.Flight;Quit" -unattended -nullrhi
// The measured numbers are logged as "MEASURE ..." lines.

#include "Misc/AutomationTest.h"
#include "FlightModel.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace FlightTest
{
	constexpr float Kt = 0.5144f;

	void FlatGround(FFlightModel& M)
	{
		M.WindNed = FVector::ZeroVector;   // POH numbers are for still air
		M.GustStrength = 0.f;
		M.GroundQuery = [](const FVector&) { FGroundSample S; S.GroundDown = 0.f; S.bRunway = true; return S; };
	}

	float Ias(const FFlightModel& M) { return M.IasMs / Kt; }
	float Vs(const FFlightModel& M) { return -M.VelWorld().Z; }

	/** Simple autopilot: wings level, elevator holds an airspeed (bSpeed) or a vertical speed. */
	struct FHold
	{
		float I = 0.f;    // outer loop (pitch command, deg)
		float Ie = 0.f;   // inner loop (elevator trim)
		void Step(FFlightModel& M, float Dt, bool bSpeed, float Target)
		{
			float Roll, Pitch, Hdg;
			M.GetEulerDeg(Roll, Pitch, Hdg);
			M.Controls.Aileron = FMath::Clamp(-0.05f * Roll - 0.3f * M.Omega.X, -1.f, 1.f);
			// outer loop: pitch attitude from airspeed (too fast -> nose up) or vertical speed
			const float E = bSpeed ? (Ias(M) - Target) : (Target - Vs(M)) * 3.f;
			I = FMath::Clamp(I + E * 0.08f * Dt, -15.f, 40.f);
			const float PitchCmd = FMath::Clamp(0.6f * E + I, -15.f, 40.f);
			// inner loop: elevator holds the pitch attitude
			const float Pe = PitchCmd - Pitch;
			Ie = FMath::Clamp(Ie + Pe * 0.02f * Dt, -1.f, 1.f);
			M.Controls.Elevator = FMath::Clamp(0.05f * Pe + Ie - 1.0f * M.Omega.Y, -1.f, 1.f);
		}
	};

	void Fly(FFlightModel& M, float Seconds, TFunctionRef<void(float)> Per)
	{
		const float Dt = 1.f / 60.f;
		for (float T = 0.f; T < Seconds && !M.bCrashed; T += Dt)
		{
			Per(Dt);
			M.Step(Dt);
		}
	}

	void Airborne(FFlightModel& M, float SpeedKt, float Thr)
	{
		FlatGround(M);
		M.ResetAirborne(FVector(0, 0, -300.f), 0.f, SpeedKt * Kt);
		M.Controls = FFlightControls();
		M.Controls.Throttle = Thr;
		M.ThrottleActual = Thr;
	}
}

using namespace FlightTest;

static void LogMeasure(const FString& S) { UE_LOG(LogTemp, Display, TEXT("%s"), *S); }

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightParked, "SpeedSeat.Flight.ParkedStable", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightParked::RunTest(const FString&)
{
	FFlightModel M;
	FlatGround(M);
	M.ResetOnRunway(FVector::ZeroVector, 0.f);
	M.Controls.bParkingBrake = true;
	Fly(M, 20.f, [](float) {});
	LogMeasure(FString::Printf(TEXT("MEASURE parked speed %.3f m/s, crashed %d"), M.VelBody.Size(), M.bCrashed ? 1 : 0));
	TestFalse(TEXT("not crashed"), M.bCrashed);
	TestTrue(TEXT("stands still"), M.VelBody.Size() < 0.05f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightTakeoff, "SpeedSeat.Flight.TakeoffRoll", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightTakeoff::RunTest(const FString&)
{
	FFlightModel M;
	FlatGround(M);
	M.ResetOnRunway(FVector::ZeroVector, 0.f);
	M.Controls.Throttle = 1.f;
	float Dist = -1.f;
	Fly(M, 60.f, [&](float)
	{
		if (Ias(M) > 55.f) M.Controls.Elevator = 0.45f;
		if (Dist < 0.f && !M.bOnGround && M.PosNed.Z < -0.3f) Dist = M.PosNed.X;
	});
	LogMeasure(FString::Printf(TEXT("MEASURE takeoff ground roll %.0f m (POH ~290 m)"), Dist));
	TestTrue(TEXT("lifted off"), Dist > 0.f);
	TestTrue(TEXT("ground roll 200..400 m"), Dist > 200.f && Dist < 400.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightClimb, "SpeedSeat.Flight.ClimbVy", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightClimb::RunTest(const FString&)
{
	FFlightModel M;
	Airborne(M, 74.f, 1.f);
	FHold H;
	float Tl = 0.f;
	Fly(M, 40.f, [&](float Dt)
	{
		H.Step(M, Dt, true, 74.f);
		Tl += Dt;
		if (FMath::Fmod(Tl, 4.f) < Dt)
		{
			float R, P, Hd;
			M.GetEulerDeg(R, P, Hd);
			LogMeasure(FString::Printf(TEXT("TRACE t=%.0f ias=%.1f vs=%.1f pitch=%.1f roll=%.1f aoa=%.1f elev=%.2f I=%.2f stalled=%d"), Tl, Ias(M), Vs(M), P, R, M.AlphaDeg, M.Controls.Elevator, H.I, M.bStalled ? 1 : 0));
		}
	});
	float Sum = 0.f;
	int32 N = 0;
	Fly(M, 30.f, [&](float Dt) { H.Step(M, Dt, true, 74.f); Sum += Vs(M); ++N; });
	const float Fpm = Sum / FMath::Max(N, 1) * 196.85f;
	LogMeasure(FString::Printf(TEXT("MEASURE climb at Vy (74 kt, full power) %.0f fpm (Godot 650..850, POH 730)"), Fpm));
	TestTrue(TEXT("climb 650..850 fpm"), Fpm > 650.f && Fpm < 850.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightCruise, "SpeedSeat.Flight.Cruise75", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightCruise::RunTest(const FString&)
{
	auto Level = [&](float Thr)
	{
		FFlightModel M;
		Airborne(M, 100.f, Thr);
		FHold H;
		Fly(M, 180.f, [&](float Dt) { H.Step(M, Dt, false, 0.f); });
		return Ias(M);
	};
	const float Cruise = Level(0.75f);
	const float Full = Level(1.f);
	LogMeasure(FString::Printf(TEXT("MEASURE level flight 75 %% power %.0f kt (Godot 108..122), full power %.0f kt (POH ~124)"), Cruise, Full));
	TestTrue(TEXT("75 % cruise 105..122 kt"), Cruise > 105.f && Cruise < 122.f);
	TestTrue(TEXT("full power 115..130 kt"), Full > 115.f && Full < 130.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightStall, "SpeedSeat.Flight.StallSpeeds", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightStall::RunTest(const FString&)
{
	auto Stall = [&](float Flaps, float& ElevAtStall)
	{
		FFlightModel M;
		Airborne(M, 70.f, 0.f);
		M.Controls.Flaps = Flaps;
		M.FlapsActual = Flaps;
		FHold H;
		float Target = 70.f;
		float StallKt = -1.f;
		Fly(M, 120.f, [&](float Dt)
		{
			Target -= Dt;   // 1 kt/s deceleration
			H.Step(M, Dt, true, Target);
			if (StallKt < 0.f && M.bStalled) { StallKt = Ias(M); ElevAtStall = M.Controls.Elevator; }
		});
		return StallKt;
	};
	float E0 = 0.f, E30 = 0.f;
	const float Clean = Stall(0.f, E0);
	const float Full = Stall(1.f, E30);
	LogMeasure(FString::Printf(TEXT("MEASURE stall clean %.1f kt at %.0f %% elevator (POH 48), flaps 30 %.1f kt (POH 40)"), Clean, E0 * 100.f, Full));
	TestTrue(TEXT("clean stall 44..52 kt"), Clean > 44.f && Clean < 52.f);
	TestTrue(TEXT("flaps 30 stall 37..45 kt"), Full > 37.f && Full < 45.f);
	TestTrue(TEXT("stall needs > 70 % elevator"), E0 > 0.7f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightGlide, "SpeedSeat.Flight.GlideRatio", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightGlide::RunTest(const FString&)
{
	FFlightModel M;
	Airborne(M, 68.f, 0.f);
	FHold H;
	Fly(M, 30.f, [&](float Dt) { H.Step(M, Dt, true, 68.f); });
	float Sum = 0.f;
	int32 N = 0;
	Fly(M, 30.f, [&](float Dt) { H.Step(M, Dt, true, 68.f); Sum += -Vs(M); ++N; });
	const float Sink = Sum / FMath::Max(N, 1);
	const float Ratio = (68.f * Kt) / FMath::Max(Sink, 0.1f);
	LogMeasure(FString::Printf(TEXT("MEASURE glide at 68 kt idle: %.0f fpm, ratio %.1f : 1 (POH ~9)"), Sink * 196.85f, Ratio));
	TestTrue(TEXT("glide ratio 8..10"), Ratio > 8.f && Ratio < 10.5f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightHardLanding, "SpeedSeat.Flight.HardLanding", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightHardLanding::RunTest(const FString&)
{
	auto Drop = [&](float SinkMs)
	{
		FFlightModel M;
		FlatGround(M);
		M.ResetAirborne(FVector(0, 0, -1.3f), 0.f, 30.f);
		M.VelBody = FVector(30.f, 0.f, SinkMs);
		M.Controls.Elevator = 0.f;
		Fly(M, 3.f, [](float) {});
		return M.bCrashed;
	};
	const bool bSoft = Drop(1.5f);
	const bool bHard = Drop(5.5f);
	LogMeasure(FString::Printf(TEXT("MEASURE touchdown 1.5 m/s crashed=%d, 5.5 m/s crashed=%d"), bSoft ? 1 : 0, bHard ? 1 : 0));
	TestFalse(TEXT("1.5 m/s survives"), bSoft);
	TestTrue(TEXT("5.5 m/s breaks the gear"), bHard);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightNoNaN, "SpeedSeat.Flight.WildInputsNoNaN", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightNoNaN::RunTest(const FString&)
{
	FFlightModel M;
	Airborne(M, 90.f, 1.f);
	FRandomStream R(7);
	Fly(M, 60.f, [&](float)
	{
		M.Controls.Elevator = R.FRandRange(-1, 1);
		M.Controls.Aileron = R.FRandRange(-1, 1);
		M.Controls.Rudder = R.FRandRange(-1, 1);
		M.Controls.Throttle = R.FRand();
	});
	const bool bFinite = !M.PosNed.ContainsNaN() && !M.VelBody.ContainsNaN() && !M.Omega.ContainsNaN() && !M.Attitude.ContainsNaN();
	TestTrue(TEXT("state finite"), bFinite);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightSlopeRoll, "SpeedSeat.Flight.SlopeRollNoCrash", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightSlopeRoll::RunTest(const FString&)
{
	// physics critic R2-1: rolling down a 15 % grass slope at 25 m/s must not count as a hard landing
	FFlightModel M;
	FlatGround(M);
	const float Slope = 0.15f;
	M.GroundQuery = [Slope](const FVector& P)
	{
		FGroundSample S;
		S.GroundDown = P.X * Slope;   // ground falls away (NED z grows) to the north
		S.Normal = FVector(Slope, 0.f, -1.f).GetSafeNormal();
		return S;
	};
	M.ResetOnRunway(FVector::ZeroVector, 0.f);
	M.Attitude = FQuat(FVector(0, 1, 0), -FMath::Atan(Slope));
	M.VelBody = FVector(25.f, 0, 0);
	M.Controls.Throttle = 0.3f;
	M.ThrottleActual = 0.3f;
	Fly(M, 6.f, [&](float) { M.Controls.Elevator = -0.1f; });
	LogMeasure(FString::Printf(TEXT("MEASURE slope 15%% roll at 25 m/s: crashed=%d (%s), speed %.1f m/s"), M.bCrashed ? 1 : 0, *M.CrashReason, M.VelBody.Size()));
	TestFalse(TEXT("no crash rolling downhill"), M.bCrashed);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightTouchdownSink, "SpeedSeat.Flight.TouchdownSinkResets", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightTouchdownSink::RunTest(const FString&)
{
	// physics critic R2-2: a soft touchdown after a hard one reports its own (small) sink rate
	FFlightModel M;
	FlatGround(M);
	auto Drop = [&](float SinkMs)
	{
		M.ResetAirborne(FVector(0, 0, SinkMs > 2.f ? -1.6f : -1.25f), 0.f, 30.f);
		M.VelBody = FVector(30.f, 0.f, SinkMs);
		Fly(M, 2.f, [](float) {});
		return M.LastTouchdownSink;
	};
	const float Hard = Drop(3.5f);
	const float Soft = Drop(0.3f);
	LogMeasure(FString::Printf(TEXT("MEASURE touchdown sink hard %.2f m/s then soft %.2f m/s, crashed=%d"), Hard, Soft, M.bCrashed ? 1 : 0));
	TestTrue(TEXT("hard recorded"), Hard > 2.5f);
	TestTrue(TEXT("soft is small"), Soft < 1.5f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightFullPull, "SpeedSeat.Flight.FullPullHold", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightFullPull::RunTest(const FString&)
{
	// physics critic test 3: full back elevator for 30 s, idle, clean
	FFlightModel M;
	Airborne(M, 70.f, 0.f);
	float MinKt = 1e9f, MaxKt = 0.f, MaxSink = 0.f, T = 0.f, SumSink = 0.f, NSink = 0.f;
	Fly(M, 40.f, [&](float Dt)
	{
		T += Dt;
		M.Controls.Elevator = 1.f;
		float R, Pt, H;
		M.GetEulerDeg(R, Pt, H);
		M.Controls.Aileron = FMath::Clamp(-0.05f * R, -1.f, 1.f);
		if (T > 10.f) { MinKt = FMath::Min(MinKt, Ias(M)); MaxKt = FMath::Max(MaxKt, Ias(M)); MaxSink = FMath::Max(MaxSink, -Vs(M) * 196.85f); SumSink += -Vs(M) * 196.85f; NSink += 1.f; }
	});
	const bool bFinite = !M.PosNed.ContainsNaN() && !M.VelBody.ContainsNaN();
	LogMeasure(FString::Printf(TEXT("MEASURE full pull (10..40 s): %.0f..%.0f kt, mean sink %.0f fpm, peak %.0f fpm, crashed=%d"), MinKt, MaxKt, SumSink / FMath::Max(NSink, 1.f), MaxSink, M.bCrashed ? 1 : 0));
	TestTrue(TEXT("finite"), bFinite);
	TestFalse(TEXT("no crash"), M.bCrashed);
	TestTrue(TEXT("mean sink < 1500 fpm"), SumSink / FMath::Max(NSink, 1.f) < 1500.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightCrosswindTakeoff, "SpeedSeat.Flight.CrosswindTakeoff", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightCrosswindTakeoff::RunTest(const FString&)
{
	// physics critic R3-1: 10 kt and 15 kt from the right, wheel (auto-rudder) steers by the heading
	for (const float WindKt : { 10.f, 15.f })
	{
		FFlightModel M;
		FlatGround(M);
		M.WindNed = FVector(0.f, -WindKt * Kt, 0.f);   // from the right (east) when heading north
		M.ResetOnRunway(FVector::ZeroVector, 0.f);
		M.Controls.Throttle = 1.f;
		M.Controls.bAutoRudder = true;
		float LatAtLiftoff = -1.f, HdgAtLiftoff = 0.f;
		const float Dt = 1.f / 60.f;
		float T = 0.f, MaxRoll = 0.f;
		for (; T < 40.f && !M.bCrashed && LatAtLiftoff < 0.f; T += Dt)
		{
			float R, P, Hd;
			M.GetEulerDeg(R, P, Hd);
			const float Err = FMath::UnwindDegrees(Hd);
			// wheel pilot: heading + centre line, and keeps the wings level (rotation lifts the nose wheel, the wheel then rolls)
			M.Controls.Aileron = FMath::Clamp(-0.06f * Err - 0.6f * M.Omega.Z - 0.04f * M.PosNed.Y - 0.05f * R - 0.3f * M.Omega.X, -1.f, 1.f);
			if (Ias(M) > 55.f) M.Controls.Elevator = 0.45f;
			M.Step(Dt);
			MaxRoll = FMath::Max(MaxRoll, FMath::Abs(R));
			if (!M.bOnGround && M.PosNed.Z < -0.5f) { LatAtLiftoff = FMath::Abs(M.PosNed.Y); HdgAtLiftoff = Err; }
		}
		LogMeasure(FString::Printf(TEXT("MEASURE crosswind %.0f kt takeoff: lateral %.1f m, heading %.0f deg, t %.1f s, ias %.0f kt, max roll %.1f, crashed=%d (%s)"), WindKt, LatAtLiftoff, HdgAtLiftoff, T, Ias(M), MaxRoll, M.bCrashed ? 1 : 0, *M.CrashReason));
		TestFalse(TEXT("no crash"), M.bCrashed);
		TestTrue(TEXT("stays on the runway (10 m)"), LatAtLiftoff >= 0.f && LatAtLiftoff < 10.f);
		TestTrue(TEXT("wings stay level at rotation (< 15 deg)"), MaxRoll < 15.f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightCrosswindHandsOff, "SpeedSeat.Flight.CrosswindHandsOff", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightCrosswindHandsOff::RunTest(const FString&)
{
	// physics critic R4: wheel released (aileron 0) from 20 kt at full power for 8 s with the wind from the right.
	// A real aircraft weathervanes INTO the wind; the old AntiVane term turned it away and ran off the runway.
	// The active-pilot test above cannot see that feedback loop.
	for (const float WindKt : { 10.f, 15.f, 20.f })
	{
		FFlightModel M;
		FlatGround(M);
		M.WindNed = FVector(0.f, -WindKt * Kt, 0.f);   // from the right (east) when heading north
		M.ResetOnRunway(FVector::ZeroVector, 0.f);
		M.Controls.Throttle = 1.f;
		M.Controls.bAutoRudder = true;
		const float Dt = 1.f / 60.f;
		float T = 0.f, Released = -1.f, Hdg0 = 0.f, MaxDev = 0.f, Dev = 0.f;
		for (; T < 60.f && !M.bCrashed; T += Dt)
		{
			float R, P, Hd;
			M.GetEulerDeg(R, P, Hd);
			const float Err = FMath::UnwindDegrees(Hd);
			if (Released < 0.f)
			{
				// pilot holds the centre line until 20 kt over the ground, then lets go
				M.Controls.Aileron = FMath::Clamp(-0.06f * Err - 0.6f * M.Omega.Z - 0.04f * M.PosNed.Y, -1.f, 1.f);
				if (M.VelBody.X > 20.f * Kt) { Released = T; Hdg0 = Err; }
			}
			else
			{
				M.Controls.Aileron = 0.f;
				Dev = FMath::UnwindDegrees(Err - Hdg0);
				if (FMath::Abs(Dev) > FMath::Abs(MaxDev)) MaxDev = Dev;
				if (T - Released >= 8.f) break;
			}
			M.Step(Dt);
		}
		LogMeasure(FString::Printf(TEXT("MEASURE crosswind %.0f kt hands-off 8 s from 20 kt: heading change %+.1f deg (max %+.1f), lateral %.1f m, crashed=%d"), WindKt, Dev, MaxDev, M.PosNed.Y, M.bCrashed ? 1 : 0));
		TestFalse(TEXT("no crash"), M.bCrashed);
		TestTrue(TEXT("released"), Released > 0.f);
		TestTrue(TEXT("turns into the wind (right, +)"), Dev > 0.f);
		TestTrue(TEXT("|heading change| < 30 deg"), FMath::Abs(MaxDev) < 30.f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightDiffBrake, "SpeedSeat.Flight.DifferentialBrake", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightDiffBrake::RunTest(const FString&)
{
	// physics critic P5: toe brakes left/right. Taxi at 10 kt with a little power, then brake one side only.
	auto Taxi = [&](float L, float R, float Both, float& OutKt)
	{
		FFlightModel M;
		FlatGround(M);
		M.ResetOnRunway(FVector::ZeroVector, 0.f);
		M.VelBody = FVector(10.f * Kt, 0.f, 0.f);
		M.Controls.Throttle = M.ThrottleActual = 0.25f;
		Fly(M, 1.f, [](float) {});
		M.Controls.BrakeLeft = L;
		M.Controls.BrakeRight = R;
		M.Controls.Brake = Both;
		Fly(M, 4.f, [](float) {});
		float Ro, P, H;
		M.GetEulerDeg(Ro, P, H);
		OutKt = M.VelBody.X / Kt;
		return FMath::UnwindDegrees(H);
	};
	float KtL, KtR, KtN, KtB;
	const float HL = Taxi(1.f, 0.f, 0.f, KtL);
	const float HR = Taxi(0.f, 1.f, 0.f, KtR);
	const float HN = Taxi(0.f, 0.f, 0.f, KtN);
	const float HB = Taxi(0.f, 0.f, 1.f, KtB);
	LogMeasure(FString::Printf(TEXT("MEASURE taxi 10 kt, 4 s: left brake %+.0f deg %.1f kt, right brake %+.0f deg %.1f kt, none %+.1f deg %.1f kt, both %+.1f deg %.1f kt"), HL, KtL, HR, KtR, HN, KtN, HB, KtB));
	TestTrue(TEXT("left brake turns left by > 20 deg"), HL < -20.f);
	TestTrue(TEXT("right brake turns right by > 20 deg"), HR > 20.f);
	TestTrue(TEXT("no brake ~straight"), FMath::Abs(HN) < 5.f);
	TestTrue(TEXT("both brakes ~straight"), FMath::Abs(HB) < 5.f);
	TestTrue(TEXT("both brakes stop"), KtB < 1.f);
	TestTrue(TEXT("one brake slows"), KtL < KtN && KtR < KtN);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFlightThrottleLatch, "SpeedSeat.Flight.ThrottleLatch", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FFlightThrottleLatch::RunTest(const FString&)
{
	// physics critic P8: throttle pedal in "hold" mode
	FThrottleLatch L;
	const float Dt = 1.f / 60.f;
	float Out = 0.f;
	for (int32 I = 0; I < 60; ++I) Out = L.Update(I / 60.f * 0.8f, Dt, false, false);   // press to 80 %
	for (int32 I = 0; I < 60; ++I) Out = L.Update(0.f, Dt, false, false);                // foot off
	TestTrue(TEXT("held after release"), FMath::IsNearlyEqual(Out, 0.8f, 0.02f));
	Out = L.Update(0.95f, Dt, false, false);
	TestTrue(TEXT("pedal raises"), FMath::IsNearlyEqual(Out, 0.95f, 1e-4f));
	for (int32 I = 0; I < 60; ++I) Out = L.Update(0.f, Dt, true, false);                 // throttle_down 1 s
	TestTrue(TEXT("throttle_down lowers 0.4/s"), FMath::IsNearlyEqual(Out, 0.55f, 0.02f));
	for (int32 I = 0; I < 120; ++I) Out = L.Update(0.5f, Dt, true, false);
	TestTrue(TEXT("never below the pedal"), FMath::IsNearlyEqual(Out, 0.5f, 1e-4f));
	Out = L.Update(0.1f, Dt, false, true);
	TestTrue(TEXT("reset drops to the pedal"), FMath::IsNearlyEqual(Out, 0.1f, 1e-4f));
	Out = L.Update(-0.5f, Dt, false, true);
	TestTrue(TEXT("clamped"), Out == 0.f);
	LogMeasure(TEXT("MEASURE throttle latch: hold, raise, lower 0.4/s, floor at pedal, reset ok"));
	return true;
}

#endif
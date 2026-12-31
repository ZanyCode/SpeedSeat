#include "PlayerModel.h"
#include "SpeedSeatTelemetry.h"
#include "HAL/PlatformProcess.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/DateTime.h"
#include "Misc/Parse.h"

#if WITH_DEV_AUTOMATION_TESTS

/**
 * Real-time flight (take-off, rolls, hard turns, landing) through the real telemetry sender, for Tools/seat_packets.py.
 * Only with -telemetryport=<port> on the command line and never on 20777, so that a test run cannot move the seat.
 * -seatflight=cessna flies the same programme with the Cessna for comparison (steep turns to both sides instead of rolls).
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSeatFlightTest, "SpeedSeat.Seat.FlightPackets",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FSeatFlightTest::RunTest(const FString&)
{
	int32 Port = 0;
	if (!FParse::Value(FCommandLine::Get(), TEXT("telemetryport="), Port) || Port == 20777)
	{
		AddInfo(TEXT("skipped: needs -telemetryport=<port other than 20777>"));
		return true;
	}
	FString Craft;
	FParse::Value(FCommandLine::Get(), TEXT("seatflight="), Craft);
	const bool bJet = Craft != TEXT("cessna");
	FPlayerModel M;
	M.bJet = bJet;
	M.GroundQuery = [](const FVector&) { FGroundSample G; G.bRunway = true; return G; };
	FSpeedSeatTelemetry Tele;
	if (!TestEqual(TEXT("test port"), Tele.Port, Port)) return false;
	Tele.bEnabled = true;
	Tele.Strength = 1.f;
	Tele.Jet = M.Jet();

	const float Dt = 1.f / 60.f;
	double Next = FPlatformTime::Seconds();
	auto Phase = [&](const TCHAR* Name, float Seconds, TFunctionRef<void(float, float, float)> Fly)
	{
		const FDateTime Now = FDateTime::UtcNow();
		UE_LOG(LogTemp, Display, TEXT("SeatPhase %s %.3f"), Name, double(Now.ToUnixTimestamp()) + Now.GetMillisecond() * 0.001);
		for (float T = 0.f; T < Seconds && !M.bCrashed; T += Dt)
		{
			float Roll, Pitch, Heading;
			M.GetEulerDeg(Roll, Pitch, Heading);
			Fly(T, Roll, Pitch);
			M.Step(Dt);
			Tele.Tick(Dt, M, true, false, FVector(M.PosNed.X, M.PosNed.Y, -M.PosNed.Z) * 100.0);
			Next += Dt;
			const double Wait = Next - FPlatformTime::Seconds();
			if (Wait > 0.0) FPlatformProcess::SleepNoStats(float(Wait));
		}
	};

	M.ResetOnRunway(FVector::ZeroVector, 0.f);
	M.Controls = FFlightControls();
	Phase(TEXT("stand"), 5.f, [&](float, float, float) {});
	Phase(TEXT("takeoff"), bJet ? 16.f : 30.f, [&](float, float Roll, float Pitch)
	{
		M.Controls.Throttle = 1.f;
		M.Controls.Aileron = FMath::Clamp(-0.03f * Roll, -0.5f, 0.5f);
		M.Controls.Elevator = M.IasMs > (bJet ? 65.f : 30.f) && Pitch < 10.f ? 0.5f : 0.f;
	});
	if (bJet) M.bGearDown = false;
	M.ResetAirborne(FVector(0, 0, -1500.f), 0.f, bJet ? 190.f : 55.f);
	Phase(TEXT("rolls"), 12.f, [&](float T, float Roll, float)
	{
		M.Controls.Throttle = 0.7f;
		M.Controls.Elevator = 0.f;
		const float Side = FMath::Fmod(T, 6.f) < 3.f ? 1.f : -1.f;
		M.Controls.Aileron = bJet ? Side : FMath::Clamp(0.05f * (Side * 45.f - Roll), -1.f, 1.f);
	});
	Phase(TEXT("turns"), 20.f, [&](float T, float Roll, float)
	{
		// hard turns left and right, stick far back, full power
		const float Side = FMath::Fmod(T, 10.f) < 5.f ? 1.f : -1.f;
		M.Controls.Throttle = 1.f;
		M.Controls.Aileron = FMath::Clamp(0.04f * (Side * (bJet ? 75.f : 60.f) - Roll), -1.f, 1.f);
		M.Controls.Elevator = bJet ? 1.f : 0.35f;
	});
	int32 Struck = 0;
	Phase(TEXT("rockets"), 10.f, [&](float T, float Roll, float)
	{
		// the arcade fight: two hits 4 s apart, as in ACessnaPawn::HitByRocket
		if (T > 2.f + 4.f * Struck && Struck < 2)
		{
			const float Side = Struck++ ? -1.f : 1.f;
			M.Omega += bJet ? FVector(1.2f * Side, 0.15f, 0.05f * Side) : FVector(0.9f * Side, -0.15f, 0.2f * Side);
			M.LastImpactSpeed = 3.f;
			++M.ImpactCount;
		}
		M.Controls.Throttle = 0.7f;
		M.Controls.Elevator = 0.f;
		M.Controls.Aileron = FMath::Clamp(-0.03f * Roll, -0.5f, 0.5f);
	});
	M.ResetAirborne(FVector(-1500.f, 0, -82.f), 0.f, bJet ? 74.f : 34.f);
	if (bJet) M.bGearDown = true;
	M.Controls = FFlightControls();
	const int32 Before = M.TouchdownCount;
	Phase(TEXT("landing"), bJet ? 45.f : 65.f, [&](float, float Roll, float)
	{
		const float H = -M.PosNed.Z - (bJet ? 2.2f : 1.3f), Vs = -M.VelWorld().Z;
		M.Controls.Aileron = FMath::Clamp(-0.03f * Roll, -0.5f, 0.5f);
		if (M.TouchdownCount > Before)
		{
			M.Controls.Throttle = 0.f;
			M.Controls.Elevator = 0.f;
			M.Controls.Brake = 1.f;
			return;
		}
		const float Approach = bJet ? 74.f : 33.f;
		const float Want = H > 12.f ? -0.052f * Approach + FMath::Clamp((-M.PosNed.X * 0.0524f + 1.f - H) * 0.15f, -2.f, 2.f) : -1.2f;
		M.Controls.Elevator = FMath::Clamp((Want - Vs) * 0.05f, -0.4f, 0.4f);
		M.Controls.Throttle = FMath::Clamp(0.42f + ((bJet ? 72.f : 33.f) - M.IasMs) * 0.05f, 0.f, 0.8f);
	});
	const FDateTime End = FDateTime::UtcNow();
	UE_LOG(LogTemp, Display, TEXT("SeatPhase end %.3f"), double(End.ToUnixTimestamp()) + End.GetMillisecond() * 0.001);
	AddInfo(FString::Printf(TEXT("%s: touchdowns %d, sink %.1f m/s, crashed %d %s, speed at the end %.1f m/s"), bJet ? TEXT("jet") : TEXT("cessna"),
		M.TouchdownCount - Before, M.LastTouchdownSink, M.bCrashed ? 1 : 0, *M.CrashReason, M.IasMs));
	if (bJet) TestFalse(TEXT("crashed"), M.bCrashed);   // the simple landing script above is made for the jet; the Cessna lands hard with it
	return true;
}

#endif

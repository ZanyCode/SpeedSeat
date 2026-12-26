#include "FlightNetState.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	constexpr EAutomationTestFlags NetFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FNetMotionTest, "SpeedSeat.Net.Motion", NetFlags)
bool FNetMotionTest::RunTest(const FString&)
{
	// a steep turn at 55 m/s, 60 packets a second through a bad WLAN: 2-40 ms late, every tenth lost, clocks 1000 s apart
	const double R = 180.0, Speed = 55.0, W = Speed / R;
	auto Truth = [&](double T) { return FVector(R * FMath::Sin(W * T), R * (1.0 - FMath::Cos(W * T)), -300.0); };
	FRandomStream Rng(7);
	FNetMotion M;
	struct FOnWay { double At; FNetState S; };
	TArray<FOnWay> Way;
	double MaxErr = 0.0, MaxStep = 0.0, NextSend = 0.0;
	FVector Prev = FVector::ZeroVector;
	uint32 Seq = 0;
	for (double T = 0.0; T < 20.0; T += 1.0 / 90.0)
	{
		if (T >= NextSend)
		{
			NextSend += 1.0 / 60.0;
			FNetState S;
			S.Type = FNetState::State;
			S.Seq = ++Seq;
			S.Time = T + 1000.0;
			const FVector P = Truth(T);
			for (int32 i = 0; i < 3; ++i) S.Pos[i] = float(P[i]);
			S.Vel[0] = float(Speed * FMath::Cos(W * T));
			S.Vel[1] = float(Speed * FMath::Sin(W * T));
			S.Omega[2] = float(W);
			const FQuat Q(FVector(0, 0, 1), W * T);
			S.Att[2] = float(Q.Z);
			S.Att[3] = float(Q.W);
			TestTrue(TEXT("sane"), S.IsSane());
			if (Rng.FRand() > 0.1f) Way.Add({ T + Rng.FRandRange(0.002f, 0.04f), S });
		}
		for (int32 i = 0; i < Way.Num();) if (Way[i].At <= T) { M.Push(Way[i].S, T); Way.RemoveAt(i); } else ++i;
		if (!M.bValid) continue;
		FVector P;
		FQuat Q;
		bool bJump;
		M.Sample(T, 1.f / 90.f, P, Q, bJump);
		if (T > 2.0)
		{
			MaxErr = FMath::Max(MaxErr, FVector::Dist(P, Truth(T)));
			MaxStep = FMath::Max(MaxStep, FMath::Abs(FVector::Dist(P, Prev) - Speed / 90.0));
			TestFalse(TEXT("no jump in flight"), bJump);
		}
		Prev = P;
	}
	AddInfo(FString::Printf(TEXT("largest error %.2f m, largest unevenness %.3f m per frame"), MaxErr, MaxStep));
	TestTrue(TEXT("shown where it is"), MaxErr < 0.8);
	TestTrue(TEXT("moves evenly"), MaxStep < 0.1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FNetSaneTest, "SpeedSeat.Net.BadPackets", NetFlags)
bool FNetSaneTest::RunTest(const FString&)
{
	FNetState S;
	TestTrue(TEXT("default"), S.IsSane());
	S.Craft = 99;
	TestFalse(TEXT("unknown craft"), S.IsSane());
	S = FNetState();
	const float Nan = NAN;
	FMemory::Memcpy(&S.Vel[1], &Nan, 4);
	TestFalse(TEXT("not a number"), S.IsSane());
	S = FNetState();
	S.Att[3] = 0.f;
	TestFalse(TEXT("no attitude"), S.IsSane());

	FNetMotion M;
	S = FNetState();
	S.Seq = 5;
	TestTrue(TEXT("first"), M.Push(S, 1.0));
	TestFalse(TEXT("doubled"), M.Push(S, 1.01));
	S.Seq = 4;
	TestFalse(TEXT("late"), M.Push(S, 1.02));
	S.Seq = 6;
	S.Pos[0] = 500.f;
	S.Jumps = 1;
	M.Push(S, 1.03);
	FVector P;
	FQuat Q;
	bool bJump = false;
	M.Sample(1.03, 0.01f, P, Q, bJump);
	TestTrue(TEXT("jumps after a restart"), bJump && FMath::IsNearlyEqual(P.X, 500.0, 0.1));
	return true;
}
#endif

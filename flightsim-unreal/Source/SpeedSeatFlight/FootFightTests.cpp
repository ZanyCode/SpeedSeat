#include "FootRules.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	/** A flat yard with doors round it and nothing to hide behind. */
	void Yard(FFootRules& R)
	{
		for (int32 K = 0; K < 12; ++K) R.World.Doors.Add(FVector(FMath::Cos(K * 0.5236), FMath::Sin(K * 0.5236), 0.0) * 3000.0);
		R.World.Trace = [](const FVector& A, const FVector& B, FVector& At, FVector& N, FName& What)
		{
			if (B.Z >= 0.0 || A.Z <= 0.0) return false;
			At = FMath::Lerp(A, B, A.Z / (A.Z - B.Z));
			N = FVector(0, 0, 1);
			What = TEXT("sand");
			return true;
		};
		R.World.Stand = [](FVector& P) { P.Z = 0.0; return true; };
		R.World.Way = [](const FVector&, const FVector& B, TArray<FVector>& Out) { Out.Add(B); return true; };
	}
}

/** A sure shot beats all three waves; somebody who only stands there is knocked out, wakes up, and nobody who was out comes back. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFootRulesTest, "SpeedSeat.Fort.Foot", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FFootRulesTest::RunTest(const FString&)
{
	constexpr float Dt = 1.f / 60.f;
	FFootRules R;
	Yard(R);
	R.Start(7);
	int32 Hits = 0, Heads = 0, Outs = 0, Waves = 0, Wins = 0;
	float Time = 0.f;
	for (; Time < 600.f && R.Phase != EFootPhase::Won; Time += Dt)
	{
		FFootInput In;
		const FFootEnemy* Best = nullptr;
		for (const FFootEnemy& E : R.Enemies) if (E.IsUp() && (!Best || E.Pos.SizeSquared() < Best->Pos.SizeSquared())) Best = &E;
		if (Best) In.Look = (Best->Head - In.Eye).GetSafeNormal();
		In.bFire = Best != nullptr;
		R.Step(Dt, Dt, In);
		for (const FFootEvent& E : R.Events)
		{
			Hits += E.Kind == FFootEvent::Hit;
			Heads += E.Kind == FFootEvent::Hit && E.HitInfo.Part == EFootPart::Head;
			Outs += E.Kind == FFootEvent::Hit && E.HitInfo.bOut;
			Waves += E.Kind == FFootEvent::Wave;
			Wins += E.Kind == FFootEvent::Phase && E.New == EFootPhase::Won;
		}
	}
	AddInfo(FString::Printf(TEXT("sure shot: %.0f s, %d hits, %d heads, %d out"), Time, Hits, Heads, Outs));
	TestEqual(TEXT("won once"), Wins, 1);
	TestEqual(TEXT("waves"), Waves, FFootRules::Waves);
	TestEqual(TEXT("each soldier is out once"), Outs, R.Player.OutToWin);
	TestTrue(TEXT("hits the heads"), Heads > 10);

	FFootRules Lazy;
	Yard(Lazy);
	Lazy.Start(3);
	int32 Downs = 0, Wakes = 0;
	for (Time = 0.f; Time < 240.f && Wakes < 2; Time += Dt)
	{
		Lazy.Step(Dt, Dt, FFootInput());
		for (const FFootEvent& E : Lazy.Events) { Downs += E.Kind == FFootEvent::Phase && E.New == EFootPhase::Down; Wakes += E.Kind == FFootEvent::Wake; }
	}
	AddInfo(FString::Printf(TEXT("who only stands there wakes up for the second time after %.0f s"), Time));
	TestEqual(TEXT("down as often as awake"), Downs, Wakes);
	TestEqual(TEXT("knocked out twice"), Wakes, 2);
	TestTrue(TEXT("healthy after waking up"), Lazy.Player.Health > 0.99f);
	TestTrue(TEXT("never more than allowed"), Lazy.Up() <= FFootRules::MostUp);
	return true;
}

#endif

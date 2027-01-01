// The arcade fight around Isla Tormenta, whole flights in fast motion with the flight models of the game (FortPilot.h flies).
// Without the engine, in seconds:  python Tools/fight_desk/run.py
// Run:  UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecCmds="Automation RunTests SpeedSeat.Fort.Fight;Quit" -unattended -nullrhi

#include "Misc/AutomationTest.h"
#ifndef SSF_DESK
#include "Dom/JsonObject.h"
#include "FlightControls.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#endif
#include "FortPilot.h"
#include "SeatMotion.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	constexpr auto FightFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter;

	/** One flight, over open sea as far as the aircraft knows. */
	struct FBout
	{
		FPlayerModel M;
		FFortFight F;
		FFortPilot Pilot;
		FSeatMotion Seat;
		FAutomationTestBase* bTell = nullptr;
		bool bOnlyStraightFlares = false;
		float Time = 0.f, Warned = -1.f, FirstRocket = -1.f, LastHit = -100.f, ShortestGap = 1e9f, DownAt = -1.f, DoneAt = -1.f;
		int32 Launched = 0, HitCount = 0, Most = 0, Missiles = 0, FlareCount = 0, Destroyed = 0, AfterDone = 0;
		float ShortestCrew = 1e9f, MaxSeatRateX = 0.f, MaxSeatRateY = 0.f, MaxSeatY = 0.f;
		TMap<int32, float> UnderFire;
		TArray<float> Bangs;

		FBout(ECraft Craft, FFortPilot::EHow How, float BearingDeg, float Height = 300.f, float From = 6500.f)
		{
			M.SetCraft(Craft);
			M.GroundQuery = [](const FVector&) { FGroundSample G; G.bWater = true; return G; };
			const FVector C = UFortState::Centre * 0.01, Out(FMath::Cos(FMath::DegreesToRadians(BearingDeg)), FMath::Sin(FMath::DegreesToRadians(BearingDeg)), 0);
			const FVector P = C + Out * From;
			M.ResetAirborne(FVector(P.X, P.Y, -Height), BearingDeg + 180.f, Craft == ECraft::Jet ? 190.f : 54.f);
			if (Craft == ECraft::Jet) M.bGearDown = false;
			Pilot.How = How;
			Pilot.CruiseHeight = Height;
			Seat.Jet = M.Jet();
		}

		void Step(float Dt)
		{
			Time += Dt;
			FFortPlayer Keys;
			Pilot.Fly(M, F, Dt, Keys);
			if (bOnlyStraightFlares) for (const FFortFight::FRocket& R : F.Rockets) Keys.bFlares |= !R.IsLost() && R.TimeToGo < 3.f;
			M.Step(Dt);
			FFortPlayer P = FFortPilot::Player(M);
			P.bFireMissile = Keys.bFireMissile;
			P.bCannon = Keys.bCannon;
			P.bFlares = Keys.bFlares;
			F.Step(Dt, P);
			if (bTell && M.bJet && int32(Time / 4.f) != int32((Time - Dt) / 4.f)) { float R, Q, H; M.GetEulerDeg(R, Q, H); const FVector C = FFortPilot::Pos(M) - UFortState::Centre * 0.01; bTell->AddInfo(FString::Printf(TEXT("    %3.0f s: at %6.0f %6.0f %5.0f, heading %4.0f, bank %4.0f, pitch %3.0f, %3.0f m/s, goal %d, out %d, target %d, rounds %d"), Time, C.X, C.Y, C.Z, H, R, Q, M.VelWorld().Size(), Pilot.Goal, Pilot.bOut, F.Arms.Target, int32(F.Arms.Rounds))); }
			if (F.Warning && Warned < 0.f) Warned = Time;
			Most = FMath::Max(Most, F.Rockets.Num());
			for (const FFortSite& S : F.Sites) if (S.bUnderFire) UnderFire.FindOrAdd(S.Id, Time); else if (S.bAlive) UnderFire.Remove(S.Id);
			for (const FFortEvent& E : F.Events)
			{
				if (E.Kind == FFortEvent::Launch && E.Threat.bAtPlayer) { ++Launched; if (FirstRocket < 0.f) FirstRocket = Time; if (DoneAt >= 0.f) ++AfterDone; }
				if (E.Kind == FFortEvent::Launch && !E.Threat.bAtPlayer) ++Missiles;
				if (E.Kind == FFortEvent::Flares) ++FlareCount;
				if (E.Kind == FFortEvent::SiteDestroyed)
				{
					++Destroyed;
					Bangs.Add(Time);
					ShortestCrew = FMath::Min(ShortestCrew, Time - UnderFire.FindRef(E.Site));
					if (F.Left() == 0) DoneAt = Time;
				}
				if (E.Kind != FFortEvent::Hit) continue;
				++HitCount;
				if (bTell) { float R, Q, H; M.GetEulerDeg(R, Q, H); FAutomationTestBase* T = bTell; T->AddInfo(FString::Printf(TEXT("    hit at %.1f s: bank %.0f, pitch %.0f, %.1f g, %.0f m/s, height %.0f"), Time, R, Q, M.LoadFactor, M.VelWorld().Size(), -M.PosNed.Z)); }
				ShortestGap = FMath::Min(ShortestGap, Time - LastHit);
				LastHit = Time;
				// as ACessnaPawn::HitByRocket
				const float Side = HitCount % 2 ? 1.f : -1.f;
				M.Omega += M.bJet ? FVector(1.2f * Side, 0.15f, 0.05f * Side) : FVector(0.9f * Side, -0.15f, 0.2f * Side);
				M.LastImpactSpeed = 3.f;
				++M.ImpactCount;
				M.PowerLeft = 1.f - 0.3f * F.PlayerDamage();
				if (E.bOnTarget) { M.bCrashed = true; DownAt = Time; }
			}
			const FVector2D Before = Seat.Cues();
			Seat.Advance(Dt, M, !M.bCrashed, FFortPilot::Pos(M) * 100.0);
			MaxSeatRateX = FMath::Max(MaxSeatRateX, float(FMath::Abs(Seat.Cues().X - Before.X)) / Dt);
			MaxSeatRateY = FMath::Max(MaxSeatRateY, float(FMath::Abs(Seat.Cues().Y - Before.Y)) / Dt);
			MaxSeatY = FMath::Max(MaxSeatY, float(FMath::Abs(Seat.Cues().Y)));
		}
		void Run(float Seconds, float Fps = 60.f) { for (float End = Time + Seconds; Time < End && !M.bCrashed;) Step(1.f / Fps); }
	};
}

#ifndef SSF_DESK
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightPlacesTest, "SpeedSeat.Fort.Fight.Places", FightFlags)
bool FFightPlacesTest::RunTest(const FString&)
{
	FString Text;
	TSharedPtr<FJsonObject> J;
	if (!FFileHelper::LoadFileToString(Text, *FPaths::Combine(FPaths::ProjectDir(), TEXT("Tools/fort_layout.json"))) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), J)) { AddInfo(TEXT("skipped: no fort_layout.json")); return true; }
	const TArray<FFortSite> Sites = FFortFight::Places();
	const auto& List = J->GetArrayField(TEXT("launchers"));
	TestEqual(TEXT("launchers"), List.Num(), Sites.Num());
	for (int32 i = 0; i < FMath::Min(List.Num(), Sites.Num()); ++i)
	{
		const auto O = List[i]->AsObject();
		const auto& P = O->GetArrayField(TEXT("pos"));
		TestEqual(TEXT("name"), Sites[i].Name, O->GetStringField(TEXT("name")));
		TestTrue(TEXT("place of ") + Sites[i].Name, FVector::Dist2D(Sites[i].Pos, UFortState::Centre + FVector(P[0]->AsNumber(), P[1]->AsNumber(), 0) * 100.0) < 100.0);
	}
	return true;
}


IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightKeysTest, "SpeedSeat.Fort.Fight.Keys", FightFlags)
bool FFightKeysTest::RunTest(const FString&)
{
	const FString File = FPaths::CreateTempFilename(*FPaths::ProjectIntermediateDir(), TEXT("fight_test"), TEXT(".ini"));
	auto Load = [&](const TCHAR* Text) { FFileHelper::SaveStringToFile(Text, *File); FFlightControlsInput In; In.ConfigFile = File; In.Load(); return In.KeyText("fire_cannon") + TEXT("|") + In.KeyText("fire_missile") + TEXT("|") + In.KeyText("flares") + TEXT("|") + In.ButtonText("fire_cannon") + TEXT("|") + In.KeyText("jump"); };
	IFileManager::Get().Delete(*File);
	{
		FFlightControlsInput In;
		In.ConfigFile = File;
		In.Load();
		for (const FName A : { FName("fire_cannon"), FName("fire_missile"), FName("flares") }) TestFalse(TEXT("a new file has them all"), In.KeyText(A).IsEmpty());
		TestEqual(TEXT("nothing is reported as bound twice"), In.DoubleBindings().Num(), 0);
		In.AssignKey("fire_cannon", EKeys::SpaceBar);
		TestFalse(TEXT("jumping keeps the key it shares with the cannon"), In.KeyText("jump").IsEmpty());
		In.AssignKey("fire_cannon", EKeys::G);
		In.AssignKey("flaps_down", EKeys::G);
		TestTrue(TEXT("but not with something the jet has too"), In.KeyText("fire_cannon").IsEmpty());
	}
	const FString Old = Load(TEXT("[keys]\nreset = R\njump = SpaceBar\n[buttons_t150]\ndevice = \"T150|TMX\"\nparking_brake = 3\n"));
	AddInfo(TEXT("an old file gets: ") + Old);
	TestFalse(TEXT("an old file gets the keys"), Old.StartsWith(TEXT("|")) || Old.Contains(TEXT("||")));
	const FString Own = Load(TEXT("[keys]\nreset = X\njump = SpaceBar\n"));
	TestTrue(TEXT("a key that is in use stays where it is"), Own.Contains(TEXT("||")));
	IFileManager::Get().Delete(*File);
	return true;
}
#endif

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightCessnaTest, "SpeedSeat.Fort.Fight.Cessna", FightFlags)
bool FFightCessnaTest::RunTest(const FString&)
{
	using EHow = FFortPilot::EHow;
	int32 DodgeRockets = 0, DodgeHits = 0;
	for (int32 B = 0; B < 360; B += 30)
	{
		{
			FBout R(ECraft::Cessna, EHow::Straight, float(B));
			R.Run(260.f);
			AddInfo(FString::Printf(TEXT("%3d straight: warned at %.0f s, first rocket %.1f s later, %d rockets, %d hits (closest %.1f s apart), down after %.0f s"), B, R.Warned, R.FirstRocket - R.Warned, R.Launched, R.HitCount, R.ShortestGap, R.DownAt));
			TestTrue(FString::Printf(TEXT("%d: warned"), B), R.Warned > 0.f);
			TestTrue(FString::Printf(TEXT("%d: 8 s before the first rocket"), B), R.FirstRocket - R.Warned >= 8.f);
			TestTrue(FString::Printf(TEXT("%d: flying straight on ends it"), B), R.HitCount == 3 && R.M.bCrashed);
			TestTrue(FString::Printf(TEXT("%d: two rockets at most, was %d"), B, R.Most), R.Most <= 2);
			TestTrue(FString::Printf(TEXT("%d: hits 3 s apart"), B), R.ShortestGap >= 3.f);
		}
		for (const float Reaction : { 1.f, 3.f, 6.f })
		{
			FBout R(ECraft::Cessna, EHow::Away, float(B));
			R.Pilot.Reaction = Reaction;
			R.Run(200.f);
			TestTrue(FString::Printf(TEXT("%d: turned away %.0f s after the warning and got away (%d rockets, %d hits)"), B, Reaction, R.Launched, R.HitCount), R.HitCount == 0 && R.F.Warning == 0);
		}
		{
			FBout R(ECraft::Cessna, EHow::Dodge, float(B));
			R.bTell = this;
			R.Run(150.f);
			DodgeRockets += R.Launched;
			DodgeHits += R.HitCount;
			TestTrue(FString::Printf(TEXT("%d: hard turns, %d rockets, %d hits"), B, R.Launched, R.HitCount), R.HitCount <= 1 && !R.M.bCrashed);
		}
		{
			FBout R(ECraft::Cessna, EHow::Sneak, float(B), 42.f);
			R.Run(260.f);
			TestTrue(FString::Printf(TEXT("%d: low over the water nobody sees him"), B), R.Warned < 0.f && R.Launched == 0 && !R.M.bCrashed);
		}
	}
	AddInfo(FString::Printf(TEXT("hard turns: %d hits of %d rockets"), DodgeHits, DodgeRockets));
	TestTrue(TEXT("a hard turn shakes a rocket off, 19 of 20 times"), DodgeRockets > 20 && DodgeHits * 20 <= DodgeRockets);

	// frame rates of the laptop and of a fast PC
	for (const float Fps : { 20.f, 144.f })
	{
		FBout R(ECraft::Cessna, EHow::Straight, 200.f), D(ECraft::Cessna, EHow::Dodge, 200.f);
		R.Run(260.f, Fps);
		D.Run(120.f, Fps);
		TestTrue(FString::Printf(TEXT("the same at %.0f fps: %d and %d hits"), Fps, R.HitCount, D.HitCount), R.HitCount == 3 && D.HitCount <= 1);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightJetTest, "SpeedSeat.Fort.Fight.Eurofighter", FightFlags)
bool FFightJetTest::RunTest(const FString&)
{
	using EHow = FFortPilot::EHow;
	for (int32 B = 0; B < 360; B += 60)
	{
		for (const EHow How : { EHow::Attack, EHow::Guns })
		{
			FBout R(ECraft::Jet, How, float(B), 450.f, 7000.f);
			if (How == EHow::Guns && B == 0) R.bTell = this;
			R.Run(600.f);
			TestFalse(TEXT("flew into the sea"), R.M.bCrashed);
			FString Bangs;
			for (const float T : R.Bangs) Bangs += FString::Printf(TEXT(" %.0f"), T);
			AddInfo(FString::Printf(TEXT("%3d %s: all out after %.0f s (at%s), %d missiles, %d flares, %d rockets, %d hits, crew had %.1f s"), B, How == EHow::Attack ? TEXT("missiles and cannon") : TEXT("cannon only"), R.DoneAt, *Bangs, R.Missiles, R.FlareCount, R.Launched, R.HitCount, R.ShortestCrew));
			TestTrue(FString::Printf(TEXT("%d: all six are out in a few minutes"), B), R.DoneAt > 0.f && R.DoneAt < 420.f);
			TestTrue(TEXT("given up"), R.F.Alert == EFortAlert::Disarmed && R.F.Warning == 0);
			TestEqual(TEXT("no rocket afterwards"), R.AfterDone, 0);
			TestTrue(TEXT("the crew had 5 s"), R.ShortestCrew >= 4.95f);
			TestTrue(TEXT("two rockets at most"), R.Most <= 2);
			// after a crash or in another aircraft they are still gone
			R.F.Clear();
			R.F.Rest(1.f, true);
			TestEqual(TEXT("ammunition is back"), R.F.Arms.Missiles, FFortArmoury::FullMissiles);
			TestEqual(TEXT("they stay out"), R.F.Left(), 0);
			TestTrue(TEXT("still friendly"), R.F.Alert == EFortAlert::Disarmed);
			R.F.Rearm();
			TestTrue(TEXT("Werfer wieder aufstellen"), R.F.Left() == 6 && R.F.Alert == EFortAlert::Calm && R.F.Sites[0].Health == 1.f && R.F.Sites[0].Rockets == 4);
		}
		FBout S(ECraft::Jet, EHow::Straight, float(B), 500.f), T(ECraft::Jet, EHow::Straight, float(B), 500.f), D(ECraft::Jet, EHow::Dodge, float(B), 700.f);
		T.bOnlyStraightFlares = true;
		S.Run(55.f);
		T.Run(55.f);
		D.Run(90.f);
		AddInfo(FString::Printf(TEXT("%3d straight through: %d rockets, %d hits; with flares %d rockets, %d hits; hard turns %d rockets, %d hits"), B, S.Launched, S.HitCount, T.Launched, T.HitCount, D.Launched, D.HitCount));
		TestTrue(TEXT("the warning first"), S.Launched == 0 || S.FirstRocket - S.Warned >= 8.f);
		TestTrue(TEXT("straight through is hit"), S.HitCount >= 1);
		TestEqual(TEXT("flares shake off"), T.HitCount, 0);
		TestEqual(TEXT("so does a hard turn"), D.HitCount, 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightRulesTest, "SpeedSeat.Fort.Fight.Rules", FightFlags)
bool FFightRulesTest::RunTest(const FString&)
{
	const FVector C = UFortState::Centre * 0.01;
	constexpr float Dt = 1.f / 60.f;
	auto Hover = [&](FFortFight& F, FFortPlayer P, float Seconds, int32& Rockets, int32& Seen)
	{
		Rockets = Seen = 0;
		for (float T = 0.f; T < Seconds; T += Dt)
		{
			F.Step(Dt, P);
			P.bFireMissile = false;
			Seen += F.Warning > 0;
			for (const FFortEvent& E : F.Events) Rockets += E.Kind == FFortEvent::Launch && E.Threat.bAtPlayer;
		}
	};
	FFortPlayer P;
	P.Pos = C + FVector(-900, 0, 200);
	P.Vel = FVector(50, 0, 0);
	P.Height = 200.f;
	int32 Rockets, Seen;
	{ FFortFight F; Hover(F, P, 60.f, Rockets, Seen); TestTrue(TEXT("in the air over the island they fire"), Rockets > 0); }
	{ FFortFight F; FFortPlayer Q = P; Q.bTarget = false; Hover(F, Q, 120.f, Rockets, Seen); TestTrue(TEXT("nobody is fired at on the ground, on foot or in a car"), Rockets == 0 && Seen == 0); }
	{ FFortFight F; F.bHostile = false; Hover(F, P, 120.f, Rockets, Seen); TestTrue(TEXT("a peaceful garrison never fires"), Rockets == 0 && Seen == 0 && F.Alert == EFortAlert::Calm); }
	{ FFortFight F; FFortPlayer Q = P; Q.Pos.Z = Q.Height = 59.f; Hover(F, Q, 60.f, Rockets, Seen); TestTrue(TEXT("59 m over water is not seen"), Seen == 0); }
	{ FFortFight F; FFortPlayer Q = P; Q.Pos.Z = Q.Height = 61.f; Hover(F, Q, 2.f, Rockets, Seen); TestTrue(TEXT("61 m is"), Seen > 0); }
	{
		// lands with a rocket behind him
		FFortFight F;
		Hover(F, P, 9.f, Rockets, Seen);
		TestTrue(TEXT("one is on its way"), F.Rockets.Num() > 0);
		FFortPlayer Q = P;
		Q.bTarget = false;
		Hover(F, Q, 4.f, Rockets, Seen);
		TestTrue(TEXT("it leaves him alone once he stands"), F.Rockets.Num() == 0 && F.Hits == 0);
		Hover(F, Q, 25.f, Rockets, Seen);
		TestTrue(TEXT("they calm down"), F.Alert == EFortAlert::Calm);
	}
	{
		// one missile does half, the second ends it; damage does not come back after leaving
		FFortFight F;
		FFortPlayer Q = P;
		Q.bJet = true;
		const FVector At = F.Sites[2].Pos * 0.01;
		Q.Pos = At + FVector(-2500, 0, 400);
		Q.Fwd = (At - Q.Pos).GetSafeNormal();
		Q.Vel = FVector::ZeroVector;
		Q.bFireMissile = true;
		Hover(F, Q, 0.5f, Rockets, Seen);
		TestEqual(TEXT("no missile without a lock"), F.Arms.Missiles, FFortArmoury::FullMissiles);
		Hover(F, Q, 0.8f, Rockets, Seen);
		TestTrue(TEXT("locked after a second"), F.Arms.Lock >= 1.f && F.Arms.Target == 3);
		Hover(F, Q, 1.f, Rockets, Seen);
		TestEqual(TEXT("fired"), F.Arms.Missiles, FFortArmoury::FullMissiles - 1);
		TestTrue(TEXT("the crew knows"), F.Site(3)->bUnderFire);
		Q.bFireMissile = false;
		Hover(F, Q, 10.f, Rockets, Seen);
		TestTrue(TEXT("half"), F.Site(3)->bAlive && FMath::IsNearlyEqual(F.Site(3)->Health, 0.5f, 0.01f));
		F.Clear();
		TestTrue(TEXT("stays half"), FMath::IsNearlyEqual(F.Site(3)->Health, 0.5f, 0.01f));
		Hover(F, Q, 1.5f, Rockets, Seen);
		Q.bFireMissile = true;
		Hover(F, Q, 10.f, Rockets, Seen);
		TestFalse(TEXT("the second ends it"), F.Site(3)->bAlive);
	}
	{
		// ammunition
		FFortArmoury A;
		A.Missiles = 0; A.Rounds = 0.f; A.Flares = 0;
		for (float T = 0.f; T < 75.f; T += Dt) A.Rest(Dt);
		TestTrue(TEXT("everything is back after 75 s"), A.Missiles == A.FullMissiles && A.Flares == A.FullFlares && A.Rounds == A.FullRounds);
	}
	{
		// damage mends
		FFortFight F;
		F.Hits = 2;
		F.MendIn = FFortFight::MendTime;
		for (float T = 0.f; T < 61.f; T += Dt) F.Rest(Dt, false);
		TestEqual(TEXT("mended after a minute"), F.Hits, 0);
	}
	{
		// cost of the rules with two rockets and the cannon on
		FFortFight F;
		F.Arms.GroundAt = nullptr;
		FFortPlayer Q = P;
		Q.bJet = true;
		Q.bCannon = true;
		double Sum = 0.0, Worst = 0.0;
		int32 N = 0;
		for (float T = 0.f; T < 60.f; T += Dt, ++N)
		{
			const double T0 = FPlatformTime::Seconds();
			F.Step(Dt, Q);
			const double Ms = (FPlatformTime::Seconds() - T0) * 1000.0;
			Sum += Ms;
			Worst = FMath::Max(Worst, Ms);
			F.Hits = 0;
		}
		AddInfo(FString::Printf(TEXT("cost of a step: %.4f ms, longest %.4f"), Sum / N, Worst));
		TestTrue(TEXT("cheap"), Sum / N < 0.03);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightHeliPilotTest, "SpeedSeat.Fort.Fight.ApachePilot", FightFlags)
bool FFightHeliPilotTest::RunTest(const FString&)
{
	for (int32 B = 0; B < 360; B += 120)
	{
		FBout R(ECraft::Heli, FFortPilot::EHow::Attack, float(B), 150.f);
		R.F.Arms.Fit(true);
		float Far = 0.f;
		for (int32 i = 0; i < 60 * 600 && !R.M.bCrashed && R.DoneAt < 0.f; ++i)
		{
			R.Step(1.f / 60.f);
			Far = FMath::Max(Far, float((FFortPilot::Pos(R.M) - UFortState::Centre * 0.01).Size2D()));
		}
		AddInfo(FString::Printf(TEXT("%3d: all out after %.0f s, %d missiles, %d rockets, %d hits, never more than %.0f m away"), B, R.DoneAt, R.Missiles, R.Launched, R.HitCount, Far));
		TestTrue(FString::Printf(TEXT("%d: does not fly away"), B), Far < 6600.f);
		TestTrue(FString::Printf(TEXT("%d: it puts out launchers"), B), R.Destroyed >= 3);
	}
	return true;
}

// ------------------------------------------------------------------- the Apache: rockets without a target, guided ones with one, free fire

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightHeliTest, "SpeedSeat.Fort.Fight.Apache", FightFlags)
bool FFightHeliTest::RunTest(const FString&)
{
	constexpr float Dt = 1.f / 60.f;
	TArray<FFortSite> Sites;
	FFortSite S;
	S.Id = 2;
	S.Pos = FVector(100000, 0, 0);
	Sites.Add(S);
	FFortPlayer P;
	P.bHeli = true;
	P.Pos = FVector(0, 0, 60);
	P.Vel = FVector(30, 0, 0);
	P.Height = 60.f;
	FFortArmoury A;
	A.GroundAt = [](const FVector& From, const FVector& To, FVector& At) { if (To.Z >= 0.0 || From.Z <= 0.0) return false; At = From + (To - From) * (From.Z / (From.Z - To.Z)); return true; };
	A.Fit(true);
	TestEqual(TEXT("eight guided missiles"), A.Missiles, FFortArmoury::HeliMissiles);
	uint32 Id = 1;
	TArray<FFortEvent> Ev;
	float Done = 0.f;
	int32 Launched = 0, Blasts = 0;
	auto Run = [&](float For, bool bPress, bool bHold)
	{
		for (float T = 0.f; T < For; T += Dt)
		{
			Ev.Reset();
			P.bFireMissile = bPress && T == 0.f;
			P.bFireHeld = bHold;
			A.Step(Dt, P, Sites, true, Id, Ev, [&](int32, float D) { Done += D; });
			for (const FFortEvent& E : Ev) { Launched += E.Kind == FFortEvent::Launch; Blasts += E.Kind == FFortEvent::Blast; }
		}
	};
	// away from the launcher: the key held gives a salvo of the small ones, and they come down where the gun points
	P.Fwd = FVector(0, 1, -0.1).GetSafeNormal();
	Run(1.f, true, true);
	TestTrue(TEXT("a salvo"), Launched >= 6 && Launched <= 8 && A.Missiles == FFortArmoury::HeliMissiles);
	const FFortArmoury::FMissile Last = A.Flying.Last();
	TestTrue(TEXT("to the place the gun points at"), FMath::Abs(Last.At.Y - 600.0) < 40.0 && FMath::Abs(Last.At.Z) < 1.0);
	const int32 Was = Launched;
	Run(6.f, false, false);
	TestEqual(TEXT("released: no more"), Launched, Was);
	TestTrue(TEXT("all came down, nobody was hurt"), Blasts == Launched && Done == 0.f && A.Flying.Num() == 0);
	Run(6.f, false, true);
	TestEqual(TEXT("held without a press: nothing"), Launched, Was);
	// empty and full again
	Run(8.f, true, true);
	TestTrue(TEXT("until they are gone"), Launched - Was == FFortArmoury::FullRockets && A.Rockets < 20.f);
	Run(10.f, false, false);
	TestTrue(TEXT("they come back quickly"), A.Rockets >= FFortArmoury::FullRockets);
	// at the launcher: one press is one guided missile, holding on does not add rockets
	P.Fwd = (FVector(1000, 0, 2.5) - P.Pos).GetSafeNormal();
	Run(1.5f, false, false);
	TestTrue(TEXT("locked"), A.Lock >= 1.f && A.Target == 2);
	const int32 Before = Launched;
	Run(3.f, true, true);
	TestTrue(TEXT("one guided missile"), Launched == Before + 1 && A.Missiles == FFortArmoury::HeliMissiles - 1);
	Run(4.f, false, false);
	TestTrue(TEXT("it hit"), FMath::Abs(Done - FFortArmoury::MissileDamage) < 0.01f);
	// small rockets hurt what stands next to them: not locked on because it is out of sight of the seeker
	Done = 0.f;
	A.InSight = [](const FVector&, const FVector&) { return false; };
	P.Fwd = (FVector(1000, 0, 0) - P.Pos).GetSafeNormal();
	Run(1.f, false, false);
	Run(2.f, true, true);
	Run(4.f, false, false);
	TestTrue(TEXT("rockets hurt the launcher"), Done > 0.5f);
	A.Fit(false);
	TestTrue(TEXT("the jet has its own load"), A.Missiles == FFortArmoury::FullMissiles);

	// far away or at peace: the same weapons, nobody answers
	FFortFight F;
	F.Arms.Fit(true);
	F.Arms.GroundAt = A.GroundAt;
	P.Fwd = FVector(0, 1, -0.1).GetSafeNormal();
	P.bCannon = P.bFireMissile = P.bFireHeld = true;
	int32 Rounds = 0, Rockets = 0;
	for (float T = 0.f; T < 3.f; T += Dt)
	{
		F.FreeFire(Dt, P);
		P.bFireMissile = false;
		for (const FFortEvent& E : F.Events) { Rounds += E.Kind == FFortEvent::Round; Rockets += E.Kind == FFortEvent::Launch; }
	}
	TestTrue(TEXT("free fire: gun and rockets"), Rounds > 40 && Rockets > 15 && F.Rockets.Num() == 0 && F.Warning == 0 && F.Left() == 6 && F.Alert == EFortAlert::Calm);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFightSeatTest, "SpeedSeat.Fort.Fight.Seat", FightFlags)
bool FFightSeatTest::RunTest(const FString&)
{
	using EHow = FFortPilot::EHow;
	for (const ECraft Craft : { ECraft::Cessna, ECraft::Jet })
	{
		const bool bJet = Craft == ECraft::Jet;
		FBout R(Craft, EHow::Straight, 210.f, 500.f);
		R.Run(bJet ? 50.f : 260.f);
		TestTrue(TEXT("was hit"), R.HitCount > 0);
		const float MaxX = FJetSeatCues::JetRateLat, MaxY = FJetSeatCues::JetRateLong;      // the softer ones, for both
		AddInfo(FString::Printf(TEXT("%s: %d hits, seat at most %.1f/s sideways (allowed %.0f), %.1f/s along (allowed %.0f), %.1f along (full tilt 14.3)"), bJet ? TEXT("jet") : TEXT("cessna"), R.HitCount, R.MaxSeatRateX, MaxX, R.MaxSeatRateY, MaxY, R.MaxSeatY));
		TestTrue(TEXT("no faster than allowed"), R.MaxSeatRateX <= MaxX * 1.01f && R.MaxSeatRateY <= MaxY * 1.01f);
		TestTrue(TEXT("no further than allowed"), R.MaxSeatY <= FJetSeatCues::JetMaxLong + 0.01f);
	}
	// a hit with the nose far down: the seat is tilted far already, and nothing may jump when the slower time after the hit is over
	FPlayerModel M;
	FSeatMotion Seat;
	M.GroundQuery = [](const FVector&) { FGroundSample G; G.bWater = true; return G; };
	M.ResetAirborne(FVector(0, 0, -1500.f), 0.f, 55.f);
	const float Dt = 1.f / 60.f;
	float Fastest = 0.f, Furthest = 0.f;
	for (int32 i = 0; i < 25 * 60; ++i)
	{
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		M.Controls.Throttle = 0.7f;
		M.Controls.Aileron = FMath::Clamp(-0.03f * Roll, -0.5f, 0.5f);
		M.Controls.Elevator = FMath::Clamp(0.04f * (-30.f - Pitch), -0.5f, 0.5f);
		if (i == 15 * 60 || i == 19 * 60) { M.LastImpactSpeed = 3.f; ++M.ImpactCount; }
		M.Step(Dt);
		const FVector2D Before = Seat.Cues();
		Seat.Advance(Dt, M, true, FVector(M.PosNed.X, M.PosNed.Y, -M.PosNed.Z) * 100.0);
		if (i < 15 * 60) continue;
		Fastest = FMath::Max(Fastest, float(FMath::Abs(Seat.Cues().Y - Before.Y)) / Dt);
		Furthest = FMath::Max(Furthest, float(FMath::Abs(Seat.Cues().Y)));
	}
	AddInfo(FString::Printf(TEXT("cessna, nose down: seat at most %.1f/s along (allowed %.0f), %.1f along"), Fastest, FJetSeatCues::JetRateLong, Furthest));
	TestTrue(TEXT("tilted far"), Furthest > 9.f);
	TestTrue(TEXT("no jump after the hit"), Fastest <= FJetSeatCues::JetRateLong * 1.01f);
	return true;
}

#endif

// The campaign without the engine: a computer player finishes every mission at the real places, and everything that can go wrong does.
// Also runs with a plain compiler: Tools/headless/run_campaign_tests.sh

#include "CampaignHunt.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace CampTest
{
	using P = ECampPlace;

	int32 Length(const TCHAR* T)
	{
		// characters, not bytes: the same with the plain compiler, where a text is UTF-8
		int32 N = 0;
		for (; *T; ++T) N += sizeof(TCHAR) > 1 || (uint8(*T) & 0xC0) != 0x80;
		return N;
	}

	int32 IndexOf(const TCHAR* Key)
	{
		for (int32 i = 0; i < CampMissions().Num(); ++i) if (FString(CampMissions()[i].Key) == FString(Key)) return i;
		return -1;
	}

	/** Plays like a calm person: goes to the marker at the usual speed of the craft and does there what is asked. It knows the displays and nothing else. */
	struct FPlayer
	{
		FCampaign C;
		FCampSense S;
		const FCampMap& Map = FCampMap::Islands();
		ECampMood Mood = ECampMood::Friendly;
		int32 Supply = 36;                 // soldiers that are left, as in FootRules.h
		FVector Parked = FVector::ZeroVector;
		ECraft ParkedCraft = ECraft::Cessna;
		FVector Dir = FVector(1, 0, 0);
		float Busy = 0.f, Clock = 0.f, Dt = 1.f / 20.f;
		int32 Saves = 0, Photos = 0, Places = 0, Missiles = 0;
		FSeatHunt Hunt;
		bool bTrace = false;

		static float SpeedOf(ECraft K) { return K == ECraft::Cessna ? 50.f : K == ECraft::Jet ? 180.f : K == ECraft::Toy ? 9.f : K == ECraft::Jeep ? 12.f : K == ECraft::RcCar ? 5.f : 6.f; }
		static bool Flies(ECraft K) { return K == ECraft::Cessna || K == ECraft::Jet || K == ECraft::Toy; }

		bool Begin(int32 Mission)
		{
			for (int32 i = 0; i < Mission; ++i) C.Results[i].Cans |= 1;
			if (!C.Open(Mission)) return false;
			C.Play();
			return true;
		}

		void Obey()
		{
			const FCampOrders O = C.TakeOrders();
			if (O.bMood) Mood = O.Mood;
			if (O.bFreshLaunchers) { S.LaunchersOff = 0; Supply = 36; S.bGaveUp = false; }
			Saves += O.bSave;
			Photos += O.bPhoto;
			if (!O.bPlace) return;
			++Places;
			const float H = FMath::DegreesToRadians(O.Start.HeadingDeg);
			S.Craft = O.Start.Craft;
			Dir = FVector(FMath::Cos(H), FMath::Sin(H), 0);
			S.Pos = Map[O.Start.Place] - Dir * O.Start.AheadOf;
			S.bOnGround = O.Start.Altitude <= 0.f;
			if (!S.bOnGround) S.Pos.Z = -O.Start.Altitude;
			S.Vel = S.bOnGround ? FVector::ZeroVector : Dir * SpeedOf(S.Craft);
			S.bDown = false;
			Busy = 0.f;
			if (O.Start.Parked != P::None) { Parked = Map[O.Start.Parked]; ParkedCraft = ECraft::Cessna; }
		}

		/** One step towards a point; aircraft cannot stop or turn on the spot, and nobody walks through houses (Detour). */
		void Go(const FVector& To, float Stop)
		{
			FVector D = To - S.Pos;
			const float Speed = SpeedOf(S.Craft) * Throttle;
			if (Flies(S.Craft))
			{
				S.bOnGround = false;
				const float Turn = (S.Craft == ECraft::Jet ? 12.f : S.Craft == ECraft::Toy ? 110.f : 15.f) * Dt;
				FVector Want = D.GetSafeNormal();
				const float Steep = S.Craft == ECraft::Toy ? 0.9f : 0.15f;
				Want.Z = FMath::Clamp(Want.Z, double(-Steep), double(Steep));
				Want = Want.GetSafeNormal();
				const float Angle = FMath::RadiansToDegrees(float(FMath::Acos(FMath::Clamp(FVector::DotProduct(Want, Dir), -1.0, 1.0))));
				if (Angle <= Turn) Dir = Want;
				else if (Angle > 179.f) Dir = FVector(-Dir.Y, Dir.X, 0).GetSafeNormal();
				else Dir = (Dir * FMath::Sin(FMath::DegreesToRadians(Angle - Turn)) + Want * FMath::Sin(FMath::DegreesToRadians(Turn))).GetSafeNormal();
				S.Vel = Dir * Speed;
			}
			else
			{
				const float Detour = S.Craft == ECraft::Walker ? 1.5f : 1.2f;
				const double Dist = D.Size();
				if (Dist > 0.1) Dir = D * (1.0 / Dist);
				S.Vel = Dist <= Stop ? FVector::ZeroVector : Dir * (FMath::Min(double(Speed / Detour), Dist / Dt));
			}
			S.Pos += S.Vel * Dt;
			S.View = Dir;
		}

		void Play()
		{
			const FCampStep& T = C.Step();
			const float High = S.Craft == ECraft::Jet ? 500.f : 200.f;
			S.bUse = false;
			Throttle = 1.f;
			switch (T.Goal)
			{
			case ECampGoal::Talk: Go(S.Pos + Dir * 1000.0, 1e9f); break;
			case ECampGoal::Height: Go(S.Pos + Dir * 400.0 + FVector(0, 0, -100), 0.f); break;
			case ECampGoal::Reach:
			{
				FVector To = C.Marker;
				if (Flies(S.Craft)) To.Z -= T.MaxAgl > 0.f ? T.MaxAgl * 0.5f : High;
				Go(To, 1.f);
				break;
			}
			case ECampGoal::Route: case ECampGoal::Photo: case ECampGoal::Touch: Go(C.Marker, 1.f); break;
			case ECampGoal::Land:
				if (FVector::Dist2D(S.Pos, C.Marker) < 500.0 && S.Pos.Z > C.Marker.Z - 30.0) { S.Pos.Z = C.Marker.Z; S.bOnGround = true; S.Vel = FVector::ZeroVector; }
				else Go(C.Marker, 0.f);
				break;
			case ECampGoal::GetOut: S.bOnGround = true; S.Vel = FVector::ZeroVector; if ((Busy += Dt) > 2.f) { Busy = 0.f; Parked = S.Pos; ParkedCraft = S.Craft; S.Craft = ECraft::Walker; } break;
			case ECampGoal::GetIn: Go(Parked, 1.f); if (FVector::Dist(S.Pos, Parked) < 2.0) S.Craft = ParkedCraft; break;
			case ECampGoal::Use: Go(C.Marker, T.Radius * 0.5f); S.bUse = S.Vel.IsNearlyZero(); break;
			case ECampGoal::Still: S.Vel = FVector::ZeroVector; break;
			case ECampGoal::Leave:
			{
				FVector To = S.Pos + (S.Pos - Map[T.Place]).GetSafeNormal() * 2000.0;
				To.Z = T.Ceiling > 0.f ? -T.Ceiling * 0.6f : -High;
				Go(To, 0.f);
				break;
			}
			case ECampGoal::Launchers:
			{
				static const FVector At[6] = { { 2400, 10240, -500 }, { 680, 9960, -500 }, { 1320, 10240, -500 }, { 2520, 11330, -500 }, { 1650, 12050, -500 }, { 420, 12010, -500 } };
				if (S.LaunchersOff < 6) { Go(At[S.LaunchersOff], 0.f); if (FVector::Dist2D(S.Pos, At[S.LaunchersOff]) < 900.0 && (Busy += Dt) > 4.f) { Busy = 0.f; ++S.LaunchersOff; } }
				break;
			}
			case ECampGoal::Soldiers:
				S.Vel = FVector::ZeroVector;
				if (Mood == ECampMood::Soldiers && (Busy += Dt) > 4.5f) { Busy = 0.f; if (Supply > 0) { --Supply; ++S.SoldiersOut; } S.bGaveUp = Supply == 0; }
				break;
			case ECampGoal::Boss:
			{
				const double Far = FVector::Dist(S.Pos, C.Seat.Pos);
				// gets behind it and keeps its speed; a tin that comes near is passed above or below, because three of them fly side by side
				Throttle = Far < 1200.0 ? FMath::Clamp(float((C.Seat.Vel.Size() + (Far - 450.0) * 0.12) / 180.0), 0.5f, 1.f) : 1.f;
				FVector To = C.Seat.Pos + C.Seat.Vel * (Far > 900.0 ? FMath::Min(Far / 180.0, 8.0) : 0.5);
				for (const FFlyingSeat::FTin& X : C.Seat.Tins) if (FVector::Dist(X.Pos, S.Pos) < 900.0 && FVector::DotProduct(S.Pos - X.Pos, X.Vel) > 0.0) To.Z = S.Pos.Z + (S.Pos.Z < C.Seat.Pos.Z ? 400.0 : -400.0);
				Go(To, 0.f);
				if (C.Phase != ECampPhase::Playing) break;
				// the weapons of the game, with the keys a person would press
				FFortPlayer Q;
				auto Up = [](const FVector& V) { return FVector(V.X, V.Y, -V.Z); };
				Q.Pos = Up(S.Pos); Q.Vel = Up(S.Vel); Q.Fwd = Up(Dir); Q.Right = FVector(-Dir.Y, Dir.X, 0).GetSafeNormal();
				Q.Height = float(Q.Pos.Z);
				Q.bJet = true;
				Q.bFireMissile = Hunt.Arms.Lock >= 1.f && Hunt.Arms.bInRange && (Busy += Dt) > 2.f;
				if (Q.bFireMissile) Busy = 0.f;
				Q.bCannon = Hunt.Arms.AimSite == FSeatHunt::SiteId;
				Hunt.Step(Dt, C.Seat, Q);
				for (const FFortEvent& E : Hunt.Events) Missiles += E.Kind == FFortEvent::Launch;
				break;
			}
			}
			S.Agl = S.bOnGround ? 0.f : FMath::Max(float(-S.Pos.Z) - 20.f, 1.f);
			if (T.Goal == ECampGoal::Reach && T.MaxAgl > 0.f) S.Agl = float(C.Marker.Z - S.Pos.Z);
		}
		float Throttle = 1.f;

		void Frame()
		{
			Obey();
			C.Tick(Dt, S, Map);
			Clock += Dt;
			if (C.Phase == ECampPhase::Playing) Play();
		}

		/** True = won within the seconds. */
		bool Run(float Seconds)
		{
			int32 Before = -1;
			for (float T = 0.f; T < Seconds; T += Dt)
			{
				Frame();
				if (bTrace && C.StepIndex != Before) { Before = C.StepIndex; UE_LOG(LogTemp, Display, TEXT("    %s"), *C.Describe()); }
				if (C.Phase == ECampPhase::Won) { Obey(); return true; }
				if (C.Phase == ECampPhase::Failed) return false;
			}
			return false;
		}
		/** Plays on until this step. */
		bool RunTo(const TCHAR* Key, float Seconds)
		{
			for (float T = 0.f; T < Seconds && C.Phase == ECampPhase::Playing; T += Dt)
			{
				Frame();
				if (FString(C.Step().Key) == FString(Key)) { Obey(); C.Tick(Dt, S, Map); return true; }
			}
			return false;
		}
		void Wait(float Seconds) { for (float T = 0.f; T < Seconds; T += Dt) { Obey(); C.Tick(Dt, S, Map); } }
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCampStoryTest, "SpeedSeat.Campaign.Story", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FCampStoryTest::RunTest(const FString&)
{
	using namespace CampTest;
	const TArray<FCampMission>& All = CampMissions();
	TestEqual(TEXT("eight missions"), All.Num(), 8);
	const FCampMap& Map = FCampMap::Islands();
	for (int32 i = 1; i < int32(P::Count); ++i) if (ECampPlace(i) != P::Boss) TestTrue(FString::Printf(TEXT("place %d is set"), i), !Map.At[i].IsZero());
	auto Lines = [this](const TArray<FCampLine>& L, const TCHAR* Where)
	{
		for (const FCampLine& X : L) if (Length(X.Text) < 3 || Length(X.Text) > 120) AddError(FString::Printf(TEXT("%s: %d characters: %s"), Where, Length(X.Text), X.Text));
	};
	for (int32 i = 0; i < All.Num(); ++i)
	{
		const FCampMission& M = All[i];
		TestTrue(FString::Printf(TEXT("%s: texts"), M.Key), Length(M.Key) > 0 && Length(M.Name) > 0 && Length(M.Name) <= 34 && Length(M.Brief) > 60 && Length(M.Brief) <= 260 && Length(M.BonusText) > 0);
		for (int32 j = 0; j < i; ++j) TestTrue(FString::Printf(TEXT("%s: key only once"), M.Key), FString(M.Key) != FString(All[j].Key));
		TestTrue(FString::Printf(TEXT("%s: begins at a place"), M.Key), M.Steps.Num() > 0 && M.Steps[0].Start.bSet && !M.Steps[0].Start.bOnlyAgain);
		TestTrue(FString::Printf(TEXT("%s: bonus place"), M.Key), M.Bonus != ECampBonus::Visit || (M.BonusPlace != P::None && M.BonusRadius > 0.f));
		for (const FCampStep& T : M.Steps)
		{
			const FString Id = FString::Printf(TEXT("%s/%s"), M.Key, T.Key);
			TestTrue(Id + FString(TEXT(": title")), Length(T.Title) > 0 && Length(T.Title) <= 62);
			TestTrue(Id + FString(TEXT(": time limit with a reason")), (T.Limit > 0.f) == (T.FailText != nullptr));
			TestTrue(Id + FString(TEXT(": route")), (T.Goal == ECampGoal::Route) == (T.Points.Num() > 0));
			const bool bPlace = T.Goal == ECampGoal::Reach || T.Goal == ECampGoal::Land || T.Goal == ECampGoal::Use || T.Goal == ECampGoal::Photo || T.Goal == ECampGoal::Touch || T.Goal == ECampGoal::Leave;
			TestTrue(Id + FString(TEXT(": place and radius")), !bPlace || (T.Place != P::None && T.Radius > 0.f));
			TestTrue(Id + FString(TEXT(": not more counted lines than there are")), T.Counted.Num() <= (T.Goal == ECampGoal::Route ? T.Points.Num() : int32(FMath::Max(T.Amount, 3.f))));
			Lines(T.Say, *Id); Lines(T.Done, *Id); Lines(T.Hints, *Id); Lines(T.Counted, *Id);
		}
	}
	Lines(CampDownLines(), TEXT("down"));
	Lines(CampSeenLines(), TEXT("seen"));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCampPlayTest, "SpeedSeat.Campaign.PlayThrough", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FCampPlayTest::RunTest(const FString&)
{
	using namespace CampTest;
	FString Saved;
	for (int32 i = 0; i < CampMissions().Num(); ++i)
	{
		FPlayer G;
		G.C.LoadText(Saved);                          // the progress of the missions before opens this one
		TestTrue(FString::Printf(TEXT("%s is open"), CampMissions()[i].Key), G.C.IsOpen(i));
		TestTrue(TEXT("and the next one is not"), i + 1 >= CampMissions().Num() || !G.C.IsOpen(i + 1));
		if (!G.C.Open(i)) return false;
		G.C.Play();
		const bool bWon = G.Run(1500.f);
		UE_LOG(LogTemp, Display, TEXT("  %-7s %s  par %.0f s, %d hits, %d pictures, %d missiles"), CampMissions()[i].Key, *G.C.Describe(), CampMissions()[i].ParTime, G.C.HitsTaken, G.Photos, G.Missiles);
		TestTrue(FString::Printf(TEXT("%s can be won"), CampMissions()[i].Key), bWon);
		TestEqual(TEXT("saved once"), G.Saves, 1);
		TestTrue(FString::Printf(TEXT("%s: a calm player gets the can for the time"), CampMissions()[i].Key), (G.C.WonCans & 2) != 0);
		TestTrue(FString::Printf(TEXT("%s: but not without an effort (%.0f of %.0f s)"), CampMissions()[i].Key, G.C.Time, CampMissions()[i].ParTime), G.C.Time > CampMissions()[i].ParTime * 0.45f);
		// the last words are said after the mission
		G.Wait(60.f);
		TestFalse(TEXT("everything has been said"), G.C.bLine);
		Saved = G.C.SaveText();
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCampFailTest, "SpeedSeat.Campaign.FailAndRetry", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FCampFailTest::RunTest(const FString&)
{
	using namespace CampTest;
	// every mission is lost in every step once: it goes on at the checkpoint and can still be won
	for (int32 i = 0; i < CampMissions().Num(); ++i)
	{
		FPlayer G;
		G.Begin(i);
		int32 LostIn = -1;
		bool bWon = false;
		for (int32 Frames = 0; Frames < 20 * 4000 && !bWon; ++Frames)
		{
			G.Frame();
			bWon = G.C.Phase == ECampPhase::Won;
			if (G.C.Phase == ECampPhase::Playing && G.C.StepIndex > LostIn && G.C.Hold <= 0.f)
			{
				LostIn = G.C.StepIndex;
				if (G.S.Craft == ECraft::RcCar || G.S.Craft == ECraft::Toy) continue;      // those cannot be knocked out
				for (int32 k = 0; k < 3; ++k) G.Frame();
				if (G.C.StepIndex != LostIn) continue;
				const int32 Off = G.S.LaunchersOff;
				G.S.bDown = true;
				G.Obey();
				G.C.Tick(G.Dt, G.S, G.Map);
				if (G.C.Phase != ECampPhase::Failed) { AddError(FString::Printf(TEXT("%s: not lost in %s"), CampMissions()[i].Key, G.C.Step().Key)); break; }
				TestTrue(TEXT("says why"), !G.C.FailText.IsEmpty());
				G.C.Retry();
				TestTrue(TEXT("put back"), G.C.Phase == ECampPhase::Playing && G.C.StepIndex <= LostIn);
				G.Obey();
				TestFalse(TEXT("whole again"), G.S.bDown);
				const FCampStep& T = G.C.Step();
				TestTrue(TEXT("soldiers come again"), T.Goal != ECampGoal::Soldiers || (G.Mood == ECampMood::Soldiers && G.Supply == 36));
				TestTrue(TEXT("launchers that are off stay off"), T.Goal != ECampGoal::Launchers || (G.Mood == ECampMood::Launchers && G.S.LaunchersOff == Off));
			}
		}
		TestTrue(FString::Printf(TEXT("%s is won after losing in every step: %s"), CampMissions()[i].Key, *G.C.Describe()), bWon);
		if (CampMissions()[i].Bonus != ECampBonus::Visit && G.C.Tries > 1) TestTrue(TEXT("no bonus after that"), (G.C.WonCans & 4) == 0);
	}
	{
		FPlayer G;
		G.Begin(IndexOf(TEXT("bohnen")));
		TestTrue(TEXT("gets to the way back"), G.RunTo(TEXT("zurueck"), 900.f));
		G.Wait(G.C.Step().Limit + 1.f);
		TestTrue(TEXT("the general has counted"), G.C.Phase == ECampPhase::Failed);
		G.C.Restart();
		TestTrue(TEXT("the whole mission again"), G.RunTo(TEXT("flucht"), 900.f));
		G.S.Craft = ECraft::Cessna;
		G.S.Pos = G.Map[P::Island] + FVector(0, 0, -300);
		G.Wait(3.f);
		TestTrue(TEXT("a short hop is not seen yet"), G.C.Phase == ECampPhase::Playing && G.C.Seen > 0.5f);
		G.S.Pos.Z = -50;
		G.Wait(4.5f);
		TestTrue(TEXT("forgotten when low"), G.C.Phase == ECampPhase::Playing && G.C.Seen <= 0.f);
		G.S.Pos.Z = -300;
		G.Wait(4.5f);
		TestTrue(TEXT("seen by the radar"), G.C.Phase == ECampPhase::Failed);
	}
	{
		// keeping still: every twitch starts it again
		FPlayer G;
		G.Begin(IndexOf(TEXT("keller")));
		TestTrue(TEXT("gets to the general"), G.RunTo(TEXT("still"), 300.f));
		G.S.Vel = FVector::ZeroVector;
		G.Wait(10.f);
		const float Before = G.C.Hold;
		G.S.Vel = FVector(1, 0, 0);
		G.Wait(0.1f);
		TestTrue(TEXT("twitched"), Before > 0.5f && G.C.Hold <= 0.f);
		G.Wait(80.f);
		TestTrue(TEXT("found"), G.C.Phase == ECampPhase::Failed);
	}
	{
		// the reset key: back to the last checkpoint, and that counts as another try
		FPlayer G;
		G.Begin(IndexOf(TEXT("bohnen")));
		TestTrue(TEXT("gets to the canteen"), G.RunTo(TEXT("plan"), 900.f));
		G.C.TryAgain();
		G.Obey();
		TestTrue(TEXT("in front of the workshop, with the aircraft on the runway"), FString(G.C.Step().Key) == FString(TEXT("kantine")) && G.C.Tries == 2 && G.S.Craft == ECraft::Walker && FVector::Dist(G.Parked, G.Map[P::Runway]) < 0.1);
		TestTrue(TEXT("and on from there"), G.Run(900.f));
	}
	{
		// every goal can be skipped by the command for tests
		FPlayer G;
		G.Begin(IndexOf(TEXT("uboot")));
		for (int32 i = 0; i < 200 && G.C.Phase == ECampPhase::Playing; ++i) { G.Obey(); G.C.SkipStep(); }
		TestTrue(TEXT("skipped to the end"), G.C.Phase == ECampPhase::Won);
	}
	{
		// leaving gives everything back, also in the middle of a goal
		FPlayer G;
		G.Begin(IndexOf(TEXT("werfer")));
		G.Run(5.f);
		G.C.Stop();
		const FCampOrders O = G.C.TakeOrders();
		TestTrue(TEXT("released"), O.bReleased && G.C.Phase == ECampPhase::Off && !G.C.bLine && !O.bPlace && !O.bMood);
		G.Wait(5.f);
		TestTrue(TEXT("and stays off"), G.C.Phase == ECampPhase::Off);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCampGoalTest, "SpeedSeat.Campaign.Goals", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FCampGoalTest::RunTest(const FString&)
{
	using namespace CampTest;
	{
		// three launchers off, shot down: the three stay off; a new beginning brings them back
		FPlayer G;
		TestTrue(TEXT("launchers begin"), G.Begin(IndexOf(TEXT("werfer"))));
		G.Obey();
		G.C.Tick(G.Dt, G.S, G.Map);
		G.S.LaunchersOff = 3;
		G.C.Tick(G.Dt, G.S, G.Map);
		G.S.bDown = true;
		G.C.Tick(G.Dt, G.S, G.Map);
		TestTrue(TEXT("shot down"), G.C.Phase == ECampPhase::Failed);
		G.C.Retry();
		G.Obey();
		TestTrue(TEXT("three stay off"), G.S.LaunchersOff == 3 && G.C.Count == 3 && G.Mood == ECampMood::Launchers);
		G.C.Restart();
		G.Obey();
		TestTrue(TEXT("all stand again"), G.S.LaunchersOff == 0 && G.C.Count == 0);
	}
	{
		// the button is hit at full speed on a slow computer: 15 m between two pictures
		FPlayer G;
		G.Begin(IndexOf(TEXT("silo")));
		G.Wait(0.2f);
		const FVector Button = G.Map[P::SiloButton];
		G.S.Pos = Button + FVector(0, 1.0, -8.0);
		G.Wait(0.05f);
		TestEqual(TEXT("not yet"), G.C.StepIndex, 0);
		G.S.Pos = Button + FVector(0, 1.0, 7.0);
		G.Wait(0.05f);
		TestEqual(TEXT("hit on the way"), G.C.StepIndex, 1);
	}
	{
		// the crash of the model plane is the way to do it, not a failure
		FPlayer G;
		G.Begin(IndexOf(TEXT("silo")));
		G.Wait(0.2f);
		G.S.bDown = true;
		G.Wait(0.5f);
		TestTrue(TEXT("a broken model plane goes on"), G.C.Phase == ECampPhase::Playing);
	}
	{
		// all soldiers out of a smaller fight than the goal wants
		FPlayer G;
		G.Begin(IndexOf(TEXT("kokos")));
		TestTrue(TEXT("gets to the guard"), G.RunTo(TEXT("wache1"), 120.f));
		G.S.bGaveUp = true;
		G.Wait(0.2f);
		TestTrue(TEXT("nobody left is also done"), G.C.StepIndex == 2);
	}
	{
		// bonus: a walk past the football pitch
		FPlayer G;
		G.Begin(IndexOf(TEXT("bohnen")));
		TestTrue(TEXT("gets out"), G.RunTo(TEXT("werkstatt"), 300.f));
		G.S.Pos = G.Map[P::Pitch];
		G.Wait(0.1f);
		TestTrue(TEXT("has seen the football"), G.C.bBonusFound);
		TestTrue(TEXT("wins"), G.Run(900.f));
		TestTrue(TEXT("with the can for it"), (G.C.WonCans & 4) != 0);
	}
	{
		// somebody who does nothing gets a hint, and not one after the other
		FPlayer G;
		G.Begin(0);
		G.Wait(25.f);
		TestFalse(TEXT("everything said"), G.C.bLine);
		float Quiet = 25.f;
		while (!G.C.bLine && Quiet < 120.f) { G.Wait(1.f); Quiet += 1.f; }
		TestTrue(TEXT("a hint"), G.C.bLine && Quiet > FCampaign::HintSeconds);
		G.C.SkipLine();
		G.Wait(0.2f);
		TestFalse(TEXT("skipped"), G.C.bLine);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCampSaveTest, "SpeedSeat.Campaign.Progress", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FCampSaveTest::RunTest(const FString&)
{
	FCampaign C;
	TestTrue(TEXT("only the first is open"), C.IsOpen(0) && !C.IsOpen(1) && !C.IsOpen(-1) && !C.IsOpen(99) && !C.Open(3));
	TestTrue(TEXT("nothing to save"), C.SaveText().IsEmpty());
	C.Results[0] = { 7, 300.f };
	C.Results[1] = { 3, 512.f };
	FCampaign D;
	D.LoadText(C.SaveText());
	TestTrue(TEXT("the same again"), D.CansOf(0) == 3 && D.CansOf(1) == 2 && D.CansAll() == 5 && D.NextMission() == 2 && D.Results[1].BestTime == 512.f);
	for (const TCHAR* Bad : { TEXT(""), TEXT(","), TEXT(":::,,:"), TEXT("eis"), TEXT("eis:"), TEXT("eis:6:10"), TEXT("ei:7:1"), TEXT("eisbaer:7:1"), TEXT("eis:-1:-5"), TEXT("quatsch:7:10,") })
	{
		D.LoadText(Bad);
		TestEqual(TEXT("nonsense is no progress"), D.CansAll(), 0);
	}
	D.LoadText(TEXT("neu:7:1,eis:99999999999999999999:99999999999999999999,finale:1:5"));
	TestTrue(TEXT("large numbers and unknown missions do no harm"), D.CansAll() <= 4 && D.CansOf(7) == 1);
	TestTrue(TEXT("ranks"), FString(CampRank(0)) != FString(CampRank(24)));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCampDuelTest, "SpeedSeat.Campaign.LastFight", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FCampDuelTest::RunTest(const FString&)
{
	// from twenty places: whoever stays behind the seat and dodges wins it, so one lucky fight proves nothing
	using namespace CampTest;
	int32 Won = 0, Hits = 0;
	float Longest = 0.f;
	for (int32 i = 0; i < 20; ++i)
	{
		FPlayer G;
		G.Begin(7);
		G.Obey();
		G.S.Pos += FVector((i * 37) % 300, i * 75 - 700, 0);
		for (float T = 0.f; T < 400.f && G.C.Phase == ECampPhase::Playing && G.C.StepIndex == 0; T += G.Dt) G.Frame();
		Won += G.C.StepIndex > 0;
		Hits += G.C.HitsTaken;
		Longest = FMath::Max(Longest, G.C.Time);
	}
	UE_LOG(LogTemp, Display, TEXT("  %d of 20 won, %.1f hits each, at most %.0f s"), Won, Hits / 20.f, Longest);
	TestEqual(TEXT("always won"), Won, 20);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCampSeatTest, "SpeedSeat.Campaign.FlyingSeat", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FCampSeatTest::RunTest(const FString&)
{
	const float Dt = 1.f / 60.f;
	const FVector Island = FCampMap::Islands()[ECampPlace::Island];
	// somebody passes by, straight on or in a turn of 4 g that begins when it throws
	int32 Passes = 0, Straight = 0, Turning = 0;
	for (int32 Broken = 0; Broken < 3; ++Broken)
		for (float Heading = 0.f; Heading < 360.f; Heading += 30.f)
			for (float Far = 500.f; Far < 1400.f; Far += 400.f)
			{
				++Passes;
				for (int32 Turn = 0; Turn < 2; ++Turn)
				{
					FFlyingSeat F;
					F.Start(Island);
					for (int32 i = 0; i < Broken; ++i) F.Health[i] = 0.f;
					while (F.Warning < 0.95f) F.Tick(Dt, F.Pos + FVector(0, Far, 0), FVector::ZeroVector);      // about to throw
					FVector Player = F.Pos + FVector(0, Far, 60);
					FVector V = FVector(FMath::Cos(FMath::DegreesToRadians(Heading)), FMath::Sin(FMath::DegreesToRadians(Heading)), 0) * 130.0;
					int32 N = 0;
					for (float T = 0.f; T < 9.f; T += Dt)
					{
						if (Turn && F.Tins.Num()) V = V.RotateAngleAxis(FMath::RadiansToDegrees(40.f / 130.f) * Dt, FVector(0, 0, 1));
						Player += V * Dt;
						N += F.Tick(Dt, Player, V);
					}
					(Turn ? Turning : Straight) += N > 0;
				}
			}
	UE_LOG(LogTemp, Display, TEXT("  %d throws: %d hit who flies straight on, %d who turns"), Passes, Straight, Turning);
	TestTrue(TEXT("tins hit who flies straight on"), Straight * 10 >= Passes * 8);
	TestTrue(TEXT("and mostly miss who turns"), Turning * 4 <= Passes);
	FFlyingSeat F;
	F.Start(Island);
	double Lowest = 1e9, Fastest = 0.0, Jump = 0.0;
	FVector Before = F.Pos;
	for (float T = 0.f; T < 300.f; T += Dt)
	{
		F.Tick(Dt, FVector(1e6, 0, 0), FVector::ZeroVector);
		if (T == 100.f || F.Left() == 3) if (T > 100.f) F.Health[0] = 0.f;
		if (F.Left() == 2 && T > 200.f) F.Health[1] = 0.f;
		Lowest = FMath::Min(Lowest, -F.Pos.Z);
		Jump = FMath::Max(Jump, (F.Pos - Before).Size());
		Before = F.Pos;
		Fastest = FMath::Max(Fastest, F.Vel.Size());
	}
	TestTrue(FString::Printf(TEXT("stays above the mountain of 263 m (%.0f)"), Lowest), Lowest > 380.0);
	TestTrue(FString::Printf(TEXT("a Eurofighter can follow (%.0f m/s)"), Fastest), Fastest < 190.0 && Jump < 4.0);
	F.Start(Island);
	TestFalse(TEXT("one missile does not do it"), F.Hit(F.SpindlePos(0), FFortArmoury::MissileDamage * 100.f));
	for (int32 i = 0; i < 3; ++i) F.Hit(F.SpindlePos(0), FFortArmoury::MissileDamage * 100.f);
	TestTrue(TEXT("five do"), F.Hit(F.SpindlePos(0), FFortArmoury::MissileDamage * 100.f));
	TestFalse(TEXT("no second one while it tumbles"), F.Hit(F.SpindlePos(1), 1000.f));
	F.Tumble = 0.f;
	TestTrue(TEXT("a hit on a broken one goes to the next"), F.Hit(F.SpindlePos(0), 1000.f) && F.Left() == 1);
	F.Tumble = 0.f;
	TestTrue(TEXT("beaten"), F.Hit(F.Pos, 1000.f) && F.IsBeaten());
	return true;
}

#endif

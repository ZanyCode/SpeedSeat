// The life on Isla Tormenta in fast motion, with the plan and the ground of the game (Content/Data/fort_life.txt, fort_walk.bin).
// Run:  UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecCmds="Automation RunTests SpeedSeat.Fort.Life;Quit" -unattended -nullrhi
// The same and more over many hours, without Unreal: python Tools/fort_desk/run.py

#include "Misc/AutomationTest.h"
#include "FortLife.h"
#include "FortLifeRun.h"
#include "FortState.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
	constexpr auto FortLifeFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter;
	constexpr float Dt = 1.f / 20.f;

	struct FPlay
	{
		FFortLifeSim S;
		bool bOk = false;
		std::vector<FFlObstacle> Visitor;

		explicit FPlay(float Hour, uint32 Seed = 3)
		{
			bOk = AFortLife::ReadPlan(S) && AFortLife::ReadGround(S.Crowd.Ground);
			if (!bOk) return;
			S.Traffic.Start(9, 5, Seed);
			S.Guide.OnGround(S.Crowd.Ground);
			S.Crowd.AlsoLanes = S.Guide.Ways();
			S.Crowd.Start(S.Traffic, Seed);
			S.Crowd.Settle(Hour);
			S.Hour = Hour;
		}
		float HourPerS = 1.f / 3600.f;
		void Step()
		{
			std::vector<FFlObstacle> Road = Visitor;
			S.Crowd.PeopleOnRoads(Road);
			S.Crowd.AtTheGates(S.Traffic);
			S.Traffic.Step(Dt, Road);
			S.Guide.Step(Dt, false, FFlVec(4000, 0), 0.0, 0.f, &Road, S.Traffic.bRunwayFree);
			std::vector<FFlObstacle> Around = Visitor;
			S.Guide.Bodies(Around);
			S.Hour = FMath::Fmod(S.Hour + Dt * HourPerS, 24.f);
			S.Crowd.Step(Dt, S.Hour, S.Traffic, Around);
			while (!S.Crowd.Wishes.empty())
			{
				const auto W = S.Crowd.Wishes.back();
				S.Crowd.Wishes.pop_back();
				std::vector<FFlVec> Way;
				S.Crowd.Ground.FindWay(W.A, W.B, Way);
				S.Crowd.Deliver(W, std::move(Way));
			}
		}
		int32 Count(TFunctionRef<bool(const FFlPerson&)> F) const
		{
			int32 N = 0;
			for (const FFlPerson& Q : S.Crowd.People) N += F(Q);
			return N;
		}
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFortLifeTwentyMinutes, "SpeedSeat.Fort.Life.TwentyMinutes", FortLifeFlags)
bool FFortLifeTwentyMinutes::RunTest(const FString&)
{
	FPlay P(9.f);
	if (!TestTrue(TEXT("plan and ground"), P.bOk)) return false;
	int32 Overlaps = 0, Touch = 0, Under = 0, Trips = 0, Tour = 0;
	float Stuck = 0.f;
	std::vector<bool> Was(P.S.Traffic.Vehicles.size());
	for (int32 n = 0; n < int32(1200.f / Dt); ++n)
	{
		P.Step();
		const auto& V = P.S.Traffic.Vehicles;
		for (size_t i = 0; i < V.size(); ++i)
		{
			Stuck = FMath::Max(Stuck, V[i].Blocked);
			Trips += Was[i] && !V[i].bMoving;
			Was[i] = V[i].bMoving;
			for (size_t k = i + 1; k < V.size(); ++k) Overlaps += FFlTraffic::Overlap(V[i], V[k], 0.f);
		}
		// the follow-me car and the lorry behind it
		const FFlGuide& G = P.S.Guide;
		Tour += G.bGuest && FFlVec::Dist2D(G.P, G.Guest.Middle()) < 4.5;
		Tour += G.bGuest && std::abs(G.Guest.RearAxle.Z - P.S.Crowd.Ground.HeightAt(G.Guest.RearAxle.X, G.Guest.RearAxle.Y)) > 0.5;      // on the ground, not under it
		for (const FFlVehicle& C : V) Tour += FFlTraffic::Overlap(C, G.Guest, 0.f);
		const auto& Q = P.S.Crowd.People;
		for (size_t i = 0; i < Q.size(); ++i)
		{
			if (Q[i].State == FFlPerson::Inside) continue;
			Tour += FFlVec::Dist2D(Q[i].P, G.P) < 0.95 || FFlVec::Dist2D(Q[i].P, G.Guest.FrontAxle) < 1.25 || FFlVec::Dist2D(Q[i].P, G.Guest.RearAxle) < 1.25;
			for (size_t k = i + 1; k < Q.size(); ++k) Touch += Q[k].State != FFlPerson::Inside && FFlVec::Dist2D(Q[i].P, Q[k].P) < 0.45;
			for (const FFlVehicle& C : V)
			{
				const FFlVec D = Q[i].P - C.Middle();
				const double Cy = std::cos(C.Yaw()), Sy = std::sin(C.Yaw());
				const double Fore = Cy * D.X + Sy * D.Y;      // the middle lies between the axles, not between the bumpers
				Under += Fore < C.Shape.Base * 0.5 + C.Shape.Front && Fore > -C.Shape.Base * 0.5 - C.Shape.Rear && std::abs(-Sy * D.X + Cy * D.Y) < C.Shape.Half;
			}
		}
	}
	TestEqual(TEXT("vehicles that overlap"), Overlaps, 0);
	TestEqual(TEXT("people in each other"), Touch, 0);
	TestEqual(TEXT("people under a vehicle"), Under, 0);
	TestEqual(TEXT("whoever the follow-me car or its lorry touch"), Tour, 0);
	TestTrue(FString::Printf(TEXT("the follow-me car shows the lorry round (%d times)"), P.S.Guide.Tours), P.S.Guide.Tours >= 6);
	TestTrue(FString::Printf(TEXT("nobody is stuck on the road (longest stop %.0f s)"), Stuck), Stuck < 60.f);
	TestTrue(FString::Printf(TEXT("they get somewhere (%d trips)"), Trips), Trips > 30);
	TestTrue(FString::Printf(TEXT("people find their way (%d gave up)"), P.S.Crowd.GaveUp), P.S.Crowd.GaveUp < 5);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFortLifeDay, "SpeedSeat.Fort.Life.Day", FortLifeFlags)
bool FFortLifeDay::RunTest(const FString&)
{
	auto Out = [](const FFlPerson& Q) { return Q.State != FFlPerson::Inside; };
	FPlay Night(3.f), Morning(9.5f), Evening(17.f);
	if (!TestTrue(TEXT("plan and ground"), Night.bOk && Morning.bOk && Evening.bOk)) return false;
	for (int32 n = 0; n < 1200; ++n) { Night.Step(); Morning.Step(); Evening.Step(); }
	const int32 N = Night.Count(Out), M = Morning.Count(Out);
	TestTrue(FString::Printf(TEXT("at three in the night only guards and patrols are out (%d), by day most (%d)"), N, M), N > 0 && N < 12 && M > 30);
	TestTrue(TEXT("the squad marches in the morning"), Morning.Count([](const FFlPerson& Q) { return Q.State == FFlPerson::InRank && FCStringAnsi::Strcmp(Q.Clip, "march") == 0; }) >= 6);
	// a whole day in twelve minutes: every change of duty, and nobody holds a place that is not in his group
	FPlay Whole(5.f, 2);
	Whole.HourPerS = 1.f / 30.f;
	int32 Wrong = 0;
	for (int32 n = 0; n < int32(720.f / Dt); ++n)
	{
		Whole.Step();
		Wrong += Whole.Count([&](const FFlPerson& Q) { return Q.Spot >= 0 && (Q.Duty < 0 || Q.Spot >= int(Whole.S.Crowd.Groups[Q.Duty].size()) || Whole.S.Crowd.Groups[Q.Duty][Q.Spot].Owner != int(&Q - Whole.S.Crowd.People.data())); });
	}
	TestEqual(TEXT("places that do not belong to their person, through a whole day"), Wrong, 0);
	TestTrue(TEXT("football in the afternoon"), Evening.S.Crowd.bBall && Evening.Count([](const FFlPerson& Q) { return Q.State == FFlPerson::Playing; }) >= 8);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFortLifePlaces, "SpeedSeat.Fort.Life.Places", FortLifeFlags)
bool FFortLifePlaces::RunTest(const FString&)
{
	FPlay P(10.f);
	if (!TestTrue(TEXT("plan and ground"), P.bOk)) return false;
	// "seat" x y yaw, half depth, half length; "piece" name x y yaw, outline (make_fort_life.py takes them from the places of houses and vehicles)
	struct FBox { double X, Y, Yaw, X0, X1, Y0, Y1; };
	TArray<FBox> Seats, Pieces;
	for (const TArray<FString>& W : P.S.Rest)
	{
		auto F = [&W](int32 i) { return W.IsValidIndex(i) ? FCString::Atod(*W[i]) : 0.0; };
		if (W[0] == TEXT("seat")) Seats.Add({ F(1), F(2), FMath::DegreesToRadians(F(3)), -F(4), F(4), -F(5), F(5) });
		else if (W[0] == TEXT("piece")) Pieces.Add({ F(2), F(3), FMath::DegreesToRadians(F(4)), F(5), F(6), F(7), F(8) });
	}
	TestTrue(TEXT("seats and pieces of work are known"), Seats.Num() > 20 && Pieces.Num() > 20);
	auto Off = [](const TArray<FBox>& L, double X, double Y)      // m from the nearest one, 0 = in it
	{
		double Best = 1e9;
		for (const FBox& B : L)
		{
			const double C = FMath::Cos(B.Yaw), S = FMath::Sin(B.Yaw), U = (X - B.X) * C + (Y - B.Y) * S, V = -(X - B.X) * S + (Y - B.Y) * C;
			Best = FMath::Min(Best, FMath::Sqrt(FMath::Square(FMath::Max3(B.X0 - U, 0.0, U - B.X1)) + FMath::Square(FMath::Max3(B.Y0 - V, 0.0, V - B.Y1))));
		}
		return Best;
	};
	const FFlCrowd& C = P.S.Crowd;
	struct FPlace { FFlVec P; bool bSits; };
	TArray<FPlace> All;
	for (size_t g = 0; g < C.Groups.size(); ++g)
		for (const FFlSpot& S : C.Groups[g])
		{
			auto Is = [&S](std::initializer_list<const char*> L) { for (const char* N : L) if (S.Clip == N) return true; return false; };
			const FString Where = FString::Printf(TEXT("%s of %s at (%.1f %.1f)"), UTF8_TO_TCHAR(S.Clip.c_str()), UTF8_TO_TCHAR(C.GroupNames[g].c_str()), S.P.X, S.P.Y);
			const bool bSits = Is({ "sit", "sit_talk", "eat", "cards", "table" });
			if (bSits) TestTrue(*(TEXT("something to sit on: ") + Where), Off(Seats, S.P.X, S.P.Y) < 0.15);
			const double Reach = Is({ "engine", "hose" }) ? 0.6 : Is({ "work", "kneel" }) ? 0.55 : Is({ "bench" }) ? 0.45 : 0.0;
			if (Reach > 0.0)
			{
				TestTrue(*(TEXT("his work before him: ") + Where), Off(Pieces, S.P.X + Reach * FMath::Cos(S.Yaw), S.P.Y + Reach * FMath::Sin(S.Yaw)) < 0.2);
				TestTrue(*(TEXT("not in his work: ") + Where), Off(Pieces, S.P.X, S.P.Y) > 0.2);
			}
			for (const FPlace& O : All) TestTrue(*(TEXT("a place of his own: ") + Where), FFlVec::Dist2D(O.P, S.P) > (O.bSits && bSits ? 0.55 : 0.72));
			All.Add({ S.P, bSits });
		}
	// nothing stands on the pitch or on the round of a squad or patrol
	int32 Things = 0;
	for (double A = -C.Pitch.Half + 1.0; A < C.Pitch.Half; A += 1.0)
		for (double B = -C.Pitch.Wide + 1.0; B < C.Pitch.Wide; B += 1.0)
		{
			const FFlVec Q = C.PitchPoint(A, B);
			if (C.Pitch.Half - FMath::Abs(A) < 1.5 && FMath::Abs(FMath::Abs(B) - 3.7) < 1.5) continue;      // the posts of the goals
			if (!C.Ground.CanStand(Q.X, Q.Y) && Things++ < 5) AddInfo(FString::Printf(TEXT("on the pitch: something at (%.1f %.1f)"), Q.X, Q.Y));
		}
	TestEqual(TEXT("square metres of the pitch with furniture on them"), Things, 0);
	for (const FFlRank& R : C.Ranks)
	{
		int32 Bad = 0;
		for (const FFlVec& Q : R.Line) Bad += !C.Ground.CanStand(Q.X, Q.Y);
		TestTrue(FString::Printf(TEXT("the round of %s is free (%d of %d points are not)"), UTF8_TO_TCHAR(R.Name.c_str()), Bad, int32(R.Line.size())), !Bad && R.Line.size() > 8);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFortLifeAlarm, "SpeedSeat.Fort.Life.Alarm", FortLifeFlags)
bool FFortLifeAlarm::RunTest(const FString&)
{
	// who decides: only an enemy in the air makes an alarm
	TestEqual(TEXT("in the air"), AFortLife::MoodOf(true, EFortAlert::Alarm, false), 1);
	TestEqual(TEXT("on the ground of the island"), AFortLife::MoodOf(true, EFortAlert::Alarm, true), 0);
	TestEqual(TEXT("peaceful garrison"), AFortLife::MoodOf(false, EFortAlert::Alarm, false), 0);
	TestEqual(TEXT("all launchers gone"), AFortLife::MoodOf(true, EFortAlert::Disarmed, true), 2);

	FPlay P(10.f);
	if (!TestTrue(TEXT("plan and ground"), P.bOk)) return false;
	FFlCrowd& C = P.S.Crowd;
	FFlTraffic& T = P.S.Traffic;
	TestEqual(TEXT("launchers in the plan"), int32(C.Sites.size()), 6);
	for (const FFlCrowd::FSite& L : C.Sites) T.Expose(L.P);
	auto Play = [&P](float Seconds) { for (int32 n = 0; n < int32(Seconds / Dt); ++n) P.Step(); };
	auto Mood = [&](EFlMood M) { C.SetMood(M, true); T.SetAlarm(M == EFlMood::Alarm); };
	auto Outside = [&P]() { return P.Count([](const FFlPerson& Q) { return Q.Post < 0 && Q.State != FFlPerson::Inside; }); };
	auto Nearest = [&C](bool bAll)
	{
		double D = 1e9;
		for (const FFlPerson& Q : C.People) if (Q.State != FFlPerson::Inside) for (const FFlCrowd::FSite& L : C.Sites) if (bAll || L.bUnderFire) D = FMath::Min(D, FFlVec::Dist2D(Q.P, L.P));
		return D;
	};
	Play(30.f);
	const int32 Before = Outside();
	Mood(EFlMood::Alarm);
	Play(80.f);
	TestEqual(TEXT("outside after 80 s of alarm"), Outside(), 0);
	TestTrue(FString::Printf(TEXT("nobody near a launcher (%.0f m)"), Nearest(true)), Nearest(true) > 38.0);
	Mood(EFlMood::Routine);
	Play(150.f);
	TestTrue(FString::Printf(TEXT("calm again: %d outside, before %d"), Outside(), Before), Outside() > Before * 0.7f);
	Mood(EFlMood::Alarm);
	Play(6.5f);
	for (FFlCrowd::FSite& L : C.Sites) L.bUnderFire = true;
	Play(5.f);      // FFortFight::UnderFireBeforeBang
	const double Five = Nearest(false);
	Play(6.f);
	TestTrue(FString::Printf(TEXT("under fire while they work on it: %.0f m away after 5 s, %.0f m after 11 s"), Five, Nearest(false)), Five > 12.0 && Nearest(false) > 28.0);
	for (FFlCrowd::FSite& L : C.Sites) L.bUnderFire = L.bAlive = false;
	Mood(EFlMood::GivenUp);
	Play(80.f);
	const int32 Lined = P.Count([](const FFlPerson& Q) { return Q.Party >= 0 && Q.Spot == Q.Party && Q.State == FFlPerson::Staying; });
	TestTrue(FString::Printf(TEXT("%d line up and wave"), Lined), Lined >= 30);
	Play(200.f);
	TestTrue(FString::Printf(TEXT("then the usual day: %d outside, before %d"), Outside(), Before), Outside() > Before * 0.7f && C.PartyLeft <= 0.f);
	TestTrue(TEXT("the crews do not go back to a wreck"), Nearest(true) > 35.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFortLifeRunway, "SpeedSeat.Fort.Life.Runway", FortLifeFlags)
bool FFortLifeRunway::RunTest(const FString&)
{
	FPlay P(10.f, 2);
	if (!TestTrue(TEXT("plan and ground"), P.bOk)) return false;
	float Longest = 0.f;
	for (int32 Landing = 0; Landing < 6; ++Landing)
	{
		P.S.Traffic.bRunwayFree = true;
		for (int32 n = 0; n < 3000; ++n) P.Step();
		P.S.Traffic.bRunwayFree = false;
		int32 Last = 0;
		for (int32 n = 0; n < 3000; ++n) { P.Step(); if (P.S.Traffic.RunwayBusy()) Last = n; }
		Longest = FMath::Max(Longest, Last * Dt);
	}
	TestTrue(FString::Printf(TEXT("the runway is empty %.0f s after somebody comes in, and stays so"), Longest), Longest < 100.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FFortLifeVisitors, "SpeedSeat.Fort.Life.Visitors", FortLifeFlags)
bool FFortLifeVisitors::RunTest(const FString&)
{
	FPlay P(10.f);
	if (!TestTrue(TEXT("plan and ground"), P.bOk)) return false;
	// an aircraft, low over the camp
	for (int32 n = 0; n < 200; ++n) P.Step();
	P.S.Crowd.LowPass({ -480, 200, 60 }, 450.f);
	int32 Heads = 0;
	for (int32 n = 0; n < 60; ++n)
	{
		P.Step();
		Heads = FMath::Max(Heads, P.Count([](const FFlPerson& Q) { return FCStringAnsi::Strcmp(Q.Clip, "look_up") == 0 || FCStringAnsi::Strcmp(Q.Clip, "wave") == 0; }));
	}
	TestTrue(FString::Printf(TEXT("they look up and wave (%d)"), Heads), Heads >= 8);
	// on foot to every barrier
	int32 Salutes = 0;
	for (const FFlBarrier& B : P.S.Traffic.Barriers)
	{
		if (B.bLight) continue;
		P.Visitor = { { B.P + FFlVec(4.5, 4.5), 0.4f, true } };
		bool bSalute = false;
		for (int32 n = 0; n < 160; ++n)
		{
			P.Step();
			bSalute |= P.Count([&B](const FFlPerson& Q) { return Q.Role == "guard" && FCStringAnsi::Strcmp(Q.Clip, "salute") == 0 && FFlVec::Dist2D(Q.P, B.P) < 20; }) > 0;
		}
		TestTrue(FString::Printf(TEXT("barrier %s opens"), UTF8_TO_TCHAR(B.Name.c_str())), B.Open > 0.95f);
		Salutes += bSalute;
	}
	TestTrue(TEXT("a guard salutes"), Salutes >= 1);
	// somebody has something to say
	for (const FFlPerson& Q : P.S.Crowd.People)
		if (Q.State == FFlPerson::Staying && Q.Role == "mechanic") { P.Visitor = { { Q.P + FFlVec(3.0, 0.0), 0.4f, true } }; break; }
	bool bSaid = false;
	for (int32 n = 0; n < 1200 && !bSaid; ++n) { P.Step(); bSaid = P.S.Crowd.Speaker >= 0; }
	TestTrue(TEXT("somebody says a line"), bSaid);
	return true;
}

#endif

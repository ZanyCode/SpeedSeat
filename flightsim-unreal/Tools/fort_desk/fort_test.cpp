#include <chrono>
#include <cstring>
// Desk test of FortLifeSim: run.py
#include "FortLifeCrowd.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <crtdbg.h>
#include <fstream>
#include <map>
#include <sstream>

/** Alarm, one launcher after the other under fire, calm again, alarm, giving up, routine: with everything that must never happen counted. */
static double WayMs = 0, WayMost = 0;
static int WayNum = 0;
static bool TimedWay(const FFlGround& G, const FFlVec& A, const FFlVec& B, std::vector<FFlVec>& Out)
{
	const auto T0 = std::chrono::steady_clock::now();
	const bool bOk = G.FindWay(A, B, Out);
	const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count();
	if (Ms > 60 && std::getenv("FORT_SLOW")) printf("slow way %.0f ms ok %d from (%.0f %.0f) to (%.0f %.0f), %d corners\n", Ms, bOk, A.X, A.Y, B.X, B.Y, int(Out.size()));
	WayMs += Ms; WayMost = std::max(WayMost, Ms); ++WayNum;
	return bOk;
}

static int Alarm(FFlTraffic T, FFlCrowd C, float Hour, bool bLoud)
{
	const float Dt = 1.f / (std::getenv("FORT_FPS") ? float(std::atof(std::getenv("FORT_FPS"))) : 20.f);      // a fast computer takes tiny steps
	const std::vector<FFlObstacle> None;
	int Bad = 0, Touch = 0, Under = 0, Clock = 0;
	for (const auto& L : C.Sites) T.Expose(L.P);
	auto Fault = [&](bool bOk, const char* What, double A, double B = 0) { if (!bOk) ++Bad; if (!bOk || bLoud) printf("  %s alarm at %.1f h: %s (%.1f %.1f)\n", bOk ? "ok  " : "BAD ", Hour, What, A, B); };
	auto Run = [&](float Seconds, auto&& Each)
	{
		for (int n = 0; n < int(Seconds / Dt); ++n, ++Clock)
		{
			std::vector<FFlObstacle> Road;
			C.PeopleOnRoads(Road);
			C.AtTheGates(T);
			T.Step(Dt, Road);
			C.Step(Dt, Hour, T, None);
			for (int k = 0; k < 8 && !C.Wishes.empty(); ++k)      // as in the game: some for each picture
			{
				const auto W = C.Wishes.front();
				C.Wishes.erase(C.Wishes.begin());
				std::vector<FFlVec> Way;
				TimedWay(C.Ground, W.A, W.B, Way);
				C.Deliver(W, std::move(Way));
			}
			for (size_t i = 0; i < C.People.size(); ++i)
			{
				const auto& Q = C.People[i];
				if (Q.State == FFlPerson::Inside) continue;
				for (size_t k = i + 1; k < C.People.size(); ++k)
					if (C.People[k].State != FFlPerson::Inside && FFlVec::Dist2D(Q.P, C.People[k].P) < 0.45 && Touch++ % 100 == 0) printf("  touch at %.1f %.1f: %s %d, %s %d\n", Q.P.X, Q.P.Y, Q.Role.c_str(), Q.State, C.People[k].Role.c_str(), C.People[k].State);
				for (const auto& V : T.Vehicles)
				{
					const FFlVec D = Q.P - V.Middle();
					const double c = std::cos(V.Yaw()), s = std::sin(V.Yaw()), F = c * D.X + s * D.Y;
					if (F < V.Shape.Base * 0.5 + V.Shape.Front && F > -V.Shape.Base * 0.5 - V.Shape.Rear && std::abs(-s * D.X + c * D.Y) < V.Shape.Half && Under++ % 50 == 0) printf("  %s under a vehicle at %.1f %.1f, v %.1f\n", Q.Role.c_str(), Q.P.X, Q.P.Y, V.V);
				}
			}
			for (size_t i = 0; i < T.Vehicles.size(); ++i) for (size_t k = i + 1; k < T.Vehicles.size(); ++k) if (FFlTraffic::Overlap(T.Vehicles[i], T.Vehicles[k], 0.f)) { ++Bad; printf("  vehicles %zu and %zu touch\n", i, k); }
			Each(n * Dt);
		}
	};
	auto Count = [&](auto&& F) { int N = 0; for (auto& Q : C.People) N += F(Q); return N; };
	auto Out = [](const FFlPerson& Q) { return Q.State != FFlPerson::Inside && Q.Post < 0; };
	auto Mood = [&](EFlMood M, bool bParty) { C.SetMood(M, bParty); T.SetAlarm(M == EFlMood::Alarm); C.Plane = { -500, -900, 300 }; };
	auto Nothing = [](float) {};

	Run(60, Nothing);
	const int Before = Count(Out);
	Mood(EFlMood::Alarm, false);
	int Wrong = 0, AtWork = 0;
	float Last = 0.f;
	std::vector<bool> Astray(C.People.size());
	int Late = 0;
	Run(120, [&](float t)
	{
		for (size_t i = 0; i < C.People.size(); ++i) if (C.People[i].Fright == FFlPerson::WrongWay) Astray[i] = true;
		int N = 0;
		for (auto& Q : C.People) N += Q.Post >= 0 && Q.State == FFlPerson::Staying && !std::strncmp(C.GroupNames[std::max(Q.Duty, 0)].c_str(), "werfer_", 7);
		AtWork = std::max(AtWork, N);
		if (Count(Out)) Last = t;
		if (t > 60.f && !Late) Late = 1 + Count(Out);
	});
	for (bool b : Astray) Wrong += b;
	Fault(Count(Out) <= 1, "everybody is in a house, the last one after s", Last, Count(Out));
	if (Count(Out)) for (auto& Q : C.People) if (Out(Q)) printf("     %s state %d fright %d at %.1f %.1f, door %s, stuck %.1f\n", Q.Role.c_str(), Q.State, Q.Fright, Q.P.X, Q.P.Y, C.HomeNames[Q.Door].c_str(), Q.Stuck);
	Fault(Late <= 6, "still outside after a minute", Late - 1);
	Fault(Before < 60 || Wrong >= 3, "some run the wrong way first", Wrong, Before);
	Fault(AtWork >= 12, "crews get their launchers ready, at most at the same time", AtWork);
	auto Nearest = [&](int L) { double D = 1e9; for (auto& Q : C.People) if (Q.State != FFlPerson::Inside) D = std::min(D, FFlVec::Dist2D(Q.P, C.Sites[L].P)); return D; };
	for (int L = 0; L < int(C.Sites.size()); ++L) Fault(Nearest(L) > 38, "nobody near a launcher any more, m", Nearest(L), L + 1);
	const int Rolling = int(std::count_if(T.Vehicles.begin(), T.Vehicles.end(), [](const FFlVehicle& V) { return V.V > 0.1f; }));
	Fault(Rolling <= 1, "vehicles that still drive after 75 s", Rolling);
	for (auto& V : T.Vehicles) for (auto& L : C.Sites) if (!V.bMoving) Fault(FFlVec::Dist2D(V.Middle(), L.P) > 35, "no vehicle beside a launcher, m", FFlVec::Dist2D(V.Middle(), L.P));

	// calm again
	Mood(EFlMood::Routine, false);
	Run(150, Nothing);
	const int Again = Count(Out);
	Fault(Again > Before * 0.75, "they come out again", Again, Before);
	Fault(std::any_of(T.Vehicles.begin(), T.Vehicles.end(), [](const FFlVehicle& V) { return V.V > 1.f; }), "and the vehicles drive", 0);

	// the worst case: under fire just when they are at work on it
	Mood(EFlMood::Alarm, false);
	Run(6.5, Nothing);
	for (auto& L : C.Sites) L.bUnderFire = true;
	double Least = 1e9, After3 = 1e9;
	Run(5, Nothing);      // FFortFight::UnderFireBeforeBang
	for (int L = 0; L < int(C.Sites.size()); ++L) After3 = std::min(After3, Nearest(L));
	Fault(After3 > 12, "5 s after the first shot nobody is inside the ring of planks, m", After3);
	Run(6, Nothing);
	for (int L = 0; L < int(C.Sites.size()); ++L) { Least = std::min(Least, Nearest(L)); C.Sites[L].bAlive = C.Sites[L].bUnderFire = false; }
	Fault(Least > 28, "11 s after it nobody is near, m", Least);

	// all six are gone
	Mood(EFlMood::GivenUp, true);
	int Party = 0, At20 = 0;
	float There = 0.f;
	std::map<std::string, int> Heard;
	C.Events.clear();
	Run(80, [&](float t) { const int N = Count([](const FFlPerson& Q) { return Q.Party >= 0 && Q.State == FFlPerson::Staying && Q.Spot == Q.Party; }); if (N > Party) { Party = N; There = t; } if (t < 20.f) At20 = N; });
	for (auto& E : C.Events) ++Heard[E.What];
	Fault(Party >= 30, "line up and wave, the last one after s", Party, There);
	Fault(At20 >= 12, "already there after 20 s", At20);
	Fault(Heard["cheer"] >= 3, "cheers", Heard["cheer"]);
	Run(240, Nothing);
	const int Friendly = Count(Out);
	Fault(Friendly > Before * 0.75, "and then the usual day", Friendly, Before);
	Fault(C.PartyLeft <= 0.f && !Count([](const FFlPerson& Q) { return Q.Fright != FFlPerson::None; }), "nobody is frightened any more", 0);
	// from the first second: the player comes back into the danger zone
	Mood(EFlMood::Alarm, false);
	C.Settle(Hour);
	Fault(Count(Out) == 0, "settled into an alarm: nobody outside", Count(Out));
	Fault(!Touch && !Under, "people in each other, under a vehicle", Touch, Under);
	Fault(C.GaveUp <= 8, "gave up", C.GaveUp);
	return Bad;
}

int main(int Argc, char** Argv)
{
#ifdef _CRT_REPORT_STDERR
	for (int k : { _CRT_ERROR, _CRT_ASSERT }) { _CrtSetReportMode(k, _CRTDBG_MODE_FILE); _CrtSetReportFile(k, _CRTDBG_FILE_STDERR); }
	_set_abort_behavior(0, _WRITE_ABORT_MSG);
#endif
	std::ifstream F(Argv[1]);
	const float Seconds = Argc > 2 ? float(atof(Argv[2])) : 1200.f;
	const uint32_t Seed = Argc > 3 ? atoi(Argv[3]) : 1;
	FFlTraffic T;
	FFlCrowd C;
	FFlGuide Guide;
	std::string Line;
	while (std::getline(F, Line))
	{
		std::istringstream I(Line);
		std::string K, X;
		I >> K;
		if (K.empty() || K[0] == '#') continue;
		std::vector<std::string> W;
		while (I >> X) W.push_back(X);
		if (T.Read(K, W) || C.Read(K, W) || K == "guide" && Guide.Read(W)) continue;
		if ((K == "seg" || K == "next" || K == "zone" || K == "stop" || K == "barrier" || K == "light" || K == "person" || K == "spot" || K == "home" || K == "rank" || K == "pitch")) { printf("bad line: %.80s\n", Line.c_str()); return 1; }
	}
	// ---- the follow-me car: an aircraft lands at several places, taxis after the car, stops now and then
	for (int Try = 0; Try < 6 && Guide.bThere; ++Try)
	{
		FFlGuide Q = Guide;
		FFlVec A(-900, Try * 150.0 - 400);
		double Head = Try % 2 ? -1.5708 : 1.5708;
		float V = 26.f, Nearest = 1e9f, Took = 0.f, Fast = 0.f;
		bool bArrived = false;
		const float Dt = 1.f / 60.f;
		for (int n = 0; n < 60 * 400 && !(bArrived && Q.State == FFlGuide::Home); ++n)
		{
			Q.Step(Dt, true, A, Head, V);
			if (!bArrived)
			{
				float Want = Q.State == FFlGuide::Lead ? std::min(9.f, float(FFlVec::Dist2D(A, Q.P) - 20.0) * 0.5f) : 5.f;
				if (n % 3000 > 2700) Want = 0.f;
				FFlVec To = Q.State == FFlGuide::Lead ? Q.P : A + FFlVec(std::cos(Head), std::sin(Head));
				if (FFlVec::Dist2D(A, Q.Stand) < 35) { To = Q.Stand; Want = std::min(Want + 2.f, float(FFlVec::Dist2D(A, Q.Stand)) * 0.4f); if (FFlVec::Dist2D(A, Q.Stand) < 6) Want = 0.f; }
				V += std::min(std::max(Want - V, -2.5f * Dt), 1.f * Dt);
				double Off = std::atan2(To.Y - A.Y, To.X - A.X) - Head;
				while (Off > 3.1416) Off -= 6.2832;
				while (Off < -3.1416) Off += 6.2832;
				Head += std::min(std::max(Off, -0.6 * Dt), 0.6 * Dt) * std::min(V, 3.f) / 3.f;
				A = A + FFlVec(std::cos(Head), std::sin(Head)) * double(std::max(V, 0.f) * Dt);
			}
			Took += Dt;
			if (FFlVec::Dist2D(A, Q.P) < 10.0 && n % 40 == 0) printf("   %.1f s state %d car %.0f %.0f yaw %.1f v %.1f aircraft %.0f %.0f head %.1f v %.1f\n", Took, Q.State, Q.P.X, Q.P.Y, Q.Yaw, Q.V, A.X, A.Y, Head, V);
			Nearest = std::min(Nearest, float(FFlVec::Dist2D(A, Q.P)));
			Fast = std::max(Fast, Q.V);
			bArrived |= Q.bArrived;
		}
		printf("follow-me from y %.0f: %s after %.0f s, never nearer than %.1f m, up to %.0f m/s, back home: %s\n", Try * 150.0 - 400, bArrived ? "at the stand" : "LOST", Took, Nearest, Fast, Q.State == FFlGuide::Home ? "yes" : "NO");
		if (!bArrived || Nearest < 9.f || Q.State != FFlGuide::Home) return 1;
	}
	T.Start(9, 5, Seed);
	// the scanned ground if there is one, otherwise a plain with some houses
	FFlGround& G = C.Ground;
	std::ifstream Scan(Argc > 4 ? Argv[4] : "", std::ios::binary);
	if (Scan)
	{
		int H[4];
		Scan.read((char*)H, 16);
		G.X0 = H[0]; G.Y0 = H[1]; G.Nx = H[2]; G.Ny = H[3];
		G.Kind.resize(size_t(G.Nx) * G.Ny);
		G.Height.resize(G.Kind.size());
		Scan.read((char*)G.Kind.data(), G.Kind.size());
		Scan.read((char*)G.Height.data(), G.Height.size() * 2);
	}
	else
	{
		G.X0 = -960; G.Y0 = -500; G.Nx = 1900; G.Ny = 1500;
		G.Kind.assign(size_t(G.Nx) * G.Ny, FFlGround::Free);
		G.Height.assign(G.Kind.size(), 0);
		const double Houses[][4] = { { -575, -35, -557, -5 }, { -575, 15, -557, 45 }, { -575, 65, -557, 95 }, { -535, 105, -507, 155 }, { -545, 500, -507, 540 }, { -470, 100, -455, 112 }, { -490, 200, -480, 210 } };
		for (const auto& B : Houses)
			for (double X = B[0]; X < B[2]; X += 1) for (double Y = B[1]; Y < B[3]; Y += 1) G.Kind[G.Cell(X, Y)] = FFlGround::Blocked;
	}
	Guide.OnGround(C.Ground);
	C.AlsoLanes = Guide.Ways();
	C.Start(T, Seed);
	for (auto& R : C.Ranks) printf("%s %.0f m, ", R.Name.c_str(), R.Line.size() * 0.5);
	printf("%zu people\n", C.People.size());
	int Bad0 = 0;
	if (const char* Only = std::getenv("FORT_ALARM"))
	{
		for (float H : { 9.6f, 12.4f, 17.f, 21.f, 2.f }) if (!std::getenv("FORT_HOUR") || std::abs(std::atof(std::getenv("FORT_HOUR")) - H) < 0.05) { FFlCrowd Q = C; Q.Settle(H); Bad0 += Alarm(T, Q, H, Only[0] == '2'); }
		if (Only[0] != '0') { printf("alarm: %d faults; %d ways, %.2f ms each, at most %.1f\n", Bad0, WayNum, WayMs / std::max(WayNum, 1), WayMost); return Bad0 ? 1 : 0; }
	}
	const float Hour0 = 5.5f + (Seed % 5) * 3.f, HourPerS = Seed % 2 ? 1.f / 3600.f : 1.f / 300.f;
	if (std::getenv("FORT_SQUAD")) { C.Settle(12.6f); std::vector<FFlObstacle> No; C.Settle(9.5f); for (int k = 0; k < 600; ++k) { C.Step(0.05f, 9.5f, T, No); if (k % 100 == 0) for (auto& Q : C.People) if (Q.Role == "soldier") printf("SQ %d state %d duty %d %.1f %.1f %s wait %.1f\n", k, Q.State, Q.Duty, Q.P.X, Q.P.Y, Q.Clip, Q.Wait); } }
	C.Settle(Hour0);
	int PeopleTouch = 0, UnderCar = 0, InWall = 0, NoWay = 0, Ways = 0, Arrivals = 0;
	float LongestStuck = 0.f, FastestP = 0.f;
	std::map<std::string, int> StuckAt, Asks, Heard, NoWayTo;
	std::vector<FFlObstacle> OnRoad;
	double CrowdS = 0.0;
	int Calls = 0, Opened = 0, Saluted = 0, Lines = 0;
	bool bSaluted = false;
	printf("%zu stretches, %zu stops, %zu vehicles\n", T.Segs.size(), T.Stops.size(), T.Vehicles.size());
	const float Dt = 1.f / 20.f;
	int Bad = 0, Trips = 0, Overlaps = 0;
	float WorstBlocked = 0.f, WorstA = 0.f, WorstStep = 0.f;
	std::map<std::string, int> Visits;
	std::vector<bool> Was(T.Vehicles.size());
	const auto T0 = std::chrono::steady_clock::now();
	const std::vector<FFlObstacle> None;
	float Toured = 0.f, GuestStands = 0.f, LongestGuest = 0.f, Under = 0.f;
	int TourBad = 0, TourWall = 0;
	int Said = 0, Busy = 0, Gates[5] = {}, Heeded = 0, InCamp = 0;
	float LongestBusy = 0.f;
	for (int n = 0; n < int(Seconds / Dt); ++n)
	{
		const float Time = n * Dt;
		T.bRunwayFree = !(Seed % 2 == 0 && n % 12000 > 8000);
		if (!T.bRunwayFree) { Busy += T.RunwayBusy(); LongestBusy = std::max(LongestBusy, Busy * Dt); } else Busy = 0;
		std::vector<FFlVec> Before;
		for (auto& V : T.Vehicles) Before.push_back(V.FrontAxle);
		// a visitor on foot stands for a minute at each barrier, one step beside the lane
		std::vector<FFlObstacle> Visit;
		const int Leg = n / 1200;
		if (Leg % 4 == 1)
		{
			std::vector<int> Arms;
			for (int b = 0; b < int(T.Barriers.size()); ++b) if (!T.Barriers[b].bLight) Arms.push_back(b);
			const auto& Bar = T.Barriers[Arms[Leg / 4 % Arms.size()]];
			Visit.push_back({ Bar.P + FFlVec(4.5, 4.5), 0.4f, true });
			if (n % 1200 == 200) { ++Calls; Opened += Bar.Open > 0.9f; }
			if (n % 1200 == 1199) { Saluted += bSaluted; bSaluted = false; }
		}
		OnRoad.clear();
		for (auto& O : Visit) OnRoad.push_back(O);
		C.PeopleOnRoads(OnRoad);
		C.AtTheGates(T);
		Guide.Bodies(OnRoad);
		T.Step(Dt, OnRoad);
		{
			std::vector<FFlObstacle> Others = Visit;
			C.PeopleOnRoads(Others);
			Guide.Step(Dt, false, { 4000, 0 }, 0.0, 0.f, &Others, T.bRunwayFree);
			Toured += Guide.State == FFlGuide::Tour ? Dt : 0.f;
			// the car as a vehicle like the others
			FFlVehicle Car;
			Car.Shape = { 0.7f, 0.75f, 2.4f, 0.95f, 1.4f };
			const FFlVec D(std::cos(Guide.Yaw), std::sin(Guide.Yaw));
			Car.FrontAxle = Guide.P + D * 1.2;
			Car.RearAxle = Guide.P - D * 1.2;
			if (Guide.bGuest)
			{
				const FFlVehicle* const Own[] = { &Guide.Guest, &Car };
				GuestStands = Guide.State == FFlGuide::Tour && Guide.Guest.V < 0.05f && Guide.V < 0.05f ? GuestStands + Dt : 0.f;
				LongestGuest = std::max(LongestGuest, GuestStands);
				if (FFlTraffic::Overlap(Car, Guide.Guest, 0.1f) && TourBad++ < 5) printf("%.1f s: follow-me car and its lorry touch at (%.0f %.0f)\n", Time, Guide.P.X, Guide.P.Y);
				for (const FFlVehicle* O : Own)
				{
					for (auto& V : T.Vehicles) if (FFlTraffic::Overlap(*O, V, 0.1f) && TourBad++ < 5) printf("%.1f s: the tour touches a vehicle at (%.0f %.0f)\n", Time, V.Middle().X, V.Middle().Y);
					for (auto& Q : C.People)
					{
						const FFlVec E = Q.P - O->Middle();
						const double c = std::cos(O->Yaw()), s = std::sin(O->Yaw());
						if (Q.State != FFlPerson::Inside && c * E.X + s * E.Y < O->Shape.Base * 0.5 + O->Shape.Front + 0.1 && c * E.X + s * E.Y > -O->Shape.Base * 0.5 - O->Shape.Rear - 0.1 && std::abs(-s * E.X + c * E.Y) < O->Shape.Half + 0.1 && TourBad++ < 5)
							printf("%.1f s: %s (%d) under the tour at (%.1f %.1f), v %.1f\n", Time, Q.Role.c_str(), Q.State, Q.P.X, Q.P.Y, O->V);
					}
					for (int k = 0; k < 9; ++k)
					{
						FFlVec E[4];
						FFlTraffic::Corners(*O, 0.f, E);
						const FFlVec X = k < 4 ? E[k] : O->Middle();
						if (!C.Ground.CanStand(X.X, X.Y) && TourWall++ < 5) printf("%.1f s: the tour is in something solid at (%.1f %.1f)\n", Time, X.X, X.Y);
					}
				}
			}
		}
		T.Events.clear();
		std::vector<FFlVec> Old;
		std::vector<int> OldState;
		for (auto& Q : C.People) { Old.push_back(Q.P); OldState.push_back(Q.State); }
		const float Hour = std::fmod(Hour0 + Time * HourPerS, 24.f);
		const auto Clock0 = std::chrono::steady_clock::now();
		std::vector<FFlObstacle> Around = Visit;
		Guide.Bodies(Around);
		C.Step(Dt, Hour, T, Around);
		CrowdS += std::chrono::duration<double>(std::chrono::steady_clock::now() - Clock0).count();
		for (auto& Q : C.People) if (!Visit.empty() && Q.Role == "guard" && !std::strcmp(Q.Clip, "salute") && FFlVec::Dist2D(Q.P, Visit[0].P) < 20) bSaluted = true;
		for (auto& Q : C.People) { static std::map<const void*, int> Last; if (Q.Check >= 0 && Last[&Q] != Q.Phase) ++Gates[Q.Phase]; Last[&Q] = Q.Check >= 0 ? Q.Phase : -1; }
		for (auto& Q : C.People) { static std::map<const void*, int> Last; if (Q.Heed >= 0 && !Last[&Q]) ++Heeded; Last[&Q] = Q.Heed >= 0; }
		if (C.Speaker >= 0) { ++Lines; C.Speaker = -1; }
		if (n % 2400 == 1200) C.LowPass({ -480, 200, 80 }, 500.f);
		for (auto& E : C.Events) ++Heard[E.What];
		C.Events.clear();
		while (!C.Wishes.empty())
		{
			const auto W = C.Wishes.back();
			C.Wishes.pop_back();
			std::vector<FFlVec> Way;
			++Ways;
			{ const auto& Q = C.People[W.Who]; if (Q.Tries == 3) { const auto& T_ = T; char Tx[200]; snprintf(Tx, 200, "%s%d (%.0f %.0f)->(%.0f %.0f) kind %d", Q.Role.c_str(), Q.Duty, Q.P.X, Q.P.Y, W.B.X, W.B.Y, int(G.Kind[G.Cell(W.B.X, W.B.Y)])); ++StuckAt[Tx];
				if (StuckAt.size() < 9) { printf("  %.0f s %s side %.0f:", Time, Tx, Q.Side); for (auto& O : C.People) if (&O != &Q && O.State && FFlVec::Dist2D(O.P, Q.P) < 1.6) printf(" [%s%d state %d clip %s %.2f m]", O.Role.c_str(), O.Duty, O.State, O.Clip, FFlVec::Dist2D(O.P, Q.P)); const double a = std::atan2(Q.Way.empty() ? W.B.Y - Q.P.Y : Q.Way[0].Y - Q.P.Y, W.B.X - Q.P.X); printf(" coming %d\n", int(T_.Coming(Q.P + FFlVec(std::cos(a), std::sin(a)), 0.6f, 4.f))); } } }
			++Asks[C.People[W.Who].Role + std::to_string(C.People[W.Who].Duty)];
			if (!TimedWay(C.Ground, W.A, W.B, Way)) { ++NoWay; ++NoWayTo[std::to_string(int(W.B.X)) + "," + std::to_string(int(W.B.Y))]; }
			C.Deliver(W, std::move(Way));
		}
		for (size_t i = 0; i < C.People.size(); ++i)
		{
			const auto& Q = C.People[i];
			if (Q.State == FFlPerson::Inside) continue;
			Arrivals += OldState[i] == FFlPerson::Walking && Q.State == FFlPerson::Staying;
			LongestStuck = std::max(LongestStuck, Q.Stuck);
			if (OldState[i] != FFlPerson::Inside && FFlVec::Dist2D(Q.P, Old[i]) / Dt > 7.0) printf("jump: %s state %d -> %d, %.2f m at (%.1f %.1f)\n", Q.Role.c_str(), int(OldState[i]), int(Q.State), FFlVec::Dist2D(Q.P, Old[i]), Q.P.X, Q.P.Y);
			if (OldState[i] != FFlPerson::Inside) FastestP = std::max(FastestP, float(FFlVec::Dist2D(Q.P, Old[i]) / Dt));
			const int Cl = G.Cell(Q.P.X, Q.P.Y);
			const bool bDeep = !G.CanStand(Q.P.X + .3, Q.P.Y + .3) && !G.CanStand(Q.P.X - .3, Q.P.Y + .3) && !G.CanStand(Q.P.X + .3, Q.P.Y - .3) && !G.CanStand(Q.P.X - .3, Q.P.Y - .3);
			bool bSeat = false;      // on the way to or from a seat
			for (auto& Gr : C.Groups) for (auto& Sp : Gr) bSeat |= (Sp.Clip == "sit" || Sp.Clip == "sit_talk" || Sp.Clip == "table" || Sp.Clip == "cards" || Sp.Clip == "eat" || Sp.Clip == "fish" || Sp.Clip == "engine" || Sp.Clip == "work" || Sp.Clip == "bench" || Sp.Clip == "kneel" || Sp.Clip == "hose") && FFlVec::Dist2D(Sp.P, Q.P) < 3.0;
			if (Cl >= 0 && bDeep && !bSeat && (Q.State == FFlPerson::InRank || Q.Way.size() && FFlVec::Dist2D(Q.P, Q.Way.back()) > 2.5) && InWall++ < 5) printf("%.0f s: person %zu in a wall at (%.1f %.1f)\n", Time, i, Q.P.X, Q.P.Y);
			for (size_t k = i + 1; k < C.People.size(); ++k)
				if (C.People[k].State != FFlPerson::Inside && FFlVec::Dist2D(Q.P, C.People[k].P) < 0.45 && PeopleTouch++ % 200 == 0)
					printf("%.0f s: %zu (%s, %d) and %zu (%s, %d) touch at (%.1f %.1f)\n", Time, i, Q.Role.c_str(), Q.State, k, C.People[k].Role.c_str(), C.People[k].State, Q.P.X, Q.P.Y);
			for (size_t v = 0; v < T.Vehicles.size(); ++v)
			{
				const auto& V = T.Vehicles[v];
				const FFlVec D = Q.P - V.Middle();
				const double c = std::cos(V.Yaw()), s = std::sin(V.Yaw());
				const double Fore = c * D.X + s * D.Y;      // the middle lies between the axles, not between the bumpers
				if (Fore < V.Shape.Base * 0.5 + V.Shape.Front + 0.1 && Fore > -V.Shape.Base * 0.5 - V.Shape.Rear - 0.1 && std::abs(-s * D.X + c * D.Y) < V.Shape.Half + 0.1 && UnderCar++ % 50 == 0)
					printf("%.0f s: person %zu (%s %d) at vehicle %zu (%.1f m/s) (%.1f %.1f), v %.1f, stuck %.1f, vehicle at (%.1f %.1f) why '%s' moving %d\n", Time, i, Q.Role.c_str(), Q.State, v, V.V, Q.P.X, Q.P.Y, Q.V, Q.Stuck, V.FrontAxle.X, V.FrontAxle.Y, V.Why, V.bMoving);
			}
		}
		for (size_t i = 0; i < T.Vehicles.size(); ++i)
		{
			const auto& V = T.Vehicles[i];
			InCamp += V.bMoving && V.FrontAxle.X > -590 && V.FrontAxle.X < -370 && V.FrontAxle.Y > -60 && V.FrontAxle.Y < 300;
			if (Was[i] && !V.bMoving) { ++Trips; ++Visits[V.Stop >= 0 ? T.Stops[V.Stop].Name : "(roadside)"]; }
			Was[i] = V.bMoving;
			Under += V.V > 1.f ? Dt : 0.f;
			WorstBlocked = std::max(WorstBlocked, V.Blocked);
			WorstA = std::max(WorstA, std::abs(V.A));
			WorstStep = std::max(WorstStep, float(FFlVec::Dist2D(V.FrontAxle, Before[i]) / Dt));
			if (V.Blocked > 90.f && int(V.Blocked / Dt) % 2000 == 1 && Said++ < 3)
			{
				++Bad;
				for (size_t k = 0; k < T.Vehicles.size(); ++k)
				{
					const auto& U = T.Vehicles[k];
					printf("   %zu: %s at (%.0f %.0f) to %s, %.1f m to go, blocked %.0f why '%s' v %.1f holds", k, U.bMoving ? "drives" : "stands", U.FrontAxle.X, U.FrontAxle.Y, U.Stop >= 0 ? T.Stops[U.Stop].Name.c_str() : "-", U.End - U.S, U.Blocked, U.Why, U.V);
					for (auto& H : U.Held) printf(" %d", H.Zone);
					printf("\n");
				}
			printf("%.0f s: %zu stands since %.0f s on %s (%s), to %s\n", Time, i, V.Blocked, T.Segs[V.Route[0]].Name.c_str(), V.Why, V.Stop >= 0 ? T.Stops[V.Stop].Name.c_str() : "-"); }
			for (size_t k = i + 1; k < T.Vehicles.size(); ++k)
				if (FFlTraffic::Overlap(V, T.Vehicles[k], 0.1f) && ++Overlaps <= 10)
					printf("%.1f s: %zu and %zu touch, on %s and %s at (%.0f %.0f), v %.1f %.1f\n", Time, i, k, T.Segs[V.Route.back()].Name.c_str(), T.Segs[T.Vehicles[k].Route.back()].Name.c_str(), V.Middle().X, V.Middle().Y, V.V, T.Vehicles[k].V);
		}
	}
	if (std::getenv("FORT_SQUAD")) for (auto& V : T.Vehicles) if (V.Convoy >= 0) printf("CONVOY %d side %d stop %s moving %d wait %.0f way %.0f\n", V.Convoy, T.ConvoySide, T.Stops[V.Stop].Name.c_str(), V.bMoving, V.Wait, V.Way);
	const double Took = std::chrono::duration<double>(std::chrono::steady_clock::now() - T0).count();
	printf("%.0f s played in %.2f s (%.1f us per step), %d trips, %d overlaps, longest stop on the way %.0f s, hardest %.1f m/s2, fastest %.1f m/s\n", Seconds, Took, Took / (Seconds / Dt) * 1e6, Trips, Overlaps, WorstBlocked, WorstA, WorstStep);
	printf("people: %d ways (%d not found), %d arrivals, touches %d, under a vehicle %d, in walls %d, longest stuck %.0f s, fastest %.1f m/s, goals %d:%d\n", Ways, NoWay, Arrivals, PeopleTouch, UnderCar, InWall, LongestStuck, FastestP, C.Goals[0], C.Goals[1]);
	for (auto& E : Heard) printf("  %s %d", E.first.c_str(), E.second);
	printf("\n");
	for (auto& E : Asks) printf("  %s:%d", E.first.c_str(), E.second);
	for (auto& E : StuckAt) printf("\n  stuck %s: %d", E.first.c_str(), E.second);
	for (auto& E : NoWayTo) printf("  no way to %s: %d", E.first.c_str(), E.second);
	printf("\ncrowd without ways %.1f us per step; %d visits at a barrier: %d opened, %d salutes; %d lines said, %d gave up", CrowdS * 1e6 / (Seconds / Dt), Calls, Opened, Saluted, Lines, C.GaveUp);
	printf("\nrunway empty after at most %.0f s\n", LongestBusy);
	for (auto& V : Visits) printf("  %s %d", V.first.c_str(), V.second);
	printf("\n");
	printf("tour: %d rounds, %.0f s, longest stop %.0f s, %d touches, in walls %d; vehicles under way on average %.1f\n", Guide.Tours, Toured, LongestGuest, TourBad, TourWall, Under / Seconds);
	printf("gates: seen %d, to the window %d, papers %d, back %d, waved through %d; turned to a vehicle %d\n", Gates[0], Gates[1], Gates[2], Gates[3], Gates[4], Heeded);
	printf("cars that drive inside the camp: %.2f on average\n", InCamp * Dt / Seconds);
	if (Guide.bGuest && (Guide.Tours < Seconds / 200 && Seed % 2 || TourBad || TourWall)) return 1;
	return Bad || Overlaps || LongestBusy > 100 || Opened != Calls || C.GaveUp > 3 + Seconds / 600 || PeopleTouch || UnderCar || InWall > Seconds / 20 ?      // the scan calls a whole square metre solid when a wall touches it
		 1 : 0;
}

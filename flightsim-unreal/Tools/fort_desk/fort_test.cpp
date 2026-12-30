// Desk test of FortLifeSim: run.py
#include "FortLifeSim.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <map>
#include <sstream>

int main(int Argc, char** Argv)
{
	std::ifstream F(Argv[1]);
	const float Seconds = Argc > 2 ? float(atof(Argv[2])) : 1200.f;
	const uint32_t Seed = Argc > 3 ? atoi(Argv[3]) : 1;
	FFlTraffic T;
	std::string Line;
	while (std::getline(F, Line))
	{
		std::istringstream I(Line);
		std::string K, X;
		I >> K;
		if (K.empty() || K[0] == '#') continue;
		std::vector<std::string> W;
		while (I >> X) W.push_back(X);
		if (!T.Read(K, W) && (K == "seg" || K == "next" || K == "zone" || K == "stop" || K == "barrier" || K == "light")) { printf("bad line: %.80s\n", Line.c_str()); return 1; }
	}
	T.Start(7, 4, Seed);
	printf("%zu stretches, %zu stops, %zu vehicles\n", T.Segs.size(), T.Stops.size(), T.Vehicles.size());
	const float Dt = 1.f / 20.f;
	int Bad = 0, Trips = 0, Overlaps = 0;
	float WorstBlocked = 0.f, WorstA = 0.f, WorstStep = 0.f;
	std::map<std::string, int> Visits;
	std::vector<bool> Was(T.Vehicles.size());
	const auto T0 = std::chrono::steady_clock::now();
	const std::vector<FFlObstacle> None;
	int Said = 0, Busy = 0;
	float LongestBusy = 0.f;
	for (int n = 0; n < int(Seconds / Dt); ++n)
	{
		const float Time = n * Dt;
		T.bRunwayFree = !(Seed % 2 == 0 && n % 4000 > 3000);
		if (!T.bRunwayFree) { Busy += T.RunwayBusy(); LongestBusy = std::max(LongestBusy, Busy * Dt); } else Busy = 0;
		std::vector<FFlVec> Before;
		for (auto& V : T.Vehicles) Before.push_back(V.FrontAxle);
		T.Step(Dt, None);
		T.Events.clear();
		for (size_t i = 0; i < T.Vehicles.size(); ++i)
		{
			const auto& V = T.Vehicles[i];
			if (Was[i] && !V.bMoving) { ++Trips; ++Visits[V.Stop >= 0 ? T.Stops[V.Stop].Name : "(roadside)"]; }
			Was[i] = V.bMoving;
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
	const double Took = std::chrono::duration<double>(std::chrono::steady_clock::now() - T0).count();
	printf("%.0f s played in %.2f s (%.1f us per step), %d trips, %d overlaps, longest stop on the way %.0f s, hardest %.1f m/s2, fastest %.1f m/s\n", Seconds, Took, Took / (Seconds / Dt) * 1e6, Trips, Overlaps, WorstBlocked, WorstA, WorstStep);
	printf("runway empty after at most %.0f s\n", LongestBusy);
	for (auto& V : Visits) printf("  %s %d", V.first.c_str(), V.second);
	printf("\n");
	return Bad || Overlaps ? 1 : 0;
}

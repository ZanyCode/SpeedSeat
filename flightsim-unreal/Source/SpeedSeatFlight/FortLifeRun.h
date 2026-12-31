#pragma once

#include "FortLifeCrowd.h"
#include "HAL/PlatformTime.h"
#include "Tasks/Task.h"

/** The whole life of the island and its step on another thread. Between Step.Wait() and Launch() it belongs to the game thread. */
struct FFortLifeSim : public TSharedFromThis<FFortLifeSim>
{
	FFlTraffic Traffic;
	FFlCrowd Crowd;
	FFlGuide Guide;
	TArray<TArray<FString>> Rest;            // lines of the plan that only the actor needs

	// what the step is told
	float Dt = 0.f, Hour = 12.f;
	bool bSettle = false, bCrowd = true, bLowPass = false, bTaxi = false;
	FFlVec Pass, Aircraft;
	double Heading = 0.0;
	float Speed = 0.f;
	std::vector<FFlObstacle> Obstacles;
	float TourSoon = 0.f;
	EFlMood Mood = EFlMood::Routine;
	bool bParty = false;                     // they have just given up
	struct FSiteNow { bool bAlive = true, bUnderFire = false; };
	std::vector<FSiteNow> Sites;             // as Crowd.Sites

	UE::Tasks::FTask Step, Search;
	double StepMs = 0.0;
	float Behind = 0.f, MostBehind = 0.f;    // s since somebody last waited for no way

	void Run()
	{
		const double T0 = FPlatformTime::Seconds();
		for (size_t i = 0; i < Sites.size() && i < Crowd.Sites.size(); ++i) { Crowd.Sites[i].bAlive = Sites[i].bAlive; Crowd.Sites[i].bUnderFire = Sites[i].bUnderFire; }
		Crowd.Plane = Aircraft;
		Crowd.SetMood(Mood, bParty);
		Traffic.SetAlarm(Mood == EFlMood::Alarm);
		if (bSettle) Crowd.Settle(Hour);
		// the light of the new hour, and with it how much is going on, may come some pictures later
		TourSoon = bSettle ? 1.f : TourSoon - Dt;
		if (TourSoon > 0.f && !bTaxi && !Traffic.bAlarm && Traffic.bRunwayFree && Traffic.Busy > 0.6f)
		{
			TourSoon = 0.f;
			std::vector<FFlObstacle> There = Obstacles;
			if (bCrowd) Crowd.PeopleOnRoads(There);
			Guide.Settle(There);
		}
		if (bLowPass) Crowd.LowPass(Pass, 450.f);
		const int32 N = FMath::Max(1, FMath::CeilToInt(Dt / 0.05f));
		std::vector<FFlObstacle> Road;
		for (int32 i = 0; i < N; ++i)
		{
			Road = Obstacles;
			Guide.Bodies(Road);
			const size_t Mine = Road.size();
			if (bCrowd) Crowd.PeopleOnRoads(Road);
			if (bCrowd) Crowd.AtTheGates(Traffic);
			Traffic.Step(Dt / N, Road);
			// the last ones are people and the player, not itself
			std::vector<FFlObstacle> Others = Obstacles;
			Others.insert(Others.end(), Road.begin() + Mine, Road.end());
			Guide.Step(Dt / N, bTaxi, Aircraft, Heading, Speed, &Others, Traffic.bRunwayFree && Traffic.Busy > 0.6f && !Traffic.bAlarm);
			Road.resize(Mine);
			if (bCrowd) Crowd.Step(Dt / N, Hour, Traffic, Road);
		}
		StepMs = StepMs * 0.99 + (FPlatformTime::Seconds() - T0) * 10.0;
	}

	void Launch()
	{
		Behind = Crowd.Wishes.empty() && Search.IsCompleted() ? 0.f : Behind + Dt;
		MostBehind = FMath::Max(MostBehind, Behind);
		if (Search.IsCompleted())
		{
			for (auto& [W, Way] : Found) Crowd.Deliver(W, std::move(Way));
			Found.clear();
			Crowd.Wishes.insert(Crowd.Wishes.begin(), Later.begin(), Later.end());
			Later.clear();
			if (!Crowd.Wishes.empty())
			{
				// who has changed his mind in the meantime needs no way any more
				std::erase_if(Crowd.Wishes, [this](const FFlCrowd::FWish& W) { return Crowd.People[W.Who].Asked != W.Id; });
				std::vector<FFlCrowd::FWish> Now;
				Now.swap(Crowd.Wishes);
				Search = UE::Tasks::Launch(TEXT("FortLifeWays"), [Me = AsShared(), Now = MoveTemp(Now)]()
				{
					const double T0 = FPlatformTime::Seconds();
					for (const FFlCrowd::FWish& W : Now)
					{
						if (FPlatformTime::Seconds() - T0 > 0.004) { Me->Later.push_back(W); continue; }
						std::vector<FFlVec> Way;
						Me->Crowd.Ground.FindWay(W.A, W.B, Way);
						Me->Found.emplace_back(W, std::move(Way));
					}
				}, UE::Tasks::ETaskPriority::Normal);      // short, and in the background it waits for whatever else the engine does there
			}
		}
		Step = UE::Tasks::Launch(TEXT("FortLife"), [Me = AsShared()]() { Me->Run(); });
	}

	void WaitAll()
	{
		Step.Wait();
		Search.Wait();
	}

private:
	std::vector<std::pair<FFlCrowd::FWish, std::vector<FFlVec>>> Found;       // both belong to Search until it is done
	std::vector<FFlCrowd::FWish> Later;
};

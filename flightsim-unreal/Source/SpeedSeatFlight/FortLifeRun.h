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

	UE::Tasks::FTask Step, Search;
	double StepMs = 0.0;

	void Run()
	{
		const double T0 = FPlatformTime::Seconds();
		if (bSettle) Crowd.Settle(Hour);
		// the light of the new hour, and with it how much is going on, may come some pictures later
		TourSoon = bSettle ? 1.f : TourSoon - Dt;
		if (TourSoon > 0.f && !bTaxi && Traffic.bRunwayFree && Traffic.Busy > 0.6f)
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
			Guide.Step(Dt / N, bTaxi, Aircraft, Heading, Speed, &Others, Traffic.bRunwayFree && Traffic.Busy > 0.6f);
			Road.resize(Mine);
			if (bCrowd) Crowd.Step(Dt / N, Hour, Traffic, Road);
		}
		StepMs = StepMs * 0.99 + (FPlatformTime::Seconds() - T0) * 10.0;
	}

	void Launch()
	{
		if (Search.IsCompleted())
		{
			for (auto& [W, Way] : Found) Crowd.Deliver(W, std::move(Way));
			Found.clear();
			if (!Crowd.Wishes.empty())
			{
				const size_t K = FMath::Min<size_t>(Crowd.Wishes.size(), 8);
				std::vector<FFlCrowd::FWish> Now(Crowd.Wishes.begin(), Crowd.Wishes.begin() + K);
				Crowd.Wishes.erase(Crowd.Wishes.begin(), Crowd.Wishes.begin() + K);
				Search = UE::Tasks::Launch(TEXT("FortLifeWays"), [Me = AsShared(), Now = MoveTemp(Now)]()
				{
					for (const FFlCrowd::FWish& W : Now)
					{
						std::vector<FFlVec> Way;
						Me->Crowd.Ground.FindWay(W.A, W.B, Way);
						Me->Found.emplace_back(W, std::move(Way));
					}
				}, UE::Tasks::ETaskPriority::BackgroundNormal);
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
	std::vector<std::pair<FFlCrowd::FWish, std::vector<FFlVec>>> Found;       // belongs to Search until it is done
};

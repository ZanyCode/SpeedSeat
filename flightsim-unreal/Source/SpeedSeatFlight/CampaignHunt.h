#pragma once

#include "Campaign.h"
#include "FortWeapons.h"

/**
 * The last fight of the campaign: the Eurofighter's weapons of the fight against the launchers (FFortArmoury), with the flying seat as their only
 * target. Plain C++, so that the tests play it. Axes and units as in FortWeapons.h (z up), the seat itself counts north, east, down.
 */
struct FSeatHunt
{
	static constexpr int32 SiteId = 31;      // none of the launchers
	FFortArmoury Arms;
	TArray<FFortSite> Target;
	TArray<FFortEvent> Events;               // of the last Step
	uint32 NextId = 900000;
	int32 Broken = -1;                       // the spindle that broke in the last Step

	void Start()
	{
		Arms.Clear();
		Arms.Refill();
		Target.Reset();
		FFortSite S;
		S.Id = SiteId;
		S.Name = TEXT("Riesensitz");
		Target.Add(S);
	}
	/** bUsable = false: nothing is aimed at yet. */
	void Step(float Dt, FFlyingSeat& Seat, const FFortPlayer& P, bool bUsable = true)
	{
		Events.Reset();
		Broken = -1;
		if (Target.Num() == 0) Start();
		FFortSite& S = Target[0];
		const FVector Mid = Seat.Middle();
		S.Pos = FVector(Mid.X, Mid.Y, -Mid.Z - 2.5) * 100.0;      // the seeker looks 2.5 m above it
		S.bAlive = Seat.bActive && Seat.Left() > 0;
		float All = 0.f;
		for (float H : Seat.Health) All += H;
		S.Health = All / (FFlyingSeat::Spindles * FFlyingSeat::SpindleHealth);
		// where the last shot came from decides which spindle it meets
		const FVector From = P.Pos;
		Arms.Step(Dt, P, Target, Seat.bActive && bUsable, NextId, Events, [&](int32, float Damage)
		{
			bool bWas[FFlyingSeat::Spindles];
			for (int32 i = 0; i < FFlyingSeat::Spindles; ++i) bWas[i] = Seat.Health[i] > 0.f;
			const FVector At = Seat.Pos + (FVector(From.X, From.Y, -From.Z) - Seat.Pos).GetSafeNormal() * (5.0 * FFlyingSeat::Size);
			if (!Seat.Hit(At, Damage * 100.f)) return;
			for (int32 i = 0; i < FFlyingSeat::Spindles; ++i) if (bWas[i] && Seat.Health[i] <= 0.f) Broken = i;
		});
	}
};

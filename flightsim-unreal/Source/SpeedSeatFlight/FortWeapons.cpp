#include "FortWeapons.h"

namespace
{
	const FFortSite* Find(const TArray<FFortSite>& Sites, int32 Id) { return Sites.FindByPredicate([Id](const FFortSite& S) { return S.Id == Id; }); }
	/** What is aimed at: the middle of the launcher, not the ground under it. */
	FVector Middle(const FFortSite& S) { return S.Pos * 0.01 + FVector(0, 0, 2.5); }
	float DegBetween(const FVector& A, const FVector& B) { return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(A.GetSafeNormal() | B.GetSafeNormal()), -1.f, 1.f))); }
}

void FFortArmoury::Refill()
{
	Missiles = MostMissiles;
	Rockets = FullRockets;
	Rounds = FullRounds;
	Flares = FullFlares;
	MissileTime = FlareTime = 0.f;
}

void FFortArmoury::Fit(bool bHeli)
{
	const int32 Most = bHeli ? HeliMissiles : FullMissiles;
	if (Most == MostMissiles) return;
	MostMissiles = Most;
	Refill();
}

void FFortArmoury::Clear()
{
	Flying.Reset();
	OnTheWay.Reset();
	Target = AimSite = 0;
	Lock = 0.f;
	bInRange = bCannonOn = false;
	Aim = FVector::ZeroVector;
}

void FFortArmoury::Rest(float Dt)
{
	MissileTime = Missiles < MostMissiles ? MissileTime + Dt : 0.f;
	if (MissileTime >= MissileRefill) { MissileTime = 0.f; ++Missiles; }
	FlareTime = Flares < FullFlares ? FlareTime + Dt : 0.f;
	if (FlareTime >= FlareRefill) { FlareTime = 0.f; ++Flares; }
	SinceShot += Dt;
	SinceRocket += Dt;
	if (SinceRocket > 2.f) Rockets = FMath::Min(Rockets + RocketsRefill * Dt, float(FullRockets));
	if (SinceShot > RoundsPause) Rounds = FMath::Min(Rounds + RoundsRefill * Dt, float(FullRounds));
}

float FFortArmoury::Coming(int32 Site) const
{
	float D = 0.f;
	for (const FMissile& M : Flying) if (Site && M.Site == Site) D += MissileDamage;
	return D;
}

void FFortArmoury::Seek(float Dt, const FFortPlayer& P, const TArray<FFortSite>& Sites)
{
	// the launcher nearest to the nose; the one it already looks at stays unless another is clearly better, and one that is as good as gone is left alone
	int32 Best = 0;
	float BestDeg = LockCone;
	for (const FFortSite& S : Sites)
	{
		if (!S.bAlive || S.Health - Coming(S.Id) <= 0.01f) continue;
		const FVector To = Middle(S) - P.Pos;
		if (To.SizeSquared() > FMath::Square(LockRange)) continue;
		const float Deg = DegBetween(To, P.Fwd) - (S.Id == Target ? 4.f : 0.f);
		if (Deg < BestDeg) { BestDeg = Deg; Best = S.Id; }
	}
	if (Best != Target) { Target = Best; Lock = 0.f; SightTime = 0.f; bTargetSeen = true; }
	bInRange = false;
	if (!Target) { Lock = 0.f; return; }
	const FVector At = Middle(*Find(Sites, Target));
	if ((SightTime -= Dt) <= 0.f)
	{
		SightTime = 0.25f;
		bTargetSeen = !InSight || InSight(P.Pos, At + FVector(0, 0, 4.0));
	}
	Lock = FMath::Clamp(Lock + (bTargetSeen ? Dt : -2.f * Dt) / LockTime, 0.f, 1.f);
	bInRange = FVector::DistSquared(P.Pos, At) < FMath::Square(FireRange);
}

void FFortArmoury::Cannon(float Dt, const FFortPlayer& P, const TArray<FFortSite>& Sites, bool bUsable, TArray<FFortEvent>& Events)
{
	// aim help: a launcher near the nose draws the rounds to itself
	AimSite = 0;
	Aim = FVector::ZeroVector;
	bCannonOn = false;
	if (!bUsable) return;
	float Best = CannonHelp;
	for (const FFortSite& S : Sites)
	{
		const FVector To = Middle(S) - P.Pos;
		if (!S.bAlive || To.SizeSquared() > FMath::Square(CannonRange)) continue;
		const float Deg = DegBetween(To, P.Fwd);
		if (Deg < Best) { Best = Deg; AimSite = S.Id; Aim = Middle(S); }
	}
	if (AimSite && AimSite == Target && !bTargetSeen) { AimSite = 0; Aim = FVector::ZeroVector; }
	if (!AimSite && GroundAt)
	{
		FVector At;
		if (GroundAt(P.Pos, P.Pos + P.Fwd * CannonRange, At)) Aim = At;
	}
	bCannonOn = P.bCannon && Rounds >= 1.f;
	if (!bCannonOn) { RoundTime = 0.f; return; }
	SinceShot = 0.f;
	for (RoundTime += Dt * RoundsPerS; RoundTime >= 1.f && Rounds >= 1.f; RoundTime -= 1.f)
	{
		Rounds -= 1.f;
		if (Aim.IsZero()) continue;      // into the blue
		const float Spread = AimSite ? 2.2f : 4.f;
		const FVector At = Aim + FVector(Dice.FRandRange(-Spread, Spread), Dice.FRandRange(-Spread, Spread), AimSite ? Dice.FRandRange(-2.f, 1.5f) : 0.f);
		OnTheWay.Add({ float(FVector::Dist(P.Pos, At)) / RoundSpeed, At, AimSite });
	}
}

void FFortArmoury::Fire(const FMissile& M, TArray<FFortEvent>& Events)
{
	Flying.Add(M);
	FFortEvent E{ FFortEvent::Launch, M.Pos * 100.0 };
	E.Site = M.Site;
	E.Threat.Id = M.Id;
	E.Threat.Pos = M.Pos * 100.0;
	E.Threat.Vel = M.Vel * 100.0;
	E.Threat.bAtPlayer = false;
	E.Threat.Site = M.Site;
	Events.Add(E);
}

/** One of the small rockets, left and right in turn: flies to what the gun is aimed at. */
void FFortArmoury::Rocket(const FFortPlayer& P, uint32& NextId, TArray<FFortEvent>& Events)
{
	Rockets -= 1.f;
	SinceRocket = 0.f;
	Side = -Side;
	FVector At = P.Pos + P.Fwd * RocketRange;
	if (!Aim.IsZero()) At = Aim;
	else if (FVector G; GroundAt && GroundAt(P.Pos, At, G)) At = G;
	const float Spread = 2.f + 0.012f * float(FVector::Dist(P.Pos, At));
	FMissile M;
	M.Id = NextId++;
	M.Site = 0;
	M.Pos = P.Pos + P.Right * (2.4 * Side) - FVector(0, 0, 0.8);
	M.Vel = P.Vel + P.Fwd * 90.0;
	M.At = At + FVector(Dice.FRandRange(-Spread, Spread), Dice.FRandRange(-Spread, Spread), 0);
	Fire(M, Events);
}

void FFortArmoury::Step(float Dt, const FFortPlayer& P, const TArray<FFortSite>& Sites, bool bUsable, uint32& NextId, TArray<FFortEvent>& Events, const TFunctionRef<void(int32, float)>& Hurt)
{
	Rest(Dt);
	SinceMissile += Dt;
	bUsable &= P.HasArms() && P.bTarget;
	if (bUsable) Seek(Dt, P, Sites);
	else { Target = 0; Lock = 0.f; bInRange = false; }

	if (!P.bFireHeld) bSalvo = false;
	if (bUsable && P.bFireMissile && SinceMissile > 0.3f)
	{
		if (Missiles > 0 && Lock >= 1.f && bInRange)
		{
			--Missiles;
			SinceMissile = 0.f;
			Side = -Side;
			FMissile M;
			M.Id = NextId++;
			M.Site = Target;
			M.Pos = P.Pos + P.Right * (3.0 * Side) - FVector(0, 0, 1.0);
			M.Vel = P.Vel + P.Fwd * 30.0;
			Fire(M, Events);
		}
		else if (P.bHeli) bSalvo = true;      // nothing to lock on to: the small rockets, for as long as the key is held
		else if (Missiles <= 0) Events.Add({ FFortEvent::OutOfAmmo, P.Pos * 100.0 });
	}

	if (bUsable && bSalvo && SinceRocket > RocketEvery)
	{
		if (Rockets >= 1.f) Rocket(P, NextId, Events);
		else { bSalvo = false; Events.Add({ FFortEvent::OutOfAmmo, P.Pos * 100.0 }); }
	}

	for (int32 i = Flying.Num() - 1; i >= 0; --i)
	{
		FMissile& M = Flying[i];
		const FFortSite* S = Find(Sites, M.Site);
		M.Age += Dt;
		const FVector To = (S ? Middle(*S) : M.Site ? M.Pos : M.At) - M.Pos;
		const float Dist = float(To.Size());
		// it was fired with a lock, so it arrives: turns quickly, and near its target as quickly as it needs to
		float Speed = FMath::Min(float(M.Vel.Size()) + 160.f * Dt, 480.f);
		const float Turn = FMath::DegreesToRadians(Dist < 700.f || M.Age > 8.f ? 720.f : 50.f) * Dt;
		const FVector Dir = M.Vel.GetSafeNormal(), Want = To.GetSafeNormal();
		const float Off = FMath::Acos(FMath::Clamp(float(Dir | Want), -1.f, 1.f));
		const FVector New = Off <= Turn ? Want : FQuat(FVector::CrossProduct(Dir, Want).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector), Turn).RotateVector(Dir);
		M.Vel = New * Speed;
		if (Dist > Speed * Dt + 3.f) { M.Pos += M.Vel * Dt; continue; }
		const FVector At = M.Pos + To;
		const int32 Site = M.Site;
		Flying.RemoveAt(i);
		FFortEvent E{ FFortEvent::Blast, At * 100.0, Site ? 15.f : 9.f };
		E.Site = Site;
		Events.Add(E);
		if (Site) Hurt(Site, MissileDamage);
		else for (const FFortSite& N : Sites) if (N.bAlive && FVector::DistSquared(N.Pos * 0.01, At) < FMath::Square(RocketNear)) Hurt(N.Id, RocketDamage);
	}

	Cannon(Dt, P, Sites, bUsable, Events);
	for (int32 i = OnTheWay.Num() - 1; i >= 0; --i)
	{
		FRound& R = OnTheWay[i];
		if ((R.Left -= Dt) > 0.f) continue;
		FFortEvent E{ FFortEvent::Round, R.Pos * 100.0 };
		E.Site = R.Site;
		E.bOnTarget = R.Site != 0;
		Events.Add(E);
		if (R.Site) Hurt(R.Site, RoundDamage);
		OnTheWay.RemoveAt(i);
	}
}

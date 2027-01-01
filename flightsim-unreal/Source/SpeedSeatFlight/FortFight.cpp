// The rules of the arcade fight (FortCombat.h): a game, made-up numbers, nothing here knows the world or draws anything.

#include "FortCombat.h"

namespace
{
	const FVector CentreM = UFortState::Centre * 0.01;
	float YawOf(const FVector& D) { return FMath::RadiansToDegrees(FMath::Atan2(float(D.Y), float(D.X))); }
	FVector Along(float YawDeg, float PitchDeg) { return FRotator(PitchDeg, YawDeg, 0.f).Vector(); }

	/** s until something at rest-relative place To with speed V is reached at speed S, 99 = never. */
	float TimeToReach(const FVector& To, const FVector& V, float S)
	{
		const double A = V.SizeSquared() - double(S) * S, B = 2.0 * (To | V), C = To.SizeSquared();
		if (FMath::Abs(A) < 1e-3) return B < 0.0 ? float(-C / B) : 99.f;
		const double D = B * B - 4.0 * A * C;
		if (D < 0.0) return 99.f;
		const double Q = FMath::Sqrt(D), T1 = (-B - Q) / (2.0 * A), T2 = (-B + Q) / (2.0 * A);
		const double Lo = FMath::Min(T1, T2), Hi = FMath::Max(T1, T2), T = Lo > 0.0 ? Lo : Hi;
		return T > 0.0 ? FMath::Min(float(T), 99.f) : 99.f;
	}
}

TArray<FFortSite> FFortFight::Places()
{
	// Tools/fort_layout.json "launchers" (checked by a test), heights from Tools/out/fort_meta.json
	struct FAt { int32 Id; const TCHAR* Name; double X, Y, Z; };
	static const FAt List[] = { { 1, TEXT("Nordkap"), 900, -760, 92.5 }, { 2, TEXT("Westkap"), -820, -1040, 5.65 }, { 3, TEXT("Mole"), -180, -760, 3.0 },
		{ 4, TEXT("Gipfel"), 1020, 330, 206.0 }, { 5, TEXT("Ostküste"), 150, 1050, 67.32 }, { 6, TEXT("Südost"), -1080, 1010, 11.65 } };
	TArray<FFortSite> Out;
	for (const FAt& L : List)
	{
		FFortSite S;
		S.Id = L.Id;
		S.Name = L.Name;
		S.Pos = UFortState::Centre + FVector(L.X, L.Y, L.Z) * 100.0;
		S.AimPitchDeg = RestPitch;
		S.AimYawDeg = YawOf(FVector(L.X, L.Y, 0));      // out to sea
		Out.Add(S);
	}
	return Out;
}

FFortFight::FFortFight() { SetSites(Places()); }

void FFortFight::SetSites(const TArray<FFortSite>& New)
{
	TArray<FFortSite> Old = MoveTemp(Sites);
	Sites = New;
	More.Reset();
	More.SetNum(Sites.Num());
	for (int32 i = 0; i < Sites.Num(); ++i)
	{
		More[i].RestYaw = Sites[i].AimYawDeg;
		if (const FFortSite* O = Old.FindByPredicate([&](const FFortSite& S) { return S.Id == Sites[i].Id; }); O && !O->bAlive) { Sites[i].bAlive = false; Sites[i].Health = 0.f; Sites[i].Rockets = 0; }
	}
}

void FFortFight::Rearm()
{
	for (int32 i = 0; i < Sites.Num(); ++i)
	{
		FFortSite& S = Sites[i];
		S.bAlive = true;
		S.bUnderFire = false;
		S.Health = 1.f;
		S.Rockets = RocketsOnRail;
		S.AimYawDeg = More[i].RestYaw;
		S.AimPitchDeg = RestPitch;
		More[i] = { More[i].RestYaw };
	}
	Clear();
	Alert = EFortAlert::Calm;
}

void FFortFight::Clear()
{
	Rockets.Reset();
	Flares.Reset();
	Arms.Clear();
	SeenTime = 0.f;
	HiddenTime = 100.f;
	SinceLaunch = SinceHit = 100.f;
	AimFor = 0.f;
	AimSite = LastSite = 0;
	Warning = 0;
	if (Alert == EFortAlert::Alarm) Alert = EFortAlert::Calm;
	for (int32 i = 0; i < Sites.Num(); ++i)
	{
		Sites[i].bUnderFire = false;
		More[i].UnderFire = -1.f;
		// hit to nothing, but he was gone before the bang
		if (Sites[i].bAlive && Sites[i].Health <= 0.f) { Sites[i].bAlive = false; Sites[i].Rockets = 0; }
	}
	if (Left() == 0) Alert = EFortAlert::Disarmed;
}

void FFortFight::Mend(float Dt)
{
	if (Hits <= 0) { MendIn = 0.f; return; }
	if (Hits >= HitsToEnd) return;
	MendIn -= Dt;
	if (MendIn > 0.f) return;
	--Hits;
	MendIn = Hits ? MendTime : 0.f;
}

void FFortFight::Rest(float Dt, bool bOnGround)
{
	if (bOnGround)
	{
		Arms.Refill();
		Hits = 0;
		MendIn = 0.f;
		return;
	}
	Arms.Rest(Dt);
	Mend(Dt);
}

void FFortFight::FreeFire(float Dt, const FFortPlayer& P)
{
	Events.Reset();
	if (P.bFlares && P.bTarget)
	{
		if (Arms.Flares > 0) { --Arms.Flares; ThrowFlares(P); }
		else Events.Add({ FFortEvent::OutOfAmmo, P.Pos * 100.0 });
	}
	StepFlares(Dt);
	Mend(Dt);
	Warning = 0;
	Arms.Step(Dt, P, TArray<FFortSite>(), true, NextId, Events, [](int32, float) {});
}

int32 FFortFight::Left() const
{
	int32 N = 0;
	for (const FFortSite& S : Sites) N += S.bAlive;
	return N;
}

// ------------------------------------------------------------------ launchers ---

void FFortFight::AimAt(const FFortSite& S, const FVector& At, float& Yaw, float& Pitch)
{
	const FVector To = At - S.Pos * 0.01;
	Yaw = YawOf(To);
	Pitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(float(To.Z), float(To.Size2D()))) + 22.f, 25.f, 65.f);
}

bool FFortFight::IsAligned(const FFortSite& S, const FVector& At) const
{
	float Yaw, Pitch;
	AimAt(S, At, Yaw, Pitch);
	return FMath::Abs(FMath::FindDeltaAngleDegrees(S.AimYawDeg, Yaw)) < 6.f && FMath::Abs(S.AimPitchDeg - Pitch) < 6.f;
}

void FFortFight::TurnArm(FFortSite& S, float Dt, const FVector* At) const
{
	float Yaw = More[int32(&S - Sites.GetData())].RestYaw, Pitch = RestPitch;
	if (At) AimAt(S, *At, Yaw, Pitch);
	S.AimYawDeg = FRotator::NormalizeAxis(S.AimYawDeg + FMath::Clamp(FMath::FindDeltaAngleDegrees(S.AimYawDeg, Yaw), -TurnRate * Dt, TurnRate * Dt));
	S.AimPitchDeg += FMath::Clamp(Pitch - S.AimPitchDeg, -LiftRate * Dt, LiftRate * Dt);
}

void FFortFight::Launch(FFortSite& S, const FVector& At, const FVector& Vel)
{
	FRocket R;
	R.Id = NextId++;
	R.Site = S.Id;
	FVector Dir = Along(S.AimYawDeg, S.AimPitchDeg);
	R.Pos = S.Pos * 0.01 + FVector(0, 0, 3.0) + Dir * 3.0;
	if (Muzzle) Muzzle(S.Id, R.Pos, Dir);
	R.Vel = Dir * 45.0;
	R.TimeToGo = TimeToReach(At - R.Pos, Vel, RocketMin);
	S.Rockets = FMath::Max(S.Rockets - 1, 0);
	Rockets.Add(R);
	FFortEvent E{ FFortEvent::Launch, R.Pos * 100.0 };
	E.Site = S.Id;
	E.Threat.Id = R.Id;
	E.Threat.Pos = R.Pos * 100.0;
	E.Threat.Vel = R.Vel * 100.0;
	E.Threat.TimeToGo = R.TimeToGo;
	E.Threat.Site = S.Id;
	Events.Add(E);
}

bool FFortFight::CanFire(const FFortSite& S, const FFortPlayer& P) const
{
	if (!S.bAlive || S.bUnderFire || S.Health <= 0.f || S.Rockets <= 0) return false;
	const FVector To = P.Pos - S.Pos * 0.01;
	const float Dist = float(To.Size()), Speed = float(P.Vel.Size());
	if (Dist > LaunchRange + FMath::Clamp((Speed - 70.f) * 12.f, 0.f, LaunchRangeFast - LaunchRange)) return false;
	// who flies away is let go
	return Dist < 900.f || (To.GetSafeNormal() | P.Vel) < 0.2f * Speed;
}

void FFortFight::Command(float Dt, const FFortPlayer& P, bool bSeen)
{
	SinceLaunch += Dt;
	FFortSite* S = AimSite ? Site(AimSite) : nullptr;
	if (!bSeen || SeenTime < AimAfter) S = nullptr;
	else if (!S || !CanFire(*S, P))
	{
		S = nullptr;
		float Best = 1e9f;
		for (FFortSite& C : Sites)
		{
			if (!CanFire(C, P)) continue;
			const float Far = float(FVector::Dist(P.Pos, C.Pos * 0.01)) + (C.Id == LastSite ? 900.f : 0.f);      // they take turns
			if (Far < Best) { Best = Far; S = &C; }
		}
		AimFor = 0.f;
	}
	AimSite = S ? S->Id : 0;
	if (!S) return;
	AimFor += Dt;
	if (SeenTime < FireAfter || AimFor < AimTime || SinceLaunch < BetweenRockets || SinceHit < PauseAfterHit || Rockets.Num() >= MostRockets || !IsAligned(*S, P.Pos)) return;
	Launch(*S, P.Pos, P.Vel);
	SinceLaunch = 0.f;
	LastSite = S->Id;
	AimSite = 0;
	AimFor = 0.f;
}

void FFortFight::Destroy(FFortSite& S)
{
	S.bAlive = false;
	S.Health = 0.f;
	S.Rockets = 0;
	S.bUnderFire = false;
	FFortEvent E{ FFortEvent::SiteDestroyed, S.Pos + FVector(0, 0, 250.0), 25.f };
	E.Site = S.Id;
	Events.Add(E);
	if (Left() > 0) return;
	// the last one: whatever is in the air flies off, from now on they are friendly
	Alert = EFortAlert::Disarmed;
	for (FRocket& R : Rockets) if (!R.IsLost()) R.LostFor = 0.f;
}

void FFortFight::Hurt(int32 Id, float Damage)
{
	FFortSite* S = Site(Id);
	if (!S || !S->bAlive) return;
	S->Health = FMath::Max(S->Health - Damage, 0.f);
	if (S->Health < 0.02f) S->Health = 0.f;
	FMore& M = More[int32(S - Sites.GetData())];
	M.SinceFire = 0.f;
	if (M.UnderFire < 0.f) M.UnderFire = 0.f;
}

void FFortFight::StepSites(float Dt)
{
	for (int32 i = 0; i < Sites.Num(); ++i)
	{
		FFortSite& S = Sites[i];
		FMore& M = More[i];
		if (!S.bAlive) continue;
		M.SinceFire += Dt;
		const bool bComing = Arms.Flying.ContainsByPredicate([&](const FFortArmoury::FMissile& F) { return F.Site == S.Id; });
		if (bComing || M.SinceFire < 4.f || S.Health <= 0.f) M.UnderFire = FMath::Max(M.UnderFire, 0.f) + Dt;
		else M.UnderFire = -1.f;
		S.bUnderFire = M.UnderFire >= 0.f;
		if (S.Health <= 0.f && M.UnderFire >= UnderFireBeforeBang) { Destroy(S); continue; }
		M.ReloadTime = S.Rockets < RocketsOnRail && AimSite != S.Id ? M.ReloadTime + Dt : 0.f;
		if (M.ReloadTime >= Reload) { M.ReloadTime = 0.f; ++S.Rockets; }
	}
}

// ------------------------------------------------------------------ rockets and flares ---

void FFortFight::StepRockets(float Dt, const FFortPlayer& P, bool bSeen)
{
	const float Speed = float(P.Vel.Size());
	const float Want = FMath::Clamp(Speed * RocketFaster, RocketMin, RocketMax);
	for (int32 i = Rockets.Num() - 1; i >= 0; --i)
	{
		FRocket& R = Rockets[i];
		R.Age += Dt;
		const FVector Before = R.Pos;
		float V = float(R.Vel.Size());
		V += FMath::Clamp(Want - V, -30.f * Dt, 70.f * Dt);
		const FVector To = P.Pos - R.Pos;
		bool bHit = false;
		if (!R.IsLost())
		{
			R.HiddenFor = bSeen ? 0.f : R.HiddenFor + Dt;
			R.TimeToGo = TimeToReach(To, P.Vel, FMath::Max(V, 60.f));
			if (R.Age > RocketLife || !P.bTarget || R.HiddenFor > 2.f) R.LostFor = 0.f;
			// who flees is let go
			if (const FFortSite* S = Site(R.Site))
			{
				const FVector Off = P.Pos - S->Pos * 0.01;
				const bool bFlees = Off.SizeSquared() > FMath::Square(FleeRange + FMath::Clamp((Speed - 70.f) * 12.f, 0.f, LaunchRangeFast - LaunchRange)) && (Off.GetSafeNormal() | P.Vel) > 0.6 * Speed;
				R.Fleeing = bFlees ? R.Fleeing + Dt : 0.f;
				if (R.Fleeing > FleeFor) R.LostFor = 0.f;
			}
		}
		FVector Dir = R.Vel.GetSafeNormal();
		auto Turn = [&](const FVector& At)
		{
			const FVector W = (At - R.Pos).GetSafeNormal();
			const float Off = FMath::Acos(FMath::Clamp(float(Dir | W), -1.f, 1.f)), Most = FMath::DegreesToRadians(RocketTurn) * Dt;
			Dir = Off <= Most ? W : FQuat(FVector::CrossProduct(Dir, W).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector), Most).RotateVector(Dir);
		};
		if (!R.IsLost())
		{
			if (R.Age > Boost)
			{
				if (!R.bBlind && R.TimeToGo < (P.bJet ? BlindJet : BlindCessna)) { R.bBlind = true; R.BlindPos = P.Pos; R.BlindVel = P.Vel; }
				if (!R.bBlind) Turn(P.Pos + P.Vel * FMath::Min(R.TimeToGo, 20.f));
			}
			R.Vel = Dir * V;
			// the nearest point of this step, both fly straight in it
			const FVector Rel = P.Vel - R.Vel;
			const float T = FMath::Clamp(-float(To | Rel) / FMath::Max(float(Rel.SizeSquared()), 1.f), 0.f, Dt);
			bHit = (To + Rel * T).SizeSquared() < FMath::Square(HitRadius);
			if (R.bBlind)
			{
				if (bHit && FVector::DistSquared(P.Pos, R.BlindPos + R.BlindVel * R.BlindFor) > FMath::Square(DodgeM)) { bHit = false; R.LostFor = 0.f; }
				R.BlindFor += Dt;
			}
			const bool bPast = (To | Rel) > 0.0;
			if (!bHit && bPast && (R.bBlind || (R.Age > Boost + 2.f && To.SizeSquared() < 600.0 * 600.0))) R.LostFor = 0.f;
			if (R.IsLost()) R.TimeToGo = 99.f;
		}
		else
		{
			R.LostFor += Dt;
			R.TimeToGo = 99.f;
			if (R.bToFlare) Turn(R.FlareAt);
			R.Vel = Dir * V;
		}
		R.Pos += R.Vel * Dt;

		FVector At = R.Pos;
		float Radius = 0.f;
		if (bHit)
		{
			At = P.Pos;
			Radius = 15.f;
			if (!bHarmless && SinceHit >= BetweenHits && Hits < HitsToEnd)
			{
				++Hits;
				MendIn = MendTime;
				SinceHit = 0.f;
				FFortEvent E{ FFortEvent::Hit, P.Pos * 100.0 };
				E.Site = R.Site;
				E.bOnTarget = Hits >= HitsToEnd;
				Events.Add(E);
			}
		}
		else if (R.LostFor > (R.bToFlare ? 1.3f : PopAfter)) Radius = 5.f;
		else if (R.Pos.Z < 0.0) { At.Z = 0.0; Radius = 12.f; }
		else if (R.Age > 0.7f && Arms.GroundAt && Arms.GroundAt(Before, R.Pos, At)) Radius = 12.f;
		if (Radius <= 0.f) continue;
		FFortEvent E{ FFortEvent::Blast, At * 100.0, Radius };
		E.Site = R.Site;
		Events.Add(E);
		Rockets.RemoveAt(i);
	}
}

void FFortFight::ThrowFlares(const FFortPlayer& P)
{
	FFortEvent E{ FFortEvent::Flares, P.Pos * 100.0 };
	E.Vel = P.Vel * 100.0;
	Events.Add(E);
	for (int32 i = 0; i < 6; ++i)
	{
		FFortFlare F;
		F.Id = NextId++;
		F.Pos = P.Pos * 100.0;
		F.Vel = (P.Vel * 0.7 + P.Right * ((i % 2 ? 1.0 : -1.0) * (12.0 + 5.0 * i)) + FVector(0, 0, -6.0 - 3.0 * (i / 2))) * 100.0;
		Flares.Add(F);
	}
	// every rocket that is on its way now goes for them
	for (FRocket& R : Rockets)
	{
		if (R.IsLost() || R.TimeToGo > FlaresFrom) continue;
		R.LostFor = 0.f;
		R.bToFlare = true;
		R.FlareAt = P.Pos + P.Vel * 0.6 + FVector(0, 0, -25.0) - P.Right * 30.0;
	}
}

void FFortFight::StepFlares(float Dt)
{
	for (int32 i = Flares.Num() - 1; i >= 0; --i)
	{
		FFortFlare& F = Flares[i];
		F.Age += Dt;
		F.Vel *= FMath::Exp(-1.6f * Dt);
		F.Vel.Z -= 600.f * Dt;
		F.Pos += F.Vel * Dt;
		if (F.Age > FlareLife || F.Pos.Z < 0.0) Flares.RemoveAt(i);
	}
}

// ------------------------------------------------------------------ one step ---

void FFortFight::Step(float Dt, const FFortPlayer& P)
{
	Events.Reset();
	const int32 N = FMath::Clamp(FMath::CeilToInt(Dt / 0.034f), 1, 8);
	const float H = Dt / N;
	FFortPlayer Q = P;
	for (int32 i = 0; i < N; ++i)
	{
		Q.Pos = P.Pos - P.Vel * double(H * (N - i));      // the start of this part of the step
		Sub(H, Q);
		Q.bFireMissile = Q.bFlares = false;
	}
}

void FFortFight::Sub(float Dt, const FFortPlayer& P)
{
	const bool bFight = bHostile && Alert != EFortAlert::Disarmed;
	const bool bSeen = bFight && P.bTarget && P.Height >= (P.bOverWater ? LowOverWater : LowOverLand)
		&& FVector::DistSquared2D(P.Pos, CentreM) < FMath::Square(double(UFortState::DangerRadiusM));
	SinceHit += Dt;
	if (bSeen)
	{
		SeenTime += Dt;
		HiddenTime = 0.f;
		Alert = EFortAlert::Alarm;
	}
	else
	{
		HiddenTime += Dt;
		if (HiddenTime > ForgetAfter || !P.bTarget) SeenTime = 0.f;
		if (Alert == EFortAlert::Alarm && (!bHostile || (HiddenTime > CalmAfter && Rockets.Num() == 0))) Alert = EFortAlert::Calm;
	}
	if (!bHostile) for (FRocket& R : Rockets) if (!R.IsLost()) R.LostFor = 0.f;

	Command(Dt, P, bSeen);
	for (int32 i = 0; i < Sites.Num(); ++i)
	{
		if (!Sites[i].bAlive) continue;
		// stays where it points for a moment after its rocket has left
		More[i].IdleFor = Sites[i].Id == AimSite ? 0.f : More[i].IdleFor + Dt;
		if (Sites[i].Id == AimSite) TurnArm(Sites[i], Dt, &P.Pos);
		else if (More[i].IdleFor > 5.f) TurnArm(Sites[i], Dt, nullptr);
	}

	if (P.bFlares && P.HasArms() && P.bTarget && bFight)
	{
		if (Arms.Flares > 0) { --Arms.Flares; ThrowFlares(P); }
		else Events.Add({ FFortEvent::OutOfAmmo, P.Pos * 100.0 });
	}
	StepFlares(Dt);
	StepRockets(Dt, P, bSeen);
	Arms.Step(Dt, P, Sites, bFight, NextId, Events, [this](int32 Id, float D) { Hurt(Id, D); });
	StepSites(Dt);
	Mend(Dt);

	Warning = bSeen && Alert == EFortAlert::Alarm ? (AimSite ? 2 : 1) : 0;
	for (const FRocket& R : Rockets) if (!R.IsLost()) Warning = 3;
}

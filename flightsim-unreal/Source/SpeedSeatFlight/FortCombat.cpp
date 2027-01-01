#include "FortCombat.h"

#include "CessnaPawn.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "FlightObstacles.h"
#include "FortLaunchers.h"
#include "FortLevel.h"
#include "FortPilot.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
	FString SettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }

	FAutoConsoleCommandWithWorldAndArgs FortTestCommand(TEXT("fort.test"), TEXT("fort.test <warn|aim|launch|incoming|flares|lock|cannon|disabled|allout|off> [launcher 1..6]: shows and repeats a state of the arcade fight"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
		{
			if (UFortCombat* C = UFortCombat::Get(W)) C->Pose(A.Num() ? A[0] : TEXT("off"), A.Num() > 1 ? FCString::Atoi(*A[1]) : 3);
		}));
	FAutoConsoleCommandWithWorldAndArgs FortRearmCommand(TEXT("fort.rearm"), TEXT("all launchers stand again"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* W) { UFortCombat::Rearm(W); }));
}

UFortCombat* UFortCombat::Get(const UObject* WorldContext)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortCombat>() : nullptr;
}

bool UFortCombat::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && W && W->IsGameWorld();
}

void UFortCombat::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	UFortState* S = UFortState::Get(&World);
	if (!S) return;
	const TCHAR* Cmd = FCommandLine::Get();
	S->Sites = Fight.Sites;
	{
		FConfigFile Cfg;
		Cfg.Read(SettingsPath());
		Cfg.GetBool(TEXT("fort"), TEXT("hostile"), S->bHostile);
	}
	S->OnRearm.AddWeakLambda(this, [this]() { Fight.Rearm(); });
	FString Text;
	FParse::Value(Cmd, TEXT("fortsite="), PoseSite);
	if (FParse::Value(Cmd, TEXT("forttest="), Text)) Pose(Text, PoseSite);
	// pictures, films and measurements show the island as it is without a visitor
	for (const TCHAR* Quiet : { TEXT("nofight"), TEXT("nofort"), TEXT("bench"), TEXT("demo"), TEXT("tour"), TEXT("menushots"), TEXT("fortvisit"), TEXT("fortscenes"), TEXT("jeepcheck"), TEXT("bakescatter") })
		bOff |= FParse::Param(Cmd, Quiet) || FParse::Value(Cmd, *(FString(Quiet) + TEXT("=")), Text);
	bOff |= FParse::Value(Cmd, TEXT("shotlist="), Text) || !World.GetMapName().Contains(TEXT("Island"));
	if (FParse::Value(Cmd, TEXT("fortpilot="), Text))
	{
		FFortPilot::EHow How;
		if (FFortPilot::Named(Text, How))
		{
			Pilot = MakeShared<FFortPilot>();
			Pilot->How = How;
			if (How == FFortPilot::EHow::Sneak) Pilot->CruiseHeight = 42.f;
		}
	}
	FParse::Value(Cmd, TEXT("fightpics="), PicDir);
	FParse::Value(Cmd, TEXT("fightevery="), PicEvery);
	FParse::Value(Cmd, TEXT("fightfor="), PicFor);
	Fight.Arms.GroundAt = [this](const FVector& A, const FVector& B, FVector& At)
	{
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(FortFight), false, UGameplayStatics::GetPlayerPawn(this, 0));
		const bool bHit = GetWorld()->LineTraceSingleByObjectType(Hit, A * 100.0, B * 100.0, FFlightObstacles::Solid(), Q);
		if (bHit) At = Hit.ImpactPoint * 0.01;
		if ((!bHit || At.Z < 0.0) && B.Z < 0.0 && A.Z > 0.0) { At = FMath::Lerp(A, B, A.Z / (A.Z - B.Z)); return true; }
		return bHit;
	};
	Fight.Arms.InSight = [this](const FVector& A, const FVector& B)
	{
		// the last 30 m do not count: earth walls and the vehicle itself
		FVector At;
		return !Fight.Arms.GroundAt(A, B, At) || FVector::DistSquared(At, B) < 900.0;
	};
}

void UFortCombat::FindSites()
{
	UFortLevel* L = UFortLevel::Get(this);
	if (!L || !L->IsReady() || !L->Level()) return;
	UFortState* S = UFortState::Get(this);
	const int32 N = S ? FFortLaunchers::FindSites(*S) : 0;
	bSites = true;
	if (N > 0) Fight.SetSites(S->Sites);
	Fight.Muzzle = [this](int32 Id, FVector& Pos, FVector& Dir)
	{
		FVector At, Along;
		if (!FFortLaunchers::Muzzle(GetWorld(), Id, At, Along) || Along.IsNearlyZero()) return false;
		Pos = At * 0.01;
		Dir = Along.GetSafeNormal();
		return true;
	};
	UE_LOG(LogTemp, Display, TEXT("FortCombat: %d of %d launchers found in the level"), N, Fight.Sites.Num());
}

void UFortCombat::SetHostile(const UObject* Ctx, bool bOn)
{
	if (UFortState* S = UFortState::Get(Ctx)) S->bHostile = bOn;
	FConfigFile Cfg;
	Cfg.Read(SettingsPath());
	Cfg.SetBool(TEXT("fort"), TEXT("hostile"), bOn);
	Cfg.Dirty = true;
	Cfg.Write(SettingsPath());
}

void UFortCombat::Rearm(const UObject* Ctx)
{
	if (UFortState* S = UFortState::Get(Ctx)) S->Rearm();      // OnRearm: the rules as well
}

FFortPlayer UFortCombat::ReadPlayer(const ACessnaPawn& Pawn) const
{
	const FPlayerModel& M = Pawn.Model;
	FFortPlayer P = FFortPilot::Player(M);
	P.Height = Pawn.AltitudeAglM;
	P.bOverWater = FMath::Abs(P.Pos.Z - P.Height) < 3.0;
	if (P.bHeli) P.Fwd = Pawn.HeliAimDir();      // gun, seeker and rockets look where the gunner does
	return P;
}

void UFortCombat::ReadKeys(FFortPlayer& Q, const ACessnaPawn& P) const
{
	Q.bFireMissile = P.Input.WasPressed("fire_missile");
	Q.bFireHeld = P.Input.IsHeld("fire_missile");
	Q.bCannon = P.Input.IsHeld("fire_cannon");
	Q.bFlares = P.Input.WasPressed("flares");
}

/** Apache without a fight around it: its weapons work everywhere. */
void UFortCombat::FreeFire(float Dt, UFortState& S, ACessnaPawn* P)
{
	FFortPlayer Q = ReadPlayer(*P);
	ReadKeys(Q, *P);
	Fight.FreeFire(Dt, Q);
	Write(S, P, true);
	Tell(S, P);
	Damage(P);
}

void UFortCombat::Tick(float Dt)
{
	Super::Tick(Dt);
	Dt = FMath::Min(Dt, 0.1f);      // as the pawn does: in a slow frame the aircraft flies no further than that
	UFortState* S = UFortState::Get(this);
	if (!S || S->bPosed) return;
	ACessnaPawn* P = Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (!bSites) FindSites();
	if (!PicDir.IsEmpty()) Pictures(Dt);
	if (!PoseName.IsEmpty()) { PosePlay(Dt, *S, P); return; }
	if (bOff || !P) return;

	const bool bNear = FVector::DistSquared2D(P->GetActorLocation(), UFortState::Centre) < FMath::Square(double(FarM) * 100.0);
	const bool bStanding = P->Model.bOnGround && !P->Model.bCrashed;
	if (bWasCrashed && !P->Model.bCrashed) { Fight.Hits = 0; Fight.MendIn = 0.f; Damage(P); }      // starts anew, whole
	bWasCrashed = P->Model.bCrashed;
	Fight.Arms.Fit(P->Model.IsHeli());
	const bool bPeace = !bNear || ((!S->bHostile || Fight.Alert == EFortAlert::Disarmed) && Fight.Rockets.Num() == 0 && Fight.Alert != EFortAlert::Alarm);
	const bool bFree = bPeace && P->Model.IsHeli() && !bStanding && !P->Model.bCrashed;
	if (bWasFree && !bFree) { Fight.Arms.Clear(); Fight.Flares.Reset(); Write(*S, P, false); }
	bWasFree = bFree;
	if (!bNear)
	{
		if (bWasNear) { Fight.Clear(); Write(*S, P, false); }
		bWasNear = false;
		if (bFree) { FreeFire(Dt, *S, P); return; }
		Fight.Rest(Dt, bStanding);
		if (S->PlayerDamage > 0.f || Fight.Hits > 0)
		{
			S->Hits = Fight.Hits;
			S->MendIn = Fight.MendIn;
			S->PlayerDamage = Fight.PlayerDamage();
			Damage(P);
		}
		return;
	}
	bWasNear = true;
	Fight.bHostile = S->bHostile;
	if (bFree) { FreeFire(Dt, *S, P); return; }
	const double T0 = FPlatformTime::Seconds();
	FFortPlayer Q = ReadPlayer(*P);
	if (Pilot)
	{
		Q.bFireMissile = PilotKeys.bFireMissile;
		Q.bCannon = PilotKeys.bCannon;
		Q.bFlares = PilotKeys.bFlares;
	}
	else ReadKeys(Q, *P);
	// peaceful or given up: nothing to work out
	if ((!S->bHostile || Fight.Alert == EFortAlert::Disarmed) && Fight.IsQuiet() && Fight.Hits == 0 && Fight.Alert != EFortAlert::Alarm)
	{
		Fight.Warning = 0;
		Fight.Events.Reset();
		if (S->Alert != Fight.Alert || S->Warning || S->Arms.bShown || S->PlayerDamage > 0.f) Write(*S, P, false);
		return;
	}
	Fight.Step(Dt, Q);
	Write(*S, P, Q.HasArms() && S->bHostile && Fight.Alert != EFortAlert::Disarmed);
	Tell(*S, P);
	Damage(P);
	const double Ms = (FPlatformTime::Seconds() - T0) * 1000.0;
	Cost += Ms;
	WorstCost = FMath::Max(WorstCost, Ms);
	++CostN;
	if (Pilot && (LogTime += Dt) > 1.f)
	{
		LogTime = 0.f;
		UE_LOG(LogTemp, Display, TEXT("Fort: warning %d, rockets %d, hits %d, launchers %d, missiles %d, rounds %.0f, flares %d, lock %.1f on %d, pos %s m, %.0f m/s, %.3f ms (longest %.3f)"), Fight.Warning, Fight.Rockets.Num(), Fight.Hits, Fight.Left(),
			Fight.Arms.Missiles, Fight.Arms.Rounds, Fight.Arms.Flares, Fight.Arms.Lock, Fight.Arms.Target, *(Q.Pos - UFortState::Centre * 0.01).ToCompactString(), Q.Vel.Size(), Cost / FMath::Max(CostN, 1), WorstCost);
		Cost = WorstCost = 0.0;
		CostN = 0;
	}
}

void UFortCombat::Pictures(float Dt)
{
	PicTime += Dt;
	if (PicTime > PicFor) { if (GEngine) GEngine->Exec(GetWorld(), TEXT("quit")); PicDir.Reset(); return; }
	if (PicTime < PicN * PicEvery) return;
	FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::Combine(PicDir, FString::Printf(TEXT("%03d.png"), FMath::RoundToInt32(PicTime)))), true, false);
	++PicN;
}

bool UFortCombat::Fly(ACessnaPawn& Pawn, float Dt)
{
	if (!Pilot) return false;
	PilotKeys = FFortPlayer();
	Pilot->Fly(Pawn.Model, Fight, Dt, PilotKeys);
	return true;
}

void UFortCombat::Write(UFortState& S, const ACessnaPawn* P, bool bArms)
{
	for (const FFortSite& F : Fight.Sites) if (FFortSite* To = S.Sites.FindByPredicate([&](const FFortSite& X) { return X.Id == F.Id; })) *To = F; else S.Sites.Add(F);
	S.Threats.Reset();
	for (const FFortFight::FRocket& R : Fight.Rockets)
	{
		FFortThreat T;
		T.Id = R.Id;
		T.Pos = R.Pos * 100.0;
		T.Vel = R.Vel * 100.0;
		T.bAtPlayer = true;
		T.bBurning = !R.IsLost();
		T.TimeToGo = R.TimeToGo;
		T.Site = R.Site;
		S.Threats.Add(T);
	}
	const FFortArmoury& A = Fight.Arms;
	for (const FFortArmoury::FMissile& M : A.Flying)
	{
		FFortThreat T;
		T.Id = M.Id;
		T.Pos = M.Pos * 100.0;
		T.Vel = M.Vel * 100.0;
		T.bAtPlayer = false;
		T.Site = M.Site;
		if (const FFortSite* To = Fight.Site(M.Site)) T.TimeToGo = float(FVector::Dist(To->Pos * 0.01, M.Pos) / FMath::Max(M.Vel.Size(), 1.0));
		S.Threats.Add(T);
	}
	S.Flares = Fight.Flares;
	S.Warning = Fight.Warning;
	S.Hits = Fight.Hits;
	S.MendIn = Fight.MendIn;
	S.PlayerDamage = Fight.PlayerDamage();
	S.Arms.bShown = bArms;
	S.Arms.Missiles = A.Missiles; S.Arms.MissilesFull = A.MostMissiles;
	const bool bHeli = P && P->Model.IsHeli();
	S.Arms.Rockets = bHeli ? FMath::FloorToInt32(A.Rockets) : 0; S.Arms.RocketsFull = bHeli ? FFortArmoury::FullRockets : 0;
	S.Arms.Rounds = FMath::FloorToInt32(A.Rounds); S.Arms.RoundsFull = FFortArmoury::FullRounds;
	S.Arms.Flares = A.Flares; S.Arms.FlaresFull = FFortArmoury::FullFlares;
	S.Arms.Target = bArms ? A.Target : 0;
	S.Arms.Lock = bArms ? A.Lock : 0.f;
	S.Arms.bInRange = bArms && A.bInRange;
	S.Arms.bCannonOn = bArms && A.bCannonOn;
	S.Arms.Aim = A.Aim * 100.0;
	S.SetAlert(Fight.Alert);
}

void UFortCombat::Tell(UFortState& S, ACessnaPawn* P)
{
	for (const FFortEvent& E : Fight.Events)
	{
		switch (E.Kind)
		{
		case FFortEvent::Launch: S.OnLaunch.Broadcast(E.Threat); break;
		case FFortEvent::Blast: S.OnBlast.Broadcast(E.Pos, E.Radius); break;
		case FFortEvent::Round: S.OnRound.Broadcast(E.Pos, E.bOnTarget); break;
		case FFortEvent::Flares: S.OnFlares.Broadcast(E.Pos, E.Vel); break;
		case FFortEvent::SiteDestroyed:
			if (const FFortSite* X = S.Sites.FindByPredicate([&](const FFortSite& Y) { return Y.Id == E.Site; })) S.OnSiteDestroyed.Broadcast(*X);
			S.OnBlast.Broadcast(E.Pos, E.Radius);
			UE_LOG(LogTemp, Display, TEXT("Fort: launcher %d is out, %d left"), E.Site, Fight.Left());
			break;
		case FFortEvent::Hit:
			S.OnPlayerHit.Broadcast(E.Pos, E.bOnTarget);
			UE_LOG(LogTemp, Display, TEXT("Fort: rocket of launcher %d hit the player, %d of %d"), E.Site, Fight.Hits, FFortFight::HitsToEnd);
			if (P) P->HitByRocket(E.bOnTarget);
			break;
		default: break;
		}
	}
}

/** The aircraft pulls less until the damage has mended. */
void UFortCombat::Damage(ACessnaPawn* P) const
{
	if (P) P->Model.PowerLeft = 1.f - 0.3f * Fight.PlayerDamage();
}

// ------------------------------------------------------------------ test poses ---

void UFortCombat::Pose(const FString& What, int32 Site)
{
	static const TCHAR* Known[] = { TEXT("warn"), TEXT("aim"), TEXT("launch"), TEXT("incoming"), TEXT("flares"), TEXT("lock"), TEXT("cannon"), TEXT("disabled"), TEXT("allout") };
	PoseName.Reset();
	for (const TCHAR* K : Known) if (What == K) PoseName = What;
	PoseSite = FMath::Clamp(Site, 1, 6);
	PoseTime = PoseRounds = 0.f;
	PosePart = -1;
	Fight.bHarmless = !PoseName.IsEmpty();
	Fight.Events.Reset();
	if (UFortState* S = UFortState::Get(this)) S->Rearm();
	UE_LOG(LogTemp, Display, TEXT("Fort: test %s, launcher %d"), PoseName.IsEmpty() ? TEXT("off") : *PoseName, PoseSite);
}

void UFortCombat::PosePlay(float Dt, UFortState& S, ACessnaPawn* Pawn)
{
	FFortSite* Site = Fight.Site(PoseSite);
	if (!Site) return;
	PoseTime += Dt;
	Fight.Events.Reset();
	const FVector At = Site->Pos * 0.01;
	// the player if he flies near, else somebody unseen who circles round the launcher
	FFortPlayer P;
	const bool bPlayer = Pawn && !Pawn->Model.IsWalker() && Pawn->AltitudeAglM > 30.f && FVector::DistSquared2D(Pawn->GetActorLocation(), UFortState::Centre) < FMath::Square(double(FarM) * 100.0);
	if (bPlayer) { P = ReadPlayer(*Pawn); P.bTarget = true; }
	else
	{
		const float R = 900.f, W = 55.f / R, A = PoseTime * W;
		P.Pos = At + FVector(R * FMath::Cos(A), R * FMath::Sin(A), 350.0);
		P.Vel = FVector(-FMath::Sin(A), FMath::Cos(A), 0) * 55.0;
		P.Fwd = P.Vel.GetSafeNormal();
		P.Right = FVector(-P.Fwd.Y, P.Fwd.X, 0);
		P.Height = 350.f;
	}
	/** True once at this moment of a round that is repeated. */
	auto Once = [&](float Round, float When, int32 Part)
	{
		const int32 N = FMath::FloorToInt32(PoseTime / Round) * 16 + Part;
		if (N <= PosePart || FMath::Fmod(PoseTime, Round) < When) return false;
		PosePart = N;
		return true;
	};
	bool bArms = false, bAim = false;
	Fight.Alert = EFortAlert::Alarm;
	Fight.Warning = 1;

	if (PoseName == TEXT("aim")) { bAim = true; Fight.Warning = 2; }
	else if (PoseName == TEXT("launch"))
	{
		bAim = true;
		Fight.Warning = 2;
		if (Once(9.f, 3.f, 1)) { Site->Rockets = Site->Rockets > 0 ? Site->Rockets : FFortFight::RocketsOnRail; Fight.Launch(*Site, P.Pos, P.Vel); }
	}
	else if (PoseName == TEXT("incoming") || PoseName == TEXT("flares"))
	{
		// comes from ahead and below and arrives after about 8 s
		if (Once(12.f, 1.f, 1))
		{
			Fight.Launch(*Site, P.Pos, P.Vel);
			Site->Rockets = FFortFight::RocketsOnRail;
			FFortFight::FRocket& R = Fight.Rockets.Last();
			R.Age = 2.f;
			R.Pos = P.Pos + P.Vel * 7.0 + P.Fwd * 900.0 + P.Right * 250.0;
			R.Pos.Z = FMath::Max(R.Pos.Z - 250.0, 20.0);
			R.Vel = (P.Pos + P.Vel * 7.0 - R.Pos).GetSafeNormal() * 130.0;
		}
		bool bNow = false;
		for (const FFortFight::FRocket& R : Fight.Rockets) bNow |= !R.IsLost() && R.TimeToGo < 3.5f;
		if (PoseName == TEXT("flares") && bNow) Fight.ThrowFlares(P);
		bArms = PoseName == TEXT("flares");
		Fight.Arms.Flares = 4;
	}
	else if (PoseName == TEXT("lock") || PoseName == TEXT("cannon"))
	{
		bArms = true;
		const float T = FMath::Fmod(PoseTime, 7.f);
		FFortArmoury& A = Fight.Arms;
		Site->bUnderFire = true;
		if (PoseName == TEXT("lock"))
		{
			A.Target = T > 1.f ? PoseSite : 0;
			A.Lock = FMath::Clamp((T - 1.5f) / 1.5f, 0.f, 1.f);
			A.bInRange = T > 3.5f;
			A.Missiles = 3;
			Site->bUnderFire = false;
		}
		else
		{
			A.bCannonOn = T < 4.f;
			A.Aim = At + FVector(0, 0, 2.5);
			A.Rounds = 250.f - 25.f * FMath::Min(T, 4.f);
			Site->Health = FMath::Max(1.f - T * 0.2f, 0.25f);
			for (PoseRounds += A.bCannonOn ? Dt * FFortArmoury::RoundsPerS : 0.f; PoseRounds >= 1.f; PoseRounds -= 1.f)
			{
				FFortEvent E{ FFortEvent::Round, (A.Aim + FMath::VRand() * 2.0) * 100.0 };
				E.Site = PoseSite;
				E.bOnTarget = true;
				Fight.Events.Add(E);
			}
		}
	}
	else if (PoseName == TEXT("disabled"))
	{
		const float T = FMath::Fmod(PoseTime, 40.f);
		if (Once(40.f, 0.f, 0) && !Site->bAlive) S.Rearm();
		if (Site->bAlive) { bAim = T < 1.f; Site->bUnderFire = T > 1.f; Site->Health = T > 1.f ? 0.4f : 1.f; }
		if (Once(40.f, 4.5f, 1)) Fight.Destroy(*Site);
		Fight.Alert = EFortAlert::Alarm;
	}
	else if (PoseName == TEXT("allout"))
	{
		if (Once(120.f, 0.f, 0) && Fight.Left() < 6) S.Rearm();
		int32 K = 1;
		for (FFortSite& X : Fight.Sites)
		{
			if (X.Id == PoseSite) continue;
			if (Once(120.f, 0.5f * K, K)) Fight.Destroy(X);
			++K;
		}
		if (Site->bAlive) Site->bUnderFire = true;
		if (Once(120.f, 5.f, 10)) Fight.Destroy(*Site);
		Fight.Alert = Fight.Left() ? EFortAlert::Alarm : EFortAlert::Disarmed;
		if (!Fight.Left()) Fight.Warning = 0;
	}
	for (FFortSite& X : Fight.Sites) if (X.bAlive) Fight.TurnArm(X, Dt, bAim && X.Id == PoseSite ? &P.Pos : nullptr);
	Fight.StepFlares(Dt);
	Fight.StepRockets(Dt, P, true);
	for (const FFortFight::FRocket& R : Fight.Rockets) if (!R.IsLost()) Fight.Warning = 3;
	Write(S, Pawn, bArms);
	Tell(S, nullptr);
}

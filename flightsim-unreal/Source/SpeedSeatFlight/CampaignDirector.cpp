#include "CampaignDirector.h"
#include "CessnaPawn.h"
#include "FlightDayNight.h"
#include "FlightHUD.h"
#include "FlightObstacles.h"
#include "FootState.h"
#include "FootRules.h"
#include "FortCombat.h"
#include "FortLevel.h"
#include "FortPilot.h"
#include "FortSound.h"
#include "FortState.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UObject/ConstructorHelpers.h"

namespace CampDirector
{
	FString SettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }

	FAutoConsoleCommandWithWorldAndArgs Skip(TEXT("campaign.skip"), TEXT("the goal of the moment counts as reached"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* W) { if (UCampaignDirector* D = UCampaignDirector::Get(W)) D->Game.SkipStep(); }));
	FAutoConsoleCommandWithWorldAndArgs Unlock(TEXT("campaign.open"), TEXT("all missions can be played, until the game ends"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* W) { if (UCampaignDirector* D = UCampaignDirector::Get(W)) for (FCampaign::FResult& R : D->Game.Results) R.Cans |= 1; }));
}

UCampaignDirector* UCampaignDirector::Get(const UObject* Ctx)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Ctx, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UCampaignDirector>() : nullptr;
}

bool UCampaignDirector::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && W && W->IsGameWorld();
}

ACessnaPawn* UCampaignDirector::Pawn() const
{
	return Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
}

FVector UCampaignDirector::MarkerUe() const
{
	return ACessnaPawn::NedToUe(Game.Marker);
}

void UCampaignDirector::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	Load();
	FParse::Value(FCommandLine::Get(), TEXT("campaign="), StartWith);
	if (FParse::Param(FCommandLine::Get(), TEXT("campaigntour"))) Tour = 6.f;
	FParse::Value(FCommandLine::Get(), TEXT("campaigntour="), Tour);
	if (Tour > 0.f && StartWith.IsEmpty()) { bTourAll = true; StartWith = TEXT("1"); }
	if (UFortState* S = UFortState::Get(&World)) S->OnPlayerHit.AddWeakLambda(this, [this](const FVector&, bool) { ++Hits; });
	if (UFootState* S = UFootState::Get(&World)) S->OnEvent.AddWeakLambda(this, [this](const FFootEvent& E) { Out += E.Kind == FFootEvent::Hit && E.HitInfo.bOut; });
}

// ------------------------------------------------------------------ progress ---

void UCampaignDirector::Load()
{
	FConfigFile Cfg;
	Cfg.Read(CampDirector::SettingsPath());
	FString Text;
	if (Cfg.GetString(TEXT("campaign"), TEXT("done"), Text)) Game.LoadText(Text);
}

void UCampaignDirector::Save() const
{
	FConfigFile Cfg;
	Cfg.Read(CampDirector::SettingsPath());
	Cfg.SetString(TEXT("campaign"), TEXT("done"), *Game.SaveText());
	Cfg.Dirty = true;
	Cfg.Write(CampDirector::SettingsPath());
}

// ------------------------------------------------------------------ menu ---

void UCampaignDirector::Begin(int32 Mission)
{
	if (HourBefore < 0.f) HourBefore = AFlightDayNight::Hour;
	EndHunt();
	if (!Game.Open(Mission)) return;
	UE_LOG(LogTemp, Display, TEXT("Campaign: mission %s"), Game.Current().Key);
	Game.Play();
	LastStep = -1;
	Dark = 1.f;
}

void UCampaignDirector::Again()
{
	EndHunt();
	Game.Restart();
	Dark = 1.f;
}

void UCampaignDirector::Leave()
{
	if (!IsOn()) return;
	EndHunt();
	Game.Stop();
	if (ACessnaPawn* P = Pawn()) Obey(Game.TakeOrders(), *P);
	Move = EMove::None;
	Dark = Flash = 0.f;
}

bool UCampaignDirector::TakesUse(const ACessnaPawn& P) const
{
	if (Game.Phase != ECampPhase::Playing || Game.Step().Goal != ECampGoal::Use || !P.IsWalker()) return false;
	return (P.Model.PosNed - Game.Marker).Size2D() <= Game.Step().Radius;
}

bool UCampaignDirector::TakesReset(const ACessnaPawn& P)
{
	// a new model plane from the hand is no new try
	if (Game.Phase != ECampPhase::Playing || P.IsModel()) return false;
	Game.TryAgain();
	return true;
}

// ------------------------------------------------------------------ every frame ---

FCampSense UCampaignDirector::Sense(const ACessnaPawn& P) const
{
	FCampSense S;
	const FPlayerModel& M = P.Model;
	S.Craft = P.Craft();
	S.Pos = M.PosNed;
	S.Vel = M.VelWorld();
	S.Agl = P.AltitudeAglM;
	S.bOnGround = M.bOnGround;
	if (P.IsWalker())
	{
		FVector Eye;
		FRotator Look;
		P.WalkEye(Eye, Look);
		const FVector D = Look.Vector();
		S.View = FVector(D.X, D.Y, -D.Z);
	}
	else S.View = M.Attitude.RotateVector(FVector(1, 0, 0));
	S.bUse = P.IsWalker() && P.Input.IsHeld("use");
	const UFootState* Foot = UFootState::Get(this);
	// a Cessna with a dead engine that has come to rest does not fly any more either
	S.bDown = P.IsWalker() ? Foot && Foot->Phase == EFootPhase::Down : M.bCrashed || (S.Craft == ECraft::Cessna && M.Damage.EngineDead() && M.VelBody.Size() < 1.0);
	S.Hits = Hits;
	S.SoldiersOut = Out;
	S.bGaveUp = Foot && Foot->Phase == EFootPhase::Won;
	if (const UFortState* F = UFortState::Get(this)) S.LaunchersOff = bHunt ? 0 : F->Sites.Num() - F->SitesLeft();
	return S;
}

void UCampaignDirector::Tick(float Dt)
{
	Super::Tick(Dt);
	Dt = FMath::Min(Dt, 0.1f);      // as the pawn and the fight do
	ACessnaPawn* P = Pawn();
	if (!P) return;
	if (!StartWith.IsEmpty() && !P->IsMenuOpen() && GetWorld()->GetTimeSeconds() > 2.0)
	{
		int32 Which = FCString::Atoi(*StartWith) - 1;
		for (int32 i = 0; i < CampMissions().Num(); ++i) if (StartWith == CampMissions()[i].Key) Which = i;
		StartWith.Reset();
		if (CampMissions().IsValidIndex(Which))
		{
			for (int32 i = 0; i < Which; ++i) Game.Results[i].Cans |= 1;      // only for this run, unless it is won
			Begin(Which);
		}
	}
	if (!IsOn()) { Dark = FMath::Max(Dark - Dt * 2.f, 0.f); return; }

	Flash = FMath::Max(Flash - Dt * 2.5f, 0.f);
	Since += Dt;
	StepFor += Dt;
	Obey(Game.TakeOrders(), *P);
	if (Move != EMove::None)
	{
		MoveFor += Dt;
		Dark = FMath::Min(Dark + Dt * 4.f, 1.f);
		if (Move == EMove::Darken && Dark >= 1.f) { Move = EMove::Wait; MoveFor = 0.f; }
		if (Move == EMove::Wait && Arrive(*P)) { Move = EMove::None; StepFor = 0.f; }
		return;
	}
	Dark = FMath::Max(Dark - Dt * 2.f, 0.f);

	if (Game.Phase == ECampPhase::Playing && !Props)
	{
		const UFortLevel* L = UFortLevel::Get(this);
		if (L && L->IsReady() && (Props = GetWorld()->SpawnActor<ACampaignProps>())) Props->Build(FCampMap::Islands());
	}
	const ECampPlace Before = Game.Phase == ECampPhase::Playing ? Game.Step().Place : ECampPlace::None;
	const int32 StepBefore = Game.StepIndex;
	FCampSense Now = Sense(*P);
	if (Tour > 0.f) TourSense(Now);
	const int32 TinsHit = Game.HitsTaken;
	const bool bFought = Game.Seat.bActive;
	Game.Tick(Dt, Now, FCampMap::Islands());
	if (bHunt && Game.Seat.bActive && Game.HitsTaken > TinsHit) { P->HitByRocket(false); Sound(TEXT("clank")); Sound(TEXT("hurt"), 0.6f); }
	if (Props && (Game.StepIndex != StepBefore || Game.Phase == ECampPhase::Won)) Props->Press(Before);
	RunHunt(Dt, *P);
	if (bFought && !Game.Seat.bActive && Game.Seat.Left() == 0)
	{
		Falling = Game.Seat;
		Falling.bActive = true;
		Falling.Tins.Reset();
	}
	if (Falling.bActive) Fall(Dt);
	// the jeep stands on a slope when he is to get out: it does not roll away under him
	if (Game.Phase == ECampPhase::Playing && Game.Step().Goal == ECampGoal::GetOut && P->IsJeep())
		P->Model.Controls.bParkingBrake = P->Model.VelBody.Size() < 3.0 && P->Model.Controls.Throttle < 0.1f;

	// what it has just said or decided
	if (Game.Phase != LastPhase)
	{
		LastPhase = Game.Phase;
		Since = 0.f;
		if (Game.Phase == ECampPhase::Won) Sound(TEXT("chord"));
		if (Game.Phase == ECampPhase::Failed) Sound(TEXT("down"));
		UE_LOG(LogTemp, Display, TEXT("Campaign: %s"), *Game.Describe());
	}
	if (Game.StepIndex != LastStep)
	{
		LastStep = Game.StepIndex;
		StepFor = 0.f;
		if (Tour > 0.f) TourPlace(*P);
		UE_LOG(LogTemp, Display, TEXT("Campaign: %s"), *Game.Describe());
	}
	Talk();
	if (Tour > 0.f && TourOn(Dt, *P)) return;
	if (Game.Phase == ECampPhase::Failed && Since > FailFor)
	{
		EndHunt();
		Game.Retry();
	}
	// the last words, then the list of the missions
	if (Game.Phase == ECampPhase::Won && Since > 6.f && !Game.bLine)
	{
		const int32 Next = Game.NextMission();
		Leave();
		const APlayerController* Pc = Cast<APlayerController>(P->GetController());
		if (AFlightHUD* Hud = Pc ? Cast<AFlightHUD>(Pc->GetHUD()) : nullptr)
		{
			P->SetMenuOpen(true);
			Hud->ShowCampaignPage(Next);
		}
	}
}

void UCampaignDirector::Obey(const FCampOrders& O, ACessnaPawn& P)
{
	if (O.bReleased)
	{
		// the garrison is as the menu says, and the clock as before
		UFortState* S = UFortState::Get(this);
		FConfigFile Cfg;
		Cfg.Read(CampDirector::SettingsPath());
		bool bHostile = true;
		Cfg.GetBool(TEXT("fort"), TEXT("hostile"), bHostile);
		if (S) S->bHostile = bHostile;
		UFortCombat::Rearm(this);
		if (HourBefore >= 0.f) AFlightDayNight::SetHour(HourBefore);
		HourBefore = -1.f;
		Falling.bActive = false;
		if (Props) { Props->Destroy(); Props = nullptr; }
		LastPhase = ECampPhase::Off;
		LastStep = -1;
		return;
	}
	if (O.bHour) AFlightDayNight::SetHour(O.Hour);
	if (O.bFreshLaunchers) UFortCombat::Rearm(this);      // the guard on foot as well
	if (O.bMood) SetMood(O.Mood);
	if (O.bSave && Tour <= 0.f) Save();
	if (O.bPhoto) { Flash = 1.f; Sound(TEXT("switch")); }
	if (O.bChecked) Sound(TEXT("ding"), 0.8f);
	if (O.bPlace)
	{
		EndHunt();
		if (Falling.bActive) { Falling.bActive = false; if (Props) Props->Show(Falling); }
		Goal = O.Start;
		Move = EMove::Darken;
		MoveFor = 0.f;
	}
}

void UCampaignDirector::SetMood(ECampMood M)
{
	// only for the moment: the choice in the menu stays as it is
	if (UFortState* S = UFortState::Get(this)) S->bHostile = M == ECampMood::Launchers || M == ECampMood::Soldiers;
}

/** Puts the player where the mission goes on. False = the island is not loaded yet. */
bool UCampaignDirector::Arrive(ACessnaPawn& P)
{
	const FCampMap& Map = FCampMap::Islands();
	const float H = FMath::DegreesToRadians(Goal.HeadingDeg);
	const FVector Dir(FMath::Cos(H), FMath::Sin(H), 0);
	if (Goal.Place == ECampPlace::HomeRunway && Goal.Altitude <= 0.f)
	{
		P.StopTour();
		P.SetCraft(Goal.Craft, false);
		P.ResetToRunway();
		return true;
	}
	FVector At = Map[Goal.Place] - Dir * Goal.AheadOf;
	const bool bAir = Goal.Altitude > 0.f;
	if (bAir) At.Z = -Goal.Altitude;
	const UFortLevel* L = UFortLevel::Get(this);
	const bool bFort = UFortLevel::IsNear(ACessnaPawn::NedToUe(Map[Goal.Place])), bThere = !bFort || (L && L->IsReady());
	if (!bThere && MoveFor < 30.f)
	{
		// nobody falls through a ground that is not there: he waits above it in the dark
		P.PlaceForCampaign(ECraft::Cessna, At - FVector(0, 0, 600.0), Goal.HeadingDeg, true);
		return false;
	}
	if (!bThere)
	{
		UE_LOG(LogTemp, Warning, TEXT("Campaign: Isla Tormenta is not there, mission left"));
		Leave();
		return true;
	}
	if (Goal.Parked != ECampPlace::None)
	{
		P.PlaceForCampaign(ECraft::Cessna, Map[Goal.Parked], 90.f, false);
		P.GetOut();
		if (P.IsWalker()) { P.StandAt(At, Goal.HeadingDeg); return true; }
	}
	// a start on the ground of the runway has the whole runway in front of it
	if (!bAir && Goal.Place == ECampPlace::Runway) At -= Dir * 740.0;
	P.PlaceForCampaign(Goal.Craft, At, Goal.HeadingDeg, bAir);
	UE_LOG(LogTemp, Display, TEXT("Campaign: %s at %s m"), CraftInfo(Goal.Craft).Key, *At.ToCompactString());
	return true;
}

// ------------------------------------------------------------------ -campaigntour ---

/** The jet behind the seat, on the same course. */
void UCampaignDirector::TourBehind(const FFlyingSeat& S, float Far, float Lower, ACessnaPawn& P) const
{
	const FVector Along = FVector(S.Vel.X, S.Vel.Y, 0).GetSafeNormal();
	const float Heading = FMath::RadiansToDegrees(float(FMath::Atan2(Along.Y, Along.X)));
	P.PlaceForCampaign(ECraft::Jet, S.Pos - Along * Far + FVector(0, 0, Lower), Heading, true);
}

void UCampaignDirector::TourPlace(ACessnaPawn& P)
{
	TourPart = -1;
	if (Game.Phase == ECampPhase::Playing && Falling.bActive) { TourBehind(Falling, 500.f, 120.f, P); return; }
	if (Game.Phase != ECampPhase::Playing) return;
	const FCampStep& T = Game.Step();
	if (T.Start.bSet && !T.Start.bOnlyAgain) return;      // goes there anyway
	FCampStart To = T.Start;
	if (!To.bSet)
	{
		To.Craft = P.Craft();
		To.Place = T.Place;
		To.HeadingDeg = 90.f;      // along the runway
		// who is to get out has landed before
		if (T.Goal == ECampGoal::GetOut && Game.StepIndex > 0) To.Place = Game.Current().Steps[Game.StepIndex - 1].Place;
		if (To.Place == ECampPlace::None || To.Place == ECampPlace::Boss || T.Goal == ECampGoal::Leave || To.Craft == ECraft::Toy) return;
		if ((To.Craft == ECraft::Cessna || To.Craft == ECraft::Jet) && T.Goal != ECampGoal::Land && T.Goal != ECampGoal::GetOut)
		{
			To.AheadOf = T.Goal == ECampGoal::Photo ? 1500.f : 900.f;
			To.Altitude = float(-FCampMap::Islands()[To.Place].Z) + 200.f;
		}
	}
	EndHunt();
	Goal = To;
	Move = EMove::Darken;
	MoveFor = 0.f;
}

/** No goal is reached by itself: every step is to be seen for the same time. */
void UCampaignDirector::TourSense(FCampSense& S) const
{
	if (Game.Phase != ECampPhase::Playing) return;
	const FCampStep& T = Game.Step();
	S.bDown = S.bUse = S.bGaveUp = false;
	S.Hits = S.LaunchersOff = S.SoldiersOut = 0;
	S.Agl = 0.f;
	S.bOnGround = true;
	if (T.Goal == ECampGoal::Boss) return;      // it throws at the real player
	S.Pos = T.Goal == ECampGoal::Leave ? FCampMap::Islands()[T.Place] : FVector(1e7, 0, 0);
	S.Pos.Z = 0.0;
	S.Vel = FVector(10, 0, 0);
}

bool UCampaignDirector::TourOn(float Dt, ACessnaPawn& P)
{
	if (Game.Phase == ECampPhase::Playing && Move == EMove::None)
	{
		if (P.IsWalker()) P.TurnWalk(Dt * 360.f / Tour, 0.f);      // once all the way round
		const ECampGoal Now = Game.Step().Goal;
		if (Now == ECampGoal::Boss)
		{
			// whole, with two spindles, with one; then the last one breaks and it falls
			const int32 Part = FMath::FloorToInt32(StepFor / Tour);
			if (Part == TourPart || !Game.Seat.bActive) return false;
			TourPart = Part;
			if (Part > 0 && Game.Seat.Left() > 0)
			{
				const int32 I = FFlyingSeat::Spindles - Game.Seat.Left();
				Game.Seat.Tumble = 0.f;
				const FVector At = Game.Seat.SpindlePos(I);
				Game.Seat.Hit(At, FFlyingSeat::SpindleHealth);
				if (UFortState* S = UFortState::Get(this)) S->OnBlast.Broadcast(ACessnaPawn::NedToUe(At), 30.f);
			}
			UE_LOG(LogTemp, Display, TEXT("Campaign tour: %s/%s %d spindles left"), Game.Current().Key, Game.Step().Key, Game.Seat.Left());
			if (Game.Seat.Left() > 0) TourBehind(Game.Seat, 450.f, 15.f, P);
			return false;
		}
		// the soldiers first have to run there from their doors; a fall from 600 m takes its time as well
		if (StepFor < Tour * (Now == ECampGoal::Soldiers ? 4.f : Falling.bActive ? 3.f : 1.f)) return false;
		const FVector At = P.Model.PosNed - FCampMap::Islands()[ECampPlace::Island];
		UE_LOG(LogTemp, Display, TEXT("Campaign tour: %s/%s %s at %.0f north, %.0f east, %.1f m, %.1f m above the ground%s%s"), Game.Current().Key, Game.Step().Key, CraftInfo(P.Craft()).Key,
			At.X, At.Y, -At.Z, P.AltitudeAglM, P.Model.bOnGround ? TEXT(", stands") : TEXT(""), P.Model.bCrashed ? TEXT(", CRASHED") : TEXT(""));
		if (Game.Step().Goal == ECampGoal::GetOut && !P.IsWalker())
		{
			P.GetOut();
			if (!P.IsWalker()) UE_LOG(LogTemp, Warning, TEXT("Campaign tour: cannot get out here"));
		}
		Game.SkipStep();
		return false;
	}
	if (Game.Phase != ECampPhase::Won) return false;
	if (Since < Tour) return true;
	if (bTourAll && Game.Mission + 1 < CampMissions().Num()) { Begin(Game.Mission + 1); return true; }
	UE_LOG(LogTemp, Display, TEXT("Campaign tour: done"));
	Tour = 0.f;
	Leave();
	if (GEngine) GEngine->Exec(GetWorld(), TEXT("quit"));
	return true;
}

// ------------------------------------------------------------------ the last fight ---

void UCampaignDirector::RunHunt(float Dt, ACessnaPawn& P)
{
	UFortState* S = UFortState::Get(this);
	if (!S) return;
	if (!Game.Seat.bActive) { if (bHunt) EndHunt(); return; }
	if (!bHunt)
	{
		// the usual fight leaves the state alone while it is "posed", and the displays of the jet work with what stands in it
		bHunt = true;
		Hunt.Start();
		SitesBefore = S->Sites;
		S->Warning = 0;
		S->Threats.Reset();
	}
	S->bPosed = S->bHostile = true;      // every frame: the scene behind the menu changes them too
	FFortPlayer Q = FFortPilot::Player(P.Model);
	Q.Height = P.AltitudeAglM;
	Q.bFireMissile = P.Input.WasPressed("fire_missile");
	Q.bCannon = P.Input.IsHeld("fire_cannon");
	Hunt.Step(Dt, Game.Seat, Q);
	for (const FFortEvent& E : Hunt.Events)
	{
		if (E.Kind == FFortEvent::Launch) S->OnLaunch.Broadcast(E.Threat);
		else if (E.Kind == FFortEvent::Blast) S->OnBlast.Broadcast(E.Pos, E.Radius);
		else if (E.Kind == FFortEvent::Round) S->OnRound.Broadcast(E.Pos, E.bOnTarget);
	}
	if (Hunt.Broken >= 0) S->OnBlast.Broadcast(ACessnaPawn::NedToUe(Game.Seat.SpindlePos(Hunt.Broken)), 30.f);
	// it loses sparks where a spindle is missing
	if ((Puff -= Dt) <= 0.f)
	{
		Puff = 0.25f;
		for (int32 i = 0; i < FFlyingSeat::Spindles; ++i) if (Game.Seat.Health[i] <= 0.f) S->OnRound.Broadcast(ACessnaPawn::NedToUe(Game.Seat.SpindlePos(i)), true);
	}
	const FFortArmoury& A = Hunt.Arms;
	S->Sites = Hunt.Target;
	S->Threats.Reset();
	for (const FFortArmoury::FMissile& M : A.Flying)
	{
		FFortThreat T;
		T.Id = M.Id;
		T.Pos = M.Pos * 100.0;
		T.Vel = M.Vel * 100.0;
		T.bAtPlayer = false;
		T.Site = M.Site;
		S->Threats.Add(T);
	}
	S->Arms.bShown = P.IsJet();
	S->Arms.Missiles = A.Missiles; S->Arms.MissilesFull = FFortArmoury::FullMissiles;
	S->Arms.Rounds = FMath::FloorToInt32(A.Rounds); S->Arms.RoundsFull = FFortArmoury::FullRounds;
	S->Arms.Flares = A.Flares; S->Arms.FlaresFull = FFortArmoury::FullFlares;
	S->Arms.Target = A.Target;
	S->Arms.Lock = A.Lock;
	S->Arms.bInRange = A.bInRange;
	S->Arms.bCannonOn = A.bCannonOn;
	S->Arms.Aim = A.Aim * 100.0;
	if (Props) Props->Show(Game.Seat);
}

/** Without spindles it is only an armchair: it tumbles down, smoking, and ends with a great bang. */
void UCampaignDirector::Fall(float Dt)
{
	UFortState* S = UFortState::Get(this);
	const FVector From = Falling.Pos;
	Falling.Vel.Z += 7.0 * Dt;
	Falling.Pos += Falling.Vel * Dt;
	Falling.PitchDeg += 55.f * Dt;
	Falling.RollDeg += 80.f * Dt;
	if ((Puff -= Dt) <= 0.f)
	{
		Puff = 0.35f;
		if (S) S->OnBlast.Broadcast(ACessnaPawn::NedToUe(Falling.Pos), 6.f);
	}
	FHitResult Hit;
	const bool bGround = GetWorld()->LineTraceSingleByObjectType(Hit, ACessnaPawn::NedToUe(From), ACessnaPawn::NedToUe(Falling.Pos), FFlightObstacles::Solid(), FCollisionQueryParams(SCENE_QUERY_STAT(CampaignFall), false, Pawn()));
	if (bGround || Falling.Pos.Z >= 0.0)
	{
		if (S) S->OnBlast.Broadcast(bGround ? FVector(Hit.ImpactPoint) : ACessnaPawn::NedToUe(Falling.Pos), 45.f);
		Falling.bActive = false;
	}
	if (Props) Props->Show(Falling);
}

void UCampaignDirector::EndHunt()
{
	if (!bHunt) return;
	bHunt = false;
	if (UFortState* S = UFortState::Get(this))
	{
		S->Sites = SitesBefore;
		S->Threats.Reset();
		S->Arms = FFortArms();
		S->bPosed = false;
		S->bHostile = false;
	}
	if (Props) Props->Show(FFlyingSeat());
}

// ------------------------------------------------------------------ sounds ---

void UCampaignDirector::Sound(const TCHAR* Name, float Gain, float Pitch) const
{
	if (UFortSound* S = UFortSound::Get(this)) S->PlayFoot(Name, nullptr, Gain, Pitch);
}

/** Nobody can be understood, but everybody mumbles in his own voice while his line stands there. */
void UCampaignDirector::Talk()
{
	const FString Line = Game.bLine ? FString(Game.Line.Text) : FString();
	if (Line == LastLine) return;
	LastLine = Line;
	if (Line.IsEmpty()) return;
	static const float Voice[] = { 1.45f, 0.72f, 1.05f, 0.9f, 1.2f, 1.9f };      // Oma, General, Blitz, Ole, Pauli, Gerda
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (UFortSound* S = UFortSound::Get(this); S && Cam) S->Play(EFortSfx::Mumble, Cam->GetCameraLocation() + Cam->GetCameraRotation().Vector() * 150.0, 0.8f, Voice[int32(Game.Line.Who)]);
	UE_LOG(LogTemp, Display, TEXT("Campaign: %s: %s"), CampWhoName(Game.Line.Who), *Line);
}

// ------------------------------------------------------------------ things in the level ---

ACampaignProps::ACampaignProps()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	// by the constructor, so that they are in a packaged game
	static ConstructorHelpers::FObjectFinder<UStaticMesh> C(TEXT("/Engine/BasicShapes/Cube.Cube")), Y(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")), K(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> M(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	Cube = C.Object;
	Cylinder = Y.Object;
	Cone = K.Object;
	Plain = M.Object;
}

USceneComponent* ACampaignProps::Node(USceneComponent* Parent)
{
	USceneComponent* N = NewObject<USceneComponent>(this);
	N->SetMobility(EComponentMobility::Movable);
	N->SetupAttachment(Parent);
	N->RegisterComponent();
	return N;
}

UStaticMeshComponent* ACampaignProps::Shape(USceneComponent* Parent, UStaticMesh* Mesh, const FVector& At, const FVector& Size, const FLinearColor& Col, const FRotator& R)
{
	UStaticMeshComponent* S = NewObject<UStaticMeshComponent>(this);
	S->SetMobility(EComponentMobility::Movable);
	S->SetStaticMesh(Mesh);
	S->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	S->SetupAttachment(Parent);
	S->SetRelativeTransform(FTransform(R, At * 100.0, Size));      // the plain shapes are 1 m
	S->RegisterComponent();
	if (UMaterialInstanceDynamic* M = Plain ? S->CreateDynamicMaterialInstance(0, Plain) : nullptr) M->SetVectorParameterValue(TEXT("Color"), Col);
	return S;
}

bool ACampaignProps::Model(USceneComponent* Parent, const TCHAR* Name)
{
	const FString Path = FString::Printf(TEXT("/Game/Flight/Fort/Campaign/%s"), Name);
	if (!FPackageName::DoesPackageExist(Path)) return false;
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.%s"), *Path, Name));
	if (!Mesh) return false;
	UStaticMeshComponent* S = NewObject<UStaticMeshComponent>(this);
	S->SetMobility(EComponentMobility::Movable);
	S->SetStaticMesh(Mesh);
	S->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	S->SetupAttachment(Parent);
	S->RegisterComponent();
	return true;
}

void ACampaignProps::Build(const FCampMap& Map)
{
	if (bBuilt) return;
	bBuilt = true;
	const FLinearColor Black(0.02f, 0.02f, 0.025f), Orange(0.62f, 0.27f, 0.025f), Iron(0.45f, 0.46f, 0.47f), Red(0.6f, 0.02f, 0.015f), Yellow(0.65f, 0.40f, 0.02f), Green(0.10f, 0.25f, 0.08f), White(0.7f, 0.7f, 0.66f), Hot(1.f, 0.45f, 0.08f);
	Seat = Node(Root);
	if (!Model(Seat, TEXT("SM_CampSeat")))
	{
		Shape(Seat, Cube, { 0, 0, 2.2 }, { 6.5, 6.0, 0.5 }, Iron);
		Shape(Seat, Cube, { 0.4, 0, 3.4 }, { 4.6, 3.6, 1.0 }, Black);
		Shape(Seat, Cube, { 0.4, -2.0, 4.0 }, { 4.4, 0.6, 1.6 }, Orange);
		Shape(Seat, Cube, { 0.4, 2.0, 4.0 }, { 4.4, 0.6, 1.6 }, Orange);
		Shape(Seat, Cube, { -2.3, 0, 6.2 }, { 0.9, 3.8, 6.2 }, Black, FRotator(8.f, 0, 0));
		Shape(Seat, Cube, { -2.4, 0, 8.6 }, { 1.0, 2.2, 1.4 }, Orange, FRotator(8.f, 0, 0));
		Shape(Seat, Cube, { 3.0, 0, 4.4 }, { 0.4, 0.5, 4.2 }, Iron);
		Shape(Seat, Cylinder, { 2.5, 0, 6.4 }, { 2.6, 2.6, 0.3 }, Black, FRotator(65.f, 0, 0));
		for (const double Y : { -2.3, 2.3 }) for (const double X : { -2.4, 2.4 }) Shape(Seat, Cone, { X, Y, 1.0 }, { 1.3, 1.3, 1.9 }, Iron);
	}
	for (const double Y : { -2.3, 2.3 }) for (const double X : { -2.4, 2.4 }) Flames.Add(Shape(Seat, Cone, { X, Y, -1.2 }, { 1.0, 1.0, 3.0 }, Hot, FRotator(180.f, 0, 0)));
	// as FFlyingSeat::SpindlePos: front left, front right, back
	for (const FVector& At : { FVector(3, -3, 0), FVector(3, 3, 0), FVector(-3, 0, 0) })
	{
		USceneComponent* N = Node(Seat);
		N->SetRelativeLocation(At * 100.0);
		if (!Model(N, TEXT("SM_CampSpindle")))
		{
			Shape(N, Cylinder, { 0, 0, 0 }, { 0.5, 0.5, 4.2 }, White);
			Shape(N, Cylinder, { 0, 0, -2.0 }, { 1.0, 1.0, 0.5 }, Yellow);
		}
		Spindles.Add(N);
	}
	for (int32 i = 0; i < MostTins; ++i)
	{
		USceneComponent* N = Node(Root);
		if (!Model(N, TEXT("SM_CampTin")))
		{
			Shape(N, Cylinder, { 0, 0, 0 }, { 1.5, 1.5, 2.0 }, Iron);
			Shape(N, Cylinder, { 0, 0, 0 }, { 1.54, 1.54, 1.3 }, Green);
		}
		N->SetVisibility(false, true);
		Tins.Add(N);
	}
	Button = Node(Root);
	ButtonAt = ACessnaPawn::NedToUe(Map[ECampPlace::SiloButton]);
	// on the wall west of the rocket, facing it
	Button->SetWorldLocationAndRotation(ButtonAt, FRotator(0, 90.f, 0));
	if (!Model(Button, TEXT("SM_CampButton")))
	{
		Shape(Button, Cube, { 0.03, 0, 0 }, { 0.06, 1.3, 1.3 }, Yellow);
		Shape(Button, Cylinder, { 0.16, 0, 0 }, { 0.8, 0.8, 0.2 }, Red, FRotator(90.f, 0, 0));
	}
	Lever = Node(Root);
	Lever->SetWorldLocationAndRotation(ACessnaPawn::NedToUe(Map[ECampPlace::SubLever]), FRotator(0, -90.f, 0));
	if (!Model(Lever, TEXT("SM_CampLever")))
	{
		Shape(Lever, Cube, { 0, 0, 0.15 }, { 0.6, 0.6, 0.3 }, Yellow);
		Shape(Lever, Cylinder, { 0, 0, 0.8 }, { 0.09, 0.09, 1.2 }, Red);
		Shape(Lever, Cylinder, { 0, 0, 1.4 }, { 0.2, 0.2, 0.2 }, Red);
	}
	Show(FFlyingSeat());
}

void ACampaignProps::Press(ECampPlace Which)
{
	if (Which == ECampPlace::SiloButton && Button) Button->SetWorldLocation(ButtonAt - FVector(0, 12.0, 0));
	if (Which == ECampPlace::SubLever && Lever) Lever->SetRelativeRotation(FRotator(-50.f, -90.f, 0));
}

void ACampaignProps::Show(const FFlyingSeat& S)
{
	if (!bBuilt) return;
	const bool bOn = S.bActive;
	if (Seat->IsVisible() != bOn) Seat->SetVisibility(bOn, true);
	if (bOn)
	{
		// its state counts like the flight models: nose up is positive in both
		Seat->SetWorldLocationAndRotation(ACessnaPawn::NedToUe(S.Pos), FRotator(S.PitchDeg, S.HeadingDeg, S.RollDeg));
		for (int32 i = 0; i < Spindles.Num(); ++i) if (Spindles[i]->IsVisible() != (S.Health[i] > 0.f)) Spindles[i]->SetVisibility(S.Health[i] > 0.f, true);
		const float T = float(GetWorld()->GetTimeSeconds());
		for (int32 i = 0; i < Flames.Num(); ++i) Flames[i]->SetRelativeScale3D(FVector(1.0, 1.0, 2.6 + 0.7 * FMath::Sin(T * 31.f + i * 1.7f)) * (S.Left() > 0 ? 1.0 : 0.01));      // falling: the jets are out
	}
	for (int32 i = 0; i < Tins.Num(); ++i)
	{
		const bool bTin = bOn && i < S.Tins.Num();
		if (Tins[i]->IsVisible() != bTin) Tins[i]->SetVisibility(bTin, true);
		if (bTin) Tins[i]->SetWorldLocationAndRotation(ACessnaPawn::NedToUe(S.Tins[i].Pos), FRotator(S.Tins[i].Age * 400.f, S.Tins[i].Age * 90.f, 0));
	}
}

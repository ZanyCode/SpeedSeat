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
#include "FortSprites.h"
#include "FortState.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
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
		if (Falling.bActive) { Falling.bActive = false; Show(Falling); }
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

/** Every frame: holds the jet 275 m behind the seat and a little above it, with the nose at it, so that it stays in the middle of the picture. */
void UCampaignDirector::TourBehind(const FFlyingSeat& S, ACessnaPawn& P) const
{
	const FVector Flat(S.Vel.X, S.Vel.Y, 0), Along = Flat.GetSafeNormal(1e-6, FVector(1, 0, 0)), Mid = S.Middle();
	FVector At = Mid - Along * 270.0 - FVector(0, 0, 45.0);
	At.Z = FMath::Min(At.Z, -330.0);      // not into the mountain while the seat falls
	const FVector To = Mid - At;
	const float Yaw = float(FMath::Atan2(To.Y, To.X)), Pitch = float(FMath::Atan2(-To.Z, To.Size2D()));
	if (!P.IsJet() || P.Model.bCrashed) P.PlaceForCampaign(ECraft::Jet, At, FMath::RadiansToDegrees(Yaw), true);
	P.Model.PosNed = At;
	P.Model.Attitude = FQuat(FVector(0, 0, 1), Yaw) * FQuat(FVector(0, 1, 0), Pitch);
	P.Model.VelBody = P.Model.Attitude.UnrotateVector(Flat);
	P.Model.Omega = FVector::ZeroVector;
}

void UCampaignDirector::TourPlace(ACessnaPawn& P)
{
	TourPart = -1;
	if (Game.Phase == ECampPhase::Playing && Falling.bActive) return;      // TourOn follows it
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

void UCampaignDirector::TourClose(int32 View)
{
	if (View == CloseView) return;
	CloseView = View;
	// m in the seat of 9.40 m: forward, right, up. From where, and at what
	struct FView { const TCHAR* Name; FVector From, To; };
	static const FView Views[] = {
		{ TEXT("front"), { 13, 2.5, 6 }, { 0, 0, 4 } }, { TEXT("side"), { -0.5, 13, 5 }, { -0.5, 0, 4 } },
		{ TEXT("front left spindle"), { 7, -8, 0.5 }, { 1.77, -2.13, 1.2 } }, { TEXT("back spindle"), { -9, 4.5, 0.5 }, { -3.33, 0, 1.2 } } };
	APlayerController* Pc = UGameplayStatics::GetPlayerController(this, 0);
	if (!Pc) return;
	AActor* Cam = View >= 0 && Props ? Props->CloseUp(Views[View].From, Views[View].To) : nullptr;
	if (Cam) UE_LOG(LogTemp, Display, TEXT("Campaign tour: seat from near by, %s"), Views[View].Name);
	if (!Cam) Cam = Pawn();
	if (Cam) Pc->SetViewTarget(Cam);
}

bool UCampaignDirector::TourOn(float Dt, ACessnaPawn& P)
{
	if (Game.Phase == ECampPhase::Playing && Move == EMove::None)
	{
		if (P.IsWalker()) P.TurnWalk(Dt * 360.f / Tour, 0.f);      // once all the way round
		const ECampGoal Now = Game.Step().Goal;
		if (Falling.bActive) TourBehind(Falling, P);
		if (Now == ECampGoal::Boss)
		{
			// whole, with two spindles, with one; then the last one breaks and it falls
			if (Game.Seat.bActive && Game.Seat.Left() > 0) TourBehind(Game.Seat, P);
			// after the first view from behind four views from near by, half as long each
			const int32 Close = FMath::FloorToInt32((StepFor - Tour) / (Tour * 0.5f));
			TourClose(Game.Seat.bActive && Close >= 0 && Close < 4 ? Close : -1);
			if (CloseView >= 0) { Game.Beans = 0.f; return false; }
			const int32 Part = StepFor < Tour ? 0 : FMath::FloorToInt32(StepFor / Tour) - 2;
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
	Hunt.Step(Dt, Game.Seat, Q, !IsTitle());
	// what hits it bursts on its near side, not hidden in the cushion
	const FVector Mid = ACessnaPawn::NedToUe(Game.Seat.Middle()), Near = (ACessnaPawn::NedToUe(P.Model.PosNed) - Mid).GetSafeNormal() * (350.0 * FFlyingSeat::Size);
	for (const FFortEvent& E : Hunt.Events)
	{
		if (E.Kind == FFortEvent::Launch) S->OnLaunch.Broadcast(E.Threat);
		else if (E.Kind == FFortEvent::Blast) S->OnBlast.Broadcast(E.Pos + Near, E.Radius * 1.6f);
		else if (E.Kind == FFortEvent::Round) S->OnRound.Broadcast(E.bOnTarget ? E.Pos + Near : E.Pos, E.bOnTarget);
	}
	if (Hunt.Broken >= 0) S->OnBlast.Broadcast(ACessnaPawn::NedToUe(Game.Seat.SpindlePos(Hunt.Broken)), 40.f);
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
	Show(Game.Seat);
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
		if (S) S->OnBlast.Broadcast(ACessnaPawn::NedToUe(Falling.Middle()), 16.f);
	}
	FHitResult Hit;
	const bool bGround = GetWorld()->LineTraceSingleByObjectType(Hit, ACessnaPawn::NedToUe(From), ACessnaPawn::NedToUe(Falling.Pos), FFlightObstacles::Solid(), FCollisionQueryParams(SCENE_QUERY_STAT(CampaignFall), false, Pawn()));
	if (bGround || Falling.Pos.Z >= 0.0)
	{
		const FVector End = bGround ? FVector(Hit.ImpactPoint) : ACessnaPawn::NedToUe(Falling.Pos);
		if (S) for (const FVector& Off : { FVector(0, 0, 0), FVector(2200, 900, 400), FVector(-1500, 1900, 200), FVector(-500, -2300, 300) }) S->OnBlast.Broadcast(End + Off, 40.f);
		Falling.bActive = false;
	}
	Show(Falling);
}

void UCampaignDirector::Show(const FFlyingSeat& S)
{
	if (!Props) return;
	Props->Show(S);
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	Props->Shine(S, Cam ? Cam->GetCameraLocation() : ACessnaPawn::NedToUe(S.Pos));
}

void UCampaignDirector::EndHunt()
{
	if (!bHunt) return;
	bHunt = false;
	TourClose(-1);
	if (UFortState* S = UFortState::Get(this))
	{
		S->Sites = SitesBefore;
		S->Threats.Reset();
		S->Arms = FFortArms();
		S->bPosed = false;
		S->bHostile = false;
	}
	Show(FFlyingSeat());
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
	const FLinearColor Black(0.02f, 0.02f, 0.025f), Orange(0.62f, 0.27f, 0.025f), Iron(0.45f, 0.46f, 0.47f), Red(0.6f, 0.02f, 0.015f), Yellow(0.65f, 0.40f, 0.02f), Green(0.10f, 0.25f, 0.08f), White(0.7f, 0.7f, 0.66f), Hot(1.f, 0.45f, 0.08f),
		Cloth(0.80f, 0.05f, 0.03f), Cream(0.85f, 0.80f, 0.66f), Gold(0.95f, 0.50f, 0.04f);      // light and strong: the sea and the sky behind it are dark
	Seat = Node(Root);
	Seat->SetRelativeScale3D(FVector(FFlyingSeat::Size));
	const bool bModel = Model(Seat, TEXT("SM_CampSeat"));
	if (bModel)
	{
		// along the back and the frame of Tools/tormenta/props_campaign.py
		for (const double Y : { -1.0, 1.0 })
			Edges.Append({ { -2.2, 1.7 * Y, 3.4 }, { -3.15, 2.1 * Y, 6.4 }, { -3.15, 2.1 * Y, 6.4 }, { -3.6, 1.35 * Y, 7.9 }, { -3.6, 1.35 * Y, 7.9 }, { -3.95, 0.85 * Y, 9.4 },
				{ 2.9, 2.45 * Y, 2.54 }, { -4.25, 1.85 * Y, 2.54 }, { 4.85, 1.2 * Y, 2.3 }, { 2.0, 1.2 * Y, 2.3 } });
		Edges.Append({ { -3.95, -0.85, 9.5 }, { -3.95, 0.85, 9.5 }, { -4.35, -1.8, 2.54 }, { -4.35, 1.8, 2.54 }, { 4.9, -1.2, 2.3 }, { 4.9, 1.2, 2.3 } });
		Nozzles = { { 3.38, -1.06, 0 }, { 3.38, 1.06, 0 }, { -3.38, -1.66, 0 }, { -3.38, 1.66, 0 } };
		Lamps = { { -4.0, -0.9, 9.7 }, { -4.0, 0.9, 9.7 }, { 4.95, 1.25, 2.4 }, { 4.95, -1.25, 2.4 }, { -4.4, 1.85, 2.6 }, { -4.4, -1.85, 2.6 } };
	}
	else
	{
		for (const double Y : { -1.0, 1.0 })
			Edges.Append({ { -1.8, 2.05 * Y, 3.2 }, { -2.65, 2.05 * Y, 9.3 }, { -2.8, 2.05 * Y, 3.0 }, { -3.25, 2.05 * Y, 9.2 }, { 2.7, 2.35 * Y, 4.9 }, { -1.8, 2.35 * Y, 4.9 }, { 3.35, 3.1 * Y, 2.2 }, { -3.35, 3.1 * Y, 2.2 } });
		Edges.Append({ { -2.8, -2.0, 9.4 }, { -2.8, 2.0, 9.4 }, { -3.35, -3.1, 2.2 }, { -3.35, 3.1, 2.2 }, { 3.35, -3.1, 2.2 }, { 3.35, 3.1, 2.2 } });
		Nozzles = { { -2.4, -2.3, 0 }, { 2.4, -2.3, 0 }, { -2.4, 2.3, 0 }, { 2.4, 2.3, 0 } };
		Lamps = { { -2.85, -2.1, 9.6 }, { -2.85, 2.1, 9.6 }, { 3.4, 3.2, 2.3 }, { 3.4, -3.2, 2.3 }, { -3.4, 3.2, 2.3 }, { -3.4, -3.2, 2.3 } };
		Shape(Seat, Cube, { 0, 0, 2.2 }, { 6.5, 6.0, 0.5 }, Cream);
		Shape(Seat, Cube, { 0.4, 0, 3.4 }, { 4.6, 3.6, 1.0 }, Cloth);
		Shape(Seat, Cube, { 0.4, -2.0, 4.0 }, { 4.4, 0.6, 1.6 }, Gold);
		Shape(Seat, Cube, { 0.4, 2.0, 4.0 }, { 4.4, 0.6, 1.6 }, Gold);
		Shape(Seat, Cube, { -2.3, 0, 6.2 }, { 0.9, 3.8, 6.2 }, Cloth, FRotator(8.f, 0, 0));
		Shape(Seat, Cube, { -2.4, 0, 8.6 }, { 1.0, 2.2, 1.4 }, Gold, FRotator(8.f, 0, 0));
		Shape(Seat, Cube, { 3.0, 0, 4.4 }, { 0.4, 0.5, 4.2 }, Cream);
		Shape(Seat, Cylinder, { 2.5, 0, 6.4 }, { 2.6, 2.6, 0.3 }, Black, FRotator(65.f, 0, 0));
		for (const double Y : { -2.3, 2.3 }) for (const double X : { -2.4, 2.4 }) Shape(Seat, Cone, { X, Y, 1.0 }, { 1.3, 1.3, 1.9 }, Iron);
	}
	// next to the real nozzles lit cones look like plastic: there the flames are only light (Shine)
	if (!bModel) for (const FVector& N : Nozzles) Flames.Add(Shape(Seat, Cone, N - FVector(0, 0, 1.2), { 1.0, 1.0, 3.0 }, Hot, FRotator(180.f, 0, 0)));
	for (int32 i = 0; i < FFlyingSeat::Spindles; ++i)
	{
		const FVector B = FFlyingSeat::SpindleBody(i), At(B.X, B.Y, -B.Z);
		USceneComponent* N = Node(Seat);
		N->SetRelativeLocation(At * 100.0);      // the seat is scaled as a whole
		N->SetRelativeRotation(FRotator(0, FMath::RadiansToDegrees(FMath::Atan2(At.Y, At.X)), 0));      // the motor points outwards
		if (!Model(N, TEXT("SM_CampSpindle")))
		{
			Shape(N, Cylinder, { 0, 0, 0 }, { 0.8, 0.8, 5.4 }, White);
			Shape(N, Cylinder, { 0, 0, -2.6 }, { 1.5, 1.5, 0.6 }, Yellow);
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
		N->SetRelativeScale3D(FVector(2.2));
		N->SetVisibility(false, true);
		Tins.Add(N);
	}
	if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortFx.M_FortFx"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		UMaterialInstanceDynamic* Look = UMaterialInstanceDynamic::Create(Mat, this);
		Look->SetScalarParameterValue(TEXT("Fire"), 5.f);
		Lights = NewObject<UFortSprites>(this);
		Lights->SetMobility(EComponentMobility::Movable);
		Lights->SetupAttachment(Root);
		Lights->SetWorldLocation(ACessnaPawn::NedToUe(Map[ECampPlace::Island]));      // near enough for numbers of 32 bits
		Lights->Material = Look;
		Lights->RegisterComponent();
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
	bLeverMoves = !Model(Lever, TEXT("SM_CampLever"));      // the model is one piece with its sign
	if (bLeverMoves)
	{
		Shape(Lever, Cube, { 0, 0, 0.15 }, { 0.6, 0.6, 0.3 }, Yellow);
		Shape(Lever, Cylinder, { 0, 0, 0.8 }, { 0.09, 0.09, 1.2 }, Red);
		Shape(Lever, Cylinder, { 0, 0, 1.4 }, { 0.2, 0.2, 0.2 }, Red);
	}
	Show(FFlyingSeat());
}

AActor* ACampaignProps::CloseUp(const FVector& From, const FVector& To)
{
	if (!Seat) return nullptr;
	if (!Camera)
	{
		Camera = GetWorld()->SpawnActor<ACameraActor>();
		if (!Camera) return nullptr;
		Camera->GetRootComponent()->SetMobility(EComponentMobility::Movable);
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		Camera->AttachToComponent(Seat, FAttachmentTransformRules::KeepRelativeTransform);
	}
	Camera->SetActorRelativeLocation(From * 100.0);
	Camera->SetActorRelativeRotation((To - From).Rotation());
	return Camera;
}

void ACampaignProps::Press(ECampPlace Which)
{
	if (Which == ECampPlace::SiloButton && Button) Button->SetWorldLocation(ButtonAt - FVector(0, 12.0, 0));
	if (Which == ECampPlace::SubLever && Lever && bLeverMoves) Lever->SetRelativeRotation(FRotator(-50.f, -90.f, 0));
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

void ACampaignProps::Shine(const FFlyingSeat& S, const FVector& Eye)
{
	if (!Lights || (!S.bActive && !bShone)) return;
	TArray<FFortSprite> Out;
	if (!S.bActive) for (TArray<FPast>& T : Trails) T.Reset();
	else
	{
		const FVector Base = Lights->GetComponentLocation();
		const FTransform Body = Seat->GetComponentTransform();
		const float Now = float(GetWorld()->GetTimeSeconds());
		constexpr float Spot = -2.f, Glare = -3.f;      // the shapes of cell 28, as in FootFx.cpp
		auto Light = [&](const FVector& At, float HalfM, const FLinearColor& C, float Heat, float Shape) -> FFortSprite&
		{
			FFortSprite& L = Out.AddDefaulted_GetRef();
			L.Pos = FVector3f(At - Base);
			L.Half = HalfM * 100.f;
			L.Cell = L.NextCell = 28.f;
			L.Tint = FLinearColor(C.R, C.G, C.B, 1.f);
			L.Heat = Heat;
			L.Glow = Shape;
			L.Soft = 60.f;
			return L;
		};
		// never thinner than about a pixel, however far away it is
		auto Line = [&](const FVector& A, const FVector& B, float HalfM, const FLinearColor& C, float Heat)
		{
			const FVector Way = (B - A) * 0.5, Mid = A + Way;
			const float Half = FMath::Max(HalfM, float(FVector::Dist(Mid, Eye)) * 0.01f * 0.0013f);
			Light(Mid, Half, C, Heat, Spot).Axis = FVector3f(Way * 1.3);
		};
		auto At = [&](double X, double Y, double Z) { return Body.TransformPosition(FVector(X, Y, Z) * 100.0); };      // m, of the seat of 9.40 m
		const bool bFlies = S.Left() > 0;
		if (bFlies)
		{
			// the outline of the armchair
			const FLinearColor Warm(1.f, 0.66f, 0.26f);
			for (int32 I = 0; I + 1 < Edges.Num(); I += 2) Line(Body.TransformPosition(Edges[I] * 100.0), Body.TransformPosition(Edges[I + 1] * 100.0), 0.9f, Warm, 1.5f);
			// engines
			for (int32 I = 0; I < Nozzles.Num(); ++I)
			{
				const FVector& N = Nozzles[I];
				const float Beat = 1.f + 0.13f * FMath::Sin(Now * 31.f + 1.7f * I);
				Light(At(N.X, N.Y, -0.6), 9.f * Beat, FLinearColor(1.f, 0.42f, 0.10f), 0.8f, Glare);
				Light(At(N.X, N.Y, -0.15), 3.4f * Beat, FLinearColor(1.f, 0.80f, 0.45f), 3.f, Spot);      // fills the mouth of the nozzle, where the flame is thin
				Line(At(N.X, N.Y, 0.4), At(N.X, N.Y, -4.4 * Beat), 2.2f, FLinearColor(1.f, 0.62f, 0.25f), 2.6f);
			}
			// blinking lamps, red and white in turn
			const bool bRed = FMath::Fmod(Now, 1.f) < 0.5f;
			const float Blink = FMath::Square(FMath::Max(FMath::Sin(Now * 2.f * UE_PI * 2.f - UE_HALF_PI) * 0.5f + 0.5f, 0.f));
			const FLinearColor Lamp = bRed ? FLinearColor(1.f, 0.05f, 0.03f) : FLinearColor(0.9f, 0.95f, 1.f);
			for (int32 I = bRed ? 0 : 1; I < Lamps.Num(); I += 2)
			{
				const FVector C = Body.TransformPosition(Lamps[I] * 100.0);
				const float Far = float(FVector::Dist(C, Eye)) * 0.01f;
				Light(C, FMath::Max(5.f, Far * 0.012f), Lamp, 1.5f * Blink, Glare);
				Light(C, FMath::Max(1.f, Far * 0.003f), Lamp, 4.f * Blink, Spot);
			}
			// it is about to throw
			if (S.Warning > 0.f) Light(At(0.4, 0, 5.0), 14.f * S.Warning, FLinearColor(1.f, 0.10f, 0.04f), 1.2f * S.Warning * (0.7f + 0.3f * FMath::Sin(Now * 40.f)), Glare);
		}
		else Light(At(0, 0, 4.4), 24.f + 3.f * FMath::Sin(Now * 23.f), FLinearColor(1.f, 0.30f, 0.06f), 1.3f, Glare);      // falling: only the fire

		// a trail for every spindle: blue while it is whole, red when it has nearly had enough, and none once it is broken
		constexpr float Lasts = 1.7f, Every = 0.09f;
		for (int32 I = 0; I < FFlyingSeat::Spindles; ++I)
		{
			TArray<FPast>& T = Trails[I];
			const FVector Here = ACessnaPawn::NedToUe(S.SpindlePos(I));
			if (S.Health[I] <= 0.f || (T.Num() && FVector::DistSquared(T.Last().At, Here) > FMath::Square(10000.0))) T.Reset();
			if (S.Health[I] <= 0.f) continue;
			if (!T.Num() || Now - T.Last().Time >= Every) T.Add({ Here, Now });
			while (T.Num() && Now - T[0].Time > Lasts) T.RemoveAt(0);
			const FLinearColor C = FMath::Lerp(FLinearColor(1.f, 0.10f, 0.03f), FLinearColor(0.16f, 0.62f, 1.f), S.Health[I] / FFlyingSeat::SpindleHealth);
			Light(Here, 5.5f, C, 1.3f, Glare);
			const FVector B = FFlyingSeat::SpindleBody(I);
			Line(At(B.X, B.Y, -B.Z - 2.3), At(B.X, B.Y, -B.Z + 1.9), 1.2f, C, 1.5f);
			// each piece reaches over the next one, so that the soft ends add up to an even line
			for (int32 K = 0; K < T.Num(); ++K)
			{
				const FVector End = K + 2 < T.Num() ? T[K + 2].At : Here;
				if (FVector::DistSquared(End, T[K].At) < 100.0) continue;
				const float Left = 1.f - (Now - T[K].Time) / Lasts;
				Line(T[K].At, End, 0.7f + 0.9f * Left, C, 2.2f * Left);
			}
		}
		for (const FFlyingSeat::FTin& Tin : S.Tins) Light(ACessnaPawn::NedToUe(Tin.Pos), 6.f, FLinearColor(0.5f, 1.f, 0.25f), 0.8f, Glare);
	}
	bShone = Out.Num() > 0;
	Lights->Show(MoveTemp(Out));
}

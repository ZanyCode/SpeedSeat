#include "FootFight.h"

#include "CessnaPawn.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "FlightObstacles.h"
#include "FootState.h"
#include "FortLevel.h"
#include "FortLife.h"
#include "FortLifeRun.h"
#include "FortSound.h"
#include "FortState.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "UnrealClient.h"

namespace
{
	FFlVec Local(const FVector& W) { return { (W.X - UFortState::Centre.X) * 0.01, (W.Y - UFortState::Centre.Y) * 0.01 }; }
	FVector World(const FFlVec& P, double ZCm) { return FVector(UFortState::Centre.X + P.X * 100.0, UFortState::Centre.Y + P.Y * 100.0, ZCm); }
}

UFootFight* UFootFight::Get(const UObject* Ctx)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Ctx, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFootFight>() : nullptr;
}

void UFootFight::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	const TCHAR* Cmd = FCommandLine::Get();
	bPilot = FParse::Param(Cmd, TEXT("footpilot"));
	bLand = FParse::Param(Cmd, TEXT("landcheck"));
	bAtOnce = !bLand && (bPilot || FParse::Param(Cmd, TEXT("footfight")));
	FParse::Value(Cmd, TEXT("footpics="), PicDir);
	FParse::Value(Cmd, TEXT("footevery="), PicEvery);
	FParse::Value(Cmd, TEXT("footfor="), PicFor);
	if (UFortState* S = UFortState::Get(&W)) S->OnRearm.AddWeakLambda(this, [this]() { Rules.Leave(); Rules.Reset(); });
	AfterTick = FWorldDelegates::OnWorldPostActorTick.AddWeakLambda(this, [this](UWorld* X, ELevelTick, float Dt) { if (X == GetWorld() && Holder && !X->IsPaused()) ShowHands(Dt); });
}

void UFootFight::Deinitialize()
{
	FWorldDelegates::OnWorldPostActorTick.Remove(AfterTick);
	Super::Deinitialize();
}

void UFootFight::Connect()
{
	Ground = MakeShared<FFlGround>();
	FFortLifeSim Plan;
	if (AFortLife::ReadPlan(Plan) && AFortLife::ReadGround(*Ground))
		for (const FFlSpot& H : Plan.Crowd.Homes)
		{
			// a step out of the door
			const FFlVec P = H.P + FFlVec(FMath::Cos(H.Yaw), FMath::Sin(H.Yaw)) * 0.8;
			Rules.World.Doors.Add(World(P, UFortState::Centre.Z + Ground->HeightAt(P.X, P.Y) * 100.0));
		}
	// the edges of the runway are one blocked cell wide on the map of the ground; the garrison does not walk there, but in the fight it has to
	for (int32 C = Ground->Ny; C < Ground->Nx * Ground->Ny - Ground->Ny; ++C)
	{
		const int32 X = Ground->X0 + C / Ground->Ny;
		if (X < -922 || X > -884 || Ground->Kind[C] != FFlGround::Blocked || Ground->Kind[C - Ground->Ny] == FFlGround::Blocked || Ground->Kind[C + Ground->Ny] == FFlGround::Blocked) continue;
		Ground->Kind[C] = FFlGround::Free;
		Ground->Height[C] = int16((Ground->Height[C - Ground->Ny] + Ground->Height[C + Ground->Ny]) / 2);
	}
	Rules.World.Trace = [this](const FVector& A, const FVector& B, FVector& At, FVector& N, FName& What) { return Trace(A, B, At, N, What); };
	Rules.World.Stand = [this](FVector& P) { return Stand(P); };
	Rules.World.Way = [this](const FVector& A, const FVector& B, TArray<FVector>& Out) { return Way(A, B, Out); };
	UE_LOG(LogTemp, Display, TEXT("FootFight: %d doors, ground %d x %d m"), Rules.World.Doors.Num(), Ground->Nx, Ground->Ny);
}

bool UFootFight::Trace(const FVector& A, const FVector& B, FVector& At, FVector& Normal, FName& What) const
{
	FHitResult H;
	const FCollisionQueryParams Q(SCENE_QUERY_STAT(FootFight), false, UGameplayStatics::GetPlayerPawn(this, 0));
	const bool bHit = GetWorld()->LineTraceSingleByObjectType(H, A, B, FFlightObstacles::Solid(), Q);
	const FVector End = bHit ? H.ImpactPoint : B;
	if (A.Z > 0.0 && End.Z < 0.0)
	{
		At = FMath::Lerp(A, End, A.Z / (A.Z - End.Z));
		Normal = FVector(0, 0, 1);
		What = TEXT("water");
		return true;
	}
	if (!bHit) return false;
	At = H.ImpactPoint;
	Normal = H.ImpactNormal;
	// by the name of what was hit: the level has no physical materials
	const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(H.GetComponent());
	const FString Name = C && C->GetStaticMesh() ? C->GetStaticMesh()->GetName().ToLower() : H.GetActor() ? H.GetActor()->GetName().ToLower() : FString();
	auto Has = [&Name](std::initializer_list<const TCHAR*> Words) { for (const TCHAR* W : Words) if (Name.Contains(W)) return true; return false; };
	if (Has({ TEXT("terrain"), TEXT("land"), TEXT("ground"), TEXT("bag"), TEXT("sand") })) What = Normal.Z < 0.7 && !Has({ TEXT("bag") }) ? TEXT("stone") : TEXT("sand");
	else if (Has({ TEXT("crate"), TEXT("pallet"), TEXT("wood"), TEXT("hut"), TEXT("bench"), TEXT("table"), TEXT("box"), TEXT("pole"), TEXT("log") })) What = TEXT("wood");
	else if (Has({ TEXT("barrel"), TEXT("drum"), TEXT("lorry"), TEXT("car"), TEXT("container"), TEXT("launcher"), TEXT("jerry"), TEXT("fence"), TEXT("gate"), TEXT("tank"), TEXT("hangar"), TEXT("mast"), TEXT("radar"), TEXT("plane") })) What = TEXT("metal");
	else What = TEXT("stone");
	return true;
}

bool UFootFight::Stand(FVector& P) const
{
	if (!Ground) return true;
	const FFlVec L = Local(P);
	const int32 C = Ground->Cell(L.X, L.Y);
	if (C < 0 || Ground->Kind[C] == FFlGround::Blocked) return false;
	P.Z = UFortState::Centre.Z + Ground->HeightAt(L.X, L.Y) * 100.0;
	return P.Z > 20.0;
}

bool UFootFight::Way(const FVector& A, const FVector& B, TArray<FVector>& Out) const
{
	// one search in a frame; whoever gets none asks again
	if (!Ground || WayFrame == GFrameCounter) return false;
	WayFrame = GFrameCounter;
	std::vector<FFlVec> W;
	if (!Ground->FindWay(Local(A), Local(B), W, true) || W.empty()) return false;
	for (const FFlVec& P : W) Out.Add(World(P, UFortState::Centre.Z + Ground->HeightAt(P.X, P.Y) * 100.0));
	return true;
}

bool UFootFight::Wanted(const ACessnaPawn& P) const
{
	const UFortState* S = UFortState::Get(this);
	return S && S->bHostile && P.IsWalker() && !P.Model.bCrashed && FVector::DistSquared2D(P.GetActorLocation(), UFortState::Centre) < FMath::Square(150000.0);
}

FFootInput UFootFight::Read(ACessnaPawn& P, float Dt)
{
	FFootInput In;
	In.Feet = P.GetActorLocation() - FVector(0, 0, FWalkModel::BodyCentre * 100.f);
	if (bHaveFeet && Dt > 1e-4f)
	{
		const FVector V = (In.Feet - LastFeet) / Dt;
		if (V.SizeSquared() < FMath::Square(3000.0)) Vel = FMath::VInterpTo(Vel, V, Dt, 12.f);
	}
	LastFeet = In.Feet;
	bHaveFeet = true;
	In.Vel = Vel;
	FRotator R;
	P.WalkEye(In.Eye, R);
	In.Look = R.Vector();
	const APlayerController* Pc = Cast<APlayerController>(P.GetController());
	if (!Pc || P.IsMenuOpen()) return In;
	In.bFire = Pc->IsInputKeyDown(EKeys::LeftMouseButton);
	In.bFirePressed = Pc->WasInputKeyJustPressed(EKeys::LeftMouseButton);
	In.bAim = Pc->IsInputKeyDown(EKeys::RightMouseButton);
	In.bThrow = P.Input.WasPressed("flaps_down");
	In.bReload = P.Input.WasPressed("reset");
	In.Switch = (Pc->WasInputKeyJustPressed(EKeys::MouseScrollUp) ? 1 : 0) - (Pc->WasInputKeyJustPressed(EKeys::MouseScrollDown) ? 1 : 0);
	In.Choose = Pc->WasInputKeyJustPressed(EKeys::One) ? 0 : Pc->WasInputKeyJustPressed(EKeys::Two) ? 1 : -1;
	In.bRunning = P.Input.IsHeld("throttle_up") && Vel.Size2D() > 350.0;
	return In;
}

void UFootFight::Tick(float Dt)
{
	Super::Tick(Dt);
	UFootState* St = UFootState::Get(this);
	ACessnaPawn* P = Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (!St || !P) return;
	if (!PicDir.IsEmpty()) Pictures(Dt);
	UFortLevel* L = UFortLevel::Get(this);
	const bool bLevel = L && L->IsReady() && L->Level();
	Dt = FMath::Min(Dt, 0.1f);
	if (bAtOnce && P->IsWalker())
	{
		// straight to the camp, for tests; the level comes when somebody is near
		Prepare();
		if (UFortState* F = UFortState::Get(this)) F->bHostile = true;
		FVector Feet = World({ -480, 60 }, 0.0);
		for (int32 K = 0; K < 64 && !Stand(Feet); ++K) Feet = World({ -480.0 + (K % 8) * 6.0, 60.0 + (K / 8) * 6.0 }, 0.0);
		P->StandAt(ACessnaPawn::UeToNed(Feet), 0.f);
		if (!bLevel || (PilotTime += Dt) < 4.f) return;
		bAtOnce = false;
	}
	const double T0 = FPlatformTime::Seconds();
	const bool bWant = bLevel && Wanted(*P);
	if (!bWant)
	{
		if (Rules.Phase != EFootPhase::Won) Rules.Leave();
		bHaveFeet = false;
		// loading takes a tenth of a second: while the aircraft stands, before he gets out
		const UFortState* F = UFortState::Get(this);
		if (!bReady && bLevel && F && F->bHostile && !P->IsWalker() && P->CanGetOut()) Prepare();
		if (!bReady) return;
	}
	else if (Rules.Phase == EFootPhase::Off)
	{
		Prepare();
		WakeNed = P->Model.PosNed + FVector(0, 0, FWalkModel::BodyCentre);
		WakeHeading = P->Model.Walk.HeadingDeg;
		Rules.Start(FPlatformTime::Cycles());
		OnFor = 0.f;
		Say(TEXT("Sie haben dich gesehen!"), TEXT("Such dir Deckung und mach deine Knatterbüchse bereit"), 2.8f);
	}
	FFootInput In;
	if (bWant)
	{
		In = Read(*P, Dt);
		if (bPilot) Pilot(*P, Dt, In);
		OnFor += Dt;
	}
	Rules.Step(Dt, FMath::Min(float(FApp::GetDeltaTime()), 0.1f), In);
	Tell(*P);
	const float Slow = Rules.TimeScale();
	if (Slow < 1.f || bSlow) UGameplayStatics::SetGlobalTimeDilation(this, Slow);
	bSlow = Slow < 1.f;
	DownFor = IsDown() ? DownFor + Dt : 0.f;
	St->Player = Rules.Player;
	St->Enemies = Rules.Enemies;
	St->Shots = Rules.Shots;
	St->Wave = Rules.Wave;
	St->SetPhase(Rules.Phase);
	ShowPeople(Dt);
	const double Ms = (FPlatformTime::Seconds() - T0) * 1000.0;
	Cost += Ms;
	CostMost = FMath::Max(CostMost, Ms);
	++CostN;
	if (bPilot)
	{
		FrameMs += FApp::GetDeltaTime() * 1000.0;
		GpuMs += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
	}
	if (bPilot && (LogIn += Dt) > 5.f)
	{
		UE_LOG(LogTemp, Display, TEXT("FootCost: %s, %d soldiers, frame %.2f ms, graphics card %.2f ms, %d frames"), Holder && Holder->IsHidden() ? TEXT("hidden") : TEXT("shown"), Rules.Enemies.Num(), FrameMs / CostN, GpuMs / CostN, CostN);
		FrameMs = GpuMs = 0.0;
		// -footcost: every other time without soldiers and hands, to see what they cost
		if (Holder && FParse::Param(FCommandLine::Get(), TEXT("footcost"))) Holder->SetActorHiddenInGame(!Holder->IsHidden());
		LogIn = 0.f;
		UE_LOG(LogTemp, Display, TEXT("FootFight: phase %d, wave %d, %d up, %d out of %d, health %.2f, %d points, %.3f ms (longest %.3f), at %s m"), int32(Rules.Phase), Rules.Wave, Rules.Up(), Rules.Player.Out, Rules.Player.OutToWin,
			Rules.Player.Health, Rules.Player.Points, Cost / CostN, CostMost, *((In.Feet - UFortState::Centre) * 0.01).ToCompactString());
		Cost = CostMost = 0.0;
		CostN = 0;
	}
}

// ------------------------------------------------------------------ the view ---

void UFootFight::Look(float& Mx, float& My)
{
	if (!IsOn()) { KickPitch = KickYaw = Drop = 0.f; return; }
	const FFootPlayer& P = Rules.Player;
	const float Less = FMath::Lerp(1.f, 0.62f, P.Aim) * (P.bOnEnemy ? 0.72f : 1.f);
	Mx *= Less;
	My *= Less;
	Sway = FMath::Clamp(Sway + Mx * 0.35f, -4.f, 4.f);
	SwayY = FMath::Clamp(SwayY + My * 0.35f, -4.f, 4.f);
	if (IsDown()) Mx = My = 0.f;
	// the kick arrives within two or three frames, then a third of it stays: pull down a little in long bursts
	const float Dt = FMath::Min(GetWorld()->GetDeltaSeconds(), 0.05f), Take = 1.f - FMath::Exp(-Dt * 28.f);
	const float Up = KickPitch * Take, Turn = KickYaw * Take;
	KickPitch -= Up;
	KickYaw -= Turn;
	Drop += Up * 0.68f;
	const float Down = Drop * (1.f - FMath::Exp(-Dt * 7.f));
	Drop -= Down;
	My += (Up - Down) * 0.5f;      // the pawn turns 2 degrees for each unit
	Mx += Turn * 0.5f;
}

float UFootFight::Fov(float Normal) const { return IsOn() ? Normal * FMath::Lerp(1.f, 0.72f, FMath::SmoothStep(0.f, 1.f, Rules.Player.Aim)) : Normal; }

FRotator UFootFight::Shake() const
{
	// only round the line of sight, so that the crosshair stays true
	return FRotator(0, 0, IsDown() ? FMath::Min(DownFor * 90.f, 62.f) : ShakeSize * FMath::Exp(-ShakeAge * 7.f) * FMath::Sin(ShakeAge * 48.f));
}

// ------------------------------------------------------------------ a player of its own ---

void UFootFight::Pilot(ACessnaPawn& P, float Dt, FFootInput& In)
{
	PilotTime += Dt;
	if (Rules.Phase == EFootPhase::Won || PilotTime > 420.f)
	{
		P.PilotWalk = FVector2D::ZeroVector;
		if (bLand) return;      // LandCheck.cpp goes on
		if ((PilotEnd += Dt) < 6.f) return;
		UE_LOG(LogTemp, Display, TEXT("FootPilot: %s after %.0f s, %d of %d out, %d points"), Rules.Phase == EFootPhase::Won ? TEXT("won") : TEXT("NOT finished"), PilotTime, Rules.Player.Out, Rules.Player.OutToWin, Rules.Player.Points);
		if (GEngine) GEngine->Exec(GetWorld(), TEXT("quit"));
		PilotEnd = -1e9f;
		return;
	}
	// the nearest one that can be seen, else the nearest
	const FFootEnemy* Best = nullptr;
	double Least = 1e18;
	bool bSees = false;
	for (const FFootEnemy& E : Rules.Enemies)
	{
		if (!E.IsUp()) continue;
		const bool bFree = Rules.World.IsFree(In.Eye, E.Head);
		const double D = FVector::Dist(E.Pos, In.Feet) + (bFree ? 0.0 : 20000.0);
		if (D < Least) { Least = D; Best = &E; bSees = bFree; }
	}
	P.PilotWalk = FVector2D::ZeroVector;
	if (!Best) return;
	if (bLand && Wakes == 0)
	{
		// first to be knocked out: out into the open and no shot
		if (Rules.Phase == EFootPhase::Fight && PilotTime < 25.f) P.PilotWalk = FVector2D(1.f, 0.f);
		return;
	}
	const FVector To = (bSees ? Best->Head * 0.4 + Best->Chest * 0.6 : Best->Chest) - In.Eye;
	const FRotator Want = To.Rotation(), Has = In.Look.Rotation();
	const float Max = 260.f * Dt, Off = FRotator::NormalizeAxis(Want.Yaw - Has.Yaw);
	P.TurnWalk(FMath::Clamp(Off, -Max, Max), FMath::Clamp(float(FRotator::NormalizeAxis(Want.Pitch - Has.Pitch)), -Max, Max));
	const bool bOn = bSees && FMath::Abs(Off) < 2.5f;
	In.bFire = bOn && FMath::Fmod(PilotTime, 0.9f) < 0.6f;
	In.bAim = bOn && To.Size() > 1500.0;
	In.bThrow = bSees && Rules.Player.Coconuts > 0 && To.Size() > 900.0 && To.Size() < 2200.0 && FMath::Fmod(PilotTime, 7.f) < Dt;
	In.Choose = To.Size() < 800.0 ? 1 : 0;
	// runs against something: round it
	if (bSees || In.Vel.SizeSquared2D() > 10000.0) PilotStuck = FMath::Max(PilotStuck - Dt, 0.f);
	else if ((PilotStuck += Dt) > 2.5f) PilotStuck = 2.5f;
	if (!bSees && PilotStuck > 0.6f) { P.PilotWalk = FVector2D(-0.3f, FMath::Fmod(PilotTime, 16.f) < 8.f ? 1.f : -1.f); return; }
	P.PilotWalk = FVector2D(!bSees || To.Size() > 2500.0 ? 1.f : To.Size() < 700.0 ? -1.f : 0.f, bSees ? (FMath::Sin(PilotTime * 0.9f) > 0.f ? 1.f : -1.f) : 0.f);
}

void UFootFight::Pictures(float Dt)
{
	PicTime += Dt;
	if (PicTime > PicFor) { if (GEngine) GEngine->Exec(GetWorld(), TEXT("quit")); PicDir.Reset(); return; }
	if (PicTime < PicN * PicEvery) return;
	FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::Combine(PicDir, FString::Printf(TEXT("%03d.png"), PicN))), true, false);
	++PicN;
}

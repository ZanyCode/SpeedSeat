#include "PlayBot.h"

#include "CampaignDirector.h"
#include "CessnaPawn.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "FootFight.h"
#include "FootRules.h"
#include "FootState.h"
#include "FortCombat.h"
#include "FortLevel.h"
#include "FortPilot.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace PlayBotHelp
{
	float Wrap(float D) { return FRotator::NormalizeAxis(D); }
	float Course(const FVector& D) { return FMath::RadiansToDegrees(float(FMath::Atan2(D.Y, D.X))); }
	FVector Along(float Deg) { const float R = FMath::DegreesToRadians(Deg); return FVector(FMath::Cos(R), FMath::Sin(R), 0); }
}
using namespace PlayBotHelp;

TUniquePtr<FPlayBot> FPlayBot::Create()
{
	FString File;
	if (!FParse::Value(FCommandLine::Get(), TEXT("playbot="), File)) return nullptr;
	TUniquePtr<FPlayBot> B = MakeUnique<FPlayBot>();
	if (!FFileHelper::LoadFileToStringArray(B->Lines, *File)) { UE_LOG(LogTemp, Error, TEXT("Bot: no script %s"), *File); return nullptr; }
	FParse::Value(FCommandLine::Get(), TEXT("playbotout="), B->Dir);
	if (!B->Dir.IsEmpty()) B->Dir = FPaths::ConvertRelativePathToFull(B->Dir);
	return B;
}

FPlayBot::~FPlayBot()
{
	if (UFootState* F = Foot.Get()) F->OnEvent.Remove(FootEvents);
}

// ------------------------------------------------------------------ keys and mouse ---

void FPlayBot::Hold(const FKey& K, bool b)
{
	const bool bHas = Down.Contains(K);
	// the window may have lost the focus meanwhile, then the game lets go of all keys
	if (b && bHas && (GFrameCounter % 10 || Pc->IsInputKeyDown(K))) return;
	if (!b && !bHas) return;
	Pc->InputKey(FInputKeyEventArgs::CreateSimulated(K, b ? IE_Pressed : IE_Released, b ? 1.f : 0.f));
	if (b) Down.Add(K); else Down.Remove(K);
}

void FPlayBot::Tap(const FKey& K, float Seconds)
{
	if (Taps.Contains(K)) return;
	Hold(K, true);
	Taps.Add(K, Seconds);
}

void FPlayBot::AllUp()
{
	for (const FKey& K : Down.Array()) if (!Taps.Contains(K)) Hold(K, false);
}

void FPlayBot::Turn(float Yaw, float Pitch)
{
	// 2 degrees for each unit, a unit is 0.07 x field of view / 90 counts of the mouse
	const float Counts = 1.f / (2.f * 0.07f * 0.88f);
	if (FMath::Abs(Yaw) > 0.01f) Pc->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::MouseX, IE_Axis, Yaw * Counts, 1));
	if (FMath::Abs(Pitch) > 0.01f) Pc->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::MouseY, IE_Axis, Pitch * Counts, 1));
}

void FPlayBot::Follow(float Want, float Has, const FKey& Less, const FKey& More, float Slack)
{
	Hold(More, Want > Has + Slack && Want > 0.03f);
	Hold(Less, Want < Has - Slack && Want < -0.03f);
}

// ------------------------------------------------------------------ script ---

void FPlayBot::Say(const FString& S) const { UE_LOG(LogTemp, Display, TEXT("Bot: %.2f %s"), Clock, *S); }

FString FPlayBot::Where() const
{
	const FVector Isle = FCampMap::Islands()[ECampPlace::Island];
	const FVector& P = Me->Model.PosNed;
	float R, Pi, H;
	Me->Model.GetEulerDeg(R, Pi, H);
	return FString::Printf(TEXT("%s at %.1f %.1f up %.1f (island %.0f %.0f) agl %.1f speed %.1f ias %.0f roll %.0f pitch %.0f heading %.0f"), CraftInfo(Me->Craft()).Key, P.X, P.Y, -P.Z, P.X - Isle.X, P.Y - Isle.Y, Me->AltitudeAglM,
		Me->Model.VelWorld().Size(), Me->Model.IasMs, R, Pi, Me->IsWalker() ? Me->Model.Walk.HeadingDeg : H);
}

void FPlayBot::Picture(const FString& Name)
{
	PicAt = Clock;
	if (Dir.IsEmpty()) return;
	FScreenshotRequest::RequestScreenshot(FPaths::Combine(Dir, Name + TEXT(".png")), true, false);
	Say(FString::Printf(TEXT("picture %s; %s"), *Name, *Where()));
}

void FPlayBot::Next()
{
	AllUp();
	bDone = false;
	For = 0.f;
	NoWay = 0;
	Way.Reset();
	WayTo = FVector(1e9);
	while (++At < Lines.Num())
	{
		FString L = Lines[At].TrimStartAndEnd();
		if (L.IsEmpty() || L.StartsWith(TEXT("#"))) continue;
		Arg.Reset();
		L.ParseIntoArrayWS(Arg);
		Cmd = Arg[0];
		Arg.RemoveAt(0);
		Say(FString::Printf(TEXT("> %s; %s"), *L, *Where()));
		return;
	}
	Cmd = TEXT("quit");
}

void FPlayBot::Run()
{
	auto Num = [this](int32 I, float Def) { return Arg.IsValidIndex(I) ? FCString::Atof(*Arg[I]) : Def; };
	auto Rest = [this]() { return FString::Join(Arg, TEXT(" ")); };
	UCampaignDirector* D = UCampaignDirector::Get(Me);
	const bool bFirst = For == 0.f;
	For += Dt;
	if (Cmd == TEXT("wait")) bDone = For >= Num(0, 1.f);
	else if (Cmd == TEXT("note")) bDone = true;
	else if (Cmd == TEXT("key"))
	{
		if (bFirst) Tap(FKey(*Arg[0]), Num(1, 0.08f));
		bDone = For > Num(1, 0.08f) + 0.1f;
	}
	else if (Cmd == TEXT("hold") || Cmd == TEXT("release"))
	{
		const FKey K(*Arg[0]);
		if (Cmd == TEXT("release")) { Down.Add(K); Hold(K, false); }
		else { Hold(K, true); Taps.Add(K, 1e9f); }      // survives the next commands
		if (Cmd == TEXT("release")) Taps.Remove(K);
		bDone = true;
	}
	else if (Cmd == TEXT("mouse"))
	{
		const float S = FMath::Max(Num(2, 0.3f), Dt);
		Turn(Num(0, 0.f) * Dt / S, Num(1, 0.f) * Dt / S);
		bDone = For >= S;
	}
	else if (Cmd == TEXT("shot")) { if (bFirst) Picture(Arg[0]); bDone = For > 0.3f; }
	else if (Cmd == TEXT("every")) { Every = Num(0, 0.f); ShotIn = 0.f; bDone = true; }
	else if (Cmd == TEXT("cmd")) { Pc->ConsoleCommand(Rest()); bDone = true; }
	else if (Cmd == TEXT("reset")) { Me->ResetToRunway(); bDone = true; }
	else if (Cmd == TEXT("craft"))
	{
		if (const FCraftInfo* C = FindCraft(Arg[0])) { Me->SetCraft(C->Craft, false); Me->ResetToRunway(); if (Arg.Num() > 1) Me->ResetAirborne(Num(1, 400.f), Num(2, 100.f)); }
		bDone = true;
	}
	else if (Cmd == TEXT("place"))      // place <n> <e> <up> <heading> [air]: for tests of a spot
	{
		Me->PlaceForCampaign(Me->Craft(), FVector(Num(0, 0), Num(1, 0), -Num(2, 0)), Num(3, 0), Arg.Num() > 4);
		bDone = true;
	}
	else if (Cmd == TEXT("mission"))
	{
		for (FCampaign::FResult& R : D->Game.Results) R.Cans |= 1;
		int32 Which = -1;
		for (int32 i = 0; i < CampMissions().Num(); ++i) if (Arg[0] == CampMissions()[i].Key) Which = i;
		if (Me->IsMenuOpen()) Me->SetMenuOpen(false);
		if (D->IsOn()) D->Leave();
		if (Which >= 0) D->Begin(Which);
		LastPhase.Reset();
		bDone = true;
	}
	else if (Cmd == TEXT("play") || Cmd == TEXT("until"))
	{
		const bool bUntil = Cmd == TEXT("until");
		const float Limit = Num(bUntil ? 1 : 0, 600.f);
		const ECampPhase Ph = D->Game.Phase;
		if (bUntil && Ph == ECampPhase::Playing && Arg[0] == D->Game.Step().Key) bDone = true;
		else if (Ph == ECampPhase::Won || Ph == ECampPhase::Off) { AllUp(); bDone = true; Say(FString::Printf(TEXT("RESULT %s: %s, %.0f s"), Ph == ECampPhase::Won ? TEXT("won") : TEXT("campaign is off"), *D->Game.Describe(), For)); }
		else if (For > Limit || NoWay >= 8) { AllUp(); bDone = true; Say(FString::Printf(TEXT("RESULT not finished: %s after %.0f s; %s"), *D->Game.Describe(), For, *Where())); Picture(FString::Printf(TEXT("timeout_%s"), D->Game.Step().Key)); }
		else PlayMission();
	}
	else if (Cmd == TEXT("goto") || Cmd == TEXT("land"))
	{
		FWant W;
		W.To = FVector(Num(0, 0), Num(1, 0), -Num(2, 0));
		W.bLand = Cmd == TEXT("land");
		(W.bLand ? W.Heading : W.Radius) = Num(3, 10.f);
		const float Limit = Num(4, 120.f);
		const bool bThere = W.bLand ? Me->Model.bOnGround && Me->Model.VelBody.Size() < 1.0 && For > 3.f : (Me->Model.PosNed - W.To).Size2D() < W.Radius;
		if (bThere || For > Limit) { AllUp(); bDone = true; Say(FString::Printf(TEXT("RESULT %s after %.0f s; %s"), bThere ? TEXT("there") : TEXT("NOT there"), For, *Where())); }
		else Go(W);
	}
	else if (Cmd == TEXT("fight"))
	{
		const UFootFight* F = UFootFight::Get(Me);
		if (For > Num(0, 120.f) || (F && F->Game().Phase == EFootPhase::Won)) { AllUp(); bDone = true; Say(FString::Printf(TEXT("RESULT fight phase %d wave %d out %d after %.0f s"), int32(F->Game().Phase), F->Game().Wave, F->Game().Player.Out, For)); }
		else Shoot();
	}
	else if (Cmd == TEXT("attack"))
	{
		const UFortCombat* F = UFortCombat::Get(Me);
		if (For > Num(0, 200.f) || !F || F->Fight.Left() == 0) { AllUp(); bDone = true; Say(FString::Printf(TEXT("RESULT launchers left %d, hits taken %d, after %.0f s"), F ? F->Fight.Left() : -1, F ? F->Fight.Hits : 0, For)); }
		else Attack();
	}
	else if (Cmd == TEXT("trace"))      // trace <s> [<Key> <from> <to>]: every frame, and a key in between: time from the key to the reaction
	{
		if (Arg.Num() > 3) Hold(FKey(*Arg[1]), For >= Num(2, 0.f) && For < Num(3, 0.f));
		float R, Pi, H;
		Me->Model.GetEulerDeg(R, Pi, H);
		FRotator V = Pc->PlayerCameraManager ? Pc->PlayerCameraManager->GetCameraRotation() : FRotator::ZeroRotator;
		UE_LOG(LogTemp, Display, TEXT("BotTrace: %.4f dt %.4f key %d | %.3f %.3f %.3f | %.3f %.3f %.3f | %.3f | %.3f %.3f %.3f"), For, Dt, Arg.Num() > 1 && Down.Contains(FKey(*Arg[1])), R, Pi, H, Me->Model.PosNed.X, Me->Model.PosNed.Y, -Me->Model.PosNed.Z,
			Me->Model.VelWorld().Size(), V.Roll, V.Pitch, V.Yaw);
		bDone = For >= Num(0, 3.f);
	}
	else if (Cmd == TEXT("quit"))
	{
		if (bFirst) { Say(TEXT("done")); AllUp(); Pc->ConsoleCommand(TEXT("quit")); }
	}
	else { Say(FString::Printf(TEXT("ERROR unknown command %s"), *Cmd)); bDone = true; }
}

void FPlayBot::Tick(ACessnaPawn& P, float InDt)
{
	Me = &P;
	Pc = Cast<APlayerController>(P.GetController());
	Dt = InDt;
	if (!Pc || P.GetWorld()->GetTimeSeconds() < 4.0) return;
	if (!Foot.IsValid())
	{
		Foot = UFootState::Get(&P);
		if (UFootState* F = Foot.Get()) FootEvents = F->OnEvent.AddRaw(this, &FPlayBot::OnFoot);
	}
	Clock += Dt;
	for (auto It = Taps.CreateIterator(); It; ++It)
	{
		if ((It.Value() -= Dt) > 0.f) { Hold(It.Key(), true); continue; }
		const FKey K = It.Key();
		It.RemoveCurrent();
		Hold(K, false);
	}
	Watch();
	if (Every > 0.f && (ShotIn -= Dt) <= 0.f) { ShotIn = Every; Picture(FString::Printf(TEXT("p%04d"), Pics++)); }
	if (bDone) Next();
	Run();
}

// ------------------------------------------------------------------ what it notices ---

void FPlayBot::OnFoot(const FFootEvent& E)
{
	if (!Me) return;
	const UFootFight* F = UFootFight::Get(Me);
	if (E.Kind == FFootEvent::Fire) ++Shots;
	else if (E.Kind == FFootEvent::EnemyFire) ++EnemyShots;
	else if (E.Kind == FFootEvent::Hit)
	{
		++HitsDone;
		if (E.HitInfo.bOut) Say(FString::Printf(TEXT("foot: enemy %d out, part %d; shots %d hits %d"), E.HitInfo.Enemy, int32(E.HitInfo.Part), Shots, HitsDone));
	}
	else if (E.Kind == FFootEvent::Hurt)
	{
		++HurtCount;
		FVector Eye;
		FRotator Look;
		Me->WalkEye(Eye, Look);
		const bool bFree = F && F->Game().World.IsFree(E.At, Eye - FVector(0, 0, 40));
		HurtHidden += !bFree;
		Say(FString::Printf(TEXT("foot: hurt %.2f from %.0f m, %s, health %.2f"), E.Amount, FVector::Dist(E.At, Eye) * 0.01, bFree ? TEXT("free view") : TEXT("SOMETHING IN BETWEEN"), F ? F->Game().Player.Health : 0.f));
	}
	else if (E.Kind == FFootEvent::Phase) Say(FString::Printf(TEXT("foot: phase %d -> %d"), int32(E.Old), int32(E.New)));
	else if (E.Kind == FFootEvent::Wave) Say(FString::Printf(TEXT("foot: wave %d; enemies shot %d times so far and hit %d times"), E.Number, EnemyShots, HurtCount));
}

void FPlayBot::Watch()
{
	UCampaignDirector* D = UCampaignDirector::Get(Me);
	const FPlayerModel& M = Me->Model;
	const bool bDark = D && (D->Dark > 0.01f || D->Move != UCampaignDirector::EMove::None);
	if (D && D->IsOn())
	{
		StepTime += Dt;
		const FString Now = FString::Printf(TEXT("%s/%s#%d"), D->Game.Current().Key, D->Game.Step().Key, int32(D->Game.Phase));
		if (Now != LastPhase)
		{
			Say(FString::Printf(TEXT("STEP %s after %.1f s of %s; %s; %s"), *Now, StepTime, *LastPhase, *D->Game.Describe(), *Where()));
			if (D->Game.Phase == ECampPhase::Failed) { Say(FString::Printf(TEXT("FAILED: %s"), *D->Game.FailText)); Picture(FString::Printf(TEXT("fail_%s_%s_%d"), D->Game.Current().Key, D->Game.Step().Key, D->Game.Tries)); }
			LastPhase = Now;
			StepTime = 0.f;
			Stucks = 0;
		}
	}
	if (M.bCrashed && !LastCrash) { Say(FString::Printf(TEXT("CRASH %s; %s"), *M.CrashReason, *Where())); }
	LastCrash = M.bCrashed;

	// jumps of the place and of the view that nobody asked for
	const FRotator View = Pc->PlayerCameraManager ? Pc->PlayerCameraManager->GetCameraRotation() : FRotator::ZeroRotator;
	const FRotator Turned = (View - PrevView).GetNormalized();
	if (bPrev && !bDark && PrevCraft == Me->Craft() && Dt > 0.001f && !Me->IsMenuOpen())
	{
		const double Step = (M.PosNed - PrevPos).Size();
		if (Step > M.VelWorld().Size() * FMath::Max(Dt, PrevDt) * 1.6 + 1.5 && Clock - PicAt > 0.5f) Say(FString::Printf(TEXT("ODD jump of %.1f m in %.0f ms; %s"), Step, Dt * 1000.f, *Where()));
		const float Jerk = FMath::Max3(FMath::Abs(Wrap(Turned.Yaw - PrevTurn.Yaw)) * FMath::Cos(FMath::DegreesToRadians(float(View.Pitch))), FMath::Abs(Wrap(Turned.Pitch - PrevTurn.Pitch)), FMath::Abs(Wrap(Turned.Roll - PrevTurn.Roll)));
		if (Jerk > 4.f && !Me->IsWalker() && !M.bCrashed) Say(FString::Printf(TEXT("ODD view jerks by %.1f degrees in %.0f ms; %s"), Jerk, Dt * 1000.f, *Where()));
	}
	if (Dt >= 0.099f && !bDark && Clock - PicAt > 0.5f) Say(FString::Printf(TEXT("SLOW frame; %s"), *Where()));
	PrevTurn = Turned;
	PrevView = View;
	PrevPos = M.PosNed;
	PrevDt = Dt;
	PrevCraft = Me->Craft();
	bPrev = true;

	// under the ground? the terrain is above the head, and it is not one of the known caves
	if ((LogIn -= Dt) > 0.f) return;
	LogIn = 1.f;
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PlayBot), false, Me);
	TArray<FHitResult> Above;
	const FVector U = ACessnaPawn::NedToUe(M.PosNed);
	Me->GetWorld()->LineTraceMultiByObjectType(Above, FVector(U.X, U.Y, 300000.0), U, FFlightObstacles::Solid(), Params);
	bool bUnder = false;
	for (const FHitResult& H : Above) bUnder |= H.GetComponent() && H.GetComponent()->GetClass()->GetName().Contains(TEXT("Landscape"));
	FString S = Where();
	if (D && D->IsOn()) S += TEXT("; ") + D->Game.Describe() + (D->Game.bMarker ? FString::Printf(TEXT(" marker %.0f m, %.0f higher"), (D->Game.Marker - M.PosNed).Size2D(), M.PosNed.Z - D->Game.Marker.Z) : FString());
	if (bUnder) S += TEXT("; UNDER the terrain");
	if (const UFootFight* F = UFootFight::Get(Me); F && F->IsOn()) S += FString::Printf(TEXT("; foot wave %d up %d out %d health %.2f ammo %d"), F->Game().Wave, F->Game().Up(), F->Game().Player.Out, F->Game().Player.Health, F->Game().Player.Rounds);
	if (const UFortCombat* F = UFortCombat::Get(Me); F && !F->Fight.IsQuiet()) S += FString::Printf(TEXT("; launchers %d rockets %d hits %d"), F->Fight.Left(), F->Fight.Rockets.Num(), F->Fight.Hits);
	if (D && D->Game.Seat.bActive) S += FString::Printf(TEXT("; seat %.0f m, left %d, lock %.1f, beans %.2f"), (D->Game.Seat.Middle() - M.PosNed).Size(), D->Game.Seat.Left(), D->Hunt.Arms.Lock, D->Game.Beans);
	Say(TEXT("at ") + S);
}

// ------------------------------------------------------------------ a mission ---

void FPlayBot::PlayMission()
{
	UCampaignDirector* D = UCampaignDirector::Get(Me);
	const FCampaign& G = D->Game;
	if (Me->IsMenuOpen()) { AllUp(); Tap(EKeys::Escape); return; }
	if (G.Phase != ECampPhase::Playing || D->Move != UCampaignDirector::EMove::None || D->Dark > 0.6f) { AllUp(); WayTo = FVector(1e9); bRound = false; UseFor = 0.f; return; }
	const FCampStep& T = G.Step();
	const FVector P = Me->Model.PosNed;
	const FVector Isle = FCampMap::Islands()[ECampPlace::Island];
	float R, Pi, Heading;
	Me->Model.GetEulerDeg(R, Pi, Heading);
	FWant W;
	W.To = G.Marker;
	W.Radius = G.MarkerRadius;
	switch (T.Goal)
	{
	case ECampGoal::Talk:
		if (Me->IsWalker() || Me->Model.IsDriven()) { AllUp(); return; }
		W.To = Isle + FVector(0, 0, -900);
		W.Radius = 100.f;
		break;
	case ECampGoal::Height: W.To = P + Along(Heading) * 3000.0; W.To.Z = P.Z - 200.0; break;
	case ECampGoal::Reach:
		if (T.MaxAgl > 0.f) { W.bHugGround = true; W.Low = T.MaxAgl * 0.55f; }
		break;
	case ECampGoal::Route: break;
	case ECampGoal::Land: W.bLand = true; W.Heading = 90.f; break;
	case ECampGoal::GetOut:
		AllUp();
		Hold(EKeys::B, true);
		if (Me->CanGetOut() && (UseFor -= Dt) <= 0.f) { Tap(EKeys::G); UseFor = 1.f; }
		return;
	case ECampGoal::GetIn:
	{
		const FPlayerModel* C = Me->ParkedVehicle();
		if (!C) { AllUp(); if ((UseFor -= Dt) < 0.f) { Say(TEXT("ERROR there is no vehicle to get into")); UseFor = 10.f; } return; }
		if (Me->CanGetIn()) { AllUp(); if ((UseFor -= Dt) <= 0.f) { Tap(EKeys::G); UseFor = 1.f; } return; }
		W.To = C->PosNed + C->Attitude.RotateVector(FVector(0, -2.2, 0));
		W.To.Z = C->PosNed.Z + 1.0;
		W.Radius = 1.6f;
		break;
	}
	case ECampGoal::Use:
	{
		const bool bIn = (P - G.Marker).Size2D() < T.Radius * 0.85 && FMath::Abs(P.Z - G.Marker.Z) < 5.5;
		if (bIn) { for (const FKey& K : { EKeys::W, EKeys::A, EKeys::S, EKeys::D, EKeys::LeftShift }) Hold(K, false); Hold(EKeys::G, true); return; }
		Hold(EKeys::G, false);
		W.Radius = T.Radius * 0.8f;
		break;
	}
	case ECampGoal::Still: AllUp(); Hold(EKeys::B, true); return;
	case ECampGoal::Photo: W.bNose = true; break;
	case ECampGoal::Launchers: Attack(); return;
	case ECampGoal::Soldiers: Shoot(); return;
	case ECampGoal::Leave:
	{
		const FVector Out = P - Isle;
		const FVector Off = Out.Size2D() > 1500.0 ? Out.GetSafeNormal2D() : Along(Heading);
		W.To = P + Off * 3000.0;
		W.To.Z = -300.0;
		if (T.Ceiling > 0.f) { W.To.Z = -(T.Ceiling * 0.55f); W.Ceiling = T.Ceiling; }
		break;
	}
	case ECampGoal::Touch: break;
	case ECampGoal::Boss: Hunt(); return;
	}
	Go(W);
}

void FPlayBot::Go(const FWant& W)
{
	if (Me->IsMenuOpen()) { AllUp(); return; }
	if (Me->IsWalker()) { Walk(W); return; }
	if (Me->IsJeep()) { Drive(W); return; }
	if (Me->IsRcCar()) { DriveCar(W); return; }
	if (Me->IsToy()) { FlyToy(W); return; }
	if (Me->IsHeli()) { FlyHeli(W); return; }
	if (W.bLand) { Land(W); return; }
	if (Me->IsJet()) FlyJet(W); else FlyCessna(W);
}

// ------------------------------------------------------------------ on foot ---

bool FPlayBot::FindWay(const FVector& From, const FVector& To, float Radius, bool bCar)
{
	// weighted A* over the places where the feet really find ground; takes real time but none of the game's
	struct FNode { FVector P; float G; FIntVector Parent; bool bClosed; };
	struct FOpen { float F; FIntVector K; };
	auto Less = [](const FOpen& A, const FOpen& B) { return A.F < B.F; };
	const float Dist = float((To - From).Size2D()), C = bCar ? 0.4f : Dist > 200.f ? 1.f : Dist > 60.f ? 0.8f : 0.5f;
	const float Step = bCar ? 0.10f : FWalkModel::StepUp - 0.05f, Ball = bCar ? 0.17f : 0.3f, Slope = bCar ? 0.9f : 1.1f;
	auto Key = [C, &From](const FVector& P) { return FIntVector(FMath::RoundToInt32((P.X - From.X) / C), FMath::RoundToInt32((P.Y - From.Y) / C), FMath::RoundToInt32(P.Z / 1.2)); };
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PlayBotWay), true, Me);
	for (const TWeakObjectPtr<AActor>& O : Me->Oceans) if (O.IsValid()) Params.AddIgnoredActor(O.Get());
	const FCollisionObjectQueryParams Types = FFlightObstacles::Solid();
	const UWorld* World = Me->GetWorld();
	const double T0 = FPlatformTime::Seconds();
	TMap<FIntVector, FNode> Nodes;
	TArray<FOpen> Heap;
	auto Guess = [&To](const FVector& P) { return float(FVector::Dist(FVector(P.X, P.Y, P.Z * 1.5), FVector(To.X, To.Y, To.Z * 1.5))) * 1.5f; };
	const FIntVector Start = Key(From);
	Nodes.Add(Start, { From, 0.f, Start, false });
	Heap.HeapPush({ Guess(From), Start }, Less);
	FIntVector Best = Start;
	float BestD = 1e9f;
	bool bFound = false;
	int32 N = 0;
	const float End = FMath::Max(Radius * 0.6f, C);
	while (Heap.Num() && ++N < 400000 && FPlatformTime::Seconds() - T0 < 25.0)
	{
		FOpen O;
		Heap.HeapPop(O, Less);
		FNode& Ref = Nodes[O.K];
		if (Ref.bClosed) continue;
		Ref.bClosed = true;
		const FNode Here = Ref;
		const float D = float((Here.P - To).Size2D()) + 2.f * FMath::Max(float(FMath::Abs(Here.P.Z - To.Z)) - 2.f, 0.f);
		if (D < BestD) { BestD = D; Best = O.K; }
		if ((Here.P - To).Size2D() <= End && FMath::Abs(Here.P.Z - To.Z) < 3.5) { Best = O.K; bFound = true; break; }
		for (int32 i = 0; i < 8; ++i)
		{
			const FVector Go(i == 0 || i == 1 || i == 7 ? 1 : i >= 3 && i <= 5 ? -1 : 0, i >= 1 && i <= 3 ? 1 : i >= 5 ? -1 : 0, 0);
			const float L = C * (i % 2 ? 1.4142f : 1.f);
			FVector P = Here.P + Go * C;
			const float Up = Step + L * Slope * 0.5f;
			const FGroundSample G = Me->QueryWalkGround(P - FVector(0, 0, Up));
			const float Climb = float(Here.P.Z) - G.GroundDown;
			if (Climb > Up - 0.01f || Climb < -(bCar ? 0.5f : 1.3f) - L * Slope) continue;
			const float Deep = G.bWater ? G.GroundDown - G.WaterDown : 0.f;
			if (bCar && Deep > 0.05f) continue;
			P.Z = G.GroundDown;
			const FIntVector K = Key(P);
			FNode* Old = Nodes.Find(K);
			float Cost = Here.G + L * (Deep > 0.9f ? 4.f : 1.f) + FMath::Abs(Climb) * 0.5f;
			for (const FVector& B : Blocked) if ((B - P).Size() < 0.9) Cost += 15.f;
			if (Old && (Old->bClosed || Old->G <= Cost)) continue;
			bool bHit = false;
			FHitResult H;
			const FVector A = ACessnaPawn::NedToUe(Here.P), B = ACessnaPawn::NedToUe(P);
			for (float Z : { bCar ? 0.28f : 0.8f, bCar ? 0.3f : 1.5f })
			{
				bHit = World->SweepSingleByObjectType(H, A + FVector(0, 0, Z * 100.f), B + FVector(0, 0, Z * 100.f), FQuat::Identity, Types, FCollisionShape::MakeSphere(Ball * 100.f), Params);
				if (bHit && H.bStartPenetrating && O.K == Start) bHit = false;          // leaning on a wall
				if (bHit || bCar) break;
			}
			if (bHit) continue;
			Nodes.Add(K, { P, Cost, O.K, false });
			Heap.HeapPush({ Cost + Guess(P), K }, Less);
		}
	}
	Way.Reset();
	for (FIntVector K = Best; ; K = Nodes[K].Parent) { Way.Insert(Nodes[K].P, 0); if (K == Start) break; }
	WayAt = 0;
	WayAge = 0.f;
	++Plans;
	NoWay = bFound ? 0 : NoWay + 1;
	if (!bFound && Dumps < 12)          // what the search reached, to see which door or edge ends it
	{
		FString All(TEXT("x,y,up\n"));
		for (const TPair<FIntVector, FNode>& K : Nodes) All += FString::Printf(TEXT("%.1f,%.1f,%.1f\n"), K.Value.P.X, K.Value.P.Y, -K.Value.P.Z);
		FFileHelper::SaveStringToFile(All, *(Dir / FString::Printf(TEXT("reach%02d.csv"), Dumps++)));
	}
	Say(FString::Printf(TEXT("way %s: %d points, %.0f m of %.0f m, left %.1f m, %d looked at, %.1f s"), bFound ? TEXT("found") : TEXT("NOT FOUND"), Way.Num(), Nodes[Best].G, Dist, BestD, N, FPlatformTime::Seconds() - T0));
	return bFound;
}

void FPlayBot::Walk(const FWant& W)
{
	FWalkModel& M = Me->Model;
	const FVector Feet = M.PosNed + FVector(0, 0, FWalkModel::BodyCentre);
	WayAge += Dt;
	const bool bNew = (W.To - WayTo).Size() > 3.0;
	if (bNew) { Blocked.Reset(); Stucks = 0; }
	if (bNew || (WayAt >= Way.Num() && WayAge > 4.f))
	{
		WayTo = W.To;
		FindWay(Feet, W.To, W.Radius, false);
		StuckFor = 0.f;
	}
	while (WayAt < Way.Num() && (Way[WayAt] - Feet).Size2D() < 0.75 && FMath::Abs(Way[WayAt].Z - Feet.Z) < 1.6) ++WayAt;
	const FVector Next = WayAt < Way.Num() ? Way[WayAt] : W.To;
	const float Err = Wrap(Course(Next - Feet) - M.Walk.HeadingDeg);
	Turn(FMath::Clamp(Err * 0.3f, -400.f * Dt, 400.f * Dt), FMath::Clamp((Me->LookPitch + 2.f) * 0.2f, -90.f * Dt, 90.f * Dt));
	const bool bGo = FMath::Abs(Err) < 50.f;
	float Bend = 0.f;
	if (WayAt + 3 < Way.Num()) Bend = FMath::Abs(Wrap(Course(Way[WayAt + 3] - Way[WayAt]) - Course(Next - Feet)));
	Hold(EKeys::LeftShift, bGo && FMath::Abs(Err) < 25.f && Bend < 50.f && Way.Num() - WayAt > 3);
	Sidestep = FMath::Max(Sidestep - Dt, 0.f);
	Hold(EKeys::W, bGo && Sidestep <= 0.f);
	Hold(EKeys::S, Sidestep > 0.5f);
	Hold(EKeys::A, Sidestep > 0.f && SideDir < 0.f);
	Hold(EKeys::D, Sidestep > 0.f && SideDir > 0.f);
	StuckFor += Dt;
	if (StuckFor > 1.5f)
	{
		if ((Feet - StuckPos).Size() < 0.5 && bGo)
		{
			Blocked.Add(Next);
			if (++Stucks <= 12) Say(FString::Printf(TEXT("STUCK %d before %s; %s"), Stucks, *Next.ToCompactString(), *Where()));
			if (Stucks == 2) Picture(FString::Printf(TEXT("stuck_%.0f"), Clock));
			Sidestep = 0.8f;
			SideDir = -SideDir;
			if (Stucks % 2 == 0) Tap(EKeys::SpaceBar);
			if (Stucks % 3 == 2) FindWay(Feet, W.To, W.Radius, false);
		}
		StuckPos = Feet;
		StuckFor = 0.f;
	}
}

// ------------------------------------------------------------------ on wheels ---

void FPlayBot::Drive(const FWant& W)
{
	FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	if (FMath::Abs(R) > 80.f && M.VelBody.Size() < 2.0) { AllUp(); Say(TEXT("jeep lies on its side")); Tap(EKeys::V); return; }
	const FVector To = W.To - M.PosNed;
	const float Err = Wrap(Course(To) - H), Speed = float(M.VelBody.X);
	Hold(EKeys::B, false);
	if (Reverse > 0.f || Clock - DroveAt > 0.5f) { StuckFor = 0.f; StuckPos = M.PosNed; }
	DroveAt = Clock;
	StuckFor += Dt;
	if (StuckFor > 2.5f)
	{
		if ((M.PosNed - StuckPos).Size() < 1.0 && Reverse <= 0.f) { Reverse = 2.f; ++Stucks; Say(FString::Printf(TEXT("STUCK %d; %s"), Stucks, *Where())); if (Stucks == 2) Picture(FString::Printf(TEXT("stuck_%.0f"), Clock)); }
		StuckPos = M.PosNed;
		StuckFor = 0.f;
	}
	if ((Reverse -= Dt) > 0.f)
	{
		Hold(EKeys::W, false);
		Hold(EKeys::S, true);
		Follow(Err > 0.f ? -1.f : 1.f, Me->Input.Roll, EKeys::A, EKeys::D);
		return;
	}
	const float Want = W.bLand ? 0.f : FMath::Clamp(17.f - FMath::Abs(Err) * 0.3f, 4.f, 17.f);
	Follow(FMath::Clamp(Err / 25.f, -1.f, 1.f), Me->Input.Roll, EKeys::A, EKeys::D, 0.12f);
	Hold(EKeys::W, Speed < Want - 0.5f);
	Hold(EKeys::S, Speed > Want + 2.5f);
}

void FPlayBot::DriveCar(const FWant& W)
{
	FPlayerModel& M = Me->Model;
	const FVector Feet = M.PosNed + FVector(0, 0, FRcCarModel::CarRest);
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	if (FMath::Abs(R) > 80.f && M.VelBody.Size() < 1.0) { AllUp(); Say(TEXT("car lies on its roof")); Tap(EKeys::V); return; }
	WayAge += Dt;
	if ((W.To - WayTo).Size() > 2.0 || (WayAt >= Way.Num() && WayAge > 3.f)) { if ((W.To - WayTo).Size() > 2.0) Blocked.Reset(); WayTo = W.To; FindWay(Feet, W.To, W.Radius, true); }
	while (WayAt < Way.Num() && (Way[WayAt] - Feet).Size2D() < 1.0) ++WayAt;
	const FVector Next = Way.IsValidIndex(WayAt + 1) ? Way[WayAt + 1] : WayAt < Way.Num() ? Way[WayAt] : W.To;
	if (NoWay && WayAt >= Way.Num()) { AllUp(); return; }          // as far as it goes
	const float Err = Wrap(Course(Next - Feet) - H), Speed = float(M.VelBody.X);
	float Bend = 0.f;
	if (WayAt + 8 < Way.Num()) Bend = FMath::Abs(Wrap(Course(Way[WayAt + 8] - Way[WayAt + 4]) - Course(Next - Feet)));
	Hold(EKeys::B, false);
	if (Reverse > 0.f || Clock - DroveAt > 0.5f) { StuckFor = 0.f; StuckPos = M.PosNed; }
	DroveAt = Clock;
	StuckFor += Dt;
	if (StuckFor > 1.8f)
	{
		if ((M.PosNed - StuckPos).Size() < 0.4 && Reverse <= 0.f) { Reverse = 1.2f; Blocked.Add(Next); ++Stucks; Say(FString::Printf(TEXT("STUCK %d; %s"), Stucks, *Where())); if (Stucks == 2) Picture(FString::Printf(TEXT("stuck_%.0f"), Clock)); if (Stucks % 3 == 2) WayTo = FVector(1e9); }
		StuckPos = M.PosNed;
		StuckFor = 0.f;
	}
	if ((Reverse -= Dt) > 0.f)
	{
		Hold(EKeys::W, false);
		Hold(EKeys::S, true);
		Follow(Err > 0.f ? -1.f : 1.f, Me->Input.Roll, EKeys::A, EKeys::D);
		return;
	}
	const float Want = FMath::Clamp(7.f - FMath::Abs(Err) * 0.12f - Bend * 0.08f, 1.5f, 7.f);
	Follow(FMath::Clamp(Err / 30.f, -1.f, 1.f), Me->Input.Roll, EKeys::A, EKeys::D, 0.12f);
	Hold(EKeys::W, Speed < Want);
	Hold(EKeys::S, Speed > Want + 1.5f);
}

// ------------------------------------------------------------------ in the air ---

float FPlayBot::HighestAhead(float Seconds, float Aside) const
{
	const FVector P = Me->Model.PosNed, V = Me->Model.VelWorld(), F = FVector(V.X, V.Y, 0), S = FVector(-F.Y, F.X, 0).GetSafeNormal();
	float High = 0.f;
	for (int32 i = 0; i <= 10; ++i) for (int32 k = -1; k <= 1; ++k)
	{
		FVector Q = P + F * (Seconds * i / 10.f) + S * (k * (15.0 + i * 8.0) + Aside);
		Q.Z = -1500.0;
		const FGroundSample G = Me->QueryGround(Q);
		if (!G.bWater && G.GroundDown < 1e4f) High = FMath::Max(High, -G.GroundDown);
	}
	return High;
}

void FPlayBot::Throttle(float Want)
{
	const float Has = Me->Input.Throttle;
	Hold(EKeys::LeftShift, Want > Has + 0.04f);
	Hold(EKeys::LeftControl, Want < Has - 0.04f);
}

void FPlayBot::CessnaKeys(float Bank, float WantVs, float Gas)
{
	const FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	const float Ail = FMath::Clamp(0.05f * (Bank - R) - 0.25f * float(M.Omega.X), -1.f, 1.f);
	const float Elev = FMath::Clamp(0.07f * (WantVs - Me->VerticalSpeedMs) - 0.8f * float(M.Omega.Y), -0.8f, 0.8f);
	Follow(Ail, Me->Input.Roll, EKeys::A, EKeys::D);
	Follow(Elev, Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
	Hold(EKeys::Home, Elev > 0.15f && !M.bOnGround);
	Hold(EKeys::End, Elev < -0.15f && !M.bOnGround);
	Throttle(Gas);
}

void FPlayBot::FlyCessna(const FWant& W)
{
	const FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	const FVector To = W.To - M.PosNed;
	const float Alt = float(-M.PosNed.Z), Dist = float(To.Size2D());
	if (M.Controls.bParkingBrake) Tap(EKeys::P);
	Hold(EKeys::B, false);
	if (M.bOnGround || Me->AltitudeAglM < 12.f)
	{
		// take off straight on
		if (bRound || M.IasMs < 5.f) { bRound = false; AimErrYaw = H; }
		Throttle(1.f);
		Follow(FMath::Clamp(Wrap(AimErrYaw - H) * 0.12f, -1.f, 1.f), Me->Input.Yaw, EKeys::Q, EKeys::E);
		Follow(FMath::Clamp(-R * 0.05f, -1.f, 1.f), Me->Input.Roll, EKeys::A, EKeys::D);
		Follow(M.IasMs > 30.f ? FMath::Clamp((8.f - Pi) * 0.08f, -0.3f, 0.6f) : 0.f, Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
		if (Me->FlapNotch > 0 && !M.bOnGround) Tap(EKeys::V);
		return;
	}
	Hold(EKeys::Q, false);
	Hold(EKeys::E, false);
	const float Err = Wrap(Course(To) - H);
	const float High = HighestAhead(W.bHugGround ? 9.f : 16.f);
	float WantAlt = FMath::Max(float(-W.To.Z), High + 70.f);
	if (W.bHugGround) WantAlt = Dist < 1800.f ? High + W.Low : FMath::Max(High + 80.f, 180.f);
	if (W.Ceiling > 0.f) WantAlt = FMath::Clamp(High + 30.f, 45.f, W.Ceiling * 0.8f);
	float Vs = FMath::Clamp((WantAlt - Alt) * 0.12f, -6.f, 5.f);
	if (W.bNose && FMath::Abs(Err) < 30.f) Vs = FMath::Clamp(float(-To.Z) / FMath::Max(Dist, 1.f) * float(M.VelWorld().Size()), -9.f, 5.f);
	CessnaKeys(FMath::Clamp(Err * 1.2f, -32.f, 32.f), Vs, WantAlt - Alt > 30.f ? 1.f : 0.72f);
	// evades a rocket the way the hint says: turns hard
	if (const UFortCombat* F = UFortCombat::Get(Me))
	{
		float Near = 99.f;
		for (const FFortFight::FRocket& Q : F->Fight.Rockets) if (!Q.IsLost()) Near = FMath::Min(Near, Q.TimeToGo);
		if (Near < 4.f) { if (Side == 0.f) Side = Turns++ % 2 ? -1.f : 1.f; CessnaKeys(58.f * Side, 1.f, 1.f); Follow(0.45f, Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f); }
		else Side = 0.f;
	}
}

void FPlayBot::JetKeys(float Bank, float Elevator, float Gas, float R)
{
	const FPlayerModel& M = Me->Model;
	Follow(FMath::Clamp(0.03f * (Bank - R) - 0.12f * float(M.Omega.X), -1.f, 1.f), Me->Input.Roll, EKeys::A, EKeys::D);
	Follow(FMath::Clamp(Elevator, -0.4f, 0.9f), Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
	Throttle(Gas);
}

void FPlayBot::FlyJet(const FWant& W)
{
	const FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	const FVector To = W.To - M.PosNed, V = M.VelWorld();
	const float Alt = float(-M.PosNed.Z), Dist = float(To.Size2D());
	if (M.Controls.bParkingBrake) Tap(EKeys::P);
	Hold(EKeys::B, false);
	if (M.bOnGround) { Throttle(1.f); Follow(M.IasMs > 65.f ? 0.4f : 0.f, Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f); return; }
	if (M.bGearDown && Me->AltitudeAglM > 15.f) Tap(EKeys::V);
	const float Err = Wrap(Course(To) - (W.bNose ? H : Course(V)));
	float WantAlt = FMath::Max(float(-W.To.Z), HighestAhead(7.f) + 90.f);
	if (W.bHugGround) WantAlt = HighestAhead(3.5f) + (Dist < 2500.f ? W.Low : 200.f);
	const float Gamma = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(float(-V.Z / FMath::Max(V.Size(), 1.0)), -1.f, 1.f)));
	const float Want = W.bNose && FMath::Abs(Err) < 30.f ? FMath::RadiansToDegrees(float(FMath::Atan2(-To.Z, To.Size2D()))) : FMath::Clamp((WantAlt - Alt) * 0.06f, -12.f, 16.f);
	const float Lean = FMath::Abs(FMath::Sin(FMath::DegreesToRadians(R)));
	JetKeys(FMath::Clamp(Err * 4.f, -68.f, 68.f), (Want - Gamma) * 0.05f + FMath::Clamp(FMath::Abs(Err) * 0.03f, 0.f, 0.35f) * Lean, FMath::Clamp(0.4f + (160.f - M.IasMs) * 0.02f, 0.f, 0.79f), R);
}

void FPlayBot::Land(const FWant& W)
{
	const FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	const FVector Ahead = Along(W.Heading), Right(-Ahead.Y, Ahead.X, 0), Aim = W.To - Ahead * 600.0, D = M.PosNed - Aim;
	const float Before = -float(D | Ahead), Cross = float(D | Right), Agl = Me->AltitudeAglM, Alt = float(-M.PosNed.Z);
	const float Err = Wrap(W.Heading - FMath::Clamp(Cross * 0.18f, -35.f, 35.f) - (M.bJet ? Course(M.VelWorld()) : H));
	if (M.bOnGround)
	{
		Throttle(0.f);
		Hold(EKeys::B, true);
		for (const FKey& K : { EKeys::W, EKeys::A, EKeys::D, EKeys::Home, EKeys::End }) Hold(K, false);
		Follow(FMath::Clamp(Wrap(W.Heading - H) * 0.08f, -0.6f, 0.6f), Me->Input.Yaw, EKeys::Q, EKeys::E);
		Follow(M.VelBody.Size() > 12.0 ? 0.15f : 0.f, Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
		return;
	}
	Hold(EKeys::B, false);
	// too far on and still flying: go round
	if (Before < -700.f && Agl > 4.f) bRound = true;
	if (bRound)
	{
		FWant Back;
		Back.To = Aim - Ahead * 4500.0;
		Back.To.Z = W.To.Z - 300.0;
		if ((M.PosNed - Back.To).Size2D() < 700.0) { bRound = false; Say(TEXT("new approach")); }
		else { if (M.bJet) FlyJet(Back); else FlyCessna(Back); bRound = true; return; }
	}
	if (M.bJet)
	{
		if (!M.bGearDown && Before < 6000.f && M.IasMs < 130.f) Tap(EKeys::F);
		Hold(EKeys::B, M.IasMs > (bRound ? 200.f : 88.f));           // the air brake
		const FVector V = M.VelWorld();
		const float Gamma = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(float(-V.Z / FMath::Max(V.Size(), 1.0)), -1.f, 1.f)));
		const float Path = float(-W.To.Z) + FMath::Max(Before, 0.f) * 0.055f;
		const float Want = Agl < 9.f ? -1.3f : FMath::Clamp(-3.1f + (Path - Alt) * 0.08f, -9.f, 6.f);
		JetKeys(Agl < 9.f ? 0.f : FMath::Clamp(Err * 3.f, -35.f, 35.f), (Want - Gamma) * 0.07f + 0.05f, Agl < 9.f ? 0.f : FMath::Clamp(0.3f + (78.f - M.IasMs) * 0.03f, 0.f, 0.79f), R);
		return;
	}
	if (M.IasMs < 44.f && Before < 3500.f && Me->FlapNotch < 2) Tap(EKeys::F);
	const float Path = float(-W.To.Z) + FMath::Max(Before, 0.f) * 0.065f;
	const float Vs = Agl < 5.f ? -0.5f : FMath::Clamp(-2.1f + (Path - Alt) * 0.25f, -5.f, 2.f);
	CessnaKeys(Agl < 6.f ? 0.f : FMath::Clamp(Err * 1.3f, -25.f, 25.f), Vs, Agl < 4.f ? 0.f : FMath::Clamp(0.35f + (33.f - M.IasMs) * 0.07f, 0.f, 1.f));
}

void FPlayBot::FlyHeli(const FWant& W)
{
	const FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	const FVector To = W.To - M.PosNed;
	const float Dist = float(To.Size2D()), Err = Wrap(Course(To) - H), Alt = float(-M.PosNed.Z);
	const bool bDown = W.bLand && Dist < 12.f;
	const float WantSpeed = bDown ? 0.f : FMath::Abs(Err) > 60.f ? 10.f : FMath::Clamp(Dist * 0.12f, 3.f, 55.f);
	const float Climb = bDown ? -50.f : FMath::Max(float(-W.To.Z) + (W.bLand ? 25.f : 0.f), HighestAhead(8.f) + 35.f) - Alt;
	Follow(bDown ? 0.f : FMath::Clamp(Err / 35.f, -0.8f, 0.8f), Me->Input.Roll, EKeys::A, EKeys::D);
	Follow(FMath::Clamp((float(M.VelBody.X) - WantSpeed) * 0.05f, -0.8f, 0.6f), Me->Input.Pitch, EKeys::W, EKeys::S);
	Hold(EKeys::LeftShift, Climb > 6.f);
	Hold(EKeys::LeftControl, Climb < -10.f);
}

void FPlayBot::FlyToy(const FWant& W)
{
	const FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	const FVector P = M.PosNed;
	const UCampaignDirector* D = UCampaignDirector::Get(Me);
	const bool bShaft = D->Game.Phase == ECampPhase::Playing && D->Game.Step().Place == ECampPlace::SiloButton;
	if (M.WreckTime > 0.f) { AllUp(); return; }
	if (bShaft)
	{
		const FVector C = FCampMap::Islands()[ECampPlace::Silo];
		const FVector Off = P - C;
		const float Flat = float(Off.Size2D()), Depth = float(P.Z - C.Z);      // + = below the edge
		if (Flat < 11.f && Depth > -14.f) bRound = true;
		if (Flat > 25.f) bRound = false;
		if (bRound)
		{
			FVector Aim;
			const float Turned = Course(Off);
			const float Sign = float(FVector::CrossProduct(Off, M.VelWorld()).Z) >= 0.f ? 1.f : -1.f;
			if (FMath::Abs(P.Z - W.To.Z) < 5.f) Aim = W.To;
			else Aim = C + Along(Turned + Sign * 60.f) * 6.5;
			const float Err = Wrap(Course(Aim - P) - H);
			Follow(FMath::Clamp(Err / 25.f, -1.f, 1.f), Me->Input.Roll, EKeys::A, EKeys::D);
			Follow(FMath::Clamp(FMath::Abs(Err) * 0.012f - 0.12f, -0.2f, 0.5f), Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
			Throttle(0.25f);
			return;
		}
		const float Err = Wrap(Course(C - P) - H), Climb = float(-C.Z) + 7.f + float(P.Z);
		Follow(FMath::Clamp(Err / 40.f, -0.7f, 0.7f), Me->Input.Roll, EKeys::A, EKeys::D);
		Follow(FMath::Clamp(Climb * 0.05f, -0.2f, 0.35f), Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
		Throttle(Climb > 3.f ? 0.9f : 0.5f);
		return;
	}
	const float Err = Wrap(Course(W.To - P) - H);
	Follow(FMath::Clamp(Err / 40.f, -0.7f, 0.7f), Me->Input.Roll, EKeys::A, EKeys::D);
	Follow(FMath::Clamp((12.f - Me->AltitudeAglM) * 0.08f, -0.12f, 0.4f), Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
	Throttle(Me->AltitudeAglM < 9.f ? 1.f : 0.65f);
}

// ------------------------------------------------------------------ fights ---

void FPlayBot::Attack()
{
	const UFortCombat* F = UFortCombat::Get(Me);
	if (!F) return;
	static FFortPilot Pilot;      // thinks; the keys do the work
	Pilot.How = FFortPilot::EHow::Attack;
	FPlayerModel M = Me->Model;
	FFortPlayer K;
	Pilot.Fly(M, F->Fight, Dt, K);
	Follow(float(M.Controls.Aileron), Me->Input.Roll, EKeys::A, EKeys::D);
	Follow(float(M.Controls.Elevator), Me->Input.Pitch, EKeys::W, EKeys::S, 0.05f);
	if (M.IsHeli())
	{
		Follow(float(M.Controls.Rudder), Me->Input.Yaw, EKeys::Q, EKeys::E);
		Hold(EKeys::LeftShift, M.Controls.Throttle > 0.3f);
		Hold(EKeys::LeftControl, M.Controls.Brake > 0.2f);
	}
	else Throttle(float(M.Controls.Throttle));
	if (K.bFireMissile) Tap(EKeys::X);
	if (K.bFlares) Tap(EKeys::Y);
	Hold(EKeys::SpaceBar, K.bCannon);
}

void FPlayBot::Hunt()
{
	UCampaignDirector* D = UCampaignDirector::Get(Me);
	const FPlayerModel& M = Me->Model;
	float R, Pi, H;
	M.GetEulerDeg(R, Pi, H);
	const FFlyingSeat& S = D->Game.Seat;
	const FVector V = M.VelWorld();
	FVector To = S.Middle() - M.PosNed;
	const float Dist = float(To.Size());
	// comes from behind and stays there
	To += S.Vel * FMath::Clamp(Dist / 260.f, 0.f, 8.f);
	const float Err = Wrap(Course(To) - H), Lean = FMath::Abs(FMath::Sin(FMath::DegreesToRadians(R)));
	const float WantSpeed = FMath::Clamp(float(S.Vel.Size()) + (Dist - 650.f) * 0.08f, 90.f, 230.f);
	const float Level = FMath::Max(FMath::Cos(FMath::DegreesToRadians(R)), 0.2f);
	float Up = FMath::RadiansToDegrees(float(FMath::Atan2(-To.Z, To.Size2D())));
	if (-M.PosNed.Z < HighestAhead(4.f) + 120.f) Up = FMath::Max(Up, 12.f);
	JetKeys(FMath::Clamp(Err * 5.f, -75.f, 75.f), (Up - Pi) * 0.09f * Level + FMath::Clamp(FMath::Abs(Err) * 0.05f, 0.f, 0.7f) * Lean, FMath::Clamp(0.4f + (WantSpeed - float(V.Size())) * 0.02f, 0.f, 0.79f), R);
	const FFortArmoury& A = D->Hunt.Arms;
	FireWait -= Dt;
	if (A.Lock >= 1.f && A.bInRange && FireWait <= 0.f) { Tap(EKeys::X); FireWait = 1.f; }
	Hold(EKeys::SpaceBar, A.AimSite != 0);
}

void FPlayBot::Shoot()
{
	UFootFight* F = UFootFight::Get(Me);
	if (!F || !Me->IsWalker() || !F->IsOn() || F->IsDown()) { AllUp(); return; }
	const FFootRules& G = F->Game();
	FVector Eye;
	FRotator Look;
	Me->WalkEye(Eye, Look);
	const FVector Feet = Me->GetActorLocation() - FVector(0, 0, FWalkModel::BodyCentre * 100.f);
	const FFootEnemy* Best = nullptr;
	double Least = 1e18;
	bool bSees = false;
	for (const FFootEnemy& E : G.Enemies)
	{
		if (!E.IsUp()) continue;
		const bool bFree = G.World.IsFree(Eye, E.Head);
		const double Q = FVector::Dist(E.Pos, Feet) + (bFree ? 0.0 : 20000.0);
		if (Q < Least) { Least = Q; Best = &E; bSees = bFree; }
	}
	Trig += Dt;
	if (!Best) { for (const FKey& K : { EKeys::W, EKeys::A, EKeys::S, EKeys::D, EKeys::LeftMouseButton, EKeys::RightMouseButton }) Hold(K, false); return; }
	// hands that are not perfect, and a quarter of a second to notice somebody
	SeesFor = bSees ? SeesFor + Dt : 0.f;
	if ((AimErrIn -= Dt) <= 0.f) { AimErrIn = 0.35f; AimErrYaw = FMath::FRandRange(-1.3f, 1.3f); AimErrPitch = FMath::FRandRange(-1.f, 1.f); }
	WayAge += Dt;
	FVector To = (bSees ? Best->Head * 0.4 + Best->Chest * 0.6 : Best->Chest) - Eye;
	const double Dist = To.Size();
	if (!bSees)
	{
		if (WayAge > 2.5f || WayAt >= Way.Num())
		{
			TArray<FVector> W;
			if (F->Way(Feet, Best->Pos, W)) { Way = W; WayAt = 0; WayAge = 0.f; }
		}
		while (WayAt < Way.Num() && (Way[WayAt] - Feet).Size2D() < 120.0) ++WayAt;
		if (WayAt < Way.Num()) { To = Way[WayAt] - Feet; To.Z = 0.0; }
	}
	const FRotator Want = To.Rotation();
	const float Dy = Wrap(Want.Yaw - Look.Yaw + (bSees ? AimErrYaw : 0.f)), Dp = Wrap(Want.Pitch - Look.Pitch + (bSees ? AimErrPitch : 0.f));
	Turn(FMath::Clamp(Dy * 0.25f, -260.f * Dt, 260.f * Dt), FMath::Clamp(Dp * 0.25f, -180.f * Dt, 180.f * Dt));
	const bool bOn = SeesFor > 0.25f && FMath::Abs(Dy) < 3.f;
	Hold(EKeys::LeftMouseButton, bOn && FMath::Fmod(Trig, 0.9f) < 0.6f);
	Hold(EKeys::RightMouseButton, bOn && Dist > 1500.0);
	if (bSees && G.Player.Coconuts > 0 && Dist > 900.0 && Dist < 2200.0 && FMath::Fmod(Trig, 7.f) < Dt) Tap(EKeys::F);
	if (!bSees && G.Player.Rounds < 8 && FMath::Fmod(Trig, 3.f) < Dt) Tap(EKeys::R);
	StuckFor += Dt;
	if (StuckFor > 1.5f) { if (!bSees && (Feet - StuckPos).Size() < 40.0) { Sidestep = 0.8f; SideDir = -SideDir; } StuckPos = Feet; StuckFor = 0.f; }
	Sidestep = FMath::Max(Sidestep - Dt, 0.f);
	const float Strafe = bSees ? (FMath::Sin(Trig * 0.9f) > 0.f ? 1.f : -1.f) : Sidestep > 0.f ? SideDir : 0.f;
	Hold(EKeys::W, Sidestep <= 0.f && (bSees ? Dist > 2500.0 : FMath::Abs(Dy) < 50.f));
	Hold(EKeys::S, (bSees && Dist < 700.0) || Sidestep > 0.4f);
	Hold(EKeys::A, Strafe < 0.f);
	Hold(EKeys::D, Strafe > 0.f);
	Hold(EKeys::LeftShift, !bSees);
}

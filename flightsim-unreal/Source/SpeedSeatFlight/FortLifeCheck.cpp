// -fortvisit: a visit without anybody at the controls, to check what the garrison does. The aircraft is moved by hand: low over the camp, down on the runway,
// after the follow-me car to the stand; then on foot to a barrier and to somebody who works. Pictures in Saved/Screenshots/visit_*.png,
// findings in the log ("FortVisit: ok" or "FortVisit: FAILED"); quits at the end.
#include "FortLife.h"

#include "CessnaPawn.h"
#include "FlightDayNight.h"
#include "FortLifeRun.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "FortState.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/PlatformMisc.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
	struct FVisit
	{
		int32 Phase = 0, Bad = 0, Shot = 0, Lines = 0, Looked = 0;
		float T = 0.f, All = 0.f, V = 90.f, NextShot = 0.f, Nearest = 1e9f, RunwayBusy = 0.f;
		double Heading = 0.0;
		FFlVec P{ -1350, 95, 0 };
		bool bLed = false, bOpened = false, bSaluted = false;
		FString Last;
		FFlVec Place;
	};
	FVisit Vis;

	void Picture(const TCHAR* What)
	{
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FString::Printf(TEXT("visit_%02d_%s.png"), Vis.Shot++, What)), true, false);
	}
	void Must(bool bOk, const FString& What)
	{
		Vis.Bad += !bOk;
		UE_LOG(LogTemp, Display, TEXT("FortVisit: %s %s"), bOk ? TEXT("ok") : TEXT("FAILED"), *What);
	}
	bool Is(const char* A, const char* B) { return FCStringAnsi::Strcmp(A, B) == 0; }
}

void AFortLife::Check(ACessnaPawn* P, float Dt)
{
	if (!P || P->IsMenuOpen()) return;
	FVisit& C = Vis;
	const FFlCrowd& Crowd = Sim->Crowd;
	Dt = FMath::Min(Dt, 0.1f);
	C.T += Dt;
	C.All += Dt;
	auto Next = [&C]() { ++C.Phase; C.T = 0.f; C.NextShot = 0.f; };
	auto Put = [&](double Z, float Pitch)
	{
		const FVector W = UFortState::Centre * 0.01 + FVector(C.P.X, C.P.Y, Z);
		P->Model.PosNed = FVector(W.X, W.Y, -W.Z);
		P->Model.Attitude = FQuat(FVector(0, 0, 1), C.Heading) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(Pitch));
		P->Model.VelBody = FVector(C.V, 0, 0);
		P->Model.Omega = FVector::ZeroVector;
	};
	auto Shoot = [&](const TCHAR* What, float Every) { if ((C.NextShot -= Dt) < 0.f) { C.NextShot = Every; Picture(What); } };
	if (P->Notice != C.Last && P->NoticeLeft > 0.f)
	{
		C.Last = P->Notice;
		UE_LOG(LogTemp, Display, TEXT("FortVisit: %.0f s notice \"%s\""), C.All, *C.Last);
		if (C.Phase >= 5) ++C.Lines;
	}

	if (C.Phase == 0)          // the island settles
	{
		C.V = 90.f;
		Put(70, 0);
		if (C.T > 6.f) Next();
	}
	else if (C.Phase == 1)     // low over the camp
	{
		C.P.X += C.V * Dt;
		Put(Crowd.Ground.HeightAt(C.P.X, C.P.Y) + 55.0, 0);
		int32 N = 0;
		for (const FFlPerson& Q : Crowd.People) N += Is(Q.Clip, "look_up") || Is(Q.Clip, "wave");
		C.Looked = FMath::Max(C.Looked, N);
		Shoot(TEXT("pass"), 1.5f);
		if (C.T < 17.f) return;
		Must(C.Looked >= 6, FString::Printf(TEXT("%d people look up or wave at a low pass"), C.Looked));
		Next();
		C.P = { -900, -1900, 0 };
		C.Heading = HALF_PI;
		C.V = 65.f;
	}
	else if (C.Phase == 2)     // approach and touchdown
	{
		C.P.Y += C.V * Dt;
		const double Up = FMath::Max(0.0, (-420.0 - C.P.Y) * 0.075);
		Put(16.0 + Up + 1.3, Up > 0 ? -4.3f : 0.f);       // along the glide path: the garrison looks at the speed of the model
		if (Up > 0 && Sim->Traffic.bRunwayFree && C.P.Y > -1300) C.RunwayBusy += 1000.f;     // they should have noticed
		if (Up <= 0) C.V = FMath::Max(C.V - 5.f * Dt, 9.f);
		if (C.P.Y > -440 && Sim->Traffic.RunwayBusy()) C.RunwayBusy += Dt;
		Shoot(TEXT("landing"), 6.f);
		if (C.V > 9.f) return;
		Must(C.RunwayBusy <= 0.f, FString::Printf(TEXT("the runway is closed for the approach and empty at touchdown (%.0f)"), C.RunwayBusy));
		Next();
	}
	else if (C.Phase == 3)     // after the car
	{
		const FFlGuide& G = Sim->Guide;
		C.bLed |= G.State == FFlGuide::Lead;
		FFlVec To = C.P + FFlVec(FMath::Cos(C.Heading), FMath::Sin(C.Heading)) * 10.0;
		double Want = 7.0;
		const double Left = FFlVec::Dist2D(C.P, G.Stand);
		if (G.State == FFlGuide::Lead) { To = G.P; Want = FMath::Clamp((FFlVec::Dist2D(C.P, G.P) - 20.0) * 0.5, 0.0, 9.0); }
		if (Left < 38.0) { To = G.Stand; Want = Left < 5.0 ? 0.0 : FMath::Min(4.0, Left * 0.3); }
		C.V = FMath::FInterpConstantTo(C.V, float(Want), Dt, 2.f);
		const double Off = FMath::FindDeltaAngleRadians(C.Heading, FMath::Atan2(To.Y - C.P.Y, To.X - C.P.X));
		C.Heading += FMath::Clamp(Off, -0.5 * Dt, 0.5 * Dt) * FMath::Min(C.V, 3.f) / 3.f;
		C.P = C.P + FFlVec(FMath::Cos(C.Heading), FMath::Sin(C.Heading)) * double(C.V * Dt);
		Put(Crowd.Ground.HeightAt(C.P.X, C.P.Y) + 1.3, 0);
		if (G.State == FFlGuide::Lead) C.Nearest = FMath::Min(C.Nearest, float(FFlVec::Dist2D(C.P, G.P)));
		Shoot(TEXT("follow"), 12.f);
		const bool bThere = Left < 6.0 && C.V < 0.3f;
		if (!bThere && C.T < 260.f) return;
		Must(bThere && C.bLed && C.Nearest > 11.f, FString::Printf(TEXT("the follow-me car leads to the stand in %.0f s, never nearer than %.0f m"), C.T, C.Nearest));
		Next();
	}
	else if (C.Phase == 4)     // out
	{
		C.V = 0.f;
		if (C.T < 8.f) { Put(Crowd.Ground.HeightAt(C.P.X, C.P.Y) + 1.3, 0); return; }
		if (!P->IsWalker()) { P->Model.VelBody = FVector::ZeroVector; P->GetOut(); }
		if (!P->IsWalker() && C.T < 14.f) return;
		Must(P->IsWalker(), TEXT("on foot beside the aircraft"));
		Must(P->ParkedVehicle() != nullptr, TEXT("the aircraft stays there"));
		Picture(TEXT("out"));
		Next();
	}
	else if (C.Phase == 5 || C.Phase == 6)     // the barrier to the harbour, then somebody at work
	{
		const FFlBarrier* Bar = nullptr;
		for (const FFlBarrier& B : Sim->Traffic.Barriers) if (B.Name == "schranke_hafen") Bar = &B;
		if (C.T <= Dt * 1.5f)
		{
			C.Place = Bar ? Bar->P + FFlVec(4.0, 4.0) : FFlVec(0, 0);
			if (C.Phase == 6)
				for (const FFlPerson& Q : Crowd.People)
					if (Q.State == FFlPerson::Staying && Q.Role == "mechanic") { C.Place = Q.P + FFlVec(2.6, 1.0); C.Heading = FMath::Atan2(-1.0, -2.6); break; }
			if (C.Phase == 5) C.Heading = -2.4;
			const FVector W = UFortState::Centre * 0.01 + FVector(C.Place.X, C.Place.Y, Crowd.Ground.HeightAt(C.Place.X, C.Place.Y) + 0.1);
			P->Model.ResetOnRunway(FVector(W.X, W.Y, -W.Z), float(FMath::RadiansToDegrees(C.Heading)));
		}
		if (Bar) C.bOpened |= Bar->Open > 0.95f;
		for (const FFlPerson& Q : Crowd.People) C.bSaluted |= Q.Role == "guard" && Is(Q.Clip, "salute") && Bar && FFlVec::Dist2D(Q.P, Bar->P) < 20;
		Shoot(C.Phase == 5 ? TEXT("barrier") : TEXT("talk"), 5.f);
		if (C.T < (C.Phase == 5 ? 12.f : 40.f) && !(C.Phase == 6 && C.Lines && C.T > 8.f)) return;
		if (C.Phase == 5) { Must(C.bOpened, TEXT("the barrier opens for somebody on foot")); Must(C.bSaluted, TEXT("the guard salutes")); }
		else Must(C.Lines > 0, FString::Printf(TEXT("%d lines said"), C.Lines));
		Next();
	}
	else if (C.T > 2.f)
	{
		UE_LOG(LogTemp, Display, TEXT("FortVisit: done, %d failed"), C.Bad);
		FPlatformMisc::RequestExit(false);
		C.T = -1000.f;
	}
}

/** -fortscenes: frame strips of things that move, from fixed places at eye height: Saved/Screenshots/visit_*.png, then quits. */
void AFortLife::Scenes(float Dt)
{
	struct FScene { const TCHAR* Name; double X, Y, Tx, Ty; int32 Kind; float Every; int32 Num; };      // kind 1: when a vehicle is near, 2: a rank, 3: the boat, 4: anybody who moves, 5: a guard at a barrier has somebody to look after, 6: porters with crates
	static const FScene All[] = {
		{ TEXT("gate"), -344.6, -179.4, -353.5, -174.7, 5, 0.9f, 22 }, { TEXT("squad"), -423, 84, -429, 66, 2, 0.5f, 8 },
		{ TEXT("football"), -520, 212, -540, 222, 4, 0.5f, 8 }, { TEXT("porters"), -214, -370, -203, -386, 6, 0.7f, 8 }, { TEXT("boat"), 0, 0, 0, 0, 3, 1.5f, 6 } };
	static ACameraActor* Cam = nullptr;
	static int32 At = 0, Shots = 0;
	static float T = 0.f, Wait = 0.f;
	if (At >= UE_ARRAY_COUNT(All)) { FPlatformMisc::RequestExit(false); return; }
	APlayerController* Pc = UGameplayStatics::GetPlayerController(this, 0);
	if (!Pc) return;
	const FScene& S = All[At];
	const FFlCrowd& Crowd = Sim->Crowd;
	if (!Cam)
	{
		AFlightDayNight::SetHour(11.f);
		if (ACessnaPawn* Pawn = Cast<ACessnaPawn>(Pc->GetPawn())) Pawn->bHudVisible = false;
		Pc->ConsoleCommand(TEXT("DisableAllScreenMessages"));
		Cam = GetWorld()->SpawnActor<ACameraActor>();
		Cam->GetCameraComponent()->SetFieldOfView(70.f);
		Cam->GetCameraComponent()->bConstrainAspectRatio = false;
		for (FFlVehicle& V : Sim->Traffic.Vehicles) if (V.Convoy >= 0) V.Wait = 0.f;
	}
	const FVector W = UFortState::Centre + FVector(S.X, S.Y, Crowd.Ground.HeightAt(S.X, S.Y) + 1.7) * 100.0;
	Cam->SetActorLocationAndRotation(W, FRotator(-4, FMath::RadiansToDegrees(FMath::Atan2(S.Ty - S.Y, S.Tx - S.X)), 0));
	if (S.Kind == 3 && Boat)
	{
		if (T == 0.f) BoatAt = BoatLine.Num() * 0.18;
		const FVector B = Boat->GetComponentLocation(), F = Boat->GetForwardVector().GetSafeNormal2D(), Eye = B + F * 2300.0 + FVector(-F.Y, F.X, 0) * 1500.0 + FVector(0, 0, 420);
		Cam->SetActorLocationAndRotation(Eye, (B + FVector(0, 0, 200) - Eye).Rotation());
	}
	if (Pc->GetViewTarget() != Cam) Pc->SetViewTarget(Cam);
	T += Dt;
	Wait -= Dt;
	if (T < 8.f) return;
	const FFlVec Me{ S.X, S.Y }, To{ S.Tx - S.X, S.Ty - S.Y };
	auto Sees = [&](const FFlVec& P, double Reach) { const FFlVec D = P - Me; const double L = D.Size2D(); return L > 2.0 && L < Reach && (D.X * To.X + D.Y * To.Y) / (L * To.Size2D()) > 0.8; };
	auto Now = [&]()
	{
		if (S.Kind == 1) for (const FFlVehicle& V : Sim->Traffic.Vehicles) if (V.V > 0.5f && Sees(V.Middle(), 28.0)) return true;
		if (S.Kind == 2) for (const FFlPerson& Q : Crowd.People) if (Q.State == FFlPerson::InRank && Q.V > 0.5f && Sees(Q.P, 16.0)) return true;
		if (S.Kind == 6) for (const FFlPerson& Q : Crowd.People) if (Q.V > 0.5f && FCStringAnsi::Strcmp(Q.Clip, "carry_walk") == 0 && Sees(Q.P, 14.0)) return true;
		if (S.Kind == 4) for (const FFlPerson& Q : Crowd.People) if (Q.V > 0.5f && Sees(Q.P, 12.0)) return true;
		if (S.Kind == 5) for (const FFlPerson& Q : Crowd.People) if (Q.Check >= 0 && Sees(Q.P, 30.0)) return true;
		return S.Kind == 0 || S.Kind == 3;
	};
	bool bNow = Now();
	// nobody here: the island goes on without pictures until somebody comes, then half a second to settle
	for (int32 i = 0; !bNow && i < 40; ++i)
	{
		Sim->Dt = 0.05f;
		Sim->Launch();
		Sim->Step.Wait();
		T += 0.05f;
		if ((bNow = Now()) == true) { Wait = 0.5f; }
	}
	if (bNow && Wait <= 0.f) { Wait = S.Every; Picture(S.Name); ++Shots; }
	if (Shots >= S.Num || T > 600.f) { UE_LOG(LogTemp, Display, TEXT("FortScenes: %s, %d pictures"), S.Name, Shots); ++At; Shots = 0; T = 0.f; }
}

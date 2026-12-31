// -fortvisit: a visit without anybody at the controls, to check what the garrison does. The aircraft is moved by hand: low over the camp, down on the runway,
// after the follow-me car to the stand; then on foot to a barrier and to somebody who works. Pictures in Saved/Screenshots/visit_*.png,
// findings in the log ("FortVisit: ok" or "FortVisit: FAILED"); quits at the end.
#include "FortLife.h"

#include "CessnaPawn.h"
#include "FlightDayNight.h"
#include "FortLifeRun.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "FortState.h"
#include "GameFramework/PlayerController.h"
#include "ProceduralMeshComponent.h"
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
		int32 Runs = 0, AtWork = 0, Lined = 0, Before = 0;
		double Crew = 1e9;
		int32 Loose = 0;          // pictures in which a driver, a wheel or somebody of the crew was drawn without his vehicle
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
	if (Frame > 5) C.Loose += Loose() > 0;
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
		if (UFortState* St = UFortState::Get(this)) St->bHostile = false;      // no rockets at this aircraft; the alarm is ordered below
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
		C.Phase = 10;
	}
	else if (C.Phase >= 10 && C.Phase <= 12)     // alarm, giving up, the usual day again; seen from a wide turn over the camp
	{
		const float A = C.All * 0.12f;
		C.P = { -480 + 420 * FMath::Cos(A), 120 + 420 * FMath::Sin(A), 0 };
		C.Heading = A + HALF_PI;
		C.V = 50.f;
		Put(150.0, 0);
		auto Count = [&Crowd](TFunctionRef<bool(const FFlPerson&)> F) { int32 N = 0; for (const FFlPerson& Q : Crowd.People) N += F(Q); return N; };
		const int32 Outside = Count([](const FFlPerson& Q) { return Q.Post < 0 && Q.State != FFlPerson::Inside; });
		int32 Rolling = 0;
		for (const FFlVehicle& V : Sim->Traffic.Vehicles) Rolling += V.V > 0.2f;
		if (C.Phase == 10)
		{
			if (C.T <= Dt * 1.5f) { C.Before = Outside; MoodForced = 1; }
			C.Runs = FMath::Max(C.Runs, Count([](const FFlPerson& Q) { return Is(Q.Clip, "run"); }));
			C.AtWork = FMath::Max(C.AtWork, Count([&Crowd](const FFlPerson& Q) { return Q.Post >= 0 && Q.State == FFlPerson::Staying && Q.Duty >= 0 && Crowd.GroupNames[Q.Duty].compare(0, 7, "werfer_") == 0; }));
			FakeFire = C.T > 9.f && C.T < 20.f ? 1u << 2 : 0;
			Shoot(TEXT("alarm"), 4.f);
			if (C.T < 80.f) return;
			for (const FFlPerson& Q : Crowd.People) if (Q.State != FFlPerson::Inside) for (const FFlCrowd::FSite& L : Crowd.Sites) C.Crew = FMath::Min(C.Crew, FFlVec::Dist2D(Q.P, L.P));
			UE_LOG(LogTemp, Display, TEXT("FortVisit: ways at most %.1f s behind, pictures of %.0f ms"), Sim->MostBehind, Dt * 1000.f);
			Must(Sirens == 1, TEXT("one siren"));
			Must(C.Runs >= 12, FString::Printf(TEXT("%d people run at the same time, %d were outside"), C.Runs, C.Before));
			Must(C.AtWork >= 10, FString::Printf(TEXT("%d of the crews get their launchers ready"), C.AtWork));
			Must(Outside == 0, FString::Printf(TEXT("%d still outside after 80 s"), Outside));
			Must(C.Crew > 38.0, FString::Printf(TEXT("nobody nearer to a launcher than %.0f m"), C.Crew));
			Must(Rolling <= 1, FString::Printf(TEXT("%d vehicles still drive"), Rolling));
			MoodForced = 2;
			Next();
		}
		else if (C.Phase == 11)
		{
			C.Lined = FMath::Max(C.Lined, Count([](const FFlPerson& Q) { return Q.Party >= 0 && Q.Spot == Q.Party && Q.State == FFlPerson::Staying; }));
			Shoot(TEXT("give_up"), 10.f);
			if (C.T < 80.f) return;
			int32 Hang = 0;
			for (const FCloth& K : Cloths) Hang += K.Out >= 1.f && K.Mesh->IsVisible();
			Must(C.Lined >= 30, FString::Printf(TEXT("%d line up and wave"), C.Lined));
			Must(Hang == Cloths.Num() && Hang >= 5, FString::Printf(TEXT("%d of %d sheets and long johns hang on the lines"), Hang, Cloths.Num()));
			Next();
		}
		else
		{
			Shoot(TEXT("after"), 30.f);
			if (C.T < 110.f) return;
			Must(Crowd.PartyLeft <= 0.f && Outside > C.Before * 0.7f, FString::Printf(TEXT("the usual day again: %d outside, before the alarm %d"), Outside, C.Before));
			Must(Rolling > 0, FString::Printf(TEXT("%d vehicles drive again"), Rolling));
			C.Phase = 1;      // from here on as with a peaceful garrison
			Next();
			C.P = { -900, -1900, 0 };
			C.Heading = HALF_PI;
			C.V = 65.f;
		}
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
		if (C.Phase == 5 && !C.bSaluted)
			for (const FFlPerson& Q : Crowd.People)
				if (Q.Role == "guard") UE_LOG(LogTemp, Display, TEXT("FortVisit: guard at (%.1f %.1f), %.0f m from the barrier, %.1f m from the visitor, state %d, clip %s, react %.1f, calm %.1f"), Q.P.X, Q.P.Y,
					Bar ? FFlVec::Dist2D(Q.P, Bar->P) : -1.0, FFlVec::Dist2D(Q.P, C.Place), int32(Q.State), UTF8_TO_TCHAR(Q.Clip), Q.React, Q.Calm);
		if (C.Phase == 5) { Must(C.bOpened, TEXT("the barrier opens for somebody on foot")); Must(C.bSaluted, TEXT("the guard salutes")); }
		else Must(C.Lines > 0, FString::Printf(TEXT("%d lines said"), C.Lines));
		Next();
	}
	else if (C.T > 2.f)
	{
		Must(C.Loose == 0, FString::Printf(TEXT("nobody sits in the air without his vehicle (%d pictures)"), C.Loose));
		// the places as they are in the level: something to sit on under everybody who sits, a piece of work before everybody who works
		int32 Air = 0, Empty = 0;
		// the benches under the nets and at the scoreboard have no collision: there the thing itself has to stand round the place
		TArray<TPair<FTransform, FBox>> Benches;
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
			It->ForEachComponent<UStaticMeshComponent>(false, [&Benches](const UStaticMeshComponent* M)
			{
				const UStaticMesh* Mesh = M->GetStaticMesh();
				if (!Mesh || !Mesh->GetName().Contains(TEXT("shade")) && !Mesh->GetName().Contains(TEXT("scoreboard"))) return;
				const UInstancedStaticMeshComponent* Many = Cast<UInstancedStaticMeshComponent>(M);
				for (int32 i = 0; i < (Many ? Many->GetInstanceCount() : 1); ++i)
				{
					FTransform T = M->GetComponentTransform();
					if (Many) Many->GetInstanceTransform(i, T, true);
					Benches.Add({ T, Mesh->GetBoundingBox() });
				}
			});
		FCollisionQueryParams Q(SCENE_QUERY_STAT(FortVisit), true);
		Q.AddIgnoredActor(this);
		for (size_t g = 0; g < Crowd.Groups.size(); ++g)
			for (const FFlSpot& S : Crowd.Groups[g])
			{
				const FFlVec D(FMath::Cos(S.Yaw), FMath::Sin(S.Yaw));
				double Low = 1e9;
				for (int32 k = 0; k < 8; ++k) Low = FMath::Min(Low, Crowd.Ground.HeightAt(S.P.X + 1.3 * FMath::Cos(k * PI / 4), S.P.Y + 1.3 * FMath::Sin(k * PI / 4)));
				auto W = [&](const FFlVec& P, double Z) { return UFortState::Centre + FVector(P.X, P.Y, Low + Z) * 100.0; };
				FHitResult Hit;
				if (Is(S.Clip.c_str(), "sit") || Is(S.Clip.c_str(), "sit_talk") || Is(S.Clip.c_str(), "table") || Is(S.Clip.c_str(), "eat") || Is(S.Clip.c_str(), "cards"))
				{
					if (GetWorld()->SweepSingleByObjectType(Hit, W(S.P, 1.0), W(S.P, 0.25), FQuat::Identity, FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllStaticObjects), FCollisionShape::MakeSphere(6.f), Q)) continue;
					if (Benches.ContainsByPredicate([&](const TPair<FTransform, FBox>& B) { return B.Value.IsInside(B.Key.InverseTransformPosition(W(S.P, 0.5))); })) continue;
					++Air;
				}
				else if (const double Reach = Is(S.Clip.c_str(), "engine") || Is(S.Clip.c_str(), "hose") ? 0.6 : Is(S.Clip.c_str(), "work") || Is(S.Clip.c_str(), "kneel") ? 0.55 : Is(S.Clip.c_str(), "bench") ? 0.45 : 0.0; Reach > 0.0)
				{
					// from the hips forwards, at three heights
					bool bHit = Is(S.Clip.c_str(), "kneel") && FMath::Abs(S.P.Y - 519.0) < 1.0;      // at the edge of the pit there is nothing to run into
					for (const double Z : { 0.4, 0.8, 1.1 })
						bHit |= GetWorld()->SweepSingleByObjectType(Hit, W(S.P, Z), W(S.P + D * (Reach + 0.25), Z), FQuat::Identity, FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllObjects), FCollisionShape::MakeSphere(8.f), Q);
					if (bHit) continue;
					++Empty;
				}
				else continue;
				UE_LOG(LogTemp, Display, TEXT("FortVisit: nothing there for %s at (%.1f %.1f), group %s"), UTF8_TO_TCHAR(S.Clip.c_str()), S.P.X, S.P.Y, UTF8_TO_TCHAR(Crowd.GroupNames[g].c_str()));
			}
		Must(Air == 0, FString::Printf(TEXT("a seat under everybody who sits (%d without)"), Air));
		Must(Empty == 0, FString::Printf(TEXT("a piece of work before everybody who works (%d without)"), Empty));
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

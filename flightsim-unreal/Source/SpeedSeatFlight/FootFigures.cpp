// The fight on foot: the soldiers with their weapons, helmets that fly off, and the weapon in the player's hands. Part of UFootFight.
#include "FootFight.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "FlightObstacles.h"
#include "FortPeople.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"

namespace
{
	constexpr float Hidden = 0.001f;
	constexpr int32 HelmetBit = 4, VestBit = 256, PackBit = 512, ScarfBit = 1024, Hats = 1 | 2 | 4 | 64;      // Tools/fort_people.json: gear

	/** Where the weapon is in the hands of a soldier (cm, he looks along X); the numbers of Tools/fort_people_foot.py. */
	FTransform GunOf(const FString& Clip)
	{
		if (Clip == TEXT("foot_aim")) return FTransform(FRotator(0, 0, 0), FVector(25, 11.5, 143.5));
		if (Clip == TEXT("foot_hide")) return FTransform(FRotator(62, -25, 0), FVector(33, 10, 74));
		if (Clip == TEXT("foot_flinch")) return FTransform(FRotator(20, -22, 0), FVector(24, 14, 130));
		return FTransform(FRotator(34, -58, 0), FVector(23, 12, 108));
	}

	/** As many instances as places; the others vanish. */
	void Fill(UInstancedStaticMeshComponent* C, const TArray<FTransform>& T)
	{
		if (!C || !C->GetStaticMesh()) return;
		while (C->GetInstanceCount() < T.Num()) C->AddInstance(T[C->GetInstanceCount()], true);
		bool bDirty = false;
		for (int32 K = 0; K < C->GetInstanceCount(); ++K)
		{
			FTransform Old;
			C->GetInstanceTransform(K, Old, true);
			const bool bOff = K >= T.Num(), bWasOff = Old.GetScale3D().X < 0.01;
			if (bOff && bWasOff) continue;
			C->UpdateInstanceTransform(K, bOff ? FTransform(FQuat::Identity, Old.GetLocation(), FVector(Hidden)) : T[K], true, false, bOff || bWasOff);
			bDirty = true;
		}
		if (bDirty) C->MarkRenderInstancesDirty();
	}
}

/** Everything that is needed for a fight, when the first one begins. */
void UFootFight::Prepare()
{
	if (bReady) return;
	bReady = true;
	FActorSpawnParameters Sp;
	Sp.ObjectFlags |= RF_Transient;
	Holder = GetWorld()->SpawnActor<AActor>(Sp);
	USceneComponent* Root = NewObject<USceneComponent>(Holder);
	Holder->SetRootComponent(Root);
	Root->RegisterComponent();
	for (const TCHAR* Name : FFortPeople::Soldiers())
	{
		Figures.Add(FFortPeople::Make(Holder, Name));
		if (Figures.Last()) Figures.Last()->SetHasPerInstancePrevTransforms(true);
	}
	Spare.SetNum(Figures.Num());
	auto Load = [](const TCHAR* Name) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Fort/Foot/%s.%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet); };
	auto Many = [&](const TCHAR* Name)
	{
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Holder);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Load(Name));
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetHasPerInstancePrevTransforms(true);
		C->SetupAttachment(Root);
		C->RegisterComponent();
		return C;
	};
	Guns = Many(TEXT("SM_FootGun"));
	Loose = Many(TEXT("SM_FootHelmet"));
	Nuts = Many(TEXT("SM_FootCoconut"));
	for (const TCHAR* Name : { TEXT("SM_FootRifleHands"), TEXT("SM_FootBlunderHands"), TEXT("SM_FootCoconutHand") })
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Holder);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Load(Name));
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCastShadow(false);
		C->SetupAttachment(Root);
		C->RegisterComponent();
		C->SetVisibility(false);
		Hands.Add(C);
	}
	Connect();
}

void UFootFight::Free(FShown& S)
{
	if (S.Figure < 0 || !Figures[S.Figure]) return;
	Figures[S.Figure]->UpdateInstanceTransform(S.Instance, FTransform(FQuat::Identity, S.Last.GetLocation(), FVector(Hidden)), true, true, true);
	Spare[S.Figure].Add(S.Instance);
}

void UFootFight::ShowPeople(float Dt)
{
	uint32 Dirty = 0;
	for (TPair<int32, FShown>& X : Shown) X.Value.bSeen = false;
	TArray<FTransform> GunAt;
	for (const FFootEnemy& E : Rules.Enemies)
	{
		FShown* S = Shown.Find(E.Id);
		const float Size = E.Kind == EFootKind::Heavy ? 1.12f : E.Kind == EFootKind::Officer ? 1.04f : 0.97f + 0.015f * (E.Id % 4);
		if (!S)
		{
			S = &Shown.Add(E.Id);
			S->Figure = E.Kind == EFootKind::Heavy ? 0 : (E.Id * 5 + 1) % FMath::Max(Figures.Num(), 1);
			S->Z = float(E.Pos.Z);
			S->Last = FTransform(FRotator(0, E.YawDeg, 0), E.Pos, FVector(Size));
			UInstancedStaticMeshComponent* C = Figures.IsValidIndex(S->Figure) ? Figures[S->Figure].Get() : nullptr;
			if (!C) S->Figure = -1;
			else if (Spare[S->Figure].Num())
			{
				S->Instance = Spare[S->Figure].Pop();
				C->UpdateInstanceTransform(S->Instance, S->Last, true, false, true);
			}
			else S->Instance = FFortPeople::Add(C, S->Last, FFortLook(), TEXT("stand"));
			S->bHelmet = !E.bHelmet;      // so that the look below is set
		}
		S->bSeen = true;
		if (S->Figure < 0) continue;
		UInstancedStaticMeshComponent* C = Figures[S->Figure];
		const uint32 Mine = 1u << S->Figure;
		if (S->bHelmet != E.bHelmet)
		{
			S->bHelmet = E.bHelmet;
			FFortLook L = FFortPeople::RandomLook(FFortPeople::Soldiers()[S->Figure], E.Id);
			L.Gear = (L.Gear & ~(Hats | PackBit)) | (E.bHelmet ? HelmetBit : 0) | (E.Kind != EFootKind::Soldier ? VestBit : 0);
			if (E.Kind == EFootKind::Officer) { L.Top = FVector3f(0.55f, 0.05f, 0.03f); L.Gear |= ScarfBit; }      // the chief is the one in red
			if (E.Kind == EFootKind::Heavy) L.Top = L.Low = FVector3f(0.05f, 0.07f, 0.12f);
			FFortPeople::SetLook(C, S->Instance, L);
			Dirty |= Mine;
		}
		// what he does
		const TCHAR* Clip = TEXT("foot_hide");
		float Speed = -1.f, Phase = -1.f;
		switch (E.Do)
		{
		case EFootDo::Run: if (E.Vel.SizeSquared2D() > 100.0) { Clip = TEXT("foot_run"); Speed = FMath::RoundToFloat(float(E.Vel.Size2D()) * 0.05f) * 0.2f; } break;
		case EFootDo::Hide: break;
		case EFootDo::Aim: case EFootDo::Shoot: Clip = TEXT("foot_aim"); break;
		case EFootDo::Flinch: Clip = TEXT("foot_flinch"); Phase = 0.f; break;
		case EFootDo::Tumble: Clip = TEXT("foot_tumble"); Phase = 0.f; break;
		case EFootDo::Dazed: Clip = TEXT("foot_dazed"); break;
		case EFootDo::GiveUp: Clip = TEXT("foot_giveup"); break;
		}
		const bool bAgain = E.Do == EFootDo::Flinch && E.DoFor < S->DoFor;      // hit again while he still jerks
		S->DoFor = E.DoFor;
		if (S->Clip != Clip || bAgain || !FMath::IsNearlyEqual(Speed, S->Speed, 0.05f))
		{
			S->Clip = Clip;
			S->Speed = Speed;
			S->bRest = false;
			FFortPeople::Play(C, S->Instance, Clip, Speed, Phase);
			Dirty |= Mine;
		}
		if (S->bRest) continue;
		// on the real ground, not on the grid of one metre
		FVector At = E.Pos;
		FHitResult H;
		if (GetWorld()->LineTraceSingleByObjectType(H, At + FVector(0, 0, 70), At - FVector(0, 0, 120), FFlightObstacles::Solid(), FCollisionQueryParams(SCENE_QUERY_STAT(FootFeet), false))) At.Z = H.ImpactPoint.Z;
		S->Z = FMath::Abs(S->Z - At.Z) > 60.0 ? float(At.Z) : FMath::FInterpTo(S->Z, float(At.Z), Dt, 16.f);
		At.Z = S->Z;
		S->Jerk = FMath::Max(S->Jerk - Dt * 7.f, 0.f);
		const FTransform T(FRotator(E.Do == EFootDo::Shoot ? S->Jerk * 3.f : 0.f, E.YawDeg, 0), At, FVector(Size));
		S->bRest = E.Do == EFootDo::Dazed && E.DoFor > 1.f;      // sits there from now on and costs nothing
		C->UpdateInstanceTransform(S->Instance, T, true, false, S->bRest);
		Dirty |= Mine;
		S->Last = T;
		if (E.IsUp()) GunAt.Add(GunOf(Clip) * T);
	}
	for (auto It = Shown.CreateIterator(); It; ++It) if (!It.Value().bSeen) { Free(It.Value()); It.RemoveCurrent(); }
	for (int32 K = 0; K < Figures.Num(); ++K) if ((Dirty >> K & 1) && Figures[K]) Figures[K]->MarkRenderInstancesDirty();
	Fill(Guns, GunAt);

	TArray<FTransform> Things;
	for (const FFootShot& S : Rules.Shots) if (S.Weapon == EFootWeapon::Coconut && !S.bEnemy) Things.Add(FTransform(FRotator(S.Age * 400.f, S.Age * 170.f, 0), S.Pos));
	Fill(Nuts, Things);
	Things.Reset();
	for (int32 K = Helmets.Num() - 1; K >= 0; --K)
	{
		FHelmet& X = Helmets[K];
		if ((X.Age += Dt) > 9.f) { Helmets.RemoveAt(K); continue; }
		X.V.Z -= 980.f * Dt;
		X.P += X.V * Dt;
		X.R += X.Spin * Dt;
		if (X.P.Z < X.Floor && X.V.Z < 0.f)
		{
			X.P.Z = X.Floor;
			if (X.V.Z < -90.f && ++X.Clanks <= 3) Sound(TEXT("clank"), &X.P, 1.f / X.Clanks);
			X.V = FVector(X.V.X * 0.55, X.V.Y * 0.55, FMath::Abs(X.V.Z) * 0.42);
			X.Spin *= 0.5f;
			if (X.V.Z < 45.f) { X.V = FVector::ZeroVector; X.Spin = FRotator::ZeroRotator; X.R = FRotator(0, X.R.Yaw, 0); }
		}
		Things.Add(FTransform(X.R, X.P));
	}
	Fill(Loose, Things);
}

/** The weapon in the player's hands, right after the camera has been placed. */
void UFootFight::ShowHands(float Dt)
{
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FFootPlayer& P = Rules.Player;
	ThrowAge += Dt;
	Sway *= FMath::Exp(-Dt * 9.f);
	SwayY *= FMath::Exp(-Dt * 9.f);
	KickBack *= FMath::Exp(-Dt * (P.Weapon == EFootWeapon::Blunderbuss ? 6.f : 15.f));
	const bool bShow = Cam && Rules.Phase == EFootPhase::Fight;
	const float Speed = float(Vel.Size2D()), Aim = FMath::SmoothStep(0.f, 1.f, P.Aim);
	BobAt += Dt * FMath::Clamp(Speed / 100.f, 0.f, 7.f) * 1.55f;
	const float Bob = FMath::Clamp(Speed / 400.f, 0.f, 1.2f) * FMath::Lerp(1.f, 0.15f, Aim);
	const bool bRun = Speed > 350.f && P.SinceShot > 0.4f && P.Aim < 0.1f && P.Reload <= 0.f;
	Runs = FMath::FInterpTo(Runs, bRun ? 1.f : 0.f, Dt, 9.f);
	const int32 Which = ThrowAge < 0.32f ? 2 : P.Weapon == EFootWeapon::Blunderbuss ? 1 : 0;
	for (int32 K = 0; K < Hands.Num(); ++K)
	{
		UStaticMeshComponent* C = Hands[K];
		const bool bThis = bShow && K == Which;
		if (C->IsVisible() != bThis) C->SetVisibility(bThis);
		if (!bThis) continue;
		// from the eye, cm: ahead, right, up. The mesh has its grip at the origin and the sights 9.2 (blunderbuss 10.4) above it
		FVector At = FMath::Lerp(FVector(34, 13, -15), FVector(36, 0, K == 1 ? -10.4 : -9.2), Aim);
		At += FVector(-7.0 * KickBack, FMath::Sin(BobAt) * 0.9 * Bob - Sway * 0.5 * (1.f - Aim), FMath::Abs(FMath::Cos(BobAt)) * 0.9 * Bob - SwayY * 0.4 * (1.f - Aim));
		FRotator R(7.f * KickBack * (1.f - 0.8f * Aim), Sway * 0.8f * (1.f - Aim), Sway * 1.4f);
		if (P.Switch > 0.f)
		{
			const float Down = FMath::Sin(P.Switch * PI);
			At.Z -= 26.0 * Down;
			R.Pitch -= 35.f * Down;
		}
		if (P.Reload > 0.f)
		{
			const float In = FMath::SmoothStep(0.f, 0.18f, P.Reload) * (1.f - FMath::SmoothStep(0.82f, 1.f, P.Reload));
			At += FVector(-3, -4, -7.0 + 1.4 * FMath::Abs(FMath::Sin(P.Reload * PI * 3.f))) * In;
			R += FRotator(24.f, -18.f, -32.f + 9.f * FMath::Sin(P.Reload * 28.f)) * In;
		}
		At += FVector(-4, -3, -4) * Runs;
		R += FRotator(-14.f, -26.f, 0.f) * Runs;
		if (K == 2)
		{
			const float X = ThrowAge / 0.32f;
			At = FVector(20.0 + 40.0 * FMath::Sin(X * PI * 0.5f), 17.0 - 10.0 * X, -4.0 + 14.0 * FMath::Sin(X * PI) - 34.0 * X * X);
			R = FRotator(50.f - 130.f * X, 0, 0);
		}
		const FQuat View = Cam->GetCameraRotation().Quaternion();
		C->SetWorldTransform(FTransform(View * R.Quaternion(), Cam->GetCameraLocation() + View.RotateVector(At * HandSize), FVector(HandSize)));
	}
}

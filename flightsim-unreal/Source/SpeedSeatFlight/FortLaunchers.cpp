#include "FortLaunchers.h"

#include "Camera/PlayerCameraManager.h"
#include "CessnaPawn.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EurofighterRig.h"
#include "FortLevel.h"
#include "FortState.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
	// where the parts turn, cm (Tools/fort_vehicle_desk/heavy.py: PIVOT_TABLE, PIVOT_ARM, PARKED, RAILS)
	const FVector LauncherTableAt(-240, 0, 143), LauncherArmAt(-135, 0, 117), RocketOnRail(115, 0, 60);
	constexpr float ParkedPitch = 18.f, LowestPitch = 12.f, SteepestPitch = 65.f, RocketNose = 229.f;
	const float RailY[4] = { -42.f, 42.f, 126.f, -126.f };          // the last of them leaves first
	constexpr float TurnSpeed = 55.f, RaiseSpeed = 32.f;            // degrees a second
	constexpr float LauncherCull = 250000.f, WreckCull = 400000.f, SlideTime = 0.8f;

	// under the wings of the jet, cm: two pylons a side, each with two rails; the outer missiles leave first
	const FVector PylonAt[4] = { FVector(-160, 356, -53), FVector(-160, -356, -53), FVector(-235, 472, -51), FVector(-235, -472, -51) };
	const FVector UnderPylon[2] = { FVector(10, 20, -62), FVector(10, -20, -62) };

	const TCHAR* SiteName(int32 Id)
	{
		static const TCHAR* const N[] = { TEXT("Werfer"), TEXT("Nordkap"), TEXT("Westkap"), TEXT("Mole"), TEXT("Gipfel"), TEXT("Ostküste"), TEXT("Südost") };
		return N[Id >= 1 && Id <= 6 ? Id : 0];
	}

	/** Calls Do(id, actor) for every lorry that carries the tag. */
	template <typename F> void EachLorry(const UObject* Context, F Do)
	{
		const UFortLevel* L = UFortLevel::Get(Context);
		if (!L || !L->IsReady() || !L->Level()) return;
		for (AActor* A : L->Level()->Actors)
		{
			if (!A) continue;
			for (const FName& Tag : A->Tags)
			{
				FString Id = Tag.ToString();
				if (Id.RemoveFromStart(TEXT("FortLauncher:"))) Do(FCString::Atoi(*Id), A);
			}
		}
	}

	const FString& LauncherPose()
	{
		static const FString P = [] { FString S; FParse::Value(FCommandLine::Get(), TEXT("fortlauncherpose="), S); return S; }();
		return P;
	}

	float TurnToward(float From, float To, float Step) { return From + FMath::Clamp((To - From) * 0.5f, -Step, Step); }

	void FillInstances(UInstancedStaticMeshComponent* C, const TArray<FTransform>& Now, const TArray<FTransform>& Before)
	{
		if (!C) return;
		if (C->GetInstanceCount() != Now.Num())
		{
			C->ClearInstances();
			if (Now.Num()) C->AddInstances(Now, false, true);
		}
		if (Now.Num()) C->BatchUpdateInstancesTransforms(0, Now, Before, false, true, true);
		C->SetVisibility(Now.Num() > 0);
	}
}

int32 FFortLaunchers::FindSites(UFortState& State)
{
	TArray<FFortSite> Found;
	EachLorry(&State, [&Found](int32 Id, AActor* A)
	{
		FFortSite S;
		S.Id = Id;
		S.Name = SiteName(Id);
		S.Pos = A->GetActorLocation();
		S.AimYawDeg = FRotator::ClampAxis(A->GetActorRotation().Yaw);
		S.AimPitchDeg = ParkedPitch;
		Found.Add(S);
	});
	Found.Sort([](const FFortSite& A, const FFortSite& B) { return A.Id < B.Id; });
	if (Found.Num()) State.Sites = MoveTemp(Found);
	return Found.Num() ? Found.Num() : State.Sites.Num();
}

bool FFortLaunchers::Muzzle(const UWorld* World, int32 SiteId, FVector& Pos, FVector& Dir)
{
	const UFortLaunchers* L = World ? World->GetSubsystem<UFortLaunchers>() : nullptr;
	return L && L->Muzzle(SiteId, Pos, Dir);
}

// ---------------------------------------------------------------- build

UStaticMeshComponent* UFortLaunchers::Add(const TCHAR* Name, USceneComponent* Under, bool bMany, float Cull)
{
	const FString Path = FString::Printf(TEXT("/Game/Flight/Fort/Vehicles/SM_Fort%s.SM_Fort%s"), Name, Name);
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!M) { UE_LOG(LogTemp, Warning, TEXT("FortLaunchers: %s is missing"), *Path); return nullptr; }
	UStaticMeshComponent* C = bMany ? NewObject<UInstancedStaticMeshComponent>(Holder) : NewObject<UStaticMeshComponent>(Holder);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	if (Cull > 0) C->SetCullDistance(Cull);
	if (UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C)) I->SetHasPerInstancePrevTransforms(true);
	C->SetupAttachment(Under ? Under : Holder->GetRootComponent());
	C->RegisterComponent();
	Kept.Add(C);
	return C;
}

void UFortLaunchers::Build()
{
	bBuilt = true;
	FActorSpawnParameters P;
	P.ObjectFlags |= RF_Transient;
	Holder = GetWorld()->SpawnActor<AActor>(P);
	USceneComponent* Root = NewObject<USceneComponent>(Holder);
	Root->SetMobility(EComponentMobility::Movable);
	Holder->SetRootComponent(Root);
	Root->RegisterComponent();
	EachLorry(this, [this](int32 Id, AActor* A)
	{
		FRig R;
		R.Id = Id;
		R.Lorry = A;
		R.Base = FTransform(A->GetActorRotation(), A->GetActorLocation());
		R.Pitch = ParkedPitch;
		R.Slide = SlideTime;
		R.Table = Add(TEXT("Launcher_Table"), nullptr, false, LauncherCull);
		R.Arm = Add(TEXT("Launcher_Arm"), R.Table, false, LauncherCull);
		R.Wash = Add(TEXT("Launcher_Wash"), nullptr, false, 60000.f);
		R.Rockets = Cast<UInstancedStaticMeshComponent>(Add(TEXT("Launcher_Rocket"), R.Arm, true, LauncherCull));
		if (!R.Table || !R.Arm || !R.Rockets) return;
		R.Table->SetWorldTransform(FTransform(LauncherTableAt) * R.Base);
		R.Arm->SetRelativeLocationAndRotation(LauncherArmAt, FRotator(ParkedPitch, 0, 0));
		if (R.Wash) R.Wash->SetWorldTransform(R.Base);
		Load(R);
		Rigs.Add(R);
	});
	FlyRockets = Cast<UInstancedStaticMeshComponent>(Add(TEXT("Fly_Rocket"), nullptr, true, 0));
	FlyMissiles = Cast<UInstancedStaticMeshComponent>(Add(TEXT("Fly_Missile"), nullptr, true, 0));
	FlyFlares = Cast<UInstancedStaticMeshComponent>(Add(TEXT("Fly_Flare"), nullptr, true, 0));
	for (UInstancedStaticMeshComponent* C : { FlyRockets.Get(), FlyMissiles.Get(), FlyFlares.Get() }) if (C) { C->SetVisibility(false); C->SetCastShadow(false); }
	UE_LOG(LogTemp, Display, TEXT("FortLaunchers: %d launchers"), Rigs.Num());
}

void UFortLaunchers::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	AfterTickHandle = FWorldDelegates::OnWorldPostActorTick.AddUObject(this, &UFortLaunchers::AfterTick);
}

void UFortLaunchers::Deinitialize()
{
	FWorldDelegates::OnWorldPostActorTick.Remove(AfterTickHandle);
	Rigs.Reset();
	Super::Deinitialize();
}

// ---------------------------------------------------------------- launchers

void UFortLaunchers::Load(FRig& R)
{
	// a rocket that comes back slides up its rail from behind
	const float Back = -260.f * FMath::Square(1.f - FMath::Clamp(R.Slide / SlideTime, 0.f, 1.f));
	TArray<FTransform> T;
	for (int32 I = 0; I < R.Loaded; ++I) T.Add(FTransform(RocketOnRail + FVector(Back, RailY[I], 0)));
	FillInstances(R.Rockets, T, T);
}

void UFortLaunchers::ShowRig(FRig& R, const FFortSite* S, const FVector& Eye, float Dt, bool bAlarm)
{
	const bool bAlive = !S || S->bAlive;
	if (bAlive != R.bAlive)
	{
		R.bAlive = bAlive;
		if (!bAlive && !R.Wreck)
		{
			R.Wreck = Add(TEXT("Launcher_Wreck"), nullptr, false, WreckCull);
			if (R.Wreck) R.Wreck->SetWorldTransform(R.Base);
		}
		if (R.Wreck) R.Wreck->SetVisibility(!bAlive);
		if (AActor* A = R.Lorry.Get()) if (UPrimitiveComponent* C = Cast<UPrimitiveComponent>(A->GetRootComponent())) C->SetVisibility(bAlive);      // its body stays: nobody walks through the wreck
		R.Table->SetVisibility(bAlive);
		R.Arm->SetVisibility(bAlive);
		R.Rockets->SetVisibility(bAlive && R.Loaded > 0);
		R.bWash = !bAlive;                                          // set below
	}
	if (!bAlive)
	{
		if (R.Wash) R.Wash->SetVisibility(false);
		R.bWash = false;
		return;
	}
	const float Yaw = S ? FMath::UnwindDegrees(S->AimYawDeg - R.Base.Rotator().Yaw) : 0.f, Pitch = S ? FMath::Clamp(S->AimPitchDeg, LowestPitch, SteepestPitch) : ParkedPitch;
	const bool bPark = !bAlarm && FMath::Abs(Yaw) < 1.f && FMath::Abs(R.Yaw) < 2.f && FMath::Abs(Pitch - ParkedPitch) < 2.f;
	if (R.Wash && R.bWash != bPark) R.Wash->SetVisibility(R.bWash = bPark);
	const float NewYaw = FMath::UnwindDegrees(R.Yaw + TurnToward(0.f, FMath::FindDeltaAngleDegrees(R.Yaw, Yaw), TurnSpeed * Dt)), NewPitch = TurnToward(R.Pitch, Pitch, RaiseSpeed * Dt);
	const bool bFar = FVector::DistSquared(Eye, R.Base.GetLocation()) > FMath::Square(double(LauncherCull) * 1.2);
	if (FMath::Abs(FMath::FindDeltaAngleDegrees(R.Yaw, NewYaw)) > 0.005f || FMath::Abs(NewPitch - R.Pitch) > 0.005f)
	{
		R.Yaw = NewYaw;
		R.Pitch = NewPitch;
		R.bMoved = true;
	}
	if (R.bMoved && !bFar)
	{
		R.bMoved = false;
		R.Table->SetRelativeRotation((R.Base.GetRotation() * FRotator(0, R.Yaw, 0).Quaternion()).Rotator());
		R.Arm->SetRelativeRotation(FRotator(R.Pitch, 0, 0));
	}
	const int32 Rockets = S ? FMath::Clamp(S->Rockets, 0, 4) : 4;
	if (Rockets != R.Loaded)
	{
		R.Slide = Rockets > R.Loaded && R.Loaded == 0 ? 0.f : SlideTime;
		R.Loaded = Rockets;
		Load(R);
	}
	else if (R.Slide < SlideTime)
	{
		R.Slide += Dt;
		Load(R);
	}
}

bool UFortLaunchers::Muzzle(int32 SiteId, FVector& Pos, FVector& Dir) const
{
	for (const FRig& R : Rigs) if (R.Id == SiteId)
	{
		const FTransform Arm = FTransform(FRotator(R.Pitch, 0, 0), LauncherArmAt) * FTransform(FRotator(0, R.Yaw, 0), LauncherTableAt) * R.Base;
		Pos = Arm.TransformPosition(RocketOnRail + FVector(RocketNose, RailY[FMath::Clamp(R.Loaded, 1, 4) - 1], 0));
		Dir = Arm.TransformVectorNoScale(FVector::ForwardVector);
		return true;
	}
	return false;
}

// ---------------------------------------------------------------- what flies

bool UFortLaunchers::Shown(uint32 Id, FTransform& Out) const
{
	const FFlown* F = Flown.Find(Id);
	if (F) Out = F->Last;
	return F != nullptr;
}

bool UFortLaunchers::Shown(uint32 Id, FVector& Pos) const
{
	const FFlown* F = Flown.Find(Id);
	if (F) Pos = F->Last.GetLocation();
	return F != nullptr;
}

void UFortLaunchers::AfterTick(UWorld* World, ELevelTick Type, float Dt)
{
	if (World != GetWorld() || !bBuilt) return;
	const UFortState* S = UFortState::Get(this);
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (S && Cam) ShowFlying(*S, Cam->GetCameraLocation(), Dt);
}

void UFortLaunchers::ShowFlying(const UFortState& S, const FVector& Eye, float Dt)
{
	if (S.Threats.Num() == 0 && S.Flares.Num() == 0 && Flown.Num() == 0 && Lights.Num() == 0) return;
	for (auto& P : Flown) P.Value.bSeen = false;
	for (auto& P : Lights) P.Value.bSeen = false;
	TArray<FTransform> Now[3], Before[3];
	auto Put = [&](TMap<uint32, FFlown>& Map, uint32 Id, int32 Kind, const FVector& Pos, const FVector& Vel, float Full, float Most)
	{
		const bool bNew = !Map.Contains(Id);
		FFlown& F = Map.FindOrAdd(Id);
		F.bSeen = true;
		F.Age = bNew ? 0.f : F.Age + Dt;
		// drawn larger than it is: it must be seen to be dodged. It leaves the rail as slim as it lay there.
		const float Size = Kind == 0 ? FFortThreat::Drawn(FVector::Dist(Eye, Pos), F.Age) : FMath::Clamp(float(FVector::Dist(Eye, Pos)) / Full, 1.f, Most), Grow = Kind == 0 ? FMath::Clamp(0.45f + F.Age * 1.4f, 0.45f, 1.f) : 1.f;
		FQuat Q = Vel.IsNearlyZero() ? F.Last.GetRotation() : Vel.ToOrientationQuat();
		if (Kind == 0) Q = Q * FQuat(FVector::ForwardVector, F.Age * 2.2f);      // the painted checks turn
		const FTransform T(Q, Pos, FVector(Size, Size * Grow, Size * Grow));
		Now[Kind].Add(T);
		Before[Kind].Add(bNew ? T : F.Last);
		F.Last = T;
	};
	for (const FFortThreat& T : S.Threats) Put(Flown, T.Id, T.bAtPlayer ? 0 : 1, T.Pos, T.Vel, 12000.f, 6.f);
	for (const FFortFlare& T : S.Flares) Put(Lights, T.Id, 2, T.Pos, T.Vel, 5000.f, 6.f);
	for (auto It = Flown.CreateIterator(); It; ++It) if (!It.Value().bSeen) It.RemoveCurrent();
	for (auto It = Lights.CreateIterator(); It; ++It) if (!It.Value().bSeen) It.RemoveCurrent();
	FillInstances(FlyRockets, Now[0], Before[0]);
	FillInstances(FlyMissiles, Now[1], Before[1]);
	FillInstances(FlyFlares, Now[2], Before[2]);
}

void UFortLaunchers::ShowJet(const UFortState& S)
{
	const ACessnaPawn* P = Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	const bool bJet = P && P->IsJet() && P->Eurofighter && S.Arms.MissilesFull > 0;
	const int32 Full = bJet ? FMath::Min(S.Arms.MissilesFull, 8) : 0, Left = FMath::Clamp(S.Arms.Missiles, 0, Full);
	if (Full && !JetRails)
	{
		JetRails = Cast<UInstancedStaticMeshComponent>(Add(TEXT("Fly_Rail"), P->Eurofighter, true, 30000.f));
		JetMissiles = Cast<UInstancedStaticMeshComponent>(Add(TEXT("Fly_Missile"), P->Eurofighter, true, 60000.f));
	}
	if (!JetRails || !JetMissiles || (Full == JetFull && Left == JetShown)) return;
	if (Full && JetRails->GetAttachParent() != P->Eurofighter)
		for (UStaticMeshComponent* C : { static_cast<UStaticMeshComponent*>(JetRails), static_cast<UStaticMeshComponent*>(JetMissiles) }) C->AttachToComponent(P->Eurofighter, FAttachmentTransformRules::KeepRelativeTransform);
	JetFull = Full;
	JetShown = Left;
	TArray<FTransform> Rails, Missiles;
	for (int32 I = 0; I < FMath::DivideAndRoundUp(Full, 2) && I < 4; ++I) Rails.Add(FTransform(PylonAt[I]));
	if (Rails.Num() % 2) Rails.Add(FTransform(PylonAt[Rails.Num()]));      // both sides alike
	for (int32 I = 0; I < Left; ++I)
	{
		// left, right, left, right on the inner pylons, then on the outer ones; the last of them leaves first
		const FVector& A = PylonAt[I / 4 * 2 + I % 2];
		FVector U = UnderPylon[(I / 2 + I) % 2];
		Missiles.Add(FTransform(A + U));
	}
	FillInstances(JetRails, Rails, Rails);
	FillInstances(JetMissiles, Missiles, Missiles);
}

// ---------------------------------------------------------------- every picture

void UFortLaunchers::Pose(UFortState& S) const
{
	const FString& P = LauncherPose();
	if (S.Sites.Num() == 0) FFortLaunchers::FindSites(S);
	if (P == TEXT("jet"))
	{
		S.Arms.MissilesFull = 6;
		S.Arms.Missiles = 5;
		return;
	}
	for (FFortSite& Q : S.Sites)
	{
		const FRig* R = Rigs.FindByPredicate([&Q](const FRig& X) { return X.Id == Q.Id; });
		if (!R) continue;
		if (P == TEXT("wreck")) { Q.bAlive = false; continue; }
		Q.AimYawDeg = R->Base.Rotator().Yaw + 70.f;
		Q.AimPitchDeg = 42.f;
		Q.Rockets = P == TEXT("three") || P == TEXT("fly") ? 3 : 4;
	}
	if (P == TEXT("fly") && S.Threats.Num() == 0)
		for (const FRig& R : Rigs)
			for (int32 I = 0; I < 3; ++I)
			{
				FFortThreat T;
				T.Id = 1000 + R.Id * 10 + I;
				T.Pos = R.Base.GetLocation() + FVector(0, 0, 2500 + 2500 * I) + R.Base.TransformVectorNoScale(FVector(0, 1500 * I, 0));
				T.Vel = R.Base.TransformVectorNoScale(FVector(3000, 26000, 9000));
				T.bAtPlayer = I != 1;
				S.Threats.Add(T);
			}
}

void UFortLaunchers::Tick(float Dt)
{
	Super::Tick(Dt);
	UFortState* S = UFortState::Get(this);
	const UFortLevel* L = UFortLevel::Get(this);
	if (!S || !L || !L->IsReady()) return;
	if (!bBuilt) Build();
	if (!LauncherPose().IsEmpty()) Pose(*S);
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FVector Eye = Cam ? Cam->GetCameraLocation() : FVector::ZeroVector;
	for (FRig& R : Rigs) ShowRig(R, S->Sites.FindByPredicate([&R](const FFortSite& Q) { return Q.Id == R.Id; }), Eye, Dt, S->Alert == EFortAlert::Alarm);
	ShowJet(*S);
}

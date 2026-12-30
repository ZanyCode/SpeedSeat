#include "FortLevel.h"

#include "Engine/Engine.h"
#include "Engine/Level.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "FlightObstacles.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "LandscapeProxy.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"

namespace
{
	/** -fortmap=/Game/Developers/... : a copy to try things on (Content/Python/build_fort.py, SSF_FORT_MAP) */
	const FString& FortMap()
	{
		static const FString Name = []
		{
			FString Other;
			return FParse::Value(FCommandLine::Get(), TEXT("fortmap="), Other) ? Other : FString(TEXT("/Game/Maps/Tormenta"));
		}();
		return Name;
	}
	constexpr float AfterStart = 1.5f;      // s: the first pictures of the main island come first
}

// Tools/make_fort.py: centre (1500, 11000) m, 5040 m wide
const FBox2D UFortLevel::Area(FVector2D(-102000.0, 848000.0), FVector2D(402000.0, 1352000.0));

UFortLevel* UFortLevel::Get(const UObject* WorldContext)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortLevel>() : nullptr;
}

ULevel* UFortLevel::Level() const { return Streaming ? Streaming->GetLoadedLevel() : nullptr; }

bool UFortLevel::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && W && W->IsGameWorld();
}

void UFortLevel::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	const TCHAR* Cmd = FCommandLine::Get();
	if (!World.GetMapName().Contains(TEXT("Island")) || FParse::Param(Cmd, TEXT("nofort")) || FParse::Param(Cmd, TEXT("bakescatter"))) return;
	if (!FPackageName::DoesPackageExist(FortMap()))
	{
		UE_LOG(LogTemp, Warning, TEXT("FortLevel: %s is missing, no military island"), *FortMap());
		return;
	}
	bWanted = true;
	Wait = AfterStart;
	FString List;
	if (FParse::Value(Cmd, TEXT("shotlist="), List) || FParse::Param(Cmd, TEXT("bench")) || FParse::Param(Cmd, TEXT("fortnow"))) Request(true);
}

void UFortLevel::Request(bool bNow)
{
	bWanted = false;
	bool bOk = false;
	Asked = FPlatformTime::Seconds();
	Streaming = ULevelStreamingDynamic::LoadLevelInstance(GetWorld(), FortMap(), FVector::ZeroVector, FRotator::ZeroRotator, bOk);
	if (!bOk || !Streaming)
	{
		UE_LOG(LogTemp, Warning, TEXT("FortLevel: %s cannot be loaded"), *FortMap());
		Streaming = nullptr;
		return;
	}
	if (bNow)
	{
		Streaming->bShouldBlockOnLoad = true;
		GetWorld()->FlushLevelStreaming();
	}
}

void UFortLevel::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (bReady) { ShowSea(); return; }
	if (bWanted && (Wait -= DeltaTime) <= 0.f) Request(false);
	if (!Streaming) return;
	Worst = FMath::Max(Worst, float(FApp::GetDeltaTime()));
	const ULevel* L = Streaming->GetLoadedLevel();
	if (!L || !L->bIsVisible) return;
	bReady = true;
	UE_LOG(LogTemp, Display, TEXT("FortLevel: the military island is there after %.1f s, %d actors, longest frame meanwhile %.0f ms"), FPlatformTime::Seconds() - Asked, L->Actors.Num(), Worst * 1000.f);
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (!It->ActorHasTag(TEXT("Ocean"))) continue;
		if (It->ActorHasTag(TEXT("FortOcean"))) FortSea = *It;
		else if (const AStaticMeshActor* S = Cast<AStaticMeshActor>(*It); S && S->GetStaticMeshComponent()->GetStaticMesh() && S->GetStaticMeshComponent()->GetStaticMesh()->GetName() == TEXT("SM_SeaGrid")) MainSea = *It;
	}
	FFlightObstacles::PlantsAdded(Streaming->GetLoadedLevel());      // its trees are obstacles too
	ShowSea();
	OnLoaded.Broadcast();
	if (FParse::Param(FCommandLine::Get(), TEXT("fortcheck"))) CheckOpenings();
}

// The editor keeps a second ground without openings, so only a running game can tell whether one gets in and down there.
void UFortLevel::CheckOpenings() const
{
	const ALandscapeProxy* Ground = nullptr;
	for (AActor* A : Level()->Actors) if (const ALandscapeProxy* G = Cast<ALandscapeProxy>(A)) { Ground = G; break; }
	if (!Ground) return;
	struct FAt { const TCHAR* Name; double X, Y; bool bOpen; };          // Tools/make_fort.py, OPEN: local metres
	for (const FAt& P : { FAt{ TEXT("blast door"), 479, 330, true }, FAt{ TEXT("silo"), 760, 60, true }, FAt{ TEXT("submarine pen"), 530, -330, true }, FAt{ TEXT("stairs of the pen"), 597.5, -297.5, true },
		FAt{ TEXT("beside the silo"), 780, 60, false }, FAt{ TEXT("runway"), -900, 150, false } })
	{
		FHitResult Hit;
		const FVector Top(150000.0 + P.X * 100.0, 1100000.0 + P.Y * 100.0, 40000.0);
		bool bGround = false;
		for (UActorComponent* C : Ground->GetComponents())
		{
			UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(C);
			bGround |= Body && Body->IsCollisionEnabled() && Body->LineTraceComponent(Hit, Top, Top - FVector(0, 0, 50000.0), FCollisionQueryParams());
		}
		UE_LOG(LogTemp, Display, TEXT("FortCheck: %s %s: %s"), P.Name, bGround != P.bOpen ? TEXT("ok") : TEXT("WRONG"), bGround ? *FString::Printf(TEXT("ground at %.1f m"), Hit.ImpactPoint.Z / 100.0) : TEXT("open"));
	}
}

// Two seas with the same waves; the second also knows the shores of this island. From the main island nobody can tell them apart, so it keeps its own.
void UFortLevel::ShowSea()
{
	AActor* Fort = FortSea.Get();
	AActor* Main = MainSea.Get();
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Fort || !Main || !Cam) return;
	const FVector P = Cam->GetCameraLocation();
	const double Slack = bFortSea ? 20000.0 : 0.0;          // no switching to and fro
	const bool bFort = P.Y > 520000.0 - Slack || (P.Z > 60000.0 - Slack && P.Y > 100000.0 - Slack);
	if (bFort == bFortSea && Fort->IsHidden() != bFort) return;
	bFortSea = bFort;
	Fort->SetActorHiddenInGame(!bFort);
	Main->SetActorHiddenInGame(bFort);
}

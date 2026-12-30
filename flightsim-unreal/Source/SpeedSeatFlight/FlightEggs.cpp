#include "FlightEggs.h"

#include "CessnaPawn.h"
#include "FlightBench.h"
#include "Engine/Level.h"
#include "EngineUtils.h"
#include "FlightDayNight.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"

namespace
{
	FString EggSettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }

	bool TagValue(const AActor* A, const TCHAR* Prefix, FString& Out)
	{
		for (const FName& T : A->Tags)
		{
			const FString S = T.ToString();
			if (S.StartsWith(Prefix)) { Out = S.RightChop(FCString::Strlen(Prefix)); return true; }
		}
		return false;
	}
}

AFlightEggs::AFlightEggs()
{
	PrimaryActorTick.bCanEverTick = true;
}

AFlightEggs* AFlightEggs::Get(const UWorld* W)
{
	for (TActorIterator<AFlightEggs> It(const_cast<UWorld*>(W)); It; ++It) return *It;
	return nullptr;
}

void AFlightEggs::BeginPlay()
{
	Super::BeginPlay();
	FConfigFile C;
	C.Read(EggSettingsPath());
	FString F;
	if (C.GetString(TEXT("eggs"), TEXT("found"), F))
	{
		TArray<FString> Ids;
		F.ParseIntoArray(Ids, TEXT(","));
		for (const FString& I : Ids) Found.Add(FName(*I));
	}
	for (TActorIterator<AActor> It(GetWorld()); It; ++It) Add(*It);
	// Isla Tormenta is a level of its own that arrives a little later
	LevelAdded = FWorldDelegates::LevelAddedToWorld.AddWeakLambda(this, [this](ULevel* Level, UWorld* World)
	{
		if (!Level || World != GetWorld()) return;
		for (AActor* A : Level->Actors) if (A) Add(A);
		UE_LOG(LogTemp, Display, TEXT("Easter eggs: %d with the new level"), Eggs.Num());
	});
	UE_LOG(LogTemp, Display, TEXT("Easter eggs: %d placed, %d found before"), Eggs.Num(), Found.Num());
}

void AFlightEggs::EndPlay(const EEndPlayReason::Type Reason)
{
	FWorldDelegates::LevelAddedToWorld.Remove(LevelAdded);
	Super::EndPlay(Reason);
}

void AFlightEggs::Add(AActor* A)
{
	FString V;
	const bool bNight = A->ActorHasTag(TEXT("NightOnly"));
	if (TagValue(A, TEXT("Anim:"), V))
	{
		TArray<FString> P;
		V.ParseIntoArray(P, TEXT(":"));
		FAnim An;
		An.A = A;
		An.Base = A->GetActorLocation();
		An.BaseRot = A->GetActorRotation();
		An.bNightOnly = bNight;
		if (P[0] == TEXT("spin")) An.Kind = 1;
		else if (P[0] == TEXT("bob")) { An.Kind = 2; An.P1 = P.Num() > 1 ? FCString::Atof(*P[1]) : 1.f; }
		else if (P[0] == TEXT("circle")) { An.Kind = 3; An.P1 = P.Num() > 1 ? FCString::Atof(*P[1]) : 50.f; An.P2 = P.Num() > 2 ? FCString::Atof(*P[2]) : 60.f; }
		else if (P[0] == TEXT("tentacle")) { An.Kind = 4; An.P1 = P.Num() > 1 ? FCString::Atof(*P[1]) : 0.f; }
		Anims.Add(An);
	}
	else if (bNight)
	{
		FAnim An; An.A = A; An.Kind = 0; An.bNightOnly = true; An.Base = A->GetActorLocation(); An.BaseRot = A->GetActorRotation();
		Anims.Add(An);
	}
	if (!A->ActorHasTag(TEXT("Egg")) || !TagValue(A, TEXT("EggId:"), V)) return;
	const FName Id(*V);
	if (Eggs.ContainsByPredicate([Id](const FEgg& Have) { return Have.Id == Id; })) return;
	FEgg E;
	E.Id = Id;
	E.Name = TagValue(A, TEXT("EggName:"), V) ? V : Id.ToString();
	E.Pos = A->GetActorLocation();
	if (TagValue(A, TEXT("EggR:"), V)) E.Radius = FCString::Atof(*V);
	if (TagValue(A, TEXT("EggAgl:"), V)) E.MaxAgl = FCString::Atof(*V);
	E.bNightOnly = bNight;
	Eggs.Add(E);
}

void AFlightEggs::Save() const
{
	if (FFlightBench::Active()) return;
	FConfigFile C;
	C.Read(EggSettingsPath());
	TArray<FString> Ids;
	for (const FName& N : Found) Ids.Add(N.ToString());
	C.SetString(TEXT("eggs"), TEXT("found"), *FString::Join(Ids, TEXT(",")));
	C.Dirty = true;
	C.Write(EggSettingsPath());
}

void AFlightEggs::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// photo runs (-shotlist=) freeze the animations at time 0, so a circling shark or turtle is where the proof
	// photo's camera expects it (Tools/egg_shots.py)
	static const bool bPhotoRun = FString(FCommandLine::Get()).Contains(TEXT("-shotlist="));
	if (!bPhotoRun) Time += DeltaSeconds;
	const bool bNight = AFlightDayNight::NightFactor > 0.5f;
	for (const FAnim& An : Anims)
	{
		AActor* A = An.A.Get();
		if (!A) continue;
		if (An.bNightOnly) A->SetActorHiddenInGame(!bNight);
		switch (An.Kind)
		{
		case 1: A->SetActorRotation(An.BaseRot + FRotator(0.f, Time * 40.f, 0.f)); A->SetActorLocation(An.Base + FVector(0, 0, 300.f * FMath::Sin(Time * 0.7f))); break;
		case 2: A->SetActorRotation(An.BaseRot + FRotator(3.f * An.P1 * FMath::Sin(Time * 0.9f), 0.f, 4.f * An.P1 * FMath::Sin(Time * 1.1f))); break;	// the material lifts it with the swell
		case 3:
		{
			const float Ang = Time / FMath::Max(An.P2, 1.f) * 2.f * PI;
			const FVector Off(FMath::Cos(Ang) * An.P1 * 100.f, FMath::Sin(Ang) * An.P1 * 100.f, 0.f);
			A->SetActorLocation(An.Base + Off);
			A->SetActorRotation(FRotator(0.f, FMath::RadiansToDegrees(Ang) + 90.f, 0.f));
			break;
		}
		case 4: A->SetActorRotation(An.BaseRot + FRotator(4.f * FMath::Sin(Time * 0.8f + An.P1), 4.f * FMath::Sin(Time * 0.5f + An.P1 * 1.7f), 0.f)); break;
		default: break;
		}
	}

	const ACessnaPawn* P = Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (!P || P->Model.bCrashed) return;
	const FVector Loc = P->GetActorLocation();
	for (const FEgg& E : Eggs)
	{
		if (Found.Contains(E.Id) || (E.bNightOnly && !bNight)) continue;
		if (FVector::Dist(Loc, E.Pos) > E.Radius * 100.f) continue;
		if (P->AltitudeAglM > E.MaxAgl) continue;
		Found.Add(E.Id);
		Save();
		Message = FString::Printf(TEXT("Gefunden: %s   (%d / %d)"), *E.Name, Found.Num(), Eggs.Num());
		MessageTime = Time;
		UE_LOG(LogTemp, Display, TEXT("Easter egg found: %s"), *E.Name);
	}
}

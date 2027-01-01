#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FlightLife.generated.h"

class UStaticMeshComponent;

/**
 * Moving life around the island, driven by anchor actors that Content/Python/places.py places with tags:
 *   "LifeBoats:<count>:<radius m>"            boats cruising on loops, with a wake
 *   "LifeBirds:<count>:<radius m>:<height m>:<gull|frigate>"  a flock circling; scatters when the aircraft flies through
 *   "LifeDolphins:<count>:<radius m>"         dolphins leaping out of the water now and then
 */
UCLASS()
class SPEEDSEATFLIGHT_API AFlightLife : public AActor
{
	GENERATED_BODY()
public:
	AFlightLife();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	void AddJettyRamp();      // HarbourRamp.cpp

	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts;

private:
	struct FBoat { UStaticMeshComponent* Hull = nullptr; UStaticMeshComponent* Wake = nullptr; FVector C; float R = 100.f, Speed = 4.f, Phase = 0.f, Ecc = 0.7f, Dir = 1.f; };
	struct FBird { UStaticMeshComponent* Body = nullptr; UStaticMeshComponent* WingL = nullptr; UStaticMeshComponent* WingR = nullptr;
		FVector C; float R = 50.f, H = 40.f, Speed = 9.f, Phase = 0.f, FlapRate = 3.f, Dir = 1.f, Scatter = 0.f; FVector ScatterDir = FVector::ZeroVector; FVector Pos = FVector::ZeroVector; bool bBig = false, bShown = true; };
	struct FDolphin { UStaticMeshComponent* Body = nullptr; FVector C; float R = 60.f, Period = 10.f, Phase = 0.f, Heading = 0.f; };
	TArray<FBoat> Boats;
	TArray<FBird> Birds;
	TArray<FDolphin> Dolphins;
	float Time = 0.f;
	uint32 Frame = 0;
	FRandomStream Rng{ 4711 };
	UStaticMeshComponent* AddPart(class UStaticMesh* M, bool bShadow = true);
};

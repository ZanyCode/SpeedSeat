#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortLevel.generated.h"

class ULevelStreamingDynamic;

DECLARE_MULTICAST_DELEGATE(FOnFortLoaded);

/**
 * The military island is a level of its own (/Game/Maps/Tormenta, built by Content/Python/build_fort.py). It is streamed in a moment
 * after the start, piece by piece, so that it neither lengthens the loading screen nor stops the picture.
 *   -nofort      leaves it out (to measure what it costs)
 *   -shotlist, -bench, -fortnow: it is there from the first picture
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortLevel : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UFortLevel* Get(const UObject* WorldContext);

	/** The island is there, with collision. Who looks for its actors waits for this or for OnLoaded. */
	bool IsReady() const { return bReady; }
	FOnFortLoaded OnLoaded;
	/** Its level, null before it is there. */
	ULevel* Level() const;
	/** Corner and size of its landscape, cm. */
	static const FBox2D Area;
	static bool IsNear(const FVector& Ue) { return Area.IsInside(FVector2D(Ue)); }

	/** Is this actor (a landscape) part of the military island? */
	static bool Owns(const AActor* A) { return A && A->GetActorLocation().Y >= Area.Min.Y - 1000.0; }

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortLevel, STATGROUP_Tickables); }

private:
	void Request(bool bNow);
	void ShowSea();
	void CheckOpenings() const;          // -fortcheck

	UPROPERTY() TObjectPtr<ULevelStreamingDynamic> Streaming;
	TWeakObjectPtr<AActor> MainSea, FortSea;
	bool bWanted = false, bReady = false, bFortSea = false;
	float Wait = 0.f;
	double Asked = 0.0;
	float Worst = 0.f;
};

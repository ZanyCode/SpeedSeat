#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FlightEggs.generated.h"

/**
 * Easter eggs: actors placed by Content/Python/places.py carry tags
 *   "Egg", "EggId:<id>", "EggName:<display name>", "EggR:<radius m>", "EggAgl:<max height above ground m>",
 *   optional "NightOnly" and animation tags "Anim:spin", "Anim:bob", "Anim:circle:<radius m>:<period s>",
 *   "Anim:tentacle:<phase>".
 * Flying within the radius and below the height finds the egg: HUD message, saved in Saved/settings.ini [eggs].
 */
UCLASS()
class SPEEDSEATFLIGHT_API AFlightEggs : public AActor
{
	GENERATED_BODY()
public:
	AFlightEggs();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	struct FEgg { FName Id; FString Name; FVector Pos; float Radius = 100.f, MaxAgl = 100.f; bool bNightOnly = false; };
	TArray<FEgg> Eggs;
	TSet<FName> Found;
	/** Last find for the HUD. */
	FString Message;
	float MessageTime = -100.f;
	static AFlightEggs* Get(const UWorld* W);

private:
	struct FAnim { TWeakObjectPtr<AActor> A; int32 Kind = 0; FVector Base; FRotator BaseRot; float P1 = 0, P2 = 0; bool bNightOnly = false; };
	TArray<FAnim> Anims;
	float Time = 0.f;
	FDelegateHandle LevelAdded;
	/** takes an actor in when it is an egg or has something to animate */
	void Add(AActor* A);
	void Save() const;
};

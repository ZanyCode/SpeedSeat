#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortState.generated.h"

DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortSound, FName /*What*/, const FVector& /*Where, cm*/);

/**
 * What the areas of the military island Isla Tormenta share: the people and vehicles (FortLife) report what is heard, the
 * sound (FortSound) plays it; the map (FlightMap) needs the place.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortState : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	/** Never null in a game world. */
	static UFortState* Get(const UObject* WorldContext);

	/** Centre of the island, cm (Tools/fort_layout.json: centre). */
	static const FVector Centre;

	/** From the life on the island: horn, whistle, cheer, march, barrier. */
	FOnFortSound OnSound;
};

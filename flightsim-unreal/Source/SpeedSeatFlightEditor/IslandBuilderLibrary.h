#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "IslandBuilderLibrary.generated.h"

class ALandscape;
class UMaterialInterface;

/** Editor helpers called from Content/Python/build_level.py. */
UCLASS()
class SPEEDSEATFLIGHTEDITOR_API UIslandBuilderLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/**
	 * Creates a landscape from a square .r16 heightmap (Size x Size, Size = n * 126 + 1) in the
	 * current editor world. Location = corner (cm), Scale = (spacing cm, spacing cm, z scale).
	 */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static ALandscape* CreateLandscapeFromR16(const FString& R16Path, int32 Size, FVector Location, FVector Scale, UMaterialInterface* Material);
};

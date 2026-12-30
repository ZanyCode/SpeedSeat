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

	/**
	 * The same with openings (blast door, submarine pen, silo of the military island): HolesPath = Size x Size bytes,
	 * 255 = no ground. Only the components with an opening use HoleMaterial (masked, with LandscapeVisibilityMask).
	 * Components that lie wholly below DropBelowM (metres) are left out: nobody sees them through that much water.
	 */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static ALandscape* CreateLandscapeWithHoles(const FString& R16Path, const FString& HolesPath, int32 Size, FVector Location, FVector Scale, UMaterialInterface* Material,
		UMaterialInterface* HoleMaterial, const FString& Label, float DropBelowM);

	/** How many shaders are still being compiled (Tools/dev/studio_server.py waits for 0 before it takes a picture). */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static int32 ShadersCompiling();

	/** Lets go of every asset file this editor has open, so that another editor on the same project can save it. */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static void ReleaseAssetFiles();
};

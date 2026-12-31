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

	/**
	 * Writes the heights on which the landscape's own grass stands, as they are saved with the map, for Tools/fort_floating.py.
	 * Per component: int32 first sample x, y, number of samples, then the uint16 heights. Returns the number of components, -1 on an error.
	 */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static int32 DumpGrassHeights(ALandscape* Landscape, const FString& Path);

	/** Writes how much of each kind of grass the landscape stores: per component int32 x, y, samples, kinds, then per kind 16 letters and one byte per sample. */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static int32 DumpGrassWeights(ALandscape* Landscape, const FString& Path);

	/** The same text for the same stored grass (heights and kinds): a save that does not touch the ground must not change it. */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static FString GrassFingerprint(ALandscape* Landscape);

	/**
	 * Call before a map with a landscape is saved. Unreal bakes the heights for the landscape's own grass while it saves. If the render data of a component was made from
	 * a height texture that was still streaming in, this reads the wrong places: its grass hangs in the sky or lies below the ground.
	 * Loads the textures of landscape and material fully, bakes again whatever does not stand on the ground and returns how many components
	 * are still wrong (all of them if fewer than Kinds kinds of grass grow anywhere).
	 */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static int32 RebuildGrass(ALandscape* Landscape, int32 Kinds);

	/** Lets go of every asset file this editor has open, so that another editor on the same project can save it. */
	UFUNCTION(BlueprintCallable, Category = "SpeedSeat|Island")
	static void ReleaseAssetFiles();
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FieldGrass.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UStaticMesh;
class ALandscapeProxy;
struct FMeshDescription;

/**
 * The meadow: single blades of grass, computed while the game runs. Nothing of it is stored in the package except the
 * material M_FieldGrass (Content/Python/build_field_grass.py): the code throws the dice for one tile of 1.25 x 1.25 m once at
 * the start and lays it on a grid around the camera; the vertex shader gives every blade its height, bend, wind and colour
 * from its place in the world, so no two tiles look alike.
 *
 * A blade with the rank r (0..1) grows out to the distance where Keep(d) = r; the ones that stay get wider in the same
 * measure, so the meadow stays closed. The meshes of the distance rings hold only the ranks that can still be seen there,
 * so nothing pops when a tile changes its ring. Keep() is the same in the material.
 */
UCLASS()
class SPEEDSEATFLIGHT_API AFieldGrass : public AActor
{
	GENERATED_BODY()
public:
	AFieldGrass();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** New meadow or the old grass cards (for comparisons; -altesgras starts with the old ones). */
	void SetNew(bool bNew);
	bool IsNew() const { return bOn; }
	/** What presses the grass down: place (UE, cm) and radius, 0 = nothing. */
	/** @param InMown 1 = nothing grows inside the radius, instead of being pressed down */
	void SetPusher(const FVector& Ue, float RadiusCm, float InMown = 0.f) { PushAt = Ue; PushRadius = RadiusCm; Mown = InMown; }

private:
	static constexpr float Tile = 125.f;       // cm: half a square of the landscape, on its grid
	static constexpr int32 Rings = 14;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Ring;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Mat;
	TWeakObjectPtr<ALandscapeProxy> Land;
	/** Ground height at the corners of the landscape squares (cm). */
	TMap<FIntPoint, float> Heights;
	TArray<float> OldDensity, OldForest, OldSavanna;
	FVector BuiltAt = FVector(1e9);
	FVector PushAt = FVector::ZeroVector;
	float PushRadius = 0.f, Mown = 0.f;
	int32 BuiltQuality = -1;
	bool bOn = false, bIncomplete = false;

	void BuildMeshes(int32 Quality);
	void Place(const FVector& Cam);
	bool Height(const FIntPoint& Corner, int32& Budget, float& Out);
	bool TileHeight(const FIntPoint& Corner, int32& Budget, float& Out);
	void OldGrass(bool bShow);
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "IslandScatter.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UStaticMesh;

USTRUCT(BlueprintType)
struct FScatterLayer
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite) FString Name;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<TObjectPtr<UStaticMesh>> Meshes;
	/** Instances per km^2 where the zone weight is 1, at preset "Episch" (scaled by the foliage quality). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DensityPerKm2 = 200.f;
	/** Zone map (0 = zones_a, 1 = zones_b) and channel (0..3 = R G B A); -1 = no zone map, use heights only. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 ZoneMap = -1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 ZoneChannel = 0;
	/** Zone weight is raised to this power (> 1 keeps plants in the zone core). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ZonePower = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MinHeightM = -2.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MaxHeightM = 800.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MinSlopeDeg = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float MaxSlopeDeg = 35.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ScaleMin = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ScaleMax = 1.3f;
	/** Patchiness: 0 = uniform, 1 = only in noise patches (groups and clearings). 1 to 2: thickets with a full core of tall plants that thin out
	 *  to small ones at the edge and bare ground between them; the higher the smaller. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float Clumping = 0.3f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float NoiseScaleM = 120.f;
	/** Layers with the same number (>= 0) share their patches: bushes stand where the trees stand. 9 = the groups of the forest floor (ForestClumps.h). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 NoiseGroup = -1;
	/** Hills and valleys in the roof of the forest: size of the plants +- this share, changing over about 70 m. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SizeWaves = 0.f;
	/** Lean towards the slope normal (0 = upright, 1 = fully aligned). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float AlignToNormal = 0.f;
	/** Random tilt in degrees (palms lean). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RandomTiltDeg = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SinkCm = 20.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float CullDistanceM = 4000.f;
	/** The lower presets do not thin this layer below this share (the thicket that hides the ground of the forest). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DensityFloor = 0.f;
	/** Another throw of the dice for this layer alone (chosen so that no tree stands in front of the review cameras). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 Dice = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCollision = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCastShadow = true;
	/** Allow on surfaces below sea level (mangroves standing in water). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bAllowInWater = false;
};

/**
 * Places vegetation and rocks over the island at load time (deterministic seed), driven by the
 * zone maps from Tools/make_island.py (Content/Data/zones_a.png, zones_b.png). A packaged game finds the places
 * in Content/Data/scatter.bin (-bakescatter); if that does not fit the island it traces them as the editor build does.
 * Density follows the graphics preset (sg.FoliageQuality): "Niedrig" stays light for old
 * laptops, "Kino" is not capped.
 */
UCLASS()
class SPEEDSEATFLIGHT_API AIslandScatter : public AActor
{
	GENERATED_BODY()
public:
	AIslandScatter();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY(EditAnywhere, Category = "Scatter") TArray<FScatterLayer> ScatterLayers;
	/** Square covered by the zone maps, centred on the world origin (m). */
	UPROPERTY(EditAnywhere, Category = "Scatter") float ExtentM = 10080.f;
	UPROPERTY(EditAnywhere, Category = "Scatter") int32 Seed = 172;
	/** Keep-out boxes (runway, apron, village plots): centre (cm), half size (m) in X/Y, yaw (deg) in Z. */
	UPROPERTY(EditAnywhere, Category = "Scatter") TArray<FVector> KeepOutCentres;
	UPROPERTY(EditAnywhere, Category = "Scatter") TArray<FVector> KeepOutHalfSizeYaw;
	/** Rebuild when the graphics preset changes (checked once a second). */
	UPROPERTY(EditAnywhere, Category = "Scatter") bool bFollowPreset = true;

	UFUNCTION(BlueprintCallable, Category = "Scatter") void Rebuild();
	/** Soft discs under all trees and palms as a grey TGA over the whole square, for the ground material (T_TreeShade, build_level.py). */
	UFUNCTION(BlueprintCallable, Category = "Scatter") bool WriteTreeShade(const FString& Path, int32 Size);
	/** How long the last Rebuild took (for FlightBench). */
	static double LastBuildSeconds;
	static bool bLastBaked;
	/** Zone weight 0..1 at a world position (cm). */
	float SampleZone(int32 Map, int32 Channel, const FVector& PosUe) const;
	bool InKeepOut(const FVector& PosUe) const;

private:
	UPROPERTY(Transient) TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> Components;
	int32 BuiltQuality = -1;
	struct FZoneImage { int32 W = 0, H = 0; TArray<uint8> Rgba; };
	FZoneImage Zones[3];
	/** One plant as it is kept in Content/Data/scatter.bin. */
	struct FPlant { FVector3f Pos; int16 Rot[4]; float Scale; uint32 Attempt : 24; uint32 Mesh : 8; };
	static_assert(sizeof(FPlant) == 28);
	TArray<TArray<FPlant>> Baked;      // per layer, only while Rebuild runs
	void TraceLayer(int32 Layer, int32 Attempts, int32 NumMeshes, TArray<FPlant>& Out) const;
	static FString BakePath();
	uint32 RulesCrc() const;
	void SaveBaked();
	bool LoadBaked();
	bool LoadZones();
	static int32 FoliageQuality();
};

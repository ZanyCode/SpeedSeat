#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "JeepCourse.generated.h"

class UProceduralMeshComponent;
class UStaticMeshComponent;

/**
 * The jeep's playground in the dry savanna in the north of the island: heaped earth in the shape of FJeepCourseShape, laid
 * over the landscape when the game starts (so it needs no level build), with a start gate, arrow boards and tyre stacks.
 * The jeep starts here.
 */
UCLASS()
class SPEEDSEATFLIGHT_API AJeepCourse : public AActor
{
	GENERATED_BODY()
public:
	AJeepCourse();
	virtual void BeginPlay() override;

	/** Where the jeep starts: a point on the ground below it (UE, cm; the height is found by the caller's ground trace) and the heading. */
	static FVector StartUe(float ApproxHeight = 3000.f);
	static constexpr float StartHeadingDeg = 90.f;
	/** Trees stay off the whole course, grass only off what is built (UE, cm). */
	static bool KeepsClear(const FVector& Ue, bool bTree);

private:
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
	UPROPERTY(Transient) TArray<TObjectPtr<UProceduralMeshComponent>> Tiles;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Props;
	/** Natural ground (m) under the course on a coarse grid. */
	TArray<float> Ground;
	int32 GroundU = 0, GroundV = 0;
	void SampleGround();
	float GroundAt(float U, float V) const;
	float SurfaceAt(float U, float V) const;
	void BuildTile(int32 U0, int32 V0, int32 Nu, int32 Nv, class UMaterialInterface* Mat);
	void PlaceProps();
	void PlaceStones();
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "JeepCourse.generated.h"

class UProceduralMeshComponent;
class UStaticMeshComponent;

/**
 * The jeep's playground in the dry savanna in the north of the island: heaped earth, laid over the landscape when the game
 * starts (so it needs no level build), with a start gate, arrow boards and tyre stacks. The jeep starts here.
 * Two surfaces: the wheels roll on an invisible one in the shape of FJeepCourseShape; what one sees (FJeepCourseLook) follows
 * it to a few centimetres, has levels of detail and runs out into the savanna.
 */
UCLASS()
class SPEEDSEATFLIGHT_API AJeepCourse : public AActor
{
	GENERATED_BODY()
public:
	AJeepCourse();
	virtual void BeginPlay() override;
	/** Builds everything; also for the test scene, where no game runs (Tools/dev/stages/course.py). */
	UFUNCTION(BlueprintCallable, Category = "Course") void Build();

	/** Where the jeep starts: a point on the ground below it (UE, cm; the height is found by the caller's ground trace) and the heading. */
	static FVector StartUe(float ApproxHeight = 3000.f);
	static constexpr float StartHeadingDeg = 90.f;
	/** Trees stay off the whole course, grass only off what is built (UE, cm). */
	static bool KeepsClear(const FVector& Ue, bool bTree);
	/** How far the visible ground lies above (+) the one the wheels roll on: ruts and lumps (UE, cm). */
	static float SeenAbove(const FVector& Ue);

private:
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
	UPROPERTY(Transient) TArray<TObjectPtr<UProceduralMeshComponent>> Tiles;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Props;
	/** Natural ground (m) under the course on a coarse grid. */
	TArray<float> Ground;
	int32 GroundU = 0, GroundV = 0;
	void SampleGround();
	float GroundAt(float U, float V) const;
	void BuildTile(int32 U0, int32 V0, int32 Nu, int32 Nv);
	/** The landscape at its own points, as it is drawn. */
	TArray<float> Land;
	int32 LandI = 0, LandJ = 0, LandNx = 0, LandNy = 0;
	float LandAt(float U, float V) const;
	/** Heights of the visible surface, every LookCell metres. */
	TArray<float> Look;
	float LookAt(float U, float V) const;
	FVector LookNormal(float U, float V) const;
	bool TraceLandscape(const FVector& Ue, float& HeightM) const;
	void SampleLook();
	void BuildLookTile(int32 I0, int32 J0, class UMaterialInterface* Mat);
	/** The track with its ruts; the tiles leave it out. */
	void BuildStrip(class UMaterialInterface* Mat);
	void ShowMesh(const TArray<struct FMeshDescription>& Desc, const float* Sizes, const FVector& Origin, class UMaterialInterface* Mat);
	class UHierarchicalInstancedStaticMeshComponent* Swarm(const FString& Path, float Reach);
	void PlaceProps();
	void Dress();
	UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMesh>> LookMeshes;
};

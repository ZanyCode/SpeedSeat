#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "JeepCourseBake.generated.h"

class UMaterialInterface;
class UStaticMesh;

/** A piece of the ground and where it lies (UE, cm). */
USTRUCT()
struct FJeepCoursePiece
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UStaticMesh> Mesh;
	UPROPERTY() FVector At = FVector::ZeroVector;
	/** The finest level is too much for Niedrig. */
	UPROPERTY() bool bFine = false;
	/** Tyre prints: a thin layer on the ground, seen up to here, m; 0 = ground. */
	UPROPERTY() float Reach = 0.f;
};

/** Many of the same: stones, tufts, fences. */
USTRUCT()
struct FJeepCourseSwarm
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UStaticMesh> Mesh;
	/** Instead of the mesh's own. */
	UPROPERTY() TObjectPtr<UMaterialInterface> Material;
	/** Seen up to here, m. */
	UPROPERTY() float Reach = 100.f;
	/** 0 always, 1 only on Niedrig, 2 not on Niedrig. */
	UPROPERTY() int32 For = 0;
	UPROPERTY() TArray<FTransform> At;
	/** Nine numbers for each of them, or none: skin, top and lower part of a figure, paint of a car (Content/Python/import_people.py). */
	UPROPERTY() TArray<float> Colours;
	UPROPERTY() bool bShadow = true;
};

/**
 * The jeep's course as it was worked out once in the editor (Content/Python/bake_course.py), so that the game only has to load it:
 * /Game/Flight/Jeep/Ground/DA_CourseDrive is what the wheels roll on, DA_CourseLook what one sees. The meshes lie in the same files.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UJeepCourseBake : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY() TArray<FJeepCoursePiece> Pieces;
	UPROPERTY() TArray<FJeepCourseSwarm> Swarms;
	/** Points on the landscape it was made for: if they have moved, it has to be made again. */
	UPROPERTY() TArray<FVector> Probes;
	/** What lies on the plain shape of the hill, m (AJeepCourse::HillAt). */
	UPROPERTY() TArray<float> Hill;
};

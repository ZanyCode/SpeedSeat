#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FieldFlora.generated.h"

class ALandscapeProxy;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UStaticMesh;

/**
 * Flowers, herbs and insects around the camera, each kind only where it belongs: meadow, edge of the forest, beach and swamp
 * (Content/Data/groundcover.png, written by Tools/make_groundcover.py). Like the meadow (FieldGrass) nothing is modelled:
 * FloraShapes.cpp builds the meshes when the game starts, this actor throws the dice for each cell of 3 x 3 m once and puts
 * the plants of the cells near the camera into instanced meshes. Material: M_FieldFlora (Content/Python/build_field_grass.py).
 */
UCLASS()
class SPEEDSEATFLIGHT_API AFieldFlora : public AActor
{
	GENERATED_BODY()
public:
	AFieldFlora();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	void SetShown(bool bShow);
	/** What presses the plants down and scares the insects: place (UE, cm) and radius, 0 = nothing. */
	/** @param InMown 1 = nothing grows inside the radius, instead of being pressed down */
	void SetPusher(const FVector& Ue, float RadiusCm, float InMown = 0.f) { PushAt = Ue; PushRadius = RadiusCm; Mown = InMown; }

private:
	static constexpr int32 PlantKinds = 13;
	static constexpr int32 BugKinds = 8;
	static constexpr int32 Floats = 8;
	struct FPlant { FVector3f At; float Yaw, Scale, Rand, Far; uint8 Kind; bool bLean; FVector3f Up; };
	struct FHead { FVector3f At; float Flex; };
	/** Where an insect can sit: head of a flower in the world and the plant it sways with. */
	struct FPerch { FVector At; FVector Root; float Flex, Rand; uint8 Kind; };
	struct FBug
	{
		uint8 Kind = 0;
		FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector, Goal = FVector::ZeroVector;
		FPerch Perch;
		bool bPerch = false, bSitting = false, bAlive = false;
		float Timer = 0.f, Yaw = 0.f, Pitch = 0.f, Phase = 0.f, Rand = 0.f;
	};

	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Plants;   // kind * 2 + detail
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Parts;    // insect kind * 3 + body, right, left wing
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Mat;
	TWeakObjectPtr<ALandscapeProxy> Land;
	TArray<uint8> Cover;
	int32 CoverW = 0;
	TArray<uint8> Dry;                // zones_a.png, blue: the savanna
	int32 DryW = 0;
	TArray<TArray<FHead>> Heads;
	TMap<FIntPoint, TArray<FPlant>> Cells;
	TArray<FPerch> Perches;
	TArray<FBug> Bugs;
	FRandomStream Dice;
	FVector BuiltAt = FVector(1e9), PushAt = FVector::ZeroVector;
	float PushRadius = 0.f, Mown = 0.f;
	int32 BuiltQuality = -1;
	bool bShown = true, bIncomplete = false, bSeen = true;

	bool LoadCover();
	/** meadow, forest, beach, swamp at a place, each 0..1 */
	FVector4f CoverAt(double X, double Y) const;
	float DryAt(double X, double Y) const;
	void BuildMeshes();
	void Sow(const FIntPoint& Cell, TArray<FPlant>& Out) const;
	void Place(const FVector& Cam);
	UInstancedStaticMeshComponent* NewSwarm(UStaticMesh* Mesh);
	bool Hatch(FBug& Bug, const FVector& Cam, float Near, float Far);
	void NextGoal(FBug& Bug);
	void MoveBugs(float Dt, const FVector& Cam);
};

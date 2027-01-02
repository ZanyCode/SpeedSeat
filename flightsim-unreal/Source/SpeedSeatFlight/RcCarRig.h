#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "RcCarRig.generated.h"

class FRcCarModel;
class UPointLightComponent;
class UProceduralMeshComponent;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * The radio-controlled buggy (Tools/build_rccar.py): wheels, arms and shocks follow the driving model, the antenna whips, small lamps
 * at night, a little dust and the shade under it. Without its imported meshes it shows the jeep, shrunk to the same size.
 */
UCLASS()
class URcCarRig : public USceneComponent
{
	GENERATED_BODY()
public:
	URcCarRig();
	/** Camera on the roof, cm, UE body axes, relative to the CG. */
	static const FVector Eye;
	/** Creates the parts on first use, then only shows or hides them. */
	void SetShown(bool bShow);
	void Animate(float Dt, const FRcCarModel& M, float NightFactor);

private:
	void Build();
	void UpdateDust(float Dt, const FRcCarModel& M);
	void WriteShade(const FRcCarModel& M);
	void LightIndoors(float Dt);
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY(Transient) TObjectPtr<USpotLightComponent> Lamp;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> RoomLight;
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> DustMesh;
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> ShadeMesh;
	struct FPuff { FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector; FLinearColor Tint; float Size = 0.f, Age = 0.f, Life = 0.f, Alpha = 0.f, Turn = 0.f; int32 Cell = 0; };
	TArray<FPuff> Puffs;
	int32 NextPuff = 0;
	int32 GroundKind = 0;                  // 0 hard, 1 grass, 2 earth
	float LookTime = 0.f, Way = 0.f, RoofTime = 0.f, Indoors = 0.f;
	bool bRoof = false;
	bool bDustShown = false, bOwnShape = true, bCastsShadow = true;
	FRandomStream Rnd{ 11 };
	FVector LastVel = FVector::ZeroVector, LastAt = FVector::ZeroVector;
	FVector2D Whip = FVector2D::ZeroVector, WhipVel = FVector2D::ZeroVector;      // degrees: back, to the side
};

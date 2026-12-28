#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "FlightModel.h"
#include "ToyRig.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;

/**
 * The 30 cm model plane (Tools/build_modelplane.py). Broken parts fall off, bounce and stay where they land. Without its
 * imported meshes it shows the Cessna, shrunk to the same size; with the older import (one airframe) only the propeller comes off.
 */
UCLASS()
class UToyRig : public USceneComponent
{
	GENERATED_BODY()
public:
	UToyRig();
	/** On-board camera on the wing, cm, UE body axes, relative to the CG. */
	static const FVector Eye;
	/** Creates the parts on first use, then only shows or hides them. */
	void SetShown(bool bShow);
	/** bOnboard: seen from the on-board camera, right behind the propeller; the turning disc would cover half the picture. */
	void Animate(float Dt, const FFlightModel& M, bool bOnboard);
	/** After Animate. VelUe / OmegaUe: motion of the plane (cm/s, rad/s, UE world axes). Ground: height query in the model's frame. */
	void UpdateDamage(float Dt, const FAirframeDamage& D, const FVector& VelUe, const FVector& OmegaUe, const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground);
	/** Grass, straw and pebbles at true size on the ground around the plane, and the tail on the ground while it stands. After Animate. */
	void Surround(float Dt, float Speed, const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground);
	/** Puts everything back together. */
	void Repair();

private:
	void LoadMeshes();
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	/** What can come off; all pivots sit at the CG, the parts hang on them. */
	enum EPiece { WingL, WingR, Tail, Fin, Gear, Prop, NumPieces };
	UPROPERTY(Transient) TArray<TObjectPtr<USceneComponent>> Pivots;
	struct FDebris { bool bLoose = false, bRest = false; FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector, Spin = FVector::ZeroVector; FQuat Rot = FQuat::Identity; };
	FDebris Debris[NumPieces];
	bool bTouched = false;                 // something is bent or off
	float PropAngle = 0.f, DiscAngle = 0.f, Sit = 0.f;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Litter;
	TArray<FIntPoint> Cells;               // which square of the world each instance lies on
	TArray<uint8> Bands;                   // how far from the plane it was when it was laid
	int32 NextCell = 0;
	/** A card on the ground that multiplies what lies below: fine grain that holds from 30 cm away, the shadow of the plane (the shadow
	 *  maps are too coarse for it) and the dark points under the wheels. */
	void LayCard(float Above, const FVector& At, const TFunctionRef<FGroundSample(const FVector& Ue)>& Below);
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> Card;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CardLook;
	FIntPoint CardAt = FIntPoint(MAX_int32, MAX_int32);
	bool bCardHigh = false;
	/** The spot where it is parked, at the size a 30 cm plane needs: earth of its own with crumbs, short blades, clover and twigs, laid once
	 *  where it stands and left there. Few and wide blades without shadow on Niedrig. */
	void LayGround(const FVector& At, const TFunctionRef<FGroundSample(const FVector& Ue)>& Below);
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> Earth;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Turf;
	FVector EarthAt = FVector(1e9);
	bool bEarthLow = false;
	float Bank = 0.f, Rise = 0.f;          // degrees, cm: both wheels on the ground of a slope
	/** Surfaces follow the stick with the speed of small servos. */
	float Pitch = 0.f, Roll = 0.f, Yaw = 0.f;
};

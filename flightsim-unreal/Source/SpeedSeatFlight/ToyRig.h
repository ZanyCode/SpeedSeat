#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "FlightModel.h"
#include "ToyRig.generated.h"

class UStaticMesh;
class UStaticMeshComponent;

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
	/** Puts everything back together. */
	void Repair();

private:
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	/** What can come off; all pivots sit at the CG, the parts hang on them. */
	enum EPiece { WingL, WingR, Tail, Fin, Gear, Prop, NumPieces };
	UPROPERTY(Transient) TArray<TObjectPtr<USceneComponent>> Pivots;
	struct FDebris { bool bLoose = false, bRest = false; FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector, Spin = FVector::ZeroVector; FQuat Rot = FQuat::Identity; };
	FDebris Debris[NumPieces];
	bool bTouched = false;                 // something is bent or off
	float PropAngle = 0.f;
	/** Surfaces follow the stick with the speed of small servos. */
	float Pitch = 0.f, Roll = 0.f, Yaw = 0.f;
};

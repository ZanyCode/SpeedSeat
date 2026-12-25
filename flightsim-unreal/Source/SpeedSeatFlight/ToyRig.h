#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "ToyRig.generated.h"

class FFlightModel;
class UStaticMesh;
class UStaticMeshComponent;

/** The 30 cm model plane (Tools/build_modelplane.py). Without its imported meshes it shows the Cessna, shrunk to the same size. */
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

private:
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	float PropAngle = 0.f;
	/** Surfaces follow the stick with the speed of small servos. */
	float Pitch = 0.f, Roll = 0.f, Yaw = 0.f;
};

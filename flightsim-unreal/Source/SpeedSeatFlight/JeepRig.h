#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "JeepRig.generated.h"

class FJeepModel;
class UStaticMesh;
class UStaticMeshComponent;
class USpotLightComponent;
class UJeepSynth;

/** The jeep's 3D model (Tools/build_jeep.py): wheels, axles and springs follow the driving model, the dials and the steering
 *  wheel work, headlights at night. Also owns its sound. */
UCLASS()
class UJeepRig : public USceneComponent
{
	GENERATED_BODY()
public:
	UJeepRig();

	/** Driver's eye, cm, UE body axes, relative to the CG. */
	static const FVector Eye;

	/** Creates the parts on first use, then only shows or hides them. */
	void SetShown(bool bShow);
	void Animate(float Dt, const FJeepModel& M, bool bCockpitView, float NightFactor);
	UPROPERTY(Transient) TObjectPtr<UJeepSynth> Sound;

private:
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY(Transient) TArray<TObjectPtr<USpotLightComponent>> Beams;
	void Build();
};

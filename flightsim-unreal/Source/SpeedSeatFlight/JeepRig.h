#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "JeepRig.generated.h"

class FJeepModel;
class UStaticMesh;
class UStaticMeshComponent;
class USpotLightComponent;
class UJeepSynth;
class UProceduralMeshComponent;
class UMaterialInstanceDynamic;

/** The jeep's 3D model (Tools/build_jeep.py): wheels, axles and springs follow the driving model, the dials and the steering
 *  wheel work, the driver's hands hold the wheel, headlights at night, dust and tyre prints (JeepTrail.cpp). Also owns its sound. */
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
	UPROPERTY(Transient) TObjectPtr<USceneComponent> Sprung;        // everything that rests on the springs
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Mirror;
	FVector LastVel = FVector::ZeroVector;
	FVector2D Lean = FVector2D::ZeroVector;        // degrees: nose up, to the right
	void Build();
	void PoseArms(float TurnDeg);

	// ---- JeepTrail.cpp
	struct FPuff { FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector; FLinearColor Tint; float Size = 0.f, Age = 0.f, Life = 0.f, Alpha = 0.f, Turn = 0.f; int32 Cell = 0; };
	struct FPrint { FVector At, Across; float Alpha = 0.f, V = 0.f; };
	TArray<FPuff> Puffs;
	TArray<FPrint> Prints[2];
	int32 NextPuff = 0;
	int32 GroundKind[2] = {};              // under the front and the rear wheels: 0 hard, 1 grass, 2 earth
	float Travelled[4] = {};
	FVector LastAt = FVector::ZeroVector;
	FRandomStream Rnd{ 7 };
	bool bTrailMoved = false, bDustShown = false;
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> DustMesh;
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> PrintMesh;
	void BuildTrail();
	void ClearTrail();
	void UpdateTrail(float Dt, const FJeepModel& M);
	void Puff(const FVector& At, const FVector& Vel, const FLinearColor& Tint, float Size, float Life, float Alpha, bool bGrit);
	void Print(int32 Side, const FVector& Foot, const FVector& Up, bool bDown);
	void WritePrints();
};

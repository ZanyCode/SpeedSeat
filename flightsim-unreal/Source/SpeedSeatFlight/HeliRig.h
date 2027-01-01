#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "HeliRig.generated.h"

class FHeliModel;
struct FHeliAim;
class UCanvas;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UProceduralMeshComponent;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

/**
 * The Apache's 3D model (Tools/build_apache.py): the rotors turn, tilt and blur, the gun and the sight on the nose follow the gunner's
 * eyes, missiles leave their rails, stabilator, sticks and wheels move, both cockpit displays are drawn live, and the rotor wind blows up
 * dust or spray near the ground. Without its imported meshes it shows a simple shape of boxes.
 */
UCLASS()
class UHeliRig : public USceneComponent
{
	GENERATED_BODY()
public:
	UHeliRig();
	/** Eye of the player in the front seat, cm, UE body axes, relative to the CG (apache_parts.json). */
	static const FVector Eye;
	/** End of the barrel, cm, UE body axes; Yaw and Pitch of the turret in degrees (FHeliAim::Turret). */
	static FVector Muzzle(float Yaw, float Pitch);

	/** Creates the parts on first use, then only shows or hides them. */
	void SetShown(bool bShow);
	/** MissilesLeft: how many of the eight are still on the rails. */
	void Animate(float Dt, const FHeliModel& M, const FHeliAim& Aim, bool bCockpitView, float NightFactor, int32 MissilesLeft);

private:
	void Build();
	void DrawScreens(const FHeliModel& M);
	void UpdateWind(float Dt, const FHeliModel& M, float NightFactor);
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY(Transient) TObjectPtr<USceneComponent> Mast;
	UPROPERTY(Transient) TObjectPtr<USceneComponent> Rotor;
	UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> Screen;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ScreenMat;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> CockpitFill;
	UPROPERTY(Transient) TObjectPtr<USpotLightComponent> Lamp;
	UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> WindMesh;
	bool bShown = false, bOwnShape = true, bWindShown = false, bWindLook = true;
	float Spin = 0.f, TailSpin = 0.f, BlurSpin = 0.f, TailSpeed = 0.f, WheelSpin = 0.f, ScreenTimer = 0.f;
	float StickX = 0.f, StickY = 0.f, Lever = 0.f, Cone = 0.f, Tail = 0.f, Turning = 0.f;
	struct FPuff { FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector; FLinearColor Tint; float Size = 0.f, Age = 0.f, Life = 0.f, Alpha = 0.f, Turn = 0.f; int32 Cell = 0; };
	TArray<FPuff> Puffs;
	int32 NextPuff = 0, GroundKind = 0;      // 0 hard, 1 grass, 2 earth and sand, 3 water
	float PuffDue = 0.f, LookTime = 0.f, GroundZ = 0.f;
	FRandomStream Rnd{ 23 };
};

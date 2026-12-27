#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "EurofighterRig.generated.h"

class FJetModel;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UTextureRenderTarget2D;
class UTexture2D;
class UPointLightComponent;
class UCanvas;

/**
 * The Eurofighter's 3D model (Tools/build_eurofighter.py, build_eurofighter_cockpit.py): moves the control surfaces, landing gear, airbrake, stick and
 * throttle, fades nozzle glow and afterburner flame with the thrust and draws the three cockpit displays (attitude, moving
 * map, engines and systems). The head-up display is drawn by AFlightHUD.
 */
UCLASS()
class UEurofighterRig : public USceneComponent
{
	GENERATED_BODY()
public:
	UEurofighterRig();

	/** Pilot's eye, cm, UE body axes, relative to the CG (cockpit_parts.json). */
	static const FVector Eye;
	/** Head-up display glass: centre, up direction and half size, cm (cockpit_parts.json). */
	static const FVector HudCentre, HudUp;
	static constexpr float HudHalfW = 18.f, HudHalfH = 13.5f;
	/** Mach number for the displays: from speed and height, so it is also right while the simulation stands still. */
	static float ShownMach(const FJetModel& M);

	/** Creates the parts on first use, then only shows or hides them. */
	void SetShown(bool bShow);
	void Animate(float Dt, const FJetModel& M, bool bCockpitView, float NightFactor);

private:
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY() TObjectPtr<UTexture2D> MapTexture;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> GlowMat;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FlameMat;
	UPROPERTY(Transient) TArray<TObjectPtr<UTextureRenderTarget2D>> Screens;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> ScreenMats;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> BurnerLight;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> CockpitFill;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> FootLight;
	bool bShown = false;
	float ScreenTimer = 0.f;
	int32 NextScreen = 0;
	float Fuel = 4300.f;
	/** Surface positions follow the flight control computer with the speed of real actuators. */
	float Pitch = 0.f, Roll = 0.f, Yaw = 0.f;
	/** How far the pistons of the legs hang out (left, right, nose), cm. */
	float Strut[3] = { 0.f, 0.f, 0.f };

	void Build();
	void Turn(int32 Part, const FVector& Axis, float Deg);
	void DrawScreen(int32 I, const FJetModel& M);
};

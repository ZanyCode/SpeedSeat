#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FlightDayNight.generated.h"

class UDirectionalLightComponent;
class UMaterialParameterCollection;

/**
 * Day / night cycle: moves the sun (Caribbean, ~18 deg N: the sun passes high in the south) and
 * the moon, sets their intensity and colour, fades in the stars and the night lights
 * (Material Parameter Collection /Game/Flight/MPC_Flight "Night", point lights tagged "NightLight"),
 * and drives the ambience clock (FlightAudio::GTimeOfDayHours).
 * Time: -time=<hours>, menu (Tageszeit), saved in Saved/settings.ini [time].
 */
UCLASS()
class SPEEDSEATFLIGHT_API AFlightDayNight : public AActor
{
	GENERATED_BODY()
public:
	AFlightDayNight();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Current clock (0..24) and how fast it runs (1 = real time, 0 = stands). */
	static float Hour;
	static float Speed;
	static void SetHour(float H);
	static void SetSpeed(float S);
	static void Save();
	/** 0 = day, 1 = full night. */
	static float NightFactor;
	/** Lamps and windows: 0 = off, 1 = on. They come on around sunset, long before it is fully dark. */
	static float LampFactor;

private:
	TWeakObjectPtr<UDirectionalLightComponent> Sun, Moon, Afterglow;
	TWeakObjectPtr<class USkyLightComponent> Sky;
	FLinearColor SkyLowerBase = FLinearColor::Black;
	float SkyLowerScale = -1.f;
	float SkyLowerBounce = 0.f;             // how much of the tint of Niedrig the light from below was made for
	float SkyCapturedElev = 1000.f;   // sun elevation of the last sky capture (presets without real time capture)
	TArray<TWeakObjectPtr<AActor>> Stars, NightLights, LowClouds;
	TArray<float> NightLightBase;
	TWeakObjectPtr<class APostProcessVolume> Post;
	TWeakObjectPtr<class UExponentialHeightFogComponent> Haze;
	TWeakObjectPtr<class UVolumetricCloudComponent> Clouds;
	float CloudLow = -9.f;
	FVector LastSun = FVector::ZeroVector;
	int32 JumpFrames = 0;                      // > 0: the clock has just jumped, light of the old hour is thrown away
	TWeakObjectPtr<class USkyAtmosphereComponent> Air;
	FLinearColor AirTint = FLinearColor::White;
	float MieBase = 0.003996f;
	TArray<TWeakObjectPtr<class UStaticMeshComponent>> HighClouds;
	TWeakObjectPtr<class UStaticMeshComponent> DuskBand;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Mpc;
	void Apply();
	void SetUpSky();
	void SetUpLamps();
	void PaintClouds(bool bOn, const FVector& ToLight);
	UPROPERTY() TObjectPtr<class UTextureRenderTarget2D> Panorama[2];
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> CloudBake;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> CloudView;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> CloudBelowView;      // CloudView is one of these two, by the height of the camera
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> CloudAboveView;
	TWeakObjectPtr<class UStaticMeshComponent> CloudDome;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> StarView;      // stars that know the painted clouds of Niedrig
	FVector PaintedFrom[2] = { FVector::ZeroVector, FVector::ZeroVector }, PaintedLight[2] = { FVector::UpVector, FVector::UpVector };
	float PaintedTime[2] = { 0.f, 0.f };
	int32 Shown = 0, PaintStep = -1;
	int32 JumpTiles = 0;                       // > 0: painting a new sky after a jump, so many tiles are done
	int32 JumpColumn = 0;                      // it begins with the tiles in view
};

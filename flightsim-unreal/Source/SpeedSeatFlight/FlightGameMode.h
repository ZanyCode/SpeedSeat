#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "FlightGameMode.generated.h"

UCLASS()
class SPEEDSEATFLIGHT_API AFlightPlayerController : public APlayerController
{
	GENERATED_BODY()
public:
	AFlightPlayerController();
	virtual void BeginPlay() override;
};

UCLASS()
class SPEEDSEATFLIGHT_API AFlightGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AFlightGameMode();
	virtual void StartPlay() override;
};

/** Graphics presets on top of Unreal's scalability levels. */
struct SPEEDSEATFLIGHT_API FFlightGraphics
{
	static const TArray<FText>& PresetNames();
	/** 0 = Niedrig (GTX 965M class) ... 4 = Kino (no limits). */
	/** bSetResolution: also set the preset's render resolution (not at startup, so a user-chosen scale stays). */
	static void ApplyPreset(int32 Level, bool bSetResolution = true, bool bSave = true);
	static int32 CurrentPreset();
	static void SetResolutionScale(float Percent);
	static float GetResolutionScale();
	static void SetVSync(bool b);
	static bool GetVSync();
	/** Frames per second at most: 0 (no limit), 40 or 60. */
	static void SetFrameLimit(int32 Fps);
	static int32 GetFrameLimit();
	/** Niedrig: the render resolution follows the graphics card (FlightDetail.cpp) until the player sets one himself. */
	static bool GetAutoResolution();
	static void SetAutoResolution(bool b);
	/** What it uses at the moment, in percent; 0 = it is not running. */
	static float AutoResolutionPercent();
	/** DirectX 11 from the next start on, read by the engine itself ([D3DRHIPreference] of GameUserSettings.ini). -dx11 always wins. */
	static bool GetDx11Wish();
	static void SetDx11Wish(bool b);
	/** Runs Unreal's hardware benchmark and picks a preset. */
	static int32 AutoDetect();
	/** First start: auto-detect once, later starts keep the saved choice. -gfx=N overrides. */
	static void ApplyStartupSettings();
	static FString RhiDescription();
	/** DirectX 11, experiment: saves the render thread one wait per frame (FlightRhi.cpp). */
	static void UnblockReadbacks(bool bOn);
private:
	static void ApplyDetail(int32 Level);
	static void RunAutoResolution(bool bOn, float TargetFps);
	static void UpdateAutoResolution(int32 Level);
	static bool bAutoRunning;
};

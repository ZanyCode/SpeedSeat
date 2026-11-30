#include "FlightGameMode.h"
#include "CessnaPawn.h"
#include "FlightHUD.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RHI.h"
#include "RHIGlobals.h"

AFlightPlayerController::AFlightPlayerController()
{
	PrimaryActorTick.bTickEvenWhenPaused = true;
	bShouldPerformFullTickWhenPaused = true;
	bEnableClickEvents = true;
}

void AFlightPlayerController::BeginPlay()
{
	Super::BeginPlay();
	SetInputMode(FInputModeGameOnly());
	SetShowMouseCursor(false);
}

AFlightGameMode::AFlightGameMode()
{
	DefaultPawnClass = ACessnaPawn::StaticClass();
	PlayerControllerClass = AFlightPlayerController::StaticClass();
	HUDClass = AFlightHUD::StaticClass();
}

void AFlightGameMode::StartPlay()
{
	FFlightGraphics::ApplyStartupSettings();
	Super::StartPlay();
}

// ------------------------------------------------------------------ graphics ---

namespace
{
	FString GfxSettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }

	void SetCVar(const TCHAR* Name, int32 V)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name)) C->Set(V, ECVF_SetByGameSetting);
	}
	void SetCVarF(const TCHAR* Name, float V)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name)) C->Set(V, ECVF_SetByGameSetting);
	}
}

const TArray<FText>& FFlightGraphics::PresetNames()
{
	static TArray<FText> N = {
		NSLOCTEXT("Flight", "Low", "Niedrig"), NSLOCTEXT("Flight", "Med", "Mittel"), NSLOCTEXT("Flight", "High", "Hoch"),
		NSLOCTEXT("Flight", "Epic", "Episch"), NSLOCTEXT("Flight", "Cine", "Kino") };
	return N;
}

void FFlightGraphics::ApplyPreset(int32 Level, bool bSetResolution, bool bSave)
{
	Level = FMath::Clamp(Level, 0, 4);
	UGameUserSettings* S = UGameUserSettings::GetGameUserSettings();
	S->SetOverallScalabilityLevel(Level);
	// Render resolution in real percent, upscaled by TSR (FXAA on Niedrig). The "normalized" API maps 0..1 to
	// 0..100 %, not 50..100 %: using it rendered Episch at 34 % instead of 67 %.
	static const float ResPercent[] = { 75.f, 100.f, 80.f, 67.f, 100.f };
	float Percent = ResPercent[Level];
	if (!bSetResolution)
	{
		// The player's own value comes from settings.ini, not from GameUserSettings.ini: the engine writes that file
		// on every exit, so a -gfx test run would leak its resolution into the next normal start.
		FConfigFile Saved;
		Saved.Read(GfxSettingsPath());
		FString Text;
		if (Saved.GetString(TEXT("graphics"), TEXT("resolution"), Text)) Percent = FMath::Clamp(FCString::Atof(*Text), 50.f, 100.f);
	}
	S->SetResolutionScaleValueEx(Percent);
	if (bSave) S->ApplySettings(false);      // also writes GameUserSettings.ini
	else S->ApplyNonResolutionSettings();

	// Extras on top of DefaultScalability.ini that are not part of a scalability group.
	// Low: no TSR (expensive on Maxwell), FXAA, upscale from 75 %.
	SetCVar(TEXT("r.AntiAliasingMethod"), Level == 0 ? 1 : (Level == 1 ? 2 : 4));
	// not scalability variables, so they cannot live in DefaultScalability.ini: Niedrig without Lumen
	SetCVar(TEXT("r.DynamicGlobalIlluminationMethod"), Level == 0 ? 0 : 1);
	SetCVar(TEXT("r.ReflectionMethod"), Level == 0 ? 2 : 1);
	SetCVar(TEXT("r.VolumetricCloud"), Level >= 1 ? 1 : 0);
	// cloud shadows cost 6-7 ms on an RTX 3050 (Episch, 1080p at 67 %, 3 runs each with and without): Kino only
	SetCVar(TEXT("r.VolumetricCloud.ShadowMap"), Level >= 4 ? 1 : 0);
	SetCVar(TEXT("r.Water.SingleLayer.Reflection"), Level >= 2 ? 2 : 1);
	// Cinematic: hardware ray traced Lumen where the GPU can (RTX), no other caps.
	SetCVar(TEXT("r.Lumen.HardwareRayTracing"), (Level >= 4 && GRHISupportsRayTracing) ? 1 : 0);
	SetCVarF(TEXT("foliage.LODDistanceScale"), Level == 0 ? 0.8f : Level == 1 ? 0.8f : Level == 2 ? 1.f : Level == 3 ? 1.5f : 2.5f);

	if (!bSave) return;
	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	Cfg.SetInt64(TEXT("graphics"), TEXT("preset"), Level);
	Cfg.SetString(TEXT("graphics"), TEXT("resolution"), *FString::Printf(TEXT("%.0f"), Percent));
	Cfg.SetString(TEXT("graphics"), TEXT("detected"), TEXT("true"));
	Cfg.Dirty = true;
	Cfg.Write(GfxSettingsPath());
}

int32 FFlightGraphics::CurrentPreset()
{
	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	int32 L = UGameUserSettings::GetGameUserSettings()->GetOverallScalabilityLevel();
	Cfg.GetInt(TEXT("graphics"), TEXT("preset"), L);
	return FMath::Clamp(L, 0, 4);
}

void FFlightGraphics::SetResolutionScale(float Percent)
{
	UGameUserSettings* S = UGameUserSettings::GetGameUserSettings();
	Percent = FMath::Clamp(Percent, 50.f, 100.f);
	S->SetResolutionScaleValueEx(Percent);
	S->ApplySettings(false);
	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	Cfg.SetString(TEXT("graphics"), TEXT("resolution"), *FString::Printf(TEXT("%.0f"), Percent));
	Cfg.Dirty = true;
	Cfg.Write(GfxSettingsPath());
}

float FFlightGraphics::GetResolutionScale()
{
	float Norm, Percent, MinPercent, MaxPercent;
	UGameUserSettings::GetGameUserSettings()->GetResolutionScaleInformationEx(Norm, Percent, MinPercent, MaxPercent);
	return Percent;
}

void FFlightGraphics::SetVSync(bool b)
{
	UGameUserSettings* S = UGameUserSettings::GetGameUserSettings();
	S->SetVSyncEnabled(b);
	S->ApplySettings(false);
}

bool FFlightGraphics::GetVSync()
{
	return UGameUserSettings::GetGameUserSettings()->IsVSyncEnabled();
}

int32 FFlightGraphics::AutoDetect()
{
	UGameUserSettings* S = UGameUserSettings::GetGameUserSettings();
	S->RunHardwareBenchmark();
	S->ApplyHardwareBenchmarkResults();
	int32 L = S->GetOverallScalabilityLevel();
	if (L < 0) L = 1; // mixed levels: start at Mittel
	// Old GPUs without Shader Model 6 (no Nanite / Lumen) never start above Mittel.
	if (GMaxRHIFeatureLevel < ERHIFeatureLevel::SM6) L = FMath::Min(L, 1);
	// The seat needs a steady frame rate more than detail: the engine benchmark picks Episch on an RTX 3050,
	// which runs at ~20 fps here (Mittel ~62 fps, Hoch ~40 fps, measured 2026-11-29). Start at most at Mittel,
	// Hoch only on clearly faster GPUs; Episch/Kino stay a manual choice in the menu.
	const float GpuIndex = S->GetLastGPUBenchmarkResult();
	L = FMath::Min(L, GpuIndex >= 600.f ? 2 : 1);
	UE_LOG(LogTemp, Display, TEXT("Graphics auto-detect: GPU index %.0f -> preset %d"), GpuIndex, L);
	ApplyPreset(L);
	return L;
}

void FFlightGraphics::ApplyStartupSettings()
{
	int32 Forced = -1;
	if (FParse::Value(FCommandLine::Get(), TEXT("gfx="), Forced))
	{
		ApplyPreset(Forced, true, false);   // -gfx is for test runs: never overwrite the player's saved settings
		return;
	}
	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	bool bDetected = false;
	Cfg.GetBool(TEXT("graphics"), TEXT("detected"), bDetected);
	if (!bDetected)
	{
		AutoDetect();
	}
	else
	{
		ApplyPreset(CurrentPreset(), false);
	}
}

FString FFlightGraphics::RhiDescription()
{
	const TCHAR* Fl = GMaxRHIFeatureLevel >= ERHIFeatureLevel::SM6 ? TEXT("SM6") : TEXT("SM5");
	return FString::Printf(TEXT("%s %s, %s"), GDynamicRHI ? GDynamicRHI->GetName() : TEXT("?"), Fl, *GRHIAdapterName);
}

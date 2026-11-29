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

void FFlightGraphics::ApplyPreset(int32 Level, bool bSetResolution)
{
	Level = FMath::Clamp(Level, 0, 4);
	UGameUserSettings* S = UGameUserSettings::GetGameUserSettings();
	S->SetOverallScalabilityLevel(Level);
	if (bSetResolution)
	{
		// render resolution per preset, upscaled by TSR (FXAA on Niedrig): Episch at 67 % reaches ~40 fps on an
		// RTX 3050 in 1080p (graphics R7, criterion D); the user can still change it in the menu
		static const float ResPercent[] = { 75.f, 100.f, 80.f, 67.f, 100.f };
		S->SetResolutionScaleNormalized(FMath::Clamp((ResPercent[Level] - 50.f) / 50.f, 0.f, 1.f));
	}
	S->ApplySettings(false);

	// Extras on top of DefaultScalability.ini that are not part of a scalability group.
	// Low: no TSR (expensive on Maxwell), FXAA, upscale from 75 %.
	SetCVar(TEXT("r.AntiAliasingMethod"), Level == 0 ? 1 : (Level == 1 ? 2 : 4));
	// not scalability variables, so they cannot live in DefaultScalability.ini: Niedrig without Lumen
	SetCVar(TEXT("r.DynamicGlobalIlluminationMethod"), Level == 0 ? 0 : 1);
	SetCVar(TEXT("r.ReflectionMethod"), Level == 0 ? 2 : 1);
	SetCVar(TEXT("r.VolumetricCloud"), Level >= 1 ? 1 : 0);
	SetCVar(TEXT("r.Water.SingleLayer.Reflection"), Level >= 2 ? 2 : 1);
	// Cinematic: hardware ray traced Lumen where the GPU can (RTX), no other caps.
	SetCVar(TEXT("r.Lumen.HardwareRayTracing"), (Level >= 4 && GRHISupportsRayTracing) ? 1 : 0);
	SetCVarF(TEXT("foliage.LODDistanceScale"), Level == 0 ? 0.8f : Level == 1 ? 0.8f : Level == 2 ? 1.f : Level == 3 ? 1.5f : 2.5f);

	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	Cfg.SetInt64(TEXT("graphics"), TEXT("preset"), Level);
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
	S->SetResolutionScaleNormalized(FMath::Clamp((Percent - 50.f) / 50.f, 0.f, 1.f));
	S->ApplySettings(false);
}

float FFlightGraphics::GetResolutionScale()
{
	return 50.f + 50.f * UGameUserSettings::GetGameUserSettings()->GetResolutionScaleNormalized();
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
		ApplyPreset(Forced);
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

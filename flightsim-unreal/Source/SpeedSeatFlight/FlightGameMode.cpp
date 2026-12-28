#include "FlightGameMode.h"
#include "CessnaPawn.h"
#include "FlightBench.h"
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
	/** For variables that DefaultEngine.ini [RendererSettings] sets: project settings beat ECVF_SetByGameSetting (and
	 *  scalability), so a normal Set is silently ignored. The console (-ExecCmds) still wins over this. */
	void ForceCVar(const TCHAR* Name, int32 V)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name)) C->Set(V, ECVF_SetByGameOverride);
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
	// When grass.* changes, the engine rebuilds all landscape grass at once. At startup there is no camera yet, and then
	// it does so for the whole island without any culling: 27 million pieces, 50-430 ms per frame, on Episch even a
	// broken picture (GPU-Scene overflow). So the change is reported while the grass is off; afterwards it grows back
	// around the camera, piece by piece.
	IConsoleVariable* Grass = IConsoleManager::Get().FindConsoleVariable(TEXT("grass.Enable"));
	const int32 GrassOn = Grass ? Grass->GetInt() : 0;
	if (Grass) Grass->SetWithCurrentPriority(0);
	UGameUserSettings* S = UGameUserSettings::GetGameUserSettings();
	S->SetOverallScalabilityLevel(Level);
	// Episch: Lumen one step down saves 2-5 ms on an RTX 3050. Together with the far forest thinning in IslandScatter
	// this gets the five measured views above 40 fps (perf26).
	if (Level == 3) S->SetGlobalIlluminationQuality(2);
	// Render resolution in real percent, upscaled by TSR (TAA on Niedrig and Mittel). The "normalized" API maps 0..1 to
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
	FParse::Value(FCommandLine::Get(), TEXT("respercent="), Percent);      // review pictures only
	S->SetResolutionScaleValueEx(Percent);
	if (bSave) S->ApplySettings(false);      // also writes GameUserSettings.ini
	else S->ApplyNonResolutionSettings();

	// Extras on top of DefaultScalability.ini that are not part of a scalability group.
	// Niedrig and Mittel: no TSR (expensive on Maxwell) but the older temporal method. FXAA tore wires, struts and far trunks into dashes;
	// it costs 0.3 ms more (RTX 3070, measured).
	ForceCVar(TEXT("r.AntiAliasingMethod"), Level <= 1 ? 2 : 4);
	// not scalability variables, so they cannot live in DefaultScalability.ini: Niedrig without Lumen
	ForceCVar(TEXT("r.DynamicGlobalIlluminationMethod"), Level == 0 ? 0 : 1);
	ForceCVar(TEXT("r.ReflectionMethod"), Level == 0 ? 2 : 1);
	ForceCVar(TEXT("r.Shadow.Virtual.Enable"), Level == 0 ? 0 : 1);
	// Niedrig: what is hidden is tested against the depth pyramid in one pass. The 500 to 1100 single tests of the plants and houses cost
	// the card up to 1.4 ms and the processor as many draw calls (RTX 3070, DX11, 62 %); nothing appeared late in fast turns and low passes.
	SetCVar(TEXT("r.HZBOcclusion"), Level == 0 ? 1 : 0);
	SetCVar(TEXT("r.VolumetricCloud"), Level >= 1 ? 1 : 0);
	// Set on EVERY level: these used to be only in the Low section of DefaultScalability.ini, so they stayed on their
	// Low value after switching up (calm water without sky reflections on Episch after a run on Niedrig).
	SetCVar(TEXT("r.SkyLight.RealTimeReflectionCapture"), Level == 0 ? 0 : 1);
	// (r.VolumetricFog and r.AmbientOcclusionLevels are not here: BaseScalability.ini sets them on all levels)
	SetCVarF(TEXT("r.StaticMeshLODDistanceScale"), Level == 0 ? 1.6f : 1.f);
	SetCVarF(TEXT("r.LandscapeLOD0DistributionScale"), Level == 0 ? 0.8f : 1.f);
	// cloud shadows cost 6-7 ms on an RTX 3050 (Episch, 1080p at 67 %, 3 runs each with and without): Kino only
	SetCVar(TEXT("r.VolumetricCloud.ShadowMap"), Level >= 4 ? 1 : 0);
	// Hoch: captures and sky only on water (cheap). Episch and Kino: the scene's own reflections (Lumen), otherwise the
	// crater lake mirrored nothing of its walls (graphics R18 K1, R20 K1)
	// Episch / Kino: screen-space reflections only (3). The scene's Lumen reflections (1) mirrored the crater walls too,
	// but left glowing cyan specks in shallow water (graphics R22 N1, R23 N6); SSR keeps the mirrored walls.
	SetCVar(TEXT("r.Water.SingleLayer.Reflection"), Level == 2 ? 2 : (Level >= 3 ? 3 : 1));
	// Cinematic: hardware ray traced Lumen where the GPU can (RTX), no other caps.
	ForceCVar(TEXT("r.Lumen.HardwareRayTracing"), (Level >= 4 && GRHISupportsRayTracing) ? 1 : 0);
	SetCVarF(TEXT("foliage.LODDistanceScale"), Level == 0 ? 0.55f : Level == 1 ? 0.68f : Level == 2 ? 1.f : Level == 3 ? 1.5f : 2.5f);      // smaller = the simple trees begin nearer
	ApplyDetail(Level);

	IConsoleManager::Get().CallAllConsoleVariableSinks();   // the engine sees the new grass values here, with the grass off
	if (Grass) Grass->SetWithCurrentPriority(GrassOn);

	// what is really active now, not what was asked for
	FString Active;
	for (const TCHAR* Name : { TEXT("r.ScreenPercentage"), TEXT("r.AntiAliasingMethod"), TEXT("r.DynamicGlobalIlluminationMethod"), TEXT("r.ReflectionMethod"),
		TEXT("r.Shadow.Virtual.Enable"), TEXT("r.Lumen.HardwareRayTracing"), TEXT("r.SkyLight.RealTimeReflectionCapture"), TEXT("r.VolumetricCloud"),
		TEXT("r.VolumetricCloud.ShadowMap"), TEXT("r.VolumetricFog"), TEXT("r.AmbientOcclusionLevels"), TEXT("r.StaticMeshLODDistanceScale"),
		TEXT("r.LandscapeLOD0DistributionScale"), TEXT("foliage.LODDistanceScale"), TEXT("r.ViewDistanceScale"), TEXT("r.HZBOcclusion") })
	{
		const IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name);
		Active += FString::Printf(TEXT(" %s=%s"), Name, C ? *C->GetString() : TEXT("missing"));
	}
	UE_LOG(LogTemp, Display, TEXT("GfxActive preset=%d%s"), Level, *Active);

	if (!bSave) { UpdateAutoResolution(Level); return; }
	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	Cfg.SetInt64(TEXT("graphics"), TEXT("preset"), Level);
	Cfg.SetString(TEXT("graphics"), TEXT("resolution"), *FString::Printf(TEXT("%.0f"), Percent));
	Cfg.SetString(TEXT("graphics"), TEXT("detected"), TEXT("true"));
	if (bSetResolution) Cfg.SetString(TEXT("graphics"), TEXT("autores"), TEXT("true"));
	Cfg.Dirty = true;
	Cfg.Write(GfxSettingsPath());
	UpdateAutoResolution(Level);
}

void FFlightGraphics::UpdateAutoResolution(int32 Level)
{
	const int32 Limit = GetFrameLimit();
	RunAutoResolution(Level == 0 && GetAutoResolution(), Limit > 0 ? float(Limit) : 40.f);
}

bool FFlightGraphics::GetAutoResolution()
{
	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	bool bAuto = true;
	if (FParse::Param(FCommandLine::Get(), TEXT("autores"))) return true;
	if (Cfg.GetBool(TEXT("graphics"), TEXT("autores"), bAuto)) return bAuto;
	// settings of an earlier version: whoever changed the resolution keeps it
	FString Text;
	return !Cfg.GetString(TEXT("graphics"), TEXT("resolution"), Text) || FMath::IsNearlyEqual(FCString::Atof(*Text), 75.f, 0.5f);
}

void FFlightGraphics::SetAutoResolution(bool b)
{
	FConfigFile Cfg;
	Cfg.Read(GfxSettingsPath());
	Cfg.SetString(TEXT("graphics"), TEXT("autores"), b ? TEXT("true") : TEXT("false"));
	Cfg.Dirty = true;
	Cfg.Write(GfxSettingsPath());
	UpdateAutoResolution(CurrentPreset());
}

void FFlightGraphics::SetFrameLimit(int32 Fps)
{
	UGameUserSettings* S = UGameUserSettings::GetGameUserSettings();
	S->SetFrameRateLimit(float(Fps));
	S->ApplySettings(false);
	UpdateAutoResolution(CurrentPreset());
}

int32 FFlightGraphics::GetFrameLimit()
{
	return FMath::RoundToInt(UGameUserSettings::GetGameUserSettings()->GetFrameRateLimit());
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
	Cfg.SetString(TEXT("graphics"), TEXT("autores"), TEXT("false"));      // the player's own choice
	Cfg.Dirty = true;
	Cfg.Write(GfxSettingsPath());
	UpdateAutoResolution(CurrentPreset());
}

float FFlightGraphics::GetResolutionScale()
{
	if (const float Auto = AutoResolutionPercent(); Auto > 0.f) return Auto;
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
	if (FParse::Param(FCommandLine::Get(), TEXT("fastreadback"))) UnblockReadbacks(true);
	int32 Forced = FFlightBench::Active() ? 0 : -1;
	if (FParse::Value(FCommandLine::Get(), TEXT("gfx="), Forced) || Forced >= 0)
	{
		// -gfxfrom=<n>: apply another preset first, to test that nothing sticks when switching in one session
		int32 From = -1;
		if (FParse::Value(FCommandLine::Get(), TEXT("gfxfrom="), From)) ApplyPreset(From, true, false);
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

bool FFlightGraphics::GetDx11Wish()
{
	FString Name;
	return GConfig->GetString(TEXT("D3DRHIPreference"), TEXT("PreferredRHI"), Name, GGameUserSettingsIni) && Name == TEXT("dx11");
}

void FFlightGraphics::SetDx11Wish(bool b)
{
	if (b) GConfig->SetString(TEXT("D3DRHIPreference"), TEXT("PreferredRHI"), TEXT("dx11"), GGameUserSettingsIni);
	else GConfig->RemoveKey(TEXT("D3DRHIPreference"), TEXT("PreferredRHI"), GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

FString FFlightGraphics::RhiDescription()
{
	const TCHAR* Fl = GMaxRHIFeatureLevel >= ERHIFeatureLevel::SM6 ? TEXT("SM6") : TEXT("SM5");
	return FString::Printf(TEXT("%s %s, %s"), GDynamicRHI ? GDynamicRHI->GetName() : TEXT("?"), Fl, *GRHIAdapterName);
}

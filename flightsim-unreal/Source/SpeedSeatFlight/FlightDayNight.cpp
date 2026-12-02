#include "FlightDayNight.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "EngineUtils.h"
#include "FlightAudio.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

float AFlightDayNight::Hour = 11.f;
float AFlightDayNight::Speed = 0.f;
float AFlightDayNight::NightFactor = 0.f;
float AFlightDayNight::LampFactor = 0.f;

namespace
{
	FString TimeSettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }
}

AFlightDayNight::AFlightDayNight()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
}

void AFlightDayNight::SetHour(float H) { Hour = FMath::Fmod(H + 24.f, 24.f); }
void AFlightDayNight::SetSpeed(float S) { Speed = FMath::Max(S, 0.f); }

void AFlightDayNight::Save()
{
	FConfigFile C;
	C.Read(TimeSettingsPath());
	C.SetString(TEXT("time"), TEXT("hour"), *FString::Printf(TEXT("%.2f"), Hour));
	C.SetString(TEXT("time"), TEXT("speed"), *FString::Printf(TEXT("%.1f"), Speed));
	C.Dirty = true;
	C.Write(TimeSettingsPath());
}

void AFlightDayNight::BeginPlay()
{
	Super::BeginPlay();
	{
		FConfigFile C;
		C.Read(TimeSettingsPath());
		FString S;
		if (C.GetString(TEXT("time"), TEXT("hour"), S)) SetHour(FCString::Atof(*S));
		if (C.GetString(TEXT("time"), TEXT("speed"), S)) SetSpeed(FCString::Atof(*S));
		float H = 0.f;
		if (FParse::Value(FCommandLine::Get(), TEXT("-time="), H)) { SetHour(H); Speed = 0.f; }
		float Sp = 0.f;
		if (FParse::Value(FCommandLine::Get(), TEXT("-timespeed="), Sp)) SetSpeed(Sp);
	}
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (ASkyLight* Sl = Cast<ASkyLight>(A))
		{
			Sky = Sl->GetLightComponent();
			if (Sky.IsValid()) SkyLowerBase = Sky->LowerHemisphereColor;
		}
		if (A->ActorHasTag(TEXT("Sun")) || A->ActorHasTag(TEXT("Moon")))
		{
			if (ADirectionalLight* L = Cast<ADirectionalLight>(A))
			{
				UDirectionalLightComponent* C = Cast<UDirectionalLightComponent>(L->GetLightComponent());
				(A->ActorHasTag(TEXT("Sun")) ? Sun : Moon) = C;
			}
		}
		else if (A->ActorHasTag(TEXT("Stars")))
		{
			Stars.Add(A);
			// not in the sky capture: on Niedrig the bright star texture lit the whole ground at night (backlog 52)
			A->ForEachComponent<UPrimitiveComponent>(false, [](UPrimitiveComponent* P)
			{
				P->bVisibleInReflectionCaptures = false;
				P->bVisibleInRealTimeSkyCaptures = false;
				P->MarkRenderStateDirty();
			});
		}
		else if (A->ActorHasTag(TEXT("LowClouds")))
		{
			LowClouds.Add(A);
		}
		else if (A->ActorHasTag(TEXT("NightLight")))
		{
			NightLights.Add(A);
			const ULightComponent* Lc = A->FindComponentByClass<ULightComponent>();
			NightLightBase.Add(Lc ? Lc->Intensity : 0.f);
		}
	}
	Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Flight/MPC_Flight.MPC_Flight"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Apply();
}

void AFlightDayNight::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Speed > 0.f && !GetWorld()->IsPaused())
	{
		SetHour(Hour + DeltaSeconds * Speed / 3600.f);
	}
	Apply();
}

void AFlightDayNight::Apply()
{
	// Sun: rises in the east at 6:15, culminates in the south at ~70 deg, sets in the west at 18:30.
	const float DayAngle = (Hour - 12.25f) / 12.25f * PI;          // 0 at noon
	const float SunElev = 90.f - FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(0.94f * FMath::Cos(DayAngle) - 0.05f, -1.f, 1.f)));
	const float SunAz = 180.f + FMath::RadiansToDegrees(FMath::Atan2(FMath::Sin(DayAngle), 0.35f * FMath::Cos(DayAngle) + 0.1f)); // from north, clockwise
	// Twilight: the sky stays bright until the sun is well below the horizon (about 6 deg civil, 12 deg nautical)
	NightFactor = 1.f - FMath::SmoothStep(-16.f, -6.f, SunElev);
	LampFactor = 1.f - FMath::SmoothStep(-4.f, 4.f, SunElev);
	FlightAudio::GTimeOfDayHours = Hour;
	bool bRecaptureSky = false;

	if (UDirectionalLightComponent* S = Sun.Get())
	{
		// light points away from the sun: pitch = -elevation, yaw = azimuth + 180
		S->GetOwner()->SetActorRotation(FRotator(-SunElev, SunAz + 180.f, 0.f));
		// The atmosphere dims and reddens the low sun itself. Doing it here as well made the whole sunset sky orange
		// and the twilight black, because the sky is lit by this light.
		// Below the horizon it only lights the sky. The boost makes up for the lower limit of the auto exposure (needed
		// for dark nights), which otherwise turned the twilight darker than the night.
		// Exponential, like real twilight fades: a smooth step made 18:18 brighter than 18:09.
		const float Twilight = FMath::Min(FMath::Exp(0.5f * FMath::Max(0.f, 1.f - SunElev)), 30.f);
		S->SetIntensity(10.f * Twilight * FMath::SmoothStep(-18.f, -9.f, SunElev));
		S->SetUseTemperature(true);
		S->SetTemperature(5800.f);
		// Close to the horizon only pure red light gets through the air (wall RGB 42,0,0 with the sky light off). It is
		// the smaller part of the red cliffs of backlog 55, the red evening sky is the larger one (rot47 test). Tinting
		// the sky light for that moment was tried and dropped: every version made the ground brighter again (rot50, rot51).
		S->SetDiffuseScale(FMath::SmoothStep(-0.5f, 5.f, SunElev));
		S->SetVisibility(SunElev > -18.f);
	}
	if (USkyLightComponent* Sl = Sky.Get())
	{
		// solid lower hemisphere = light from the sea: follows the daylight, otherwise the waves glow at night
		// Follows the sun, not NightFactor (that only starts at -6 deg): the daytime blue from below made light blue
		// spots on the waves at sunset (graphics R11.3)
		const float Scale = FMath::Lerp(0.01f, 1.f, FMath::SmoothStep(-4.f, 20.f, SunElev));
		if (FMath::Abs(Scale - SkyLowerScale) > 0.005f)
		{
			SkyLowerScale = Scale;
			Sl->SetLowerHemisphereColor(SkyLowerBase * Scale);
		}
		// Niedrig has no real time sky capture: without this the light of the first capture stays all evening (backlog 52)
		static const IConsoleVariable* RealTime = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SkyLight.RealTimeReflectionCapture"));
		if (RealTime && RealTime->GetInt() == 0 && FMath::Abs(SunElev - SkyCapturedElev) >= 2.f)
		{
			SkyCapturedElev = SunElev;
			bRecaptureSky = true;    // after the sun and the moon are set below
		}
	}
	if (UDirectionalLightComponent* M = Moon.Get())
	{
		const float MoonElev = FMath::Clamp(-SunElev * 0.8f + 10.f, -30.f, 65.f);
		M->GetOwner()->SetActorRotation(FRotator(-MoonElev, SunAz, 0.f));
		// moonlight comes in during twilight, before the stars
		const float MoonFactor = 1.f - FMath::SmoothStep(-6.f, 1.f, SunElev);
		// Same light on flat ground at every height of the moon: with a fixed strength the rising moon made the ground
		// brighter from 18:45 (0.17) to 22:00 (0.48) (graphics R11.1)
		M->SetIntensity(0.08f / FMath::Sin(FMath::DegreesToRadians(FMath::Max(MoonElev, 12.f))) * MoonFactor * FMath::SmoothStep(0.f, 10.f, MoonElev));
		M->SetVisibility(MoonFactor > 0.02f);
	}
	if (bRecaptureSky && Sky.IsValid())
	{
		Sky->RecaptureSky();
		UE_LOG(LogTemp, Display, TEXT("Sky light captured again at sun elevation %.1f"), SunElev);
	}
	for (const TWeakObjectPtr<AActor>& A : Stars)
	{
		if (A.IsValid()) A->SetActorHiddenInGame(NightFactor < 0.05f);
	}
	for (int32 i = 0; i < NightLights.Num(); ++i)
	{
		if (!NightLights[i].IsValid()) continue;
		if (ULightComponent* Lc = NightLights[i]->FindComponentByClass<ULightComponent>())
		{
			Lc->SetIntensity(NightLightBase[i] * LampFactor);
			Lc->SetVisibility(LampFactor > 0.02f);
		}
	}
	if (Mpc)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Mpc, TEXT("Night"), NightFactor);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Mpc, TEXT("Lamps"), LampFactor);
		// for the Niedrig cloud dome: direction to the sun, its colour (warm near the horizon) and the daylight in alpha
		const float E = FMath::DegreesToRadians(SunElev), Az = FMath::DegreesToRadians(SunAz);
		const FVector Dir(FMath::Cos(E) * FMath::Cos(Az), FMath::Cos(E) * FMath::Sin(Az), FMath::Sin(E));
		const FLinearColor Warm(1.f, 0.45f, 0.20f), Day(1.f, 0.98f, 0.94f);
		FLinearColor Tint = FMath::Lerp(Warm, Day, FMath::SmoothStep(0.f, 18.f, SunElev));
		Tint.A = FMath::Lerp(0.03f, 1.f, FMath::SmoothStep(-9.f, 4.f, SunElev));
		UKismetMaterialLibrary::SetVectorParameterValue(this, Mpc, TEXT("SunDir"), FLinearColor(Dir.X, Dir.Y, Dir.Z, 0.f));
		UKismetMaterialLibrary::SetVectorParameterValue(this, Mpc, TEXT("SunTint"), Tint);
	}
	// the painted cloud layer only where the volumetric clouds are off (Niedrig); follows a preset change at once
	static const IConsoleVariable* Vc = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricCloud"));
	const bool bLowClouds = Vc && Vc->GetInt() == 0;
	for (const TWeakObjectPtr<AActor>& A : LowClouds)
	{
		if (A.IsValid() && A->IsHidden() == bLowClouds) A->SetActorHiddenInGame(!bLowClouds);
	}
}

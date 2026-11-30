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
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

float AFlightDayNight::Hour = 11.f;
float AFlightDayNight::Speed = 0.f;
float AFlightDayNight::NightFactor = 0.f;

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
		else if (A->ActorHasTag(TEXT("Stars"))) Stars.Add(A);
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
	NightFactor = 1.f - FMath::SmoothStep(-9.f, 3.f, SunElev);
	FlightAudio::GTimeOfDayHours = Hour;

	if (UDirectionalLightComponent* S = Sun.Get())
	{
		// light points away from the sun: pitch = -elevation, yaw = azimuth + 180
		S->GetOwner()->SetActorRotation(FRotator(-SunElev, SunAz + 180.f, 0.f));
		const float Up = FMath::SmoothStep(-4.f, 10.f, SunElev);
		S->SetIntensity(10.f * Up);
		S->SetUseTemperature(true);
		S->SetTemperature(FMath::Lerp(2600.f, 6000.f, FMath::SmoothStep(0.f, 25.f, SunElev)));
		S->SetVisibility(SunElev > -6.f);
	}
	if (USkyLightComponent* Sl = Sky.Get())
	{
		// solid lower hemisphere = light from the sea: follows the daylight, otherwise the waves glow at night
		const float Scale = FMath::Lerp(1.f, 0.01f, NightFactor);
		if (FMath::Abs(Scale - SkyLowerScale) > 0.005f)
		{
			SkyLowerScale = Scale;
			Sl->SetLowerHemisphereColor(SkyLowerBase * Scale);
		}
	}
	if (UDirectionalLightComponent* M = Moon.Get())
	{
		const float MoonElev = FMath::Clamp(-SunElev * 0.8f + 10.f, -30.f, 65.f);
		M->GetOwner()->SetActorRotation(FRotator(-MoonElev, SunAz, 0.f));
		M->SetIntensity(1.2f * NightFactor * FMath::SmoothStep(0.f, 10.f, MoonElev));
		M->SetVisibility(NightFactor > 0.02f);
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
			Lc->SetIntensity(NightLightBase[i] * FMath::SmoothStep(0.2f, 0.7f, NightFactor));
			Lc->SetVisibility(NightFactor > 0.2f);
		}
	}
	if (Mpc)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Mpc, TEXT("Night"), NightFactor);
	}
}

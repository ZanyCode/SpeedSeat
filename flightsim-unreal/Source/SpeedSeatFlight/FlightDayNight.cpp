#include "FlightDayNight.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/Canvas.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "EngineUtils.h"
#include "FlightAudio.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/Texture.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

float AFlightDayNight::Hour = 11.f;
float AFlightDayNight::Speed = 0.f;
float AFlightDayNight::NightFactor = 0.f;
float AFlightDayNight::LampFactor = 0.f;

namespace
{
	FString TimeSettingsPath() { return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")); }

	/** The light by height of the sun (degrees). Everything between two rows is blended. This table is the look of the
	    day: other areas check their colours at Elev >= 20 (exposure EV100 1.4 .. 4.6, sun 10 lux, sky light 1). */
	enum ELightColumn { Elev, SkyLight, SkyR, SkyG, SkyB, EvMin, EvMax, Bias, MoonLux, Lamps, Saturation, Contrast, GainR, GainG, GainB, Mist,
		Ozone, AirR, AirG, AirB, Mie, AirDepth, ShadowSat, SunGain, FogR, FogG, FogB, NumColumns };
	// Mist = density of the ground mist. Ozone: 0 = the engine's colour of ozone, which takes only green out of the light and makes
	// the twilight purple, 1 = the real one (orange and green), which leaves the blue of dusk. Air = brightness of the sky,
	// Mie = haze and glow around sun and moon, AirDepth = how fast distance fades into the air. Above 2 by day the horizon vanishes.
	// Sun = light of the sun on the ground only. Sky colours above 1 are cut off by the engine. Mist: its colour, as a factor on the mean light of the sky.
	const float LightRowsDefault[][NumColumns] = {
		//  Elev  Sky   sky colour          EvMin EvMax Bias  Moon  Lamps  Sat   Contr gain                 Mist   Ozone air                  Mie   Depth ShadowSat Sun  colour of the mist
		{ -90.f, 3.40f, 0.72f, 0.86f, 1.00f, 1.00f, 1.60f, 0.60f, 0.56f, 1.00f, 0.74f, 1.03f, 0.96f, 1.00f, 1.05f, 0.000f, 0.6f, 0.25f, 0.33f, 0.47f, 1.0f, 2.6f, 0.40f, 1.00f, 0.00f, 0.00f, 0.00f },
		{ -12.f, 3.40f, 0.72f, 0.86f, 1.00f, 1.00f, 1.60f, 0.60f, 0.56f, 1.00f, 0.74f, 1.03f, 0.96f, 1.00f, 1.05f, 0.000f, 0.6f, 0.25f, 0.33f, 0.47f, 1.0f, 2.6f, 0.40f, 1.00f, 0.00f, 0.00f, 0.00f },
		{ -9.f, 2.80f, 0.70f, 0.86f, 1.00f, 1.00f, 1.80f, 0.60f, 0.45f, 1.00f, 0.76f, 1.01f, 0.97f, 1.00f, 1.02f, 0.000f, 1.0f, 0.60f, 0.64f, 0.72f, 1.0f, 2.4f, 0.42f, 1.00f, 0.00f, 0.00f, 0.00f },
		{ -6.f, 1.75f, 0.50f, 0.64f, 1.00f, 1.00f, 2.00f, 0.55f, 0.15f, 1.00f, 0.92f, 0.96f, 1.00f, 1.00f, 1.00f, 0.024f, 1.0f, 1.00f, 1.00f, 1.00f, 1.0f, 2.90f, 0.42f, 1.00f, 1.00f, 0.88f, 1.20f },
		{ -2.f, 1.30f, 0.64f, 0.76f, 1.00f, 1.00f, 3.00f, 0.60f, 0.00f, 1.00f, 0.96f, 1.00f, 1.00f, 1.00f, 1.00f, 0.012f, 1.0f, 1.00f, 1.00f, 1.00f, 1.0f, 2.0f, 0.60f, 1.10f, 1.50f, 1.00f, 0.90f },
		{ 3.f, 1.60f, 0.84f, 0.90f, 1.00f, 1.00f, 4.00f, 0.60f, 0.00f, 0.50f, 1.02f, 1.02f, 1.03f, 0.99f, 0.95f, 0.010f, 0.155f, 1.00f, 1.00f, 1.00f, 1.0f, 2.0f, 1.00f, 1.55f, 2.10f, 1.50f, 0.90f },
		{ 4.5f, 2.20f, 0.62f, 0.80f, 1.00f, 1.00f, 4.10f, 0.90f, 0.00f, 0.50f, 0.98f, 1.05f, 1.01f, 1.00f, 0.98f, 0.028f, 0.10f, 1.00f, 1.00f, 1.00f, 1.0f, 1.80f, 1.00f, 1.85f, 1.40f, 1.15f, 1.00f },
		{ 6.f, 2.10f, 0.62f, 0.80f, 1.00f, 1.00f, 4.20f, 1.00f, 0.00f, 0.50f, 0.98f, 1.06f, 1.01f, 1.00f, 0.98f, 0.034f, 0.10f, 1.00f, 1.00f, 1.00f, 1.0f, 1.80f, 1.00f, 1.95f, 1.30f, 1.15f, 1.00f },
		{ 12.f, 1.05f, 1.00f, 1.00f, 1.00f, 1.20f, 4.40f, 0.70f, 0.00f, 0.55f, 1.04f, 1.05f, 1.01f, 1.00f, 0.99f, 0.006f, 0.05f, 1.00f, 1.00f, 1.00f, 1.0f, 2.8f, 1.00f, 1.35f, 1.50f, 1.30f, 1.10f },
		{ 20.f, 1.00f, 1.00f, 1.00f, 1.00f, 1.40f, 4.60f, 0.60f, 0.00f, 0.60f, 1.08f, 1.05f, 1.00f, 1.00f, 1.00f, 0.000f, 0.0f, 1.00f, 1.00f, 1.00f, 1.0f, 1.15f, 1.00f, 1.00f, 1.00f, 1.00f, 1.00f },
		{ 90.f, 1.00f, 1.00f, 1.00f, 1.00f, 1.40f, 4.60f, 0.60f, 0.00f, 0.60f, 1.08f, 1.09f, 1.00f, 1.00f, 1.00f, 0.000f, 0.0f, 0.95f, 0.99f, 1.05f, 0.8f, 0.85f, 1.00f, 1.00f, 1.00f, 1.00f, 1.00f } };

	/** -lighttable=<file> (same columns, '#' = comment) replaces the table, to try values without compiling. */
	const TArray<TArray<float>>& LightRows()
	{
		static const TArray<TArray<float>> Rows = []()
		{
			TArray<TArray<float>> R;
			FString File;
			TArray<FString> Lines;
			if (FParse::Value(FCommandLine::Get(), TEXT("lighttable="), File) && FFileHelper::LoadFileToStringArray(Lines, *File))
			{
				for (const FString& L : Lines)
				{
					TArray<FString> W;
					L.ParseIntoArrayWS(W);
					if (W.Num() < NumColumns || W[0].StartsWith(TEXT("#"))) continue;
					TArray<float>& Row = R.AddDefaulted_GetRef();
					for (int32 i = 0; i < NumColumns; ++i) Row.Add(FCString::Atof(*W[i]));
				}
			}
			if (R.Num() < 2)
			{
				R.Reset();
				for (const auto& Row : LightRowsDefault) R.Add(TArray<float>(Row, NumColumns));
			}
			return R;
		}();
		return Rows;
	}

	void LightAt(float SunElev, float (&Out)[NumColumns])
	{
		const TArray<TArray<float>>& R = LightRows();
		int32 i = 0;
		while (i < R.Num() - 2 && SunElev > R[i + 1][Elev]) ++i;
		const float T = FMath::Clamp((SunElev - R[i][Elev]) / FMath::Max(R[i + 1][Elev] - R[i][Elev], 0.01f), 0.f, 1.f);
		for (int32 k = 0; k < NumColumns; ++k) Out[k] = FMath::Lerp(R[i][k], R[i + 1][k], T);
	}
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
		if (APostProcessVolume* V = Cast<APostProcessVolume>(A))
		{
			if (V->bUnbound) Post = V;
		}
		if (USkyAtmosphereComponent* At = A->FindComponentByClass<USkyAtmosphereComponent>())
		{
			Air = At;
			AirTint = At->SkyLuminanceFactor;
			MieBase = At->MieScatteringScale;
		}
		if (AExponentialHeightFog* F = Cast<AExponentialHeightFog>(A)) Haze = F->GetComponent();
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
				P->TranslucencySortPriority = -200;      // behind the painted clouds of Niedrig (their dome has -100), or they shine through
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
			float Base = Lc ? Lc->Intensity : 0.f;
			if (UPointLightComponent* Pl = A->FindComponentByClass<UPointLightComponent>(); Pl && Pl->bUseInverseSquaredFalloff)
			{
				// With the square of the distance a lamp made one blown out spot and lit nothing around it. This falloff is wide and reaches grass, walls
				// and trees inside the same radius; as bright as before at a quarter of the radius. Lux = candela / m2.
				const float Candela = Pl->IntensityUnits == ELightUnits::Candelas ? Base : Pl->IntensityUnits == ELightUnits::Lumens ? Base / (4.f * UE_PI) : Base * 16.f / 10000.f;
				Base = 1.3f * Candela / FMath::Square(FMath::Max(Pl->AttenuationRadius * 0.0025f, 1.f));
				Pl->bUseInverseSquaredFalloff = false;
				Pl->SetIntensityUnits(ELightUnits::Unitless);
				// large ones (apron): separate pools instead of one oval
				const bool bLarge = Pl->AttenuationRadius > 6000.f;
				if (bLarge) Pl->SetAttenuationRadius(Pl->AttenuationRadius * 0.5f);
				Pl->SetLightFalloffExponent(bLarge ? 5.f : 3.f);
				// far away only the glow of the lamp stays (Niedrig: half of it, r.LightMaxDrawDistanceScale)
				Pl->MaxDrawDistance = bLarge ? 800000.f : 300000.f;
				Pl->MaxDistanceFadeRange = 60000.f;
				Pl->MarkRenderStateDirty();
			}
			NightLightBase.Add(Base);
		}
	}
	SetUpSky();
	Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Flight/MPC_Flight.MPC_Flight"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Apply();
}

/** The sky's materials have fixed names (build_level.py, sky_instance), so a map that was built before a change shows them too. */
void AFlightDayNight::SetUpSky()
{
	auto Material = [](const TCHAR* Name)
	{
		return LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Flight/Sky/%s.%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	};
	UMaterialInterface *Volume = Material(TEXT("MI_Clouds")), *Shadow = Material(TEXT("MI_CloudShadow")), *Low = Material(TEXT("MI_LowClouds")),
		*High = Material(TEXT("MI_HighClouds")), *Star = Material(TEXT("MI_Stars"));
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (UVolumetricCloudComponent* C = It->FindComponentByClass<UVolumetricCloudComponent>())
		{
			if (Volume) C->SetMaterial(Volume);
			Clouds = C;
			C->SetShadowTracingDistance(1.5f);        // km: the ten steps of the shadow stay within one cloud
			C->SetViewSampleCountScale(6.3f);         // the preset limits it, r.VolumetricCloud.ViewRaySampleMaxCount
		}
	}
	// the same shadows, only smaller and lighter over Isla Tormenta (import_fort_shadow.py)
	if (!FParse::Param(FCommandLine::Get(), TEXT("oldcloudshadow")))
	{
		if (UMaterialInterface* Fort = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortCloudShadow.M_FortCloudShadow"), nullptr, LOAD_NoWarn | LOAD_Quiet)) Shadow = Fort;
	}
	if (Shadow && Sun.IsValid()) Sun->SetLightFunctionMaterial(Shadow);
	if (Sun.IsValid())
	{
		// Niedrig has two shadow maps for 150 m: the first one takes the nearest 25 m. With one for all a texel was 30 cm, and legs, wheels
		// and hats had no shadow on the ground (the other presets use virtual shadow maps and ignore this).
		Sun->SetCascadeDistributionExponent(5.f);
		Sun->SetCascadeTransitionFraction(0.15f);
	}
	if (Moon.IsValid())
	{
		Moon->CloudScatteredLuminanceScale = FLinearColor(0.51f, 0.56f, 0.60f);       // darker clouds at night
		Moon->MarkRenderStateDirty();
	}
	if (Sun.IsValid())
	{
		// The sky light spreads the bright horizon after sunset evenly, and the land was one flat grey-green. This light comes from there: no shadow
		// maps, only the short shadows of the picture itself (under palms and houses).
		UDirectionalLightComponent* L = NewObject<UDirectionalLightComponent>(Sun->GetOwner());
		L->SetMobility(EComponentMobility::Movable);
		L->SetAtmosphereSunLight(false);
		L->SetCastShadows(false);
		L->ContactShadowLength = 0.06f;
		L->SetSpecularScale(0.f);
		L->SetForwardShadingPriority(-10);
		L->SetUsingAbsoluteRotation(true);
		L->SetLightColor(FLinearColor(1.f, 0.52f, 0.36f));
		L->SetVisibility(false);
		L->RegisterComponent();
		Afterglow = L;
	}
	SetUpLamps();
	// the same painted clouds with greyer undersides (import_fort_clouds.py)
	if (UMaterialInterface* Fort = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortLowClouds.M_FortLowClouds"), nullptr, LOAD_NoWarn | LOAD_Quiet)) Low = Fort;
	// bright stars shone through the dark clouds of Niedrig, which are not quite opaque (import_fort_shadow.py)
	if (UMaterialInterface* Hidden = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortStars.M_FortStars"), nullptr, LOAD_NoWarn | LOAD_Quiet)) Star = StarView = UMaterialInstanceDynamic::Create(Hidden, this);
	if (Star)
	{
		// the sky does not ask for the fine levels of a texture: on a busy PC the stars stayed a blur, that is, no stars
		TArray<UTexture*> Used;
		Star->GetUsedTextures(Used);
		for (UTexture* T : Used) if (UStreamableRenderAsset* Kept = Cast<UStreamableRenderAsset>(T)) Kept->bForceMiplevelsToBeResident = true;
	}
	for (const TWeakObjectPtr<AActor>& A : Stars)
	{
		A->ForEachComponent<UPrimitiveComponent>(false, [Star](UPrimitiveComponent* P)
		{
			if (Star) P->SetMaterial(0, Star);
			P->SetTranslucentSortPriority(-200);      // behind the painted clouds of Niedrig
		});
	}
	for (const TWeakObjectPtr<AActor>& A : LowClouds)
	{
		UStaticMeshComponent* Dome = A->FindComponentByClass<UStaticMeshComponent>();
		if (!Dome) continue;
		if (Low)
		{
			CloudView = CloudBelowView = UMaterialInstanceDynamic::Create(Low, this);
			Dome->SetMaterial(0, CloudView);
			CloudDome = Dome;
			// in and above the clouds (import_fort_clouds.py)
			if (UMaterialInterface* Above = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortCloudsAbove.M_FortCloudsAbove"), nullptr, LOAD_NoWarn | LOAD_Quiet)) CloudAboveView = UMaterialInstanceDynamic::Create(Above, this);
		}
		if (!High) continue;
		// the thin high clouds of the other presets: the same dome with another material
		UStaticMeshComponent* D = NewObject<UStaticMeshComponent>(A.Get());
		D->SetStaticMesh(Dome->GetStaticMesh());
		D->SetMaterial(0, High);
		D->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		D->SetCastShadow(false);
		D->bVisibleInReflectionCaptures = false;
		D->SetTranslucentSortPriority(-150);
		D->SetWorldTransform(Dome->GetComponentTransform());
		D->SetHiddenInGame(false);
		D->RegisterComponent();
		HighClouds.Add(D);
		// colours of the horizon after sunset (Niedrig has them in its cloud dome)
		if (UMaterialInterface* Band = Material(TEXT("MI_DuskBand")))
		{
			UStaticMeshComponent* B = NewObject<UStaticMeshComponent>(A.Get());
			B->SetStaticMesh(Dome->GetStaticMesh());
			B->SetMaterial(0, Band);
			B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			B->SetCastShadow(false);
			B->bVisibleInReflectionCaptures = false;
			B->SetTranslucentSortPriority(-140);
			B->SetWorldTransform(Dome->GetComponentTransform());
			B->SetHiddenInGame(true);
			B->RegisterComponent();
			DuskBand = B;
		}
	}
	if (!Haze.IsValid())
	{
		// mist in the low ground in the morning, coloured by the atmosphere (its own colour is black)
		AExponentialHeightFog* F = GetWorld()->SpawnActor<AExponentialHeightFog>(FVector(0.f, 0.f, 400.f), FRotator::ZeroRotator);
		if (F && F->GetComponent())
		{
			Haze = F->GetComponent();
			Haze->SetFogHeightFalloff(0.7f);
			Haze->SetSecondFogHeightFalloff(0.03f);
			Haze->SetFogInscatteringColor(FLinearColor::Black);
			Haze->SetStartDistance(3000.f);
			Haze->SetDirectionalInscatteringExponent(6.f);
			Haze->SetDirectionalInscatteringStartDistance(30000.f);
			Haze->SetFogCutoffDistance(2000000.f);    // not over the sky
			Haze->SetFogMaxOpacity(0.85f);
		}
	}
}

/** Lamps of the airfield: the materials with fixed names (LAMPS in build_level.py), and the light of the runway lamps on the ground. */
void AFlightDayNight::SetUpLamps()
{
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	UMaterialInterface* Pool = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Sky/MI_LampPool.MI_LampPool"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	int32 Lamps = 0;
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		TInlineComponentArray<UInstancedStaticMeshComponent*> Parts(*It);
		for (UInstancedStaticMeshComponent* C : Parts)
		{
			const UMaterialInterface* Old = C->GetMaterial(0);
			FString Name = Old ? Old->GetName() : FString();
			if (!Name.RemoveFromStart(TEXT("M_B_"))) continue;
			int32 Hash;
			if (Name.FindLastChar(TEXT('_'), Hash)) Name.LeftInline(Hash);                       // the cache adds a hash
			UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Flight/Sky/MI_Lamp_%s.MI_Lamp_%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (!M) continue;
			C->SetMaterial(0, M);
			C->SetBoundsScale(40.f);                                                            // drawn larger and nearer than they stand
			Lamps += C->GetInstanceCount();
			if (Name != TEXT("RunwayGlow") || !Pool || !Plane) continue;
			UInstancedStaticMeshComponent* D = NewObject<UInstancedStaticMeshComponent>(*It);
			D->SetStaticMesh(Plane);
			D->SetMaterial(0, Pool);
			D->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			D->SetCastShadow(false);
			D->bVisibleInReflectionCaptures = false;
			D->bReceivesDecals = false;
			D->RegisterComponent();
			for (int32 i = 0; i < C->GetInstanceCount(); ++i)
			{
				FTransform T;
				if (C->GetInstanceTransform(i, T, true)) D->AddInstance(FTransform(FRotator::ZeroRotator, T.GetLocation() - FVector(0.0, 0.0, 26.0), FVector(11.0, 11.0, 1.0)), true);
			}
		}
	}
	UE_LOG(LogTemp, Display, TEXT("Airfield lamps: %d with the materials of the sky"), Lamps);
}

static TAutoConsoleVariable<int32> CVarCloudTiles(TEXT("flight.CloudTiles"), 1,
	TEXT("Niedrig: tiles of the cloud panorama painted per frame (of 64). 0 = the clouds stand still; 16 to measure what a tile costs."));

/**
 * Clouds of Niedrig: a panorama of the sky, painted one tile per frame (cloud_bake_material in build_level.py). Marching the
 * clouds for every pixel of every frame left so few steps that their edges fell apart. Two panoramas: one is shown while the
 * other is painted, then they are blended. The dome moves each one to where its clouds are seen from the camera.
 */
void AFlightDayNight::PaintClouds(bool bOn, const FVector& ToLight)
{
	constexpr int32 Width = 4096, Height = 1024, Columns = 8, Tiles = 64, BlendFrames = 24;
	if (StarView) StarView->SetScalarParameterValue(TEXT("Cover"), bOn && CloudView ? 1.f : 0.f);
	if (!bOn || !CloudView)
	{
		if (Panorama[0]) { Panorama[0] = Panorama[1] = nullptr; }
		return;
	}
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Cam) return;
	const FVector At = Cam->GetCameraLocation() * 0.01;
	const float Now = GetWorld()->GetTimeSeconds();
	const FVector Wind(-6.5, 2.0, 0.0);                             // m/s, CLOUDS in build_level.py
	constexpr double CloudBase = 1150.0;                            // m, CLOUDS in build_level.py
	if (CloudAboveView && CloudDome.IsValid())
	{
		// from 420 m below them on the clouds are drawn by the other material: both look the same there
		UMaterialInstanceDynamic* Want = At.Z > CloudBase - 420.0 ? CloudAboveView : CloudBelowView;
		if (CloudView != Want)
		{
			CloudView = Want;
			CloudDome->SetMaterial(0, CloudView);
		}
	}
	if (!Panorama[0])
	{
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Sky/MI_CloudBake.MI_CloudBake"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!M) return;
		CloudBake = UMaterialInstanceDynamic::Create(M, this);
		for (TObjectPtr<UTextureRenderTarget2D>& P : Panorama)
		{
			P = UKismetRenderingLibrary::CreateRenderTarget2D(this, Width, Height, RTF_RGBA8, FLinearColor::Black);
			P->AddressX = TA_Wrap;
			P->AddressY = TA_Clamp;
			P->Filter = TF_Bilinear;
			P->UpdateResource();
		}
		PaintStep = -1;
	}
	auto Outdated = [&](int32 Which) { return FVector::Dist(At, PaintedFrom[Which]) > 2500.0 || (ToLight | PaintedLight[Which]) < 0.985; };
	auto Begin = [&](int32 Which)
	{
		PaintedFrom[Which] = At;
		PaintedLight[Which] = ToLight;
		PaintedTime[Which] = Now;
		CloudBake->SetVectorParameterValue(TEXT("Cam"), FLinearColor(At.X, At.Y, At.Z, 0.f));
		CloudBake->SetVectorParameterValue(TEXT("Sun"), FLinearColor(ToLight.X, ToLight.Y, ToLight.Z, 0.f));
		CloudBake->SetVectorParameterValue(TEXT("Wind"), FLinearColor(-Wind.X * Now, -Wind.Y * Now, 0.f, 0.f));
	};
	auto Paint = [&](int32 Which, int32 First, int32 Count)
	{
		UCanvas* Canvas = nullptr;
		FVector2D Size;
		FDrawToRenderTargetContext Context;
		UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(this, Panorama[Which], Canvas, Size, Context);
		const FVector2D Part(1.0 / Columns, double(Columns) / Tiles);
		for (int32 i = First; Canvas && i < First + Count; ++i)
		{
			const FVector2D Uv = FVector2D(i % Columns, i / Columns) * Part;
			Canvas->K2_DrawMaterial(CloudBake, Uv * FVector2D(Width, Height), Part * FVector2D(Width, Height), Uv, Part);
		}
		UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, Context);
	};
	float Blend = 0.f;
	if (PaintStep < 0)      // the first picture, still behind the loading screen
	{
		Begin(Shown);
		Paint(Shown, 0, Tiles);
		PaintStep = JumpTiles = 0;
	}
	else if (JumpTiles > 0 || Outdated(Shown))
	{
		// A jump of the camera or of the clock. All tiles in one frame were a hitch of 100 ms on the laptop: one column (8 tiles) per frame, those in
		// view first, and the old picture stays until the new one is complete.
		const int32 Next = 1 - Shown;
		if (JumpTiles == 0 || Outdated(Next))
		{
			Begin(Next);
			JumpTiles = 0;
			JumpColumn = FMath::FloorToInt32(FRotator::ClampAxis(Cam->GetCameraRotation().Yaw) / 360.0 * Columns) % Columns;
		}
		const int32 k = JumpTiles / 8, Column = (JumpColumn + (k % 2 ? (k + 1) / 2 : Columns - k / 2)) % Columns;      // 0, +1, -1, +2 ..
		for (int32 Row = 0; Row < Tiles / Columns; ++Row) Paint(Next, Row * Columns + Column, 1);
		JumpTiles += 8;
		if (JumpTiles >= Tiles)
		{
			Shown = Next;
			PaintStep = JumpTiles = 0;
		}
	}
	else
	{
		const int32 Next = 1 - Shown;
		if (PaintStep == 0) Begin(Next);
		const int32 Count = FMath::Clamp(CVarCloudTiles.GetValueOnGameThread(), 0, 16);
		if (PaintStep < Tiles && Count > 0) Paint(Next, PaintStep, FMath::Min(Count, Tiles - PaintStep));
		else if (PaintStep >= Tiles) Blend = FMath::Min(float(PaintStep - Tiles + 1) / BlendFrames, 1.f);
		PaintStep = PaintStep < Tiles ? FMath::Min(PaintStep + Count, Tiles) : PaintStep + 1;
		if (PaintStep >= Tiles + BlendFrames)
		{
			Shown = Next;
			PaintStep = 0;
			Blend = 0.f;
		}
	}
	// the clouds drifted since they were painted: the same as if the camera had been further on
	const int32 Next = 1 - Shown;
	const FVector A = PaintedFrom[Shown] + Wind * (Now - PaintedTime[Shown]), B = PaintedFrom[Next] + Wind * (Now - PaintedTime[Next]);
	CloudView->SetTextureParameterValue(TEXT("PanoA"), Panorama[Shown]);
	CloudView->SetTextureParameterValue(TEXT("PanoB"), Panorama[Next]);
	CloudView->SetVectorParameterValue(TEXT("CamA"), FLinearColor(A.X, A.Y, A.Z, 0.f));
	CloudView->SetVectorParameterValue(TEXT("CamB"), FLinearColor(B.X, B.Y, B.Z, Blend));
	if (StarView)
	{
		StarView->SetTextureParameterValue(TEXT("PanoB"), Panorama[Next]);
		StarView->SetVectorParameterValue(TEXT("CamB"), FLinearColor(B.X, B.Y, B.Z, Blend));
		if (PaintedFrom[Next].Z >= CloudBase) StarView->SetScalarParameterValue(TEXT("Cover"), 0.f);      // painted all the way round: another picture than this material reads
	}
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
	// Sun: rises in the east at 5:55, culminates in the south at 75 deg, sets in the west at 18:10 (Content/Python/stage.py has the same).
	const float DayAngle = (Hour - 12.0545f) / 12.f * PI;          // 0 at noon
	const float SunElev = 90.f - FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(0.94f * FMath::Cos(DayAngle) + 0.0266f, -1.f, 1.f)));
	const float SunAz = 180.f + FMath::RadiansToDegrees(FMath::Atan2(FMath::Sin(DayAngle), 0.35f * FMath::Cos(DayAngle) + 0.1f)); // from north, clockwise
	// Twilight: the sky stays bright until the sun is well below the horizon (about 6 deg civil, 12 deg nautical)
	NightFactor = 1.f - FMath::SmoothStep(-16.f, -6.f, SunElev);
	LampFactor = 1.f - FMath::SmoothStep(-4.f, 3.f, SunElev);
	float Light[NumColumns];
	LightAt(SunElev, Light);
	FlightAudio::GTimeOfDayHours = Hour;
	bool bRecaptureSky = false;
	// Over Isla Tormenta the night is darker from Mittel upwards: the light of the sky, bounced from the ground, made everything far from a lamp or
	// the camp fire pale green-grey. Niedrig has no such light and the main island (11 km away) keeps its night.
	float FortNight = 0.f;
	static const bool bSameNight = FParse::Param(FCommandLine::Get(), TEXT("nofortnight"));      // to compare
	if (NightFactor > 0.f && !bSameNight)
	{
		static const IConsoleVariable* Live = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SkyLight.RealTimeReflectionCapture"));
		const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
		if (Cam && Live && Live->GetInt() != 0) FortNight = NightFactor * (1.f - FMath::SmoothStep(350000.0, 550000.0, FVector::Dist2D(Cam->GetCameraLocation(), FVector(150000.0, 1100000.0, 0.0))));
	}
	Light[SkyLight] *= FMath::Lerp(1.f, 0.38f, FortNight);
	Light[MoonLux] *= FMath::Lerp(1.f, 0.70f, FortNight);

	// The clock jumped (menu, start, review pictures): from Mittel upwards the light of the old hour stayed for up to 60 pictures. The sky is captured
	// in 12 slices and only used when all of them are done, and Lumen goes on mixing what it had: a blue lagoon and bright green plants in the evening.
	{
		static IConsoleVariable* Live = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SkyLight.RealTimeReflectionCapture"));
		static IConsoleVariable* Slices = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SkyLight.RealTimeReflectionCapture.TimeSlice"));
		static const bool bOldJump = FParse::Param(FCommandLine::Get(), TEXT("oldjump"));      // to compare
		const FVector SunTo = FRotator(SunElev, SunAz, 0.f).Vector();
		if ((SunTo | LastSun) < 0.9986 && !bOldJump && Live && Live->GetInt() != 0) JumpFrames = 30;      // more than 3 degrees in one picture
		LastSun = SunTo;
		if (JumpFrames > 0)
		{
			const bool bWhole = --JumpFrames > 25;      // the first pictures: the whole sky at once, and nothing kept of the picture before
			if (Slices && Slices->GetInt() != (bWhole ? 0 : 1)) Slices->SetWithCurrentPriority(bWhole ? 0 : 1);
			if (APlayerCameraManager* Cam = bWhole ? UGameplayStatics::GetPlayerCameraManager(this, 0) : nullptr) Cam->SetGameCameraCutThisFrame();
			if (APostProcessVolume* V = Post.Get())
			{
				FPostProcessSettings& P = V->Settings;
				const bool bFast = JumpFrames > 0;
				P.bOverride_LumenFinalGatherScreenTraces = P.bOverride_LumenSceneLightingUpdateSpeed = P.bOverride_LumenFinalGatherLightingUpdateSpeed = bFast;
				P.LumenFinalGatherScreenTraces = !bFast;
				P.LumenSceneLightingUpdateSpeed = P.LumenFinalGatherLightingUpdateSpeed = bFast ? 4.f : 1.f;
			}
		}
	}

	if (UDirectionalLightComponent* S = Sun.Get())
	{
		// light points away from the sun: pitch = -elevation, yaw = azimuth + 180
		S->GetOwner()->SetActorRotation(FRotator(-SunElev, SunAz + 180.f, 0.f));
		// The atmosphere dims and reddens the low sun itself. Doing it here as well made the whole sunset sky orange
		// and the twilight black, because the sky is lit by this light.
		// Below the horizon it only lights the sky. The boost makes up for the lower limit of the auto exposure (needed
		// for dark nights), which otherwise turned the twilight darker than the night.
		// Exponential, like real twilight fades: a smooth step made 18:18 brighter than 18:09.
		const float Twilight = FMath::Min(FMath::Exp(0.82f * FMath::Max(0.f, 1.f - SunElev)), 150.f);
		S->SetIntensity(10.f * Twilight * FMath::SmoothStep(-18.f, -9.f, SunElev));
		S->SetUseTemperature(true);
		S->SetTemperature(FMath::Lerp(5800.f, 6500.f, FMath::SmoothStep(5.f, 25.f, SunElev)));
		// Close to the horizon only pure red light gets through the air (wall RGB 42,0,0 with the sky light off). It is
		// the smaller part of the red cliffs of backlog 55, the red evening sky is the larger one (rot47 test). Tinting
		// the sky light for that moment was tried and dropped: every version made the ground brighter again (rot50, rot51).
		S->SetDiffuseScale(FMath::SmoothStep(-1.0f, 4.f, SunElev) * Light[SunGain]);
		S->SetVisibility(SunElev > -18.f);
		// brilliant white tops at noon
		const float White = FMath::Lerp(1.f, 1.35f, FMath::SmoothStep(18.f, 40.f, SunElev));
		if (FMath::Abs(S->CloudScatteredLuminanceScale.R - White) > 0.03f)
		{
			S->CloudScatteredLuminanceScale = FLinearColor(White, White, White);
			S->MarkRenderStateDirty();
		}
	}
	if (UDirectionalLightComponent* L = Afterglow.Get())
	{
		const float Glow = (1.f - FMath::SmoothStep(-2.f, 1.f, SunElev)) * FMath::SmoothStep(-10.f, -4.5f, SunElev);
		L->SetWorldRotation(FRotator(-14.f, SunAz + 180.f, 0.f));
		L->SetIntensity(0.8f * Glow);
		L->SetVisibility(Glow > 0.01f);
	}
	if (USkyLightComponent* Sl = Sky.Get())
	{
		// The twilight sky is bright only in a narrow band, and a sky light spreads its average: without this factor the
		// land stayed black under a glowing sky, and at night only the lamps were visible (blind review r0)
		// Niedrig has no light bounced from the ground: with the sky alone every shaded wall was plain blue
		static const IConsoleVariable* Capture = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SkyLight.RealTimeReflectionCapture"));
		const float Bounce = Capture && Capture->GetInt() == 0 ? FMath::SmoothStep(2.f, 15.f, SunElev) : 0.f;
		// SetLightColor stores 8 bits per channel and cuts off above 1: the red of this tint was lost and only blue was taken
		// away, everything white or shiny in the shade turned teal. So the colour stays below 1 and the light gets stronger.
		const FLinearColor Tint = FMath::Lerp(FLinearColor::White, FLinearColor(1.55f, 1.f, 0.62f), Bounce);
		Sl->SetIntensity(Light[SkyLight] * Tint.R);
		Sl->SetLightColor(FLinearColor(Light[SkyR], Light[SkyG], Light[SkyB]) * Tint * (1.f / Tint.R));
		// solid lower hemisphere = light from the sea: follows the daylight, otherwise the waves glow at night
		// Follows the sun, not NightFactor (that only starts at -6 deg): the daytime blue from below made light blue
		// spots on the waves at sunset (graphics R11.3)
		const float Scale = FMath::Lerp(0.01f, 1.f, FMath::SmoothStep(-4.f, 20.f, SunElev));
		// Under the warm tint of Niedrig the green-blue from below stayed teal on chrome and white paint, so it is bluer there
		if (FMath::Abs(Scale - SkyLowerScale) > 0.005f || FMath::Abs(Bounce - SkyLowerBounce) > 0.01f)
		{
			if (FMath::Abs(Bounce - SkyLowerBounce) > 0.01f) bRecaptureSky = Capture && Capture->GetInt() == 0;      // it only shows in a new capture
			SkyLowerScale = Scale;
			SkyLowerBounce = Bounce;
			Sl->SetLowerHemisphereColor(FMath::Lerp(SkyLowerBase, FLinearColor(0.058f, 0.09f, 0.137f), Bounce) * Scale);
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
		// Low in the west to north-west all night, slower than the real one: it glitters on the bay, rims the clouds and models the land
		// from the side. Opposite the sun, as it was, it stood high behind the viewer and everything looked flat.
		const float NightHour = FMath::Clamp(FMath::Fmod(Hour + 6.f, 24.f), 0.f, 13.f);        // since 18:00
		const float MoonElev = 28.f - 1.1f * NightHour;
		M->GetOwner()->SetActorRotation(FRotator(-MoonElev, 285.f + 4.f * NightHour + 180.f, 0.f));
		// moonlight comes in during twilight, before the stars
		const float MoonFactor = 1.f - FMath::SmoothStep(-6.f, 1.f, SunElev);
		// Same light on flat ground at every height of the moon: with a fixed strength the rising moon made the ground
		// brighter from 18:45 (0.17) to 22:00 (0.48) (graphics R11.1)
		M->SetIntensity(Light[MoonLux] / FMath::Sin(FMath::DegreesToRadians(FMath::Max(MoonElev, 12.f))) * MoonFactor * FMath::SmoothStep(0.f, 10.f, MoonElev));
		M->SetVisibility(MoonFactor > 0.02f);
	}
	if (APostProcessVolume* V = Post.Get())
	{
		// The exposure still adapts by itself, but only in the range that belongs to this time of day
		FPostProcessSettings& P = V->Settings;
		P.bOverride_AutoExposureMinBrightness = P.bOverride_AutoExposureMaxBrightness = P.bOverride_AutoExposureBias = true;
		P.AutoExposureMinBrightness = Light[EvMin];
		P.AutoExposureMaxBrightness = Light[EvMax];
		P.AutoExposureBias = Light[Bias];
		P.bOverride_BloomIntensity = true;
		P.BloomIntensity = FMath::Lerp(1.1f, 0.4f, FMath::SmoothStep(3.f, 14.f, FMath::Abs(SunElev)));       // a low sun outshines the sky around it
		P.bOverride_ColorSaturation = P.bOverride_ColorContrast = P.bOverride_ColorGain = true;
		P.ColorSaturation = FVector4(1.f, 1.f, 1.f, Light[Saturation]);
		P.ColorContrast = FVector4(1.f, 1.f, 1.f, Light[Contrast]);
		// the eye sees no colours in the dark, but it does in the lamps
		P.bOverride_ColorSaturationShadows = P.bOverride_ColorCorrectionShadowsMax = true;
		P.ColorSaturationShadows = FVector4(1.f, 1.f, 1.f, Light[ShadowSat]);
		P.ColorCorrectionShadowsMax = 0.36f;
		P.bOverride_ColorSaturationHighlights = true;
		P.ColorSaturationHighlights = FVector4(1.f, 1.f, 1.f, FMath::Clamp(1.f / Light[Saturation], 1.f, 1.7f));
		P.ColorGain = FVector4(Light[GainR], Light[GainG], Light[GainB], 1.f);
	}
	if (USkyAtmosphereComponent* At = Air.Get())
	{
		// clean blue by day, the plain colours of the atmosphere at sunset
		At->SetSkyLuminanceFactor(FMath::Lerp(FLinearColor::White, AirTint, FMath::SmoothStep(4.f, 20.f, SunElev)));
		At->SetSkyAndAerialPerspectiveLuminanceFactor(FLinearColor(Light[AirR], Light[AirG], Light[AirB]));
		At->SetOtherAbsorption(FMath::Lerp(FLinearColor(0.345561f, 1.f, 0.045189f), FLinearColor(2.4f, 1.25f, 0.05f), Light[Ozone]));
		At->SetMieScatteringScale(MieBase * Light[Mie]);
		At->SetAerialPespectiveViewDistanceScale(Light[AirDepth]);
	}
	if (UVolumetricCloudComponent* C = Clouds.Get())
	{
		// light of a low sun comes through a whole cloud sideways: with the short way bright holes were left on the shaded side
		// At night the moon stands high enough for the short way, and dark clouds need fewer steps: as at sunset they cost 4.9 ms on Hoch
		const float Dark = 1.f - FMath::SmoothStep(-9.f, -5.f, SunElev);
		const float Low = (1.f - FMath::SmoothStep(8.f, 25.f, SunElev)) * (1.f - Dark);
		if (FMath::Abs(Low - Dark - CloudLow) > 0.05f)
		{
			CloudLow = Low - Dark;
			C->SetViewSampleCountScale(FMath::Lerp(6.3f, 1.7f, Dark));
			C->SetShadowTracingDistance(FMath::Lerp(1.5f, 3.2f, Low));
			C->SetShadowViewSampleCountScale(FMath::Lerp(1.f, 1.6f, Low) * FMath::Lerp(1.f, 0.7f, Dark));
		}
	}
	if (UExponentialHeightFogComponent* F = Haze.Get())
	{
		const bool bMorning = SunAz < 180.f;
		const float M = Light[Mist] * (bMorning ? 1.f : 1.f - FMath::SmoothStep(-2.5f, 0.f, SunElev));       // in the morning and after sunset
		// it glows towards the sun
		F->SetDirectionalInscatteringColor(FLinearColor(0.42f, 0.25f, 0.11f) * (bMorning ? FMath::SmoothStep(0.f, 3.f, SunElev) : 0.f));
		F->SetFogDensity(M);
		// and a thin high layer in the morning: the sea at the horizon was a hard grey strip under the yellow sky
		F->SetSecondFogDensity(bMorning ? M * 0.022f : 0.f);
		F->SetSkyAtmosphereAmbientContributionColorScale(FLinearColor(Light[FogR], Light[FogG], Light[FogB]));
		F->SetVisibility(M > 0.0001f);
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
			Lc->SetIntensity(NightLightBase[i] * LampFactor * Light[Lamps]);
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
		if (!A.IsValid()) continue;
		if (A->IsHidden()) A->SetActorHiddenInGame(false);
		if (UStaticMeshComponent* Dome = A->FindComponentByClass<UStaticMeshComponent>())
		{
			if (Dome->bHiddenInGame == bLowClouds) Dome->SetHiddenInGame(!bLowClouds);
		}
	}
	{
		const UDirectionalLightComponent* L = SunElev > -4.f || !Moon.IsValid() ? Sun.Get() : Moon.Get();
		PaintClouds(bLowClouds, L ? -L->GetForwardVector() : FVector::UpVector);
	}
	if (DuskBand.IsValid()) DuskBand->SetHiddenInGame(bLowClouds || SunElev > 0.f || SunElev < -13.f);
	for (const TWeakObjectPtr<UStaticMeshComponent>& D : HighClouds)
	{
		if (D.IsValid() && D->bHiddenInGame != bLowClouds) D->SetHiddenInGame(bLowClouds);
	}
}

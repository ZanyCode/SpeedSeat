#include "IslandScatter.h"
#include "FlightObstacles.h"
#include "JeepCourse.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Math/RandomStream.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"

namespace
{
	float Hash2(int32 X, int32 Y, int32 S)
	{
		uint32 H = uint32(X) * 374761393u + uint32(Y) * 668265263u + uint32(S) * 2246822519u;
		H = (H ^ (H >> 13)) * 1274126177u;
		return float(H ^ (H >> 16)) / float(MAX_uint32);
	}

	float ValueNoise(float X, float Y, int32 S)
	{
		const int32 Xi = FMath::FloorToInt(X), Yi = FMath::FloorToInt(Y);
		const float Xf = X - Xi, Yf = Y - Yi;
		const float Sx = Xf * Xf * (3 - 2 * Xf), Sy = Yf * Yf * (3 - 2 * Yf);
		const float A = Hash2(Xi, Yi, S), B = Hash2(Xi + 1, Yi, S), C = Hash2(Xi, Yi + 1, S), D = Hash2(Xi + 1, Yi + 1, S);
		return FMath::Lerp(FMath::Lerp(A, B, Sx), FMath::Lerp(C, D, Sx), Sy);
	}
}

double AIslandScatter::LastBuildSeconds = 0;

AIslandScatter::AIslandScatter()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 1.f;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Static);
}

int32 AIslandScatter::FoliageQuality()
{
	static IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.FoliageQuality"));
	return C ? C->GetInt() : 3;
}

bool AIslandScatter::LoadZones()
{
	IImageWrapperModule& Iw = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	bool bOk = true;
	for (int32 i = 0; i < 2; ++i)
	{
		const FString Path = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), i == 0 ? TEXT("zones_a.png") : TEXT("zones_b.png"));
		TArray<uint8> Bytes;
		TSharedPtr<IImageWrapper> W = Iw.CreateImageWrapper(EImageFormat::PNG);
		if (!FFileHelper::LoadFileToArray(Bytes, *Path) || !W->SetCompressed(Bytes.GetData(), Bytes.Num()) || !W->GetRaw(ERGBFormat::RGBA, 8, Zones[i].Rgba))
		{
			UE_LOG(LogTemp, Warning, TEXT("IslandScatter: cannot load %s"), *Path);
			bOk = false;
			continue;
		}
		Zones[i].W = W->GetWidth();
		Zones[i].H = W->GetHeight();
	}
	return bOk;
}

float AIslandScatter::SampleZone(int32 Map, int32 Channel, const FVector& P) const
{
	if (Map < 0 || Map > 1 || Zones[Map].W == 0) return 1.f;
	const FZoneImage& Z = Zones[Map];
	// image rows = world Y (east), columns = world X (north); origin at -Extent/2
	const float U = (P.X / 100.f + ExtentM * 0.5f) / ExtentM * (Z.W - 1);
	const float V = (P.Y / 100.f + ExtentM * 0.5f) / ExtentM * (Z.H - 1);
	if (U < 0 || V < 0 || U > Z.W - 1 || V > Z.H - 1) return 0.f;
	const int32 X0 = FMath::FloorToInt(U), Y0 = FMath::FloorToInt(V);
	const int32 X1 = FMath::Min(X0 + 1, Z.W - 1), Y1 = FMath::Min(Y0 + 1, Z.H - 1);
	const float Fx = U - X0, Fy = V - Y0;
	auto At = [&](int32 X, int32 Y) { return Z.Rgba[(Y * Z.W + X) * 4 + Channel] / 255.f; };
	return FMath::Lerp(FMath::Lerp(At(X0, Y0), At(X1, Y0), Fx), FMath::Lerp(At(X0, Y1), At(X1, Y1), Fx), Fy);
}

bool AIslandScatter::InKeepOut(const FVector& P) const
{
	for (int32 i = 0; i < KeepOutCentres.Num() && i < KeepOutHalfSizeYaw.Num(); ++i)
	{
		const FVector D = (P - KeepOutCentres[i]) / 100.f;
		const float Yaw = FMath::DegreesToRadians(KeepOutHalfSizeYaw[i].Z);
		const float Lx = D.X * FMath::Cos(Yaw) + D.Y * FMath::Sin(Yaw);
		const float Ly = -D.X * FMath::Sin(Yaw) + D.Y * FMath::Cos(Yaw);
		if (FMath::Abs(Lx) < KeepOutHalfSizeYaw[i].X && FMath::Abs(Ly) < KeepOutHalfSizeYaw[i].Y) return true;
	}
	return false;
}

void AIslandScatter::BeginPlay()
{
	Super::BeginPlay();
	LoadZones();
	Rebuild();
}

void AIslandScatter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bFollowPreset && FoliageQuality() != BuiltQuality)
	{
		Rebuild();
	}
}

void AIslandScatter::Rebuild()
{
	const double T0 = FPlatformTime::Seconds();
	for (UHierarchicalInstancedStaticMeshComponent* C : Components)
	{
		if (C) C->DestroyComponent();
	}
	Components.Reset();
	BuiltQuality = FoliageQuality();
	// Niedrig keeps a closed forest canopy (graphics R7: at 0.18 / 0.4 the island looked bare); it had 4-9 ms GPU to spare
	static const float DensityByQuality[] = { 0.38f, 0.5f, 0.7f, 1.f, 1.5f };
	float Density = DensityByQuality[FMath::Clamp(BuiltQuality, 0, 4)];
	static const float CullByQuality[] = { 0.75f, 0.8f, 1.f, 1.4f, 2.5f };
	float CullScale = CullByQuality[FMath::Clamp(BuiltQuality, 0, 4)];
	// for measurements only: -scatterdensity=<f> -scattercull=<f>
	FParse::Value(FCommandLine::Get(), TEXT("scatterdensity="), Density);
	FParse::Value(FCommandLine::Get(), TEXT("scattercull="), CullScale);
	// Far forest thinning: this share of the trees in long-range layers is only drawn up to NearCull x the layer's
	// distance. The rest keeps the full range, so far hills stay green (a shorter range for all trees left the volcano
	// bare from the lagoon), and close up the forest is as dense as before.
	static const float NearShareByQuality[] = { 0.f, 0.f, 0.f, 0.f, 0.f };   // off: on Episch 40 % of the trees popped in at 1.4 km (Henry)
	float NearShare = NearShareByQuality[FMath::Clamp(BuiltQuality, 0, 4)];
	float NearCull = 0.25f;   // of 4 km x 1.4 = 1.4 km for most trees on Episch
	FParse::Value(FCommandLine::Get(), TEXT("scatternearshare="), NearShare);
	FParse::Value(FCommandLine::Get(), TEXT("scatternearcull="), NearCull);
	int32 NearTotal = 0;

	UWorld* W = GetWorld();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(IslandScatter), false, this);
	int32 Total = 0;

	for (int32 L = 0; L < ScatterLayers.Num(); ++L)
	{
		const FScatterLayer& Layer = ScatterLayers[L];
		TArray<UStaticMesh*> Meshes;
		for (UStaticMesh* M : Layer.Meshes) if (M) Meshes.Add(M);
		if (Meshes.Num() == 0) continue;

		auto MakeComponent = [&](UStaticMesh* M, float CullM)
		{
			UHierarchicalInstancedStaticMeshComponent* C = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
			C->SetStaticMesh(M);
			C->SetMobility(EComponentMobility::Static);
			// plants: the Cessna hits them through FFlightObstacles, not through ten thousands of bodies in the physics scene
			C->SetCollisionEnabled(Layer.bCollision && !FFlightObstacles::IsPlant(M) ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
			C->SetCollisionObjectType(ECC_WorldStatic);
			// small plants (grass, ferns, bushes) cast no shadow: little to see, a lot of shadow-map cost
			C->SetCastShadow(Layer.bCastShadow && M->GetBounds().SphereRadius > 150.f);
			// only this actor thins the forest per preset: no second cut by foliage.DensityScale (Aufsicht R5)
			C->bEnableDensityScaling = false;
			// wind (WPO) only near the camera, and rigid shadow caching: animated leaves otherwise invalidate
			// their virtual shadow map pages every frame (Episch was 42-59 ms GPU on an RTX 3050)
			C->WorldPositionOffsetDisableDistance = 25000;
			C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
			C->SetCullDistances(int32(CullM * 100.f * 0.8f), int32(CullM * 100.f));
			C->bAffectDistanceFieldLighting = false;
			C->SetupAttachment(RootComponent);
			C->RegisterComponent();
			Components.Add(C);
			return C;
		};
		// Trees (long-range layers) have a far model as LOD 1 (build_level.py): they stay visible across the whole
		// island instead of vanishing after ~3 km on Niedrig (Henry, laptop). Far LOD costs little: few big cards.
		static const float FarTreeCullByQuality[] = { 9000.f, 9500.f, 10000.f, 12000.f, 15000.f };
		float LayerCull = Layer.CullDistanceM * CullScale;
		if (Layer.CullDistanceM >= 3000.f)
		{
			LayerCull = FMath::Max(LayerCull, FarTreeCullByQuality[FMath::Clamp(BuiltQuality, 0, 4)]);
			FParse::Value(FCommandLine::Get(), TEXT("scattertreecull="), LayerCull);   // measurements only (m, all tree layers)
		}
		TArray<UHierarchicalInstancedStaticMeshComponent*> Hism;
		for (UStaticMesh* M : Meshes) Hism.Add(MakeComponent(M, LayerCull));

		FRandomStream Rng(Seed * 31 + L * 7919);
		const double AreaKm2 = ExtentM * ExtentM / 1e6;
		const int32 Attempts = int32(Layer.DensityPerKm2 * Density * AreaKm2);
		TArray<TArray<FTransform>> PerMesh;
		PerMesh.SetNum(Hism.Num());
		for (int32 i = 0; i < Attempts; ++i)
		{
			const float Xm = (Rng.FRand() - 0.5f) * ExtentM;
			const float Ym = (Rng.FRand() - 0.5f) * ExtentM;
			const FVector P(Xm * 100.f, Ym * 100.f, 0.f);
			const float Z = Layer.ZoneMap >= 0 ? FMath::Pow(SampleZone(Layer.ZoneMap, Layer.ZoneChannel, P), Layer.ZonePower) : 1.f;
			if (Rng.FRand() >= Z) continue;
			if (Layer.Clumping > 0.f)
			{
				const float N = 0.65f * ValueNoise(Xm / Layer.NoiseScaleM, Ym / Layer.NoiseScaleM, Seed + L)
					+ 0.35f * ValueNoise(Xm / Layer.NoiseScaleM * 3.f, Ym / Layer.NoiseScaleM * 3.f, Seed + L + 99);
				if (N < Layer.Clumping * Rng.FRand()) continue;
			}
			if (InKeepOut(P)) continue;

			FHitResult Hit;
			if (!W->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 90000), P - FVector(0, 0, 20000), ECC_Visibility, Params)) continue;
			const AActor* A = Hit.GetActor();
			if (A && (A->ActorHasTag(TEXT("Runway")) || A->ActorHasTag(TEXT("NoScatter")) || A->ActorHasTag(TEXT("Ocean")) || A == this)) continue;
			if (Hit.GetComponent() && Hit.GetComponent()->IsA<UHierarchicalInstancedStaticMeshComponent>()) continue;
			const float Hm = Hit.ImpactPoint.Z / 100.f;
			if (Hm < Layer.MinHeightM || Hm > Layer.MaxHeightM) continue;
			if (Hm < 0.2f && !Layer.bAllowInWater) continue;
			const float Slope = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Hit.ImpactNormal.Z, -1.0, 1.0)));
			if (Slope > Layer.MaxSlopeDeg || Slope < Layer.MinSlopeDeg) continue;

			FVector Up = FMath::Lerp(FVector::UpVector, FVector(Hit.ImpactNormal), Layer.AlignToNormal).GetSafeNormal();
			if (Layer.RandomTiltDeg > 0.f)
			{
				const float Tilt = FMath::DegreesToRadians(Layer.RandomTiltDeg * Rng.FRand());
				const float Az = Rng.FRand() * 2.f * PI;
				Up = (Up + FVector(FMath::Cos(Az), FMath::Sin(Az), 0) * FMath::Tan(Tilt)).GetSafeNormal();
			}
			const FQuat Align = FQuat::FindBetweenNormals(FVector::UpVector, Up);
			const FQuat Yaw(FVector::UpVector, Rng.FRand() * 2.f * PI);
			const float S = FMath::Lerp(Layer.ScaleMin, Layer.ScaleMax, Rng.FRand());
			const FVector Loc = Hit.ImpactPoint - Up * Layer.SinkCm - GetActorLocation();
			const int32 Which = Rng.RandHelper(Hism.Num());
			// only here, after all the dice: no other plant of the island moves
			if (AJeepCourse::KeepsClear(Hit.ImpactPoint, Layer.CullDistanceM >= 500.f)) continue;
			PerMesh[Which].Add(FTransform(Align * Yaw, Loc, FVector(S)));
		}
		int32 LayerCount = 0;
		for (int32 m = 0; m < Hism.Num(); ++m)
		{
			LayerCount += PerMesh[m].Num();
			if (NearShare > 0.f && Layer.CullDistanceM >= 3000.f)
			{
				// split by a hash of the index: the trees stay exactly where they are, mixed evenly
				TArray<FTransform> Far, Near;
				for (int32 k = 0; k < PerMesh[m].Num(); ++k) (Hash2(k, m, Seed + L) < NearShare ? Near : Far).Add(PerMesh[m][k]);
				Hism[m]->AddInstances(Far, false, false);
				if (Near.Num() > 0) MakeComponent(Meshes[m], Layer.CullDistanceM * CullScale * NearCull)->AddInstances(Near, false, false);
				NearTotal += Near.Num();
			}
			else
			{
				Hism[m]->AddInstances(PerMesh[m], false, false);
			}
		}
		Total += LayerCount;
		UE_LOG(LogTemp, Log, TEXT("IslandScatter: layer %s: %d"), *Layer.Name, LayerCount);
	}
	FFlightObstacles::PlantsChanged();
	LastBuildSeconds = FPlatformTime::Seconds() - T0;
	UE_LOG(LogTemp, Display, TEXT("IslandScatter: %d instances (foliage quality %d, density %.2f, cull %.2f, %d only near, near cull %.2f, %.2f s)"), Total, BuiltQuality, Density, CullScale, NearTotal, NearCull,
		FPlatformTime::Seconds() - T0);
}

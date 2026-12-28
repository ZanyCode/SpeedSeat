#include "IslandScatter.h"
#include "FlightObstacles.h"
#include "ForestClumps.h"
#include "JeepCourse.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Math/RandomStream.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/Crc.h"
#include "Serialization/MemoryReader.h"
#include "Serialization/MemoryWriter.h"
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

	/** a small plant sinks less: small bushes were in the sand up to their tips, flat dark leaves on the beach */
	float SinkOf(const FScatterLayer& L, float Scale) { return L.SinkCm * FMath::Clamp(Scale, 0.3f, 1.f); }

	int16 Quant(float V) { return int16(FMath::RoundToInt(FMath::Clamp(V, -1.f, 1.f) * 32767.f)); }
}

double AIslandScatter::LastBuildSeconds = 0;
bool AIslandScatter::bLastBaked = false;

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
	for (int32 i = 0; i < 3; ++i)      // the third: where grass and undergrowth may grow, empty on roads, lots and fields
	{
		static const TCHAR* Names[] = { TEXT("zones_a.png"), TEXT("zones_b.png"), TEXT("groundcover.png") };
		const FString Path = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), Names[i]);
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
	if (Map < 0 || Map > 2 || Zones[Map].W == 0) return 1.f;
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

void AIslandScatter::TraceLayer(int32 L, int32 Attempts, int32 NumMeshes, TArray<FPlant>& Out) const
{
	const FScatterLayer& Layer = ScatterLayers[L];
	const UWorld* W = GetWorld();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(IslandScatter), false, this);
	// Every attempt has its own dice. With one row of dice for the whole layer a single ray that hits something else in the editor than in
	// the game moved all later plants: T_TreeShade (editor) then lay beside the trees (game). By name: a new layer moves no other one.
	const uint32 Name = FCrc::StrCrc32(*Layer.Name);
	for (int32 i = 0; i < Attempts; ++i)
	{
		uint32 Mix = (Name ^ uint32(Seed * 31) ^ (uint32(Layer.Dice) * 0x10001u)) + uint32(i) * 0x9E3779B9u;
		Mix = (Mix ^ (Mix >> 16)) * 0x85EBCA6Bu; Mix = (Mix ^ (Mix >> 13)) * 0xC2B2AE35u; Mix ^= Mix >> 16;
		FRandomStream Rng(int32(Mix & 0x7FFFFFFFu));
		const float Xm = (Rng.FRand() - 0.5f) * ExtentM;
		const float Ym = (Rng.FRand() - 0.5f) * ExtentM;
		const FVector P(Xm * 100.f, Ym * 100.f, 0.f);
		const float Z = Layer.ZoneMap >= 0 ? FMath::Pow(SampleZone(Layer.ZoneMap, Layer.ZoneChannel, P), Layer.ZonePower) : 1.f;
		if (Rng.FRand() >= Z) continue;
		float Core = 1.f;
		if (Layer.Clumping > 0.f && Layer.NoiseGroup == 9)
		{
			if (ForestClump(Xm, Ym) < Layer.Clumping * Rng.FRand()) continue;
		}
		else if (Layer.Clumping > 0.f)
		{
			const int32 NoiseSeed = Seed + (Layer.NoiseGroup >= 0 ? 500 + Layer.NoiseGroup : int32(Name % 100000u));
			const float N = 0.65f * ValueNoise(Xm / Layer.NoiseScaleM, Ym / Layer.NoiseScaleM, NoiseSeed)
				+ 0.35f * ValueNoise(Xm / Layer.NoiseScaleM * 3.f, Ym / Layer.NoiseScaleM * 3.f, NoiseSeed + 99);
			const float Luck = Rng.FRand();
			if (Layer.Clumping > 1.f)
			{
				Core = FMath::Clamp((N - (Layer.Clumping - 1.f)) / 0.22f, 0.f, 1.f);
				if (Core <= Luck) continue;
			}
			else if (N < Layer.Clumping * Luck) continue;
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
		float S = FMath::Lerp(Layer.ScaleMin, Layer.ScaleMax, Rng.FRand());
		if (Layer.Clumping > 1.f) S *= FMath::Lerp(0.6f, 1.1f, Core);
		if (Layer.SizeWaves > 0.f) S *= 1.f + Layer.SizeWaves * FMath::Clamp(3.f * ValueNoise(Xm / 70.f, Ym / 70.f, Seed + 700) - 1.5f, -1.f, 1.f);
		// thin forest at its edge: smaller trees. A single one of full size stood beside the palms of the coast like a tower
		if (Layer.ZoneMap == 0 && Layer.ZoneChannel == 1 && Layer.CullDistanceM >= 2000.f) S *= FMath::Lerp(0.5f, 1.f, FMath::SmoothStep(0.15f, 0.65f, SampleZone(0, 1, P)));
		// no giants: waves and dice together made a rain tree of 50 m. On the wind-swept cone and its ridges the trees stay low
		if (Layer.ZoneMap == 0 && Layer.ZoneChannel == 1 && Layer.CullDistanceM >= 2000.f) S = FMath::Min(S, Layer.ScaleMax * 1.08f) * FMath::Lerp(1.f, 0.42f, FMath::SmoothStep(260.f, 420.f, Hm));
		const FVector Loc = Hit.ImpactPoint - Up * SinkOf(Layer, S) - GetActorLocation();
		const int32 Which = Rng.RandHelper(NumMeshes);
		// only here, after all the dice: no other plant of the island moves
		if (!(Layer.ZoneMap == 1 && Layer.ZoneChannel == 3) && Layer.ZoneMap >= 0 && SampleZone(1, 3, P) > 0.2f) continue;      // nothing green on bare lava
		if (Layer.ZoneMap == 0 && Layer.ZoneChannel == 1 && Layer.CullDistanceM >= 2000.f && SampleZone(0, 0, P) > 0.3f) continue;      // no plank roots on the slope of the beach
		// no bush in the middle of a road
		const bool bOpen = (Layer.ZoneMap == 1 && Layer.ZoneChannel == 1) || (Layer.ZoneMap == 0 && Layer.ZoneChannel == 2) || (Layer.ZoneMap == 0 && Layer.ZoneChannel == 1 && Layer.CullDistanceM < 2000.f);
		if (bOpen && SampleZone(2, 0, P) + SampleZone(2, 1, P) + SampleZone(2, 2, P) + SampleZone(2, 3, P) < 0.2f) continue;
		if (AJeepCourse::KeepsClear(Hit.ImpactPoint, Layer.CullDistanceM >= 500.f)) continue;
		const FQuat4f Q(Align * Yaw);
		FPlant& O = Out.AddDefaulted_GetRef();
		O.Pos = FVector3f(Loc);
		O.Rot[0] = Quant(Q.X); O.Rot[1] = Quant(Q.Y); O.Rot[2] = Quant(Q.Z); O.Rot[3] = Quant(Q.W);
		O.Scale = S;
		O.Attempt = i;
		O.Mesh = Which;
	}
}

// ---- plants placed beforehand: -bakescatter writes Content/Data/scatter.bin (ssf.py package does it), which saves the traces at the start

FString AIslandScatter::BakePath() { return FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("scatter.bin")); }

uint32 AIslandScatter::RulesCrc() const
{
	FString Rules = FString::Printf(TEXT("v5 %d %.2f"), Seed, ExtentM);
	for (const FScatterLayer& L : ScatterLayers)
	{
		FString T;
		FScatterLayer::StaticStruct()->ExportText(T, &L, nullptr, nullptr, PPF_None, nullptr);
		Rules += T;
	}
	for (const FVector& V : KeepOutCentres) Rules += V.ToString();
	for (const FVector& V : KeepOutHalfSizeYaw) Rules += V.ToString();
	uint32 Crc = FCrc::StrCrc32(*Rules);
	for (const FZoneImage& Z : Zones) Crc = FCrc::MemCrc32(Z.Rgba.GetData(), Z.Rgba.Num(), Crc);
	return Crc;
}

void AIslandScatter::SaveBaked()
{
	TArray<uint8> Bytes;
	FMemoryWriter W(Bytes);
	uint32 Crc = RulesCrc();
	int32 Num = Baked.Num();
	W << Crc << Num;
	for (TArray<FPlant>& P : Baked) { int32 N = P.Num(); W << N; W.Serialize(P.GetData(), int64(N) * sizeof(FPlant)); }
	const bool bOk = FFileHelper::SaveArrayToFile(Bytes, *BakePath());
	UE_LOG(LogTemp, Display, TEXT("IslandScatter: baked %.1f MB into %s: %s"), Bytes.Num() / 1048576.0, *BakePath(), bOk ? TEXT("ok") : TEXT("FAILED"));
}

bool AIslandScatter::LoadBaked()
{
	Baked.Reset();
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *BakePath(), FILEREAD_Silent)) return false;
#if WITH_EDITOR
	// the map was built again since then
	const FDateTime Map = IFileManager::Get().GetTimeStamp(*FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Maps/Island.umap")));
	if (Map > IFileManager::Get().GetTimeStamp(*BakePath())) return false;
#endif
	FMemoryReader R(Bytes);
	uint32 Crc = 0;
	int32 Num = 0;
	R << Crc << Num;
	if (Crc != RulesCrc() || Num != ScatterLayers.Num()) { UE_LOG(LogTemp, Display, TEXT("IslandScatter: scatter.bin is for other rules")); return false; }
	Baked.SetNum(Num);
	int32 Total = 0;
	for (TArray<FPlant>& P : Baked)
	{
		int32 N = 0;
		R << N;
		if (N < 0 || int64(N) * int64(sizeof(FPlant)) > R.TotalSize() - R.Tell()) { Baked.Reset(); return false; }
		P.SetNumUninitialized(N);
		R.Serialize(P.GetData(), int64(N) * sizeof(FPlant));
		Total += N;
	}
	// is the ground still where it was? A few hundred plants, spread over all layers
	FCollisionQueryParams Params(SCENE_QUERY_STAT(IslandScatter), false, this);
	int32 Tested = 0, Wrong = 0, Next = 0, Seen = 0;
	for (int32 L = 0; L < Num; ++L)
	{
		for (int32 i = Next - Seen; i < Baked[L].Num(); i += FMath::Max(1, Total / 400))
		{
			const FPlant& P = Baked[L][i];
			const FVector Up = FQuat(P.Rot[0], P.Rot[1], P.Rot[2], P.Rot[3]).GetNormalized().GetUpVector();
			const FVector G = FVector(P.Pos) + Up * SinkOf(ScatterLayers[L], P.Scale) + GetActorLocation();
			FHitResult Hit;
			++Tested;
			if (!GetWorld()->LineTraceSingleByChannel(Hit, FVector(G.X, G.Y, 90000), FVector(G.X, G.Y, -20000), ECC_Visibility, Params) || FMath::Abs(Hit.ImpactPoint.Z - G.Z) > 5.f) ++Wrong;
			Next = Seen + i + FMath::Max(1, Total / 400);
		}
		Seen += Baked[L].Num();
	}
	// (a rock placed by an earlier layer may lie on a tested point later on, never at this moment)
	if (Wrong * 100 > Tested) { UE_LOG(LogTemp, Warning, TEXT("IslandScatter: scatter.bin does not fit the island (%d of %d)"), Wrong, Tested); Baked.Reset(); return false; }
	return true;
}

bool AIslandScatter::WriteTreeShade(const FString& Path, int32 Size)
{
	if (!LoadZones() || Size < 64 || Size > 8192) return false;
	TArray<float> Light;
	Light.Init(1.f, Size * Size);
	const float PxPerM = Size / ExtentM;
	int32 Trees = 0, Placed = 0;
	auto Spot = [&](const FVector& C, float Real, float Dark, float Inner)
	{
		// a crown smaller than a pixel spreads its shade over the pixel
		const float R = FMath::Max(Real, 1.1f);
		Dark *= FMath::Min(1.f, FMath::Square(Real / R) * 1.3f);
		const float Cx = (float(C.X) * 0.01f + 0.5f * ExtentM) * PxPerM - 0.5f, Cy = (float(C.Y) * 0.01f + 0.5f * ExtentM) * PxPerM - 0.5f;
		for (int32 Y = FMath::Max(0, FMath::FloorToInt32(Cy - R)); Y <= FMath::Min(Size - 1, FMath::CeilToInt32(Cy + R)); ++Y)
			for (int32 X = FMath::Max(0, FMath::FloorToInt32(Cx - R)); X <= FMath::Min(Size - 1, FMath::CeilToInt32(Cx + R)); ++X)
			{
				const float D = FMath::Sqrt(FMath::Square(X - Cx) + FMath::Square(Y - Cy)) / R;
				if (D < 1.f) Light[Y * Size + X] *= 1.f - Dark * (1.f - FMath::SmoothStep(Inner, 1.f, D));
			}
	};
	auto Plant = [&](const UStaticMesh* M, const FVector& Pos, const FQuat& Rot, float Scale, bool bTree)
	{
		const FBox B = M->GetBoundingBox();
		const bool bPalm = M->GetName().Contains(TEXT("Palm"));
		if (M->GetName().Contains(TEXT("Young"))) bTree = false;
		// middle of the crown: a leaning palm shades beside its foot
		Spot(Pos + Rot.RotateVector(B.GetCenter()) * Scale, 0.45f * float(B.GetExtent().X + B.GetExtent().Y) * 0.01f * Scale * PxPerM, !bTree ? 0.5f : bPalm ? 0.78f : 0.9f, 0.35f);
		// and every trunk stands in a dark spot of its own: on Niedrig nothing else ties it to the sand
		if (bTree) Spot(Pos, 1.35f, bPalm ? 0.50f : 0.40f, 0.1f);
	};
	// trees that were placed by hand or by the site plans (palms of the cays, palm belt, gardens): they had no shade at all
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (*It == this) continue;
		TArray<UStaticMeshComponent*> Comps;
		It->GetComponents(Comps);
		for (const UStaticMeshComponent* C : Comps)
		{
			const UStaticMesh* M = C->GetStaticMesh();
			if (!M || !FFlightObstacles::IsPlant(M) || M->GetBoundingBox().GetSize().Z < 600.0) continue;
			const UInstancedStaticMeshComponent* Many = Cast<UInstancedStaticMeshComponent>(C);
			for (int32 i = 0, N = Many ? Many->GetInstanceCount() : 1; i < N; ++i)
			{
				FTransform T = C->GetComponentTransform();
				if (Many && !Many->GetInstanceTransform(i, T, true)) continue;
				Plant(M, T.GetLocation(), T.GetRotation(), float(T.GetScale3D().Z), true);
				++Placed;
			}
		}
	}
	for (int32 L = 0; L < ScatterLayers.Num(); ++L)
	{
		const FScatterLayer& Layer = ScatterLayers[L];
		TArray<UStaticMesh*> Meshes;
		for (UStaticMesh* M : Layer.Meshes) if (M) Meshes.Add(M);
		if (Meshes.Num() == 0 || Layer.CullDistanceM < 650.f || !FFlightObstacles::IsPlant(Meshes[0])) continue;
		const bool bTree = Layer.CullDistanceM >= 2500.f;
		// bushes: only those that stand there on every preset (Rebuild: Niedrig has the first part of the attempts), otherwise bare ground had shades
		TArray<FPlant> Plants;
		TraceLayer(L, int32(Layer.DensityPerKm2 * (bTree ? 1.f : FMath::Max(0.38f, Layer.DensityFloor)) * ExtentM * ExtentM / 1e6), Meshes.Num(), Plants);
		Trees += Plants.Num();
		// (under bushes the grass goes on: build_field_grass.py ends it above 0.45)
		for (const FPlant& P : Plants)
			Plant(Meshes[FMath::Min<int32>(P.Mesh, Meshes.Num() - 1)], FVector(P.Pos) + GetActorLocation(), FQuat(P.Rot[0], P.Rot[1], P.Rot[2], P.Rot[3]).GetNormalized(), P.Scale, bTree);
	}
	// closed forest is dim down to the ground (Niedrig has no other shade there), darker still under the groups of undergrowth
	for (int32 Y = 0; Y < Size; ++Y)
		for (int32 X = 0; X < Size; ++X)
		{
			const FVector P((X + 0.5) / PxPerM * 100.0 - ExtentM * 50.0, (Y + 0.5) / PxPerM * 100.0 - ExtentM * 50.0, 0);
			const float Rain = SampleZone(0, 1, P);
			if (Rain > 0.05f) Light[Y * Size + X] *= 1.f - Rain * (0.26f + 0.18f * ForestClump(P.X / 100.0, P.Y / 100.0));
		}
	TArray<uint8> Tga;
	Tga.SetNumZeroed(18 + Size * Size);
	Tga[2] = 3; Tga[12] = Size & 255; Tga[13] = Size >> 8; Tga[14] = Size & 255; Tga[15] = Size >> 8; Tga[16] = 8; Tga[17] = 0x20;      // grey, first row on top
	for (int32 i = 0; i < Size * Size; ++i) Tga[18 + i] = uint8(FMath::RoundToInt32(255.f * (1.f - Light[i])));
	const bool bOk = Trees > 0 && FFileHelper::SaveArrayToFile(Tga, *Path);
	UE_LOG(LogTemp, Display, TEXT("IslandScatter: shade of %d scattered and %d placed trees into %s: %s"), Trees, Placed, *Path, bOk ? TEXT("ok") : TEXT("FAILED"));
	return bOk;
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
	// trees: from 800 m on they are picture cards of 6 triangles, so a thin forest with bare slopes in between saves little
	static const float TreesByQuality[] = { 0.88f, 0.9f, 0.95f, 1.f, 1.5f };
	float Trees = TreesByQuality[FMath::Clamp(BuiltQuality, 0, 4)];
	FParse::Value(FCommandLine::Get(), TEXT("scattertrees="), Trees);       // measurements only
	static const float CullByQuality[] = { 0.5f, 0.65f, 1.f, 1.4f, 2.5f };
	float CullScale = CullByQuality[FMath::Clamp(BuiltQuality, 0, 4)];
	// for measurements only: -scatterdensity=<f> -scattercull=<f>
	FParse::Value(FCommandLine::Get(), TEXT("scatterdensity="), Density);
	const bool bCullGiven = FParse::Value(FCommandLine::Get(), TEXT("scattercull="), CullScale);
	// Far forest thinning: this share of the trees in long-range layers is only drawn up to NearCull x the layer's
	// distance. The rest keeps the full range, so far hills stay green (a shorter range for all trees left the volcano
	// bare from the lagoon), and close up the forest is as dense as before.
	static const float NearShareByQuality[] = { 0.f, 0.f, 0.f, 0.f, 0.f };   // off: on Episch 40 % of the trees popped in at 1.4 km (Henry)
	float NearShare = NearShareByQuality[FMath::Clamp(BuiltQuality, 0, 4)];
	float NearCull = 0.25f;   // of 4 km x 1.4 = 1.4 km for most trees on Episch
	FParse::Value(FCommandLine::Get(), TEXT("scatternearshare="), NearShare);
	FParse::Value(FCommandLine::Get(), TEXT("scatternearcull="), NearCull);
	int32 NearTotal = 0;

	const bool bBake = FParse::Param(FCommandLine::Get(), TEXT("bakescatter"));
	if (bBake) { Density = DensityByQuality[4]; Trees = TreesByQuality[4]; }
	const bool bBaked = !bBake && !FParse::Param(FCommandLine::Get(), TEXT("nobakedscatter")) && LoadBaked();
	if (bBake) { Baked.Reset(); Baked.SetNum(ScatterLayers.Num()); }
	const double T1 = FPlatformTime::Seconds();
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
			C->bReceivesDecals = false;   // the streets and yards of the village are decals on the ground, not on the plants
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
			// the simple models of the mangroves have no stilt roots: they keep the distances from before foliage.LODDistanceScale was
			// lowered on Niedrig and Mittel (FFlightGraphics::ApplyPreset), otherwise crowns float above the beach
			if (BuiltQuality < 2 && M->GetName().Contains(TEXT("Mangrove"))) C->InstanceLODDistanceScale = BuiltQuality == 0 ? 0.8f / 0.55f : 0.8f / 0.68f;
			C->SetupAttachment(RootComponent);
			C->RegisterComponent();
			Components.Add(C);
			return C;
		};
		// Trees (long-range layers) have a far model as LOD 1 (build_level.py): they stay visible across the whole
		// island instead of vanishing after ~3 km on Niedrig (Henry, laptop). Far LOD costs little: few big cards.
		static const float FarTreeCullByQuality[] = { 9000.f, 9500.f, 10000.f, 12000.f, 15000.f };
		float LayerCull = Layer.CullDistanceM * CullScale;
		if (Layer.CullDistanceM >= 2000.f && BuiltQuality < 2 && !bCullGiven) LayerCull *= 1.2f;      // man-high and larger: the edge of the mangroves, young palms
		if (Layer.CullDistanceM >= 3000.f)
		{
			LayerCull = FMath::Max(LayerCull, FarTreeCullByQuality[FMath::Clamp(BuiltQuality, 0, 4)]);
			FParse::Value(FCommandLine::Get(), TEXT("scattertreecull="), LayerCull);   // measurements only (m, all tree layers)
		}
		TArray<UHierarchicalInstancedStaticMeshComponent*> Hism;
		for (UStaticMesh* M : Meshes) Hism.Add(MakeComponent(M, LayerCull));

		// attempts are always made in the same order: a lower density is the beginning of a higher one
		const float LayerDensity = Layer.CullDistanceM >= 3000.f ? Trees : FMath::Max(Density, Layer.DensityFloor);
		const int32 Attempts = int32(Layer.DensityPerKm2 * LayerDensity * ExtentM * ExtentM / 1e6);
		TArray<FPlant> Traced;
		if (!bBaked) TraceLayer(L, Attempts, Meshes.Num(), Traced);
		const TArray<FPlant>& Plants = bBaked ? Baked[L] : Traced;
		TArray<TArray<FTransform>> PerMesh;
		PerMesh.SetNum(Hism.Num());
		// fewer trees in the lower presets, but larger crowns: the forest roof stays closed at the same number of trees
		const float Grow = Layer.Name.Contains(TEXT("canopy")) && BuiltQuality < 2 ? 1.14f : 1.f;
		// narrow and broad crowns of the same model (the height stays: FlightObstacles reads it)
		const bool bShapes = Layer.ZoneMap == 0 && Layer.ZoneChannel == 1 && Layer.CullDistanceM >= 3000.f;
		auto Broad = [](uint32 A) { return 0.84 + 0.36 * double((A * 2654435761u) >> 16) / 65535.0; };
		for (const FPlant& P : Plants)
		{
			if (int32(P.Attempt) >= Attempts) break;
			PerMesh[FMath::Min<int32>(P.Mesh, Hism.Num() - 1)].Add(FTransform(FQuat(P.Rot[0], P.Rot[1], P.Rot[2], P.Rot[3]).GetNormalized(), FVector(P.Pos), FVector(P.Scale * Grow) * (bShapes ? FVector(Broad(P.Attempt), Broad(P.Attempt), 1.0) : FVector::OneVector)));
		}
		if (bBake) Baked[L] = MoveTemp(Traced);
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
	if (bBake)
	{
		SaveBaked();
		FPlatformMisc::RequestExit(false);
	}
	Baked.Empty();
	FFlightObstacles::PlantsChanged();
	bLastBaked = bBaked;
	LastBuildSeconds = FPlatformTime::Seconds() - T0;
	UE_LOG(LogTemp, Display, TEXT("IslandScatter: %d instances (foliage quality %d, density %.2f, trees %.2f, cull %.2f, %d only near, near cull %.2f, %s, %.2f s of it reading %.2f s)"), Total, BuiltQuality, Density, Trees, CullScale, NearTotal, NearCull,
		bBaked ? TEXT("baked") : TEXT("traced"), LastBuildSeconds, T1 - T0);
}

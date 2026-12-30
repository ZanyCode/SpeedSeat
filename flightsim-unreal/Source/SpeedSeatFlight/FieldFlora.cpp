#include "FieldFlora.h"
#include "FortLevel.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "FlightDayNight.h"
#include "FloraShapes.h"
#include "ForestClumps.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "LandscapeProxy.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MeshDescription.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"

using namespace FloraShapes;

namespace
{
	constexpr float Cell = 300.f;                    // cm
	constexpr float Extent = 1008000.f;              // the ground map covers the whole landscape, centred on the origin
	constexpr float CloseUp = 900.f;                 // full detail up to here
	constexpr float Amount[] = { 0.3f, 0.55f, 0.8f, 1.f, 1.35f };          // by graphics preset
	constexpr float Reach[] = { 1600.f, 2300.f, 3000.f, 3600.f, 5000.f };  // how far flowers are drawn; tall plants further
	constexpr int32 Swarm[] = { 14, 24, 34, 44, 60 };                      // day insects around the camera
	constexpr int32 Lights[] = { 16, 26, 36, 46, 70 };                     // fireflies

	struct FHabit
	{
		float PerM2;        // where it is at home and in the middle of a patch
		float Patch;        // size of the patches (cm)
		float Rare;         // share outside of the patches
		float Far;          // times Reach
		float Small, Big;   // scale
		float Lowest;       // ground height (cm)
	};
	const FHabit Habits[NumPlants] =
	{
		{ 2.2f, 1100.f, 0.10f, 1.0f, 0.75f, 1.15f, 60.f },    // Bidens
		{ 1.2f, 1500.f, 0.05f, 1.0f, 0.75f, 1.15f, 60.f },    // Porterweed
		{ 0.7f, 2300.f, 0.02f, 1.3f, 0.8f, 1.35f, 60.f },     // Lantana
		{ 1.6f, 1300.f, 0.06f, 1.0f, 0.75f, 1.15f, 60.f },    // Turnera
		{ 0.6f, 1900.f, 0.05f, 1.2f, 0.75f, 1.1f, 60.f },     // Milkweed
		{ 0.95f, 900.f, 0.02f, 1.4f, 0.4f, 1.3f, 60.f },      // Fern
		{ 0.80f, 1500.f, 0.0f, 2.0f, 0.35f, 1.0f, 60.f },      // Heliconia
		{ 1.8f, 1200.f, 0.02f, 1.0f, 0.7f, 1.2f, 60.f },       // Impatiens
		{ 0.42f, 1700.f, 0.04f, 1.6f, 0.8f, 1.3f, 70.f },     // BeachVine
		{ 0.40f, 1300.f, 0.05f, 1.9f, 0.7f, 1.15f, 90.f },    // SeaOats
		{ 0.75f, 1200.f, 0.03f, 2.2f, 0.75f, 1.2f, 250.f },   // Cattail: fresh water only, never at the sea
		{ 0.45f, 900.f, 0.06f, 1.6f, 0.8f, 1.2f, -12.f },     // SpiderLily
		{ 0.70f, 1400.f, 0.10f, 2.2f, 0.6f, 1.25f, 60.f },    // Tussock
	};

	int32 Preset()
	{
		static IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.FoliageQuality"));
		return FMath::Clamp(C ? C->GetInt() : 3, 0, 4);
	}

	float Hash(int32 X, int32 Y, int32 S)
	{
		return (HashCombineFast(HashCombineFast(GetTypeHash(X), GetTypeHash(Y)), GetTypeHash(S * 7919 + 13)) * 2654435761u >> 8) / 16777216.f;
	}
	/** Smooth dice 0..1 over the island, patches of the size 1. */
	float Patches(double X, double Y, int32 S)
	{
		const int32 I = FMath::FloorToInt32(X), J = FMath::FloorToInt32(Y);
		const float Fx = FMath::SmoothStep(0.f, 1.f, float(X - I)), Fy = FMath::SmoothStep(0.f, 1.f, float(Y - J));
		return FMath::Lerp(FMath::Lerp(Hash(I, J, S), Hash(I + 1, J, S), Fx), FMath::Lerp(Hash(I, J + 1, S), Hash(I + 1, J + 1, S), Fx), Fy);
	}

	/** How much a place suits a plant; W = meadow, forest, beach, swamp. */
	float Home(int32 Kind, const FVector4f& W, float Dry)
	{
		if (Kind == Tussock) return FMath::SmoothStep(0.35f, 0.8f, Dry) * FMath::Clamp(1.5f * (W.X + W.Y), 0.f, 1.f);
		if (Dry > 0.f && Kind != BeachVine && Kind != SeaOats && Kind != Cattail && Kind != SpiderLily) return (1.f - 0.8f * FMath::Min(Dry * 1.3f, 1.f)) * Home(Kind, W, 0.f);      // few fresh green herbs in the straw
		const float Edge = FMath::Clamp(4.f * FMath::Min(W.X, 1.f) * W.Y, 0.f, 1.f);
		switch (Kind)
		{
		case Fern:       return 0.65f * FMath::SmoothStep(0.6f, 0.95f, W.Y);      // not in the savanna: small green tufts all over the straw
		case Heliconia:  return FMath::SmoothStep(0.7f, 0.95f, W.Y) * 0.5f;      // in the forest, not in the savanna (half forest in the map)
		case Impatiens:  return FMath::SmoothStep(0.6f, 0.95f, W.Y) * 0.6f;
		case BeachVine: case SeaOats: return FMath::Max(W.Z - W.Y, 0.f);
		case Cattail: case SpiderLily: return FMath::SmoothStep(0.3f, 0.8f, W.W);
		case Lantana:    return FMath::Max(FMath::SmoothStep(0.5f, 0.9f, W.X) * 0.6f, Edge);
		default:         return FMath::SmoothStep(0.5f, 0.9f, W.X) * (1.f - 0.6f * Edge);
		}
	}

	bool Likes(int32 Bug, int32 Plant)
	{
		switch (Bug)
		{
		case Morpho: return Plant == Impatiens || Plant == Heliconia || Plant == Lantana;
		case DragonRed: case DragonBlue: return Plant == Cattail || Plant == SpiderLily;
		case Firefly: return Plant != BeachVine && Plant != SeaOats && Plant != Tussock;
		case Monarch: return Plant == Milkweed || Plant == Lantana || Plant == Bidens;
		case Bee: return Plant != Fern && Plant != Cattail && Plant != SeaOats && Plant != Tussock;
		default: return Plant <= Milkweed || Plant == BeachVine;
		}
	}
}

AFieldFlora::AFieldFlora()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;   // after the camera
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AFieldFlora::BeginPlay()
{
	Super::BeginPlay();
	Dice.Initialize(172);
	for (TActorIterator<ALandscapeProxy> It(GetWorld()); It; ++It) if (!UFortLevel::Owns(*It)) { Land = *It; break; }      // the ground maps are those of the main island
	UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/FieldGrass/M_FieldFlora.M_FieldFlora"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Land.IsValid() || !M || !LoadCover())
	{
		UE_LOG(LogTemp, Warning, TEXT("FieldFlora: landscape, M_FieldFlora or groundcover.png missing, no flowers"));
		Land = nullptr;
		return;
	}
	Mat = UMaterialInstanceDynamic::Create(M, this);
	BuildMeshes();
}

bool AFieldFlora::LoadCover()
{
	IImageWrapperModule& Iw = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	TSharedPtr<IImageWrapper> W = Iw.CreateImageWrapper(EImageFormat::PNG);
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("groundcover.png")))) return false;
	if (!W->SetCompressed(Bytes.GetData(), Bytes.Num()) || !W->GetRaw(ERGBFormat::RGBA, 8, Cover)) return false;
	CoverW = W->GetWidth();
	TSharedPtr<IImageWrapper> Z = Iw.CreateImageWrapper(EImageFormat::PNG);
	TArray<uint8> Rgba;
	if (FFileHelper::LoadFileToArray(Bytes, *FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("zones_a.png"))) && Z->SetCompressed(Bytes.GetData(), Bytes.Num())
		&& Z->GetRaw(ERGBFormat::RGBA, 8, Rgba) && Z->GetWidth() == Z->GetHeight())
	{
		DryW = Z->GetWidth();
		Dry.SetNumUninitialized(DryW * DryW);
		for (int32 i = 0; i < Dry.Num(); ++i) Dry[i] = Rgba[i * 4 + 2];
	}
	return CoverW > 1 && W->GetHeight() == CoverW;
}

FVector4f AFieldFlora::CoverAt(double X, double Y) const
{
	// rows = east (Y), columns = north (X), like the zone maps
	const double U = FMath::Clamp((X / Extent + 0.5) * CoverW - 0.5, 0.0, CoverW - 1.001), V = FMath::Clamp((Y / Extent + 0.5) * CoverW - 0.5, 0.0, CoverW - 1.001);
	const int32 I = int32(U), J = int32(V);
	const float Fx = U - I, Fy = V - J;
	FVector4f Out;
	for (int32 C = 0; C < 4; ++C)
	{
		auto At = [&](int32 X1, int32 Y1) { return Cover[(int64(Y1) * CoverW + X1) * 4 + C] / 255.f; };
		Out[C] = FMath::Lerp(FMath::Lerp(At(I, J), At(I + 1, J), Fx), FMath::Lerp(At(I, J + 1), At(I + 1, J + 1), Fx), Fy);
	}
	return Out;
}

float AFieldFlora::DryAt(double X, double Y) const
{
	if (DryW == 0) return 0.f;
	const int32 I = FMath::Clamp(int32((X / Extent + 0.5) * DryW), 0, DryW - 1), J = FMath::Clamp(int32((Y / Extent + 0.5) * DryW), 0, DryW - 1);
	return Dry[J * DryW + I] / 255.f;
}

UInstancedStaticMeshComponent* AFieldFlora::NewSwarm(UStaticMesh* Mesh)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
	C->SetupAttachment(RootComponent);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetCastShadow(false);
	C->bCastContactShadow = false;
	C->bAffectDistanceFieldLighting = false;
	C->bAffectDynamicIndirectLighting = false;
	C->bVisibleInRayTracing = false;
	C->SetReceivesDecals(false);
	C->NumCustomDataFloats = Floats;     // place of the root (3), dice, scale, softness, how far it is drawn (cm), glow
	C->SetStaticMesh(Mesh);
	C->SetMaterial(0, Mat);
	C->RegisterComponent();
	return C;
}

void AFieldFlora::BuildMeshes()
{
	const double T0 = FPlatformTime::Seconds();
	int32 Tris = 0;
	auto Make = [&](FMeshDescription& D)
	{
		Tris += D.Triangles().Num();
		UStaticMesh* M = NewObject<UStaticMesh>(this);
		M->bSupportRayTracing = false;
		FStaticMaterial Slot(Mat, TEXT("Grass"));
		Slot.UVChannelData = FMeshUVChannelInfo(1.f);
		M->GetStaticMaterials().Add(Slot);
		M->SetPositiveBoundsExtension(FVector(30, 30, 10));
		M->SetNegativeBoundsExtension(FVector(30, 30, 10));
		UStaticMesh::FBuildMeshDescriptionsParams P;
		P.bFastBuild = true;
		P.bCommitMeshDescription = false;
		P.bMarkPackageDirty = false;
		M->BuildFromMeshDescriptions({ &D }, P);
		M->CalculateExtendedBounds();
		Meshes.Add(M);
		return M;
	};
	for (int32 K = 0; K < NumPlants; ++K)
		for (int32 Detail = 0; Detail < 2; ++Detail)
		{
			FMeshDescription D;
			const TArray<FTop> Tops = Plant(D, K, Detail);
			if (Detail == 0)
			{
				TArray<FHead>& H = Heads.AddDefaulted_GetRef();
				for (const FTop& T : Tops) H.Add({ T.At, T.Flex });
			}
			Plants.Add(NewSwarm(Make(D)));
		}
	for (int32 K = 0; K < NumBugs; ++K)
		for (int32 Part = 0; Part < 3; ++Part)
		{
			FMeshDescription D;
			Bug(D, K, Part);
			Parts.Add(NewSwarm(Make(D)));
		}
	UE_LOG(LogTemp, Display, TEXT("FieldFlora: %d shapes, %d triangles, %.0f ms"), Meshes.Num(), Tris, (FPlatformTime::Seconds() - T0) * 1000.0);
}

void AFieldFlora::SetShown(bool bShow)
{
	if (bShow == bShown) return;
	bShown = bShow;
	for (UInstancedStaticMeshComponent* C : Plants) C->SetVisibility(bShow);
	for (UInstancedStaticMeshComponent* C : Parts) C->SetVisibility(bShow);
	bSeen = bShow;
}

void AFieldFlora::Sow(const FIntPoint& C, TArray<FPlant>& Out) const
{
	const double X0 = C.X * double(Cell), Y0 = C.Y * double(Cell);
	const FVector4f Mid = CoverAt(X0 + Cell / 2, Y0 + Cell / 2);
	if (Mid.X + Mid.Y + Mid.Z + Mid.W < 0.1f) return;
	const float Arid = DryAt(X0 + Cell / 2, Y0 + Cell / 2);
	FRandomStream R(int32(HashCombineFast(GetTypeHash(C.X), GetTypeHash(C.Y * 31 + 7))));
	for (int32 K = 0; K < NumPlants; ++K)
	{
		const float Fits = Home(K, Mid, Arid);
		const float Luck = R.FRand();
		if (Fits < 0.03f) continue;
		const FHabit& H = Habits[K];
		float Patch = FMath::SmoothStep(K == Heliconia ? 0.55f : 0.58f, K == Heliconia ? 0.72f : 0.86f, Patches(X0 / H.Patch, Y0 / H.Patch, K));
		// on the forest floor every kind stands in the same groups as the other undergrowth
		if (K == Fern) Patch = 0.35f + 0.65f * Patch;
		if (K == Fern || K == Heliconia || K == Impatiens) Patch *= ForestClump((X0 + Cell / 2) / 100.0, (Y0 + Cell / 2) / 100.0);
		const int32 N = FMath::FloorToInt32(H.PerM2 * Cell * Cell * 1e-4f * Fits * (H.Rare + Patch) * Amount[BuiltQuality] + Luck);
		for (int32 i = 0; i < N; ++i)
		{
			const double X = X0 + R.FRand() * Cell, Y = Y0 + R.FRand() * Cell;
			const float Dice1 = R.FRand(), Yaw = R.FRand() * 360.f, Size = R.FRand();
			if (Home(K, CoverAt(X, Y), Arid) < 0.25f * Fits) continue;
			const TOptional<float> Z = Land->GetHeightAtLocation(FVector(X, Y, 0));
			if (!Z.IsSet() || Z.GetValue() < H.Lowest) continue;
			FPlant P;
			P.At = FVector3f(X, Y, Z.GetValue() - 0.5f);
			P.Yaw = Yaw; P.Rand = Dice1; P.Kind = K;
			P.Scale = FMath::Lerp(H.Small, H.Big, K == Fern || K == Heliconia ? Size * Size : Size);      // many young ones
			P.Far = Reach[BuiltQuality] * H.Far;
			P.bLean = K == BeachVine;
			P.Up = FVector3f(0, 0, 1);
			if (P.bLean)
			{   // creeping plants follow the ground
				const float Zx = Land->GetHeightAtLocation(FVector(X + 60, Y, 0)).Get(Z.GetValue()) - Z.GetValue(), Zy = Land->GetHeightAtLocation(FVector(X, Y + 60, 0)).Get(Z.GetValue()) - Z.GetValue();
				P.Up = FVector3f(-Zx / 60.f, -Zy / 60.f, 1.f).GetSafeNormal();
			}
			Out.Add(P);
		}
	}
}

void AFieldFlora::Place(const FVector& Cam)
{
	BuiltAt = Cam;
	bIncomplete = false;
	if (Cells.Num() > 30000) Cells.Reset();
	const float Far = Reach[BuiltQuality] * 2.2f + Cell;
	int32 Budget = Cells.Num() < 100 ? 100000 : 160;          // cells sown per frame
	TArray<FTransform> At[PlantKinds * 2];
	TArray<float> Data[PlantKinds * 2];
	Perches.Reset();
	const int32 Side = FMath::CeilToInt32(Far / Cell);
	const FIntPoint Mid(FMath::FloorToInt32(Cam.X / Cell), FMath::FloorToInt32(Cam.Y / Cell));
	for (int32 X = -Side; X <= Side; ++X)
		for (int32 Y = -Side; Y <= Side; ++Y)
		{
			if (X * X + Y * Y > Side * Side) continue;
			const FIntPoint C = Mid + FIntPoint(X, Y);
			TArray<FPlant>* Cached = Cells.Find(C);
			if (!Cached)
			{
				if (Budget-- <= 0) { bIncomplete = true; continue; }
				Cached = &Cells.Add(C);
				Sow(C, *Cached);
			}
			for (const FPlant& P : *Cached)
			{
				const float D = FVector::Dist(FVector(P.At), Cam);
				if (D > P.Far + 300.f) continue;
				const int32 I = P.Kind * 2 + (D > CloseUp ? 1 : 0);
				FQuat Q(FVector::UpVector, FMath::DegreesToRadians(P.Yaw));
				if (P.bLean) Q = FQuat::FindBetweenNormals(FVector::UpVector, FVector(P.Up)) * Q;
				const FTransform T(Q, FVector(P.At), P.bLean ? FVector(0.65 + 0.8 * P.Rand, 1.4 - 0.7 * FMath::Frac(P.Rand * 7.3), 1.0) * P.Scale : FVector(P.Scale));      // no two mats alike
				At[I].Add(T);
				Data[I].Append({ P.At.X, P.At.Y, P.At.Z, P.Rand, P.Scale, 1.f, P.Far, 0.f });
				const TArray<FHead>& H = Heads[P.Kind];
				if (D < 2600.f && H.Num())
				{
					const FHead& One = H[int32(P.Rand * 997.f) % H.Num()];
					Perches.Add({ T.TransformPosition(FVector(One.At)), FVector(P.At), One.Flex * P.Scale, P.Rand, P.Kind });
				}
			}
		}
	for (int32 I = 0; I < PlantKinds * 2; ++I)
	{
		Plants[I]->ClearInstances();
		if (At[I].IsEmpty()) continue;
		Plants[I]->AddInstances(At[I], false, true, false);
		Plants[I]->SetCustomData(0, At[I].Num() - 1, Data[I], false);
		Plants[I]->MarkRenderInstancesDirty();
	}
}

bool AFieldFlora::Hatch(FBug& B, const FVector& Cam, float Near, float Far)
{
	for (int32 Try = 0; Try < 12 && Perches.Num(); ++Try)
	{
		const FPerch& P = Perches[Dice.RandHelper(Perches.Num())];
		const double D = FVector::Dist(P.At, Cam);
		if (D < Near || D > Far || !Likes(B.Kind, P.Kind)) continue;
		B.Perch = P;
		B.bPerch = true;
		B.bAlive = true;
		B.Pos = B.Goal = P.At;
		B.Vel = FVector::ZeroVector;
		B.bSitting = B.Kind != Firefly && Dice.FRand() < 0.6f;
		B.Timer = Dice.FRandRange(0.5f, 6.f);
		B.Yaw = Dice.FRand() * 360.f;
		if (!B.bSitting) { B.Pos += FVector(Dice.FRandRange(-60, 60), Dice.FRandRange(-60, 60), Dice.FRandRange(10, 70)); NextGoal(B); }
		return true;
	}
	return false;
}

void AFieldFlora::NextGoal(FBug& B)
{
	B.bSitting = false;
	B.bPerch = false;
	const bool bDragon = B.Kind == DragonRed || B.Kind == DragonBlue;
	const float Range = B.Kind == Bee ? 260.f : bDragon ? 600.f : B.Kind == Firefly ? 250.f : 550.f;
	if (B.Kind != Firefly && !(bDragon && Dice.FRand() < 0.7f))
		for (int32 Try = 0; Try < 24 && Perches.Num(); ++Try)
		{
			const FPerch& P = Perches[Dice.RandHelper(Perches.Num())];
			const double D = FVector::Dist(P.At, B.Pos);
			if (D < 15.f || D > Range || !Likes(B.Kind, P.Kind)) continue;
			B.Perch = P;
			B.Goal = P.At;
			B.bPerch = true;
			break;
		}
	if (!B.bPerch)
	{
		B.Goal = B.Pos + FVector(Dice.FRandRange(-1, 1), Dice.FRandRange(-1, 1), 0) * Range * 0.6f;
		const float Z = Land->GetHeightAtLocation(FVector(B.Goal.X, B.Goal.Y, 0)).Get(B.Pos.Z - 60.f);
		B.Goal.Z = FMath::Max(Z, 0.f) + Dice.FRandRange(45, bDragon ? 170 : 130);
	}
	B.Timer = bDragon ? 4.f : 9.f;
}

void AFieldFlora::MoveBugs(float Dt, const FVector& Cam)
{
	const int32 Q = BuiltQuality;
	if (Bugs.Num() != Swarm[Q] + Lights[Q])
	{
		Bugs.Reset();
		static const uint8 Mix[] = { Monarch, Bee, Sulphur, White, Bee, DragonRed, Morpho, Monarch, DragonBlue, Bee, Sulphur };
		for (int32 i = 0; i < Swarm[Q] + Lights[Q]; ++i)
		{
			FBug& B = Bugs.AddDefaulted_GetRef();
			B.Kind = i < Swarm[Q] ? Mix[i % UE_ARRAY_COUNT(Mix)] : uint8(Firefly);
			B.Rand = Dice.FRand();
			B.Phase = B.Rand * 40.f;
		}
	}
	const float Night = AFlightDayNight::NightFactor;
	TArray<FTransform> At[BugKinds * 3];
	TArray<float> Data[BugKinds * 3];
	for (FBug& B : Bugs)
	{
		const bool bLight = B.Kind == Firefly, bButterfly = B.Kind <= Morpho, bDragon = B.Kind == DragonRed || B.Kind == DragonBlue;
		const float Range = bLight ? 2600.f : bButterfly || bDragon ? 1700.f : 800.f;
		const bool bAwake = bLight ? Night > 0.35f : Night < 0.5f;
		if (B.bAlive && (!bAwake || FVector::DistSquared(B.Pos, Cam) > FMath::Square(Range * 1.15f))) B.bAlive = false;
		if (!B.bAlive)
		{
			if (!bAwake || (B.Timer -= Dt) > 0.f) continue;
			B.Timer = 0.5f;
			if (!Hatch(B, Cam, B.Kind == Bee ? 120.f : 250.f, Range)) continue;
		}
		// whoever comes close scares them away
		const float Scare = bLight || B.Kind == Bee ? 0.f : 70.f;
		if (Scare > 0.f && (FVector::DistSquared(B.Pos, Cam) < FMath::Square(Scare) || (PushRadius > 0.f && FVector::DistSquared(B.Pos, PushAt) < FMath::Square(PushRadius + Scare))))
		{
			const FVector Away = (B.Pos - (PushRadius > 0.f ? PushAt : Cam)).GetSafeNormal2D();
			B.bSitting = B.bPerch = false;
			B.Goal = B.Pos + Away * 350.f + FVector(0, 0, 120);
			B.Vel += (Away * 160.f + FVector(0, 0, 90)) * FMath::Min(Dt * 8.f, 1.f);
			B.Timer = 2.5f;
		}
		B.Timer -= Dt;
		float Flap = 0.f;
		if (B.bSitting)
		{
			B.Pos = B.Perch.At + FVector(0, 0, bButterfly ? 0.35f : 0.3f);
			B.Pitch = FMath::FInterpTo(B.Pitch, 6.f, Dt, 6.f);
			B.Phase += Dt;
			Flap = bButterfly ? 44.f + 38.f * FMath::Sin(B.Phase * (0.8f + B.Rand)) : bDragon ? -4.f : 12.f;
			if (B.Timer < 0.f) NextGoal(B);
		}
		else
		{
			const FVector To = B.Goal - B.Pos;
			const float D = To.Size(), W = B.Phase * 0.13f;
			const float Speed = bDragon ? 420.f : B.Kind == Bee ? 210.f : bLight ? 32.f : B.Kind == Morpho ? 190.f : 130.f;
			const bool bLanding = B.bPerch && D < 30.f;
			FVector Want = To.GetSafeNormal() * Speed * FMath::Clamp(D / (bDragon ? 45.f : 30.f), 0.12f, 1.f);
			if (!bLanding && !bDragon)
			{   // no straight lines: butterflies tumble, bees weave
				const float K = bButterfly ? 95.f : bLight ? 14.f : 45.f;
				Want += FVector(FMath::Sin(W * 1.7f + B.Rand * 9.f), FMath::Cos(W * 1.3f + B.Rand * 5.f), 0.75f * FMath::Sin(W * 3.1f)) * K;
				if (bButterfly) Want.Z += FMath::Clamp(D * 0.25f, 0.f, 45.f);
			}
			B.Vel = FMath::VInterpTo(B.Vel, Want, Dt, bLanding ? 9.f : bDragon ? 7.f : 4.5f);
			B.Pos += B.Vel * Dt;
			B.Phase += Dt * (bButterfly ? B.Kind == Morpho ? 38.f : 58.f : bLight ? 20.f : 240.f);
			if (B.Vel.SizeSquared2D() > 100.f) B.Yaw = FMath::RInterpTo(FRotator(0, B.Yaw, 0), FRotator(0, B.Vel.Rotation().Yaw, 0), Dt, 7.f).Yaw;
			B.Pitch = FMath::FInterpTo(B.Pitch, bButterfly ? 18.f : 4.f, Dt, 5.f);
			Flap = bButterfly ? 22.f + 52.f * FMath::Sin(B.Phase) : 8.f + (bDragon ? 24.f : 45.f) * FMath::Sin(B.Phase);
			if (bLight) Flap = 60.f + 20.f * FMath::Sin(B.Phase * 9.f);
			if (B.bPerch && D < 1.6f)
			{
				B.bSitting = true;
				B.Vel = FVector::ZeroVector;
				B.Timer = B.Kind == Bee ? Dice.FRandRange(1.f, 4.f) : Dice.FRandRange(3.f, 11.f);
			}
			else if (B.Timer < 0.f || (!B.bPerch && D < (bDragon ? 12.f : 25.f) && Dice.FRand() < Dt * (bDragon ? 0.8f : 3.f))) NextGoal(B);
		}
		const FQuat Rot = FRotator(B.Pitch, B.Yaw, 0.f).Quaternion();
		const float A = FMath::DegreesToRadians(Flap), Size = 0.9f + 0.25f * B.Rand;
		const int32 I = B.Kind * 3;
		At[I + Body].Emplace(Rot, B.Pos, FVector(Size));
		At[I + RightWing].Emplace(Rot * FQuat(FVector::ForwardVector, A), B.Pos, FVector(Size));
		At[I + LeftWing].Emplace(Rot * FQuat(FVector::ForwardVector, -A), B.Pos, FVector(Size));
		// a firefly lights up for a moment every few seconds
		const float Beat = FMath::Frac(GetWorld()->GetTimeSeconds() * (0.28f + 0.2f * B.Rand) + B.Rand * 7.f);
		const float Glow = bLight ? FMath::Clamp((Night - 0.35f) * 4.f, 0.f, 1.f) * FMath::SmoothStep(0.f, 0.08f, Beat) * (1.f - FMath::SmoothStep(0.18f, 0.42f, Beat)) : 0.f;
		// a sitting insect sways with its flower: the material needs the root and the dice of the plant
		const FVector Base = B.bSitting ? B.Perch.Root : B.Pos;
		for (int32 Part = 0; Part < 3; ++Part)
			Data[I + Part].Append({ float(Base.X), float(Base.Y), float(Base.Z), B.bSitting ? B.Perch.Rand : B.Rand, B.bSitting ? B.Perch.Flex : 0.f, 0.f, -1.f, Glow });
	}
	for (int32 I = 0; I < BugKinds * 3; ++I)
	{
		UInstancedStaticMeshComponent* C = Parts[I];
		if (C->GetInstanceCount() != At[I].Num())
		{
			C->ClearInstances();
			if (At[I].Num()) C->AddInstances(At[I], false, true, false);
		}
		else if (At[I].Num()) C->BatchUpdateInstancesTransforms(0, At[I], true, false, false);
		if (At[I].IsEmpty()) continue;
		C->SetCustomData(0, At[I].Num() - 1, Data[I], false);
		C->MarkRenderInstancesDirty();
	}
}

void AFieldFlora::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bShown || !Land.IsValid() || Plants.IsEmpty()) return;
	const APlayerController* Pc = GetWorld()->GetFirstPlayerController();
	if (!Pc || !Pc->PlayerCameraManager) return;
	if (Preset() != BuiltQuality)
	{
		BuiltQuality = Preset();
		Cells.Reset();
		BuiltAt = FVector(1e9);
	}
	const FVector Cam = Pc->PlayerCameraManager->GetCameraLocation();
	Mat->SetVectorParameterValue(TEXT("Push"), FLinearColor(PushAt.X, PushAt.Y, PushAt.Z, PushRadius));
	Mat->SetScalarParameterValue(TEXT("Mown"), Mown);
	// high above the ground nothing of it is left to see
	const TOptional<float> G = Land->GetHeightAtLocation(FVector(Cam.X, Cam.Y, 0.f));
	const bool bSee = G.IsSet() && Cam.Z - FMath::Max(G.GetValue(), 0.f) < Reach[BuiltQuality] * 2.2f;
	if (bSee != bSeen)
	{
		bSeen = bSee;
		for (UInstancedStaticMeshComponent* C : Plants) C->SetVisibility(bSee);
		for (UInstancedStaticMeshComponent* C : Parts) C->SetVisibility(bSee);
	}
	if (!bSee) return;
	if (bIncomplete || FVector::DistSquared(Cam, BuiltAt) > FMath::Square(220.f)) Place(Cam);
	if (Cam.Z - FMath::Max(G.GetValue(), 0.f) < 2500.f) MoveBugs(FMath::Min(DeltaSeconds, 0.05f), Cam);
}

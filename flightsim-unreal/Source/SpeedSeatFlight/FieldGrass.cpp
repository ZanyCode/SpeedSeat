#include "FieldGrass.h"
#include "FortLevel.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "LandscapeGrassType.h"
#include "LandscapeProxy.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/RandomStream.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "StaticMeshAttributes.h"

namespace
{
	// Keep(d) = (Near / d)^1.35, from 40 m on also times (40 m / d)^1.5 so that the meadow thins out over a long way: share of the blades that still stand at the distance d (cm), all within Near. Same in the material.
	constexpr float Near = 300.f;
	// ranks in the mesh of each ring, and where Keep has come down to that; the first ring only has smoother curves
	constexpr float RankTo[] = { 1.f, 1.f, 0.6f, 0.4f, 0.25f, 0.15f, 0.09f, 0.055f, 0.033f, 0.02f, 0.012f, 0.006f, 0.003f, 0.0015f };
	constexpr float RingFrom[] = { 0.f, 50.f, 438.f, 592.f, 838.f, 1223.f, 1786.f, 2572.f, 3754.f, 4630.f, 5540.f, 7060.f, 9000.f, 11480.f };
	constexpr int32 FirstSimple = 4;                                      // from here on a blade is a single triangle
	constexpr int32 FirstBig = 6;                                         // from here on tiles of 2.5 x 2.5 m
	constexpr float Margin = 100.f;                                       // how far the camera moves between two layouts
	constexpr float FarByQuality[] = { 8000.f, 8500.f, 9500.f, 11000.f, 14000.f };
	constexpr float BladesByQuality[] = { 1500.f, 3500.f, 8000.f, 12000.f, 16000.f };   // per m2

	enum EKind { Blade = 0, Litter = 1, Stem = 2, Mat = 3 };

	int32 Quality()
	{
		static IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.FoliageQuality"));
		return FMath::Clamp(C ? C->GetInt() : 3, 0, 4);
	}

	struct FBlade { FVector2f Root; float Rank, Rand, Angle; EKind Kind; };

	/** One tile full of blades, sorted by rank. The first n of the R2 sequence are spread evenly for every n, so a tile
	 *  that keeps only its low ranks is thinner everywhere and has no holes. */
	TArray<FBlade> Sow(int32 N, float Size)
	{
		FRandomStream R(172);
		TArray<FVector2f> Tufts;
		for (int32 i = 0; i < 46; ++i) Tufts.Add(FVector2f(R.FRand(), R.FRand()));
		TArray<FBlade> Out;
		Out.Reserve(N);
		for (int32 i = 0; i < N; ++i)
		{
			FVector2f P(FMath::Frac(0.5 + i * 0.7548776662), FMath::Frac(0.5 + i * 0.5698402910));
			FVector2f To(0, 0);
			float Best = 1e9f;
			for (const FVector2f& T : Tufts)
			{
				FVector2f D = T - P;
				D.X -= FMath::RoundToFloat(D.X);
				D.Y -= FMath::RoundToFloat(D.Y);
				if (D.SizeSquared() < Best) { Best = D.SizeSquared(); To = D; }
			}
			const float Pull = 0.45f * R.FRand();
			P += To * Pull;
			P.X = FMath::Clamp(FMath::Frac(P.X + 1.f), 0.001f, 0.999f);
			P.Y = FMath::Clamp(FMath::Frac(P.Y + 1.f), 0.001f, 0.999f);
			FBlade B;
			B.Root = P * Size;
			B.Rank = (i + 0.5f) / N;
			B.Rand = R.FRand();
			// away from the middle of its tuft, more or less
			B.Angle = FMath::Atan2(-To.Y, -To.X) + (R.FRand() - 0.5f) * 4.2f;
			const float K = R.FRand();
			B.Kind = K < 0.16f ? Litter : K < 0.168f ? Stem : Blade;
			Out.Add(B);
		}
		return Out;
	}

	/** All corners of a blade lie at its root; the material pulls it up. UV0 = along / across, UV1 = rank / dice,
	 *  UV2 = kind / direction. */
	void AddBlade(FMeshDescription& D, FStaticMeshAttributes& A, FPolygonGroupID G, const FBlade& B, const FVector2f& Shift, int32 Detail)
	{
		static const TArray<float> Cuts[] = { { 0.f, 0.3f, 0.58f, 0.82f }, { 0.f, 0.5f }, { 0.f } };
		static const TArray<float> StemCuts[] = { { 0.f, 0.5f, 0.70f, 0.76f, 0.9f }, { 0.f, 0.68f, 0.8f }, { 0.f } };
		const TArray<float>& Ts = (B.Kind == Stem ? StemCuts : Cuts)[Detail];
		TVertexInstanceAttributesRef<FVector2f> Uv = A.GetVertexInstanceUVs();
		TVertexInstanceAttributesRef<FVector3f> Nor = A.GetVertexInstanceNormals(), Tan = A.GetVertexInstanceTangents();
		TVertexInstanceAttributesRef<float> Sign = A.GetVertexInstanceBinormalSigns();
		TVertexAttributesRef<FVector3f> Pos = A.GetVertexPositions();
		auto Corner = [&](float T, float S)
		{
			const FVertexID V = D.CreateVertex();
			Pos[V] = FVector3f(B.Root.X + Shift.X, B.Root.Y + Shift.Y, 0.f);
			const FVertexInstanceID I = D.CreateVertexInstance(V);
			Uv.Set(I, 0, FVector2f(T, S));
			Uv.Set(I, 1, FVector2f(B.Rank, B.Rand));
			Uv.Set(I, 2, FVector2f(float(B.Kind), B.Angle));
			Nor[I] = FVector3f(0, 0, 1);
			Tan[I] = FVector3f(1, 0, 0);
			Sign[I] = 1.f;
			return I;
		};
		FVertexInstanceID L = Corner(0.f, -1.f), R = Corner(0.f, 1.f);
		for (int32 i = 1; i < Ts.Num(); ++i)
		{
			const FVertexInstanceID L2 = Corner(Ts[i], -1.f), R2 = Corner(Ts[i], 1.f);
			D.CreateTriangle(G, { L, R, R2 });
			D.CreateTriangle(G, { L, R2, L2 });
			L = L2; R = R2;
		}
		D.CreateTriangle(G, { L, R, Corner(1.f, 0.f) });
	}

	/** The dark felt between the blades: a thin sheet just over the ground, in the same shader. */
	void AddMat(FMeshDescription& D, FStaticMeshAttributes& A, FPolygonGroupID G, float Size)
	{
		constexpr int32 N = 3;
		TArray<FVertexInstanceID> I;
		for (int32 Y = 0; Y <= N; ++Y)
			for (int32 X = 0; X <= N; ++X)
			{
				const FVertexID V = D.CreateVertex();
				// a hair inside the tile: the shader finds the tile from the place
				A.GetVertexPositions()[V] = FVector3f(FMath::Clamp(X * Size / N, 0.1f, Size - 0.1f), FMath::Clamp(Y * Size / N, 0.1f, Size - 0.1f), 0.f);
				const FVertexInstanceID C = D.CreateVertexInstance(V);
				A.GetVertexInstanceUVs().Set(C, 0, FVector2f(0, 0));
				A.GetVertexInstanceUVs().Set(C, 1, FVector2f(0, 0.5f));
				A.GetVertexInstanceUVs().Set(C, 2, FVector2f(float(Mat), 0));
				A.GetVertexInstanceNormals()[C] = FVector3f(0, 0, 1);
				A.GetVertexInstanceTangents()[C] = FVector3f(1, 0, 0);
				A.GetVertexInstanceBinormalSigns()[C] = 1.f;
				I.Add(C);
			}
		for (int32 Y = 0; Y < N; ++Y)
			for (int32 X = 0; X < N; ++X)
			{
				const int32 V = Y * (N + 1) + X;
				D.CreateTriangle(G, { I[V], I[V + 1], I[V + N + 2] });
				D.CreateTriangle(G, { I[V], I[V + N + 2], I[V + N + 1] });
			}
	}
}

AFieldGrass::AFieldGrass()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;   // after the camera
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AFieldGrass::BeginPlay()
{
	Super::BeginPlay();
	for (TActorIterator<ALandscapeProxy> It(GetWorld()); It; ++It) if (!UFortLevel::Owns(*It)) { Land = *It; break; }      // the ground maps are those of the main island
	UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/FieldGrass/M_FieldGrass.M_FieldGrass"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Land.IsValid() || !M)
	{
		UE_LOG(LogTemp, Warning, TEXT("FieldGrass: %s missing, the old grass stays"), M ? TEXT("landscape") : TEXT("M_FieldGrass"));
		return;
	}
	Mat = UMaterialInstanceDynamic::Create(M, this);
	SetNew(!FParse::Param(FCommandLine::Get(), TEXT("altesgras")));
	// to measure what the meadow costs: neither blades nor cards on it
	if (FParse::Param(FCommandLine::Get(), TEXT("ohnegras"))) { SetNew(true); bOn = false; }
}

void AFieldGrass::SetNew(bool bNew)
{
	if (!Mat || bNew == bOn) return;
	bOn = bNew;
	OldGrass(!bNew);
	for (UInstancedStaticMeshComponent* C : Ring) C->SetVisibility(bNew);
	BuiltAt = FVector(1e9);
}

void AFieldGrass::OldGrass(bool bShow)
{
	// the cards of the landscape grass type go only on the meadow; forest floor and beach keep theirs
	ULandscapeGrassType* T = LoadObject<ULandscapeGrassType>(nullptr, TEXT("/Game/Flight/Vegetation/Ground/GT_Meadow.GT_Meadow"));
	if (!T) return;
	if (OldDensity.IsEmpty()) for (const FGrassVariety& V : T->GrassVarieties) OldDensity.Add(V.GrassDensity.Default);
	for (int32 i = 0; i < T->GrassVarieties.Num(); ++i) T->GrassVarieties[i].GrassDensity.Default = bShow ? OldDensity[i] : 0.f;
	// and the few cards of grass in the forest, dark squares next to the blades
	if (ULandscapeGrassType* F = LoadObject<ULandscapeGrassType>(nullptr, TEXT("/Game/Flight/Vegetation/Ground/GT_Forest.GT_Forest")))
	{
		if (OldForest.IsEmpty()) for (const FGrassVariety& V : F->GrassVarieties) OldForest.Add(V.GrassDensity.Default);
		for (int32 i = 0; i < F->GrassVarieties.Num(); ++i)
		{
			const FString N = GetNameSafe(F->GrassVarieties[i].GrassMesh);
			if (N.Contains(TEXT("Sward")) || N.Contains(TEXT("Tuft")) || N.Contains(TEXT("Rosette"))) F->GrassVarieties[i].GrassDensity.Default = bShow ? OldForest[i] : 0.f;
		}
	}
	// the savanna grows from the blades too (dry and tall, build_field_grass.py); of its cards only twigs and stones stay
	if (ULandscapeGrassType* S = LoadObject<ULandscapeGrassType>(nullptr, TEXT("/Game/Flight/Vegetation/Ground/GT_Savanna.GT_Savanna"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		if (OldSavanna.IsEmpty()) for (const FGrassVariety& V : S->GrassVarieties) OldSavanna.Add(V.GrassDensity.Default);
		for (int32 i = 0; i < S->GrassVarieties.Num(); ++i)
		{
			const FString N = GetNameSafe(S->GrassVarieties[i].GrassMesh);
			if (N.Contains(TEXT("Sward")) || N.Contains(TEXT("Tuft"))) S->GrassVarieties[i].GrassDensity.Default = bShow ? OldSavanna[i] : 0.f;
		}
	}
	for (TActorIterator<ALandscapeProxy> It(GetWorld()); It; ++It) It->FlushGrassComponents(nullptr, false);
}

void AFieldGrass::BuildMeshes(int32 Q)
{
	const double T0 = FPlatformTime::Seconds();
	BuiltQuality = Q;
	Meshes.Reset();
	const TArray<FBlade> Blades = Sow(FMath::RoundToInt32(BladesByQuality[Q] * Tile * Tile * 1e-4f), Tile);
	int32 Tris[Rings] = {};
	for (int32 K = 0; K < Rings; ++K)
	{
		FMeshDescription D;
		FStaticMeshAttributes A(D);
		A.Register();
		A.GetVertexInstanceUVs().SetNumChannels(3);
		const FPolygonGroupID G = D.CreatePolygonGroup();
		A.GetPolygonGroupMaterialSlotNames()[G] = TEXT("Grass");
		const int32 Side = K >= FirstBig ? 2 : 1;
		for (int32 X = 0; X < Side; ++X)
			for (int32 Y = 0; Y < Side; ++Y)
				for (const FBlade& B : Blades)
				{
					if (B.Rank > RankTo[K]) break;
					if (B.Kind == Litter && K >= FirstSimple) continue;   // nobody sees the ground there
					AddBlade(D, A, G, B, FVector2f(X * Tile, Y * Tile), K == 0 ? 0 : K < FirstSimple ? 1 : 2);
				}
		AddMat(D, A, G, Tile * Side);
		Tris[K] = D.Triangles().Num();
		UStaticMesh* M = NewObject<UStaticMesh>(this);
		M->bSupportRayTracing = false;
		FStaticMaterial Slot(Mat, TEXT("Grass"));
		Slot.UVChannelData = FMeshUVChannelInfo(1.f);   // texture streaming asks for it, a mesh made at runtime has none
		M->GetStaticMaterials().Add(Slot);
		M->SetPositiveBoundsExtension(FVector(60, 60, 260));
		M->SetNegativeBoundsExtension(FVector(60, 60, 20));
		UStaticMesh::FBuildMeshDescriptionsParams P;
		P.bFastBuild = true;
		P.bCommitMeshDescription = false;
		P.bMarkPackageDirty = false;
		M->BuildFromMeshDescriptions({ &D }, P);
		M->CalculateExtendedBounds();
		Meshes.Add(M);
		if (!Ring.IsValidIndex(K))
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
			// (without velocity the wind smears under TSR, and it costs the same: what writes velocity skips the depth pass)
			C->NumCustomDataFloats = 5;                 // height of the four corners over the instance, size of the tile
			C->SetVisibility(bOn);
			C->RegisterComponent();
			Ring.Add(C);
		}
		Ring[K]->SetStaticMesh(M);
		Ring[K]->SetMaterial(0, Mat);
	}
	Mat->SetScalarParameterValue(TEXT("Far"), FarByQuality[Q]);
	Mat->SetScalarParameterValue(TEXT("Calm"), Q == 0 ? 1.f : Q == 1 ? 0.4f : 0.f);      // few broad blades: they have to vanish in the ground
	Mat->SetScalarParameterValue(TEXT("Wide"), 0.85f * FMath::Sqrt(12000.f / BladesByQuality[Q]));
	BuiltAt = FVector(1e9);
	FString Counts;
	for (int32 T : Tris) Counts += FString::Printf(TEXT(" %d"), T);
	UE_LOG(LogTemp, Display, TEXT("FieldGrass: quality %d, %d blades per tile, triangles per tile%s, %.0f ms"), Q, Blades.Num(), *Counts, (FPlatformTime::Seconds() - T0) * 1000.0);
}

bool AFieldGrass::Height(const FIntPoint& C, int32& Budget, float& Out)
{
	if (const float* H = Heights.Find(C)) { Out = *H; return true; }
	if (Budget <= 0) return false;
	--Budget;
	const TOptional<float> H = Land->GetHeightAtLocation(FVector(C.X * Tile * 2.f, C.Y * Tile * 2.f, 0.f));
	Out = Heights.Add(C, H.Get(-1e6f));
	return true;
}

bool AFieldGrass::TileHeight(const FIntPoint& C, int32& Budget, float& Out)
{
	// Exactly the two triangles the landscape draws (diagonal from corner 0,0 to 1,1). Heights taken at any other places
	// cut through the ground: the felt sank under it in long straight stripes.
	const FIntPoint L(FMath::FloorToInt32(C.X * 0.5f), FMath::FloorToInt32(C.Y * 0.5f));
	const bool bX = (C.X & 1) != 0, bY = (C.Y & 1) != 0;
	float A, B;
	if (!Height(L, Budget, A)) return false;
	if (!bX && !bY) { Out = A; return true; }
	if (!Height(L + FIntPoint(bX, bY), Budget, B)) return false;
	Out = 0.5f * (A + B);
	return true;
}

void AFieldGrass::Place(const FVector& Cam)
{
	BuiltAt = Cam;
	bIncomplete = false;
	const float Far = FarByQuality[BuiltQuality];
	if (Heights.Num() > 60000) Heights.Reset();
	int32 Budget = Heights.Num() < 200 ? 20000 : 1500;
	TArray<FTransform> At[Rings];
	TArray<float> Data[Rings];
	auto Add = [&](int32 K, const FIntPoint& C, int32 Side)
	{
		float H[4];
		for (int32 i = 0; i < 4; ++i)
			if (!TileHeight(FIntPoint(C.X + (i & 1) * Side, C.Y + (i >> 1) * Side), Budget, H[i])) { bIncomplete = true; return; }
		const float Low = FMath::Min(FMath::Min(H[0], H[1]), FMath::Min(H[2], H[3]));
		if (Low < 0.f) return;                                        // sea and lagoon
		At[K].Emplace(FVector(C.X * Tile, C.Y * Tile, Low));
		for (float V : H) Data[K].Add(V - Low);
		Data[K].Add(Tile * Side);
	};
	auto Distance = [&](const FIntPoint& C, int32 Side)
	{
		const float X = FMath::Max3(C.X * Tile - Cam.X, 0.0, Cam.X - (C.X + Side) * Tile), Y = FMath::Max3(C.Y * Tile - Cam.Y, 0.0, Cam.Y - (C.Y + Side) * Tile);
		return FMath::Sqrt(X * X + Y * Y);
	};
	const float Big = Tile * 2.f;
	const int32 X0 = FMath::FloorToInt32((Cam.X - Far) / Big), X1 = FMath::FloorToInt32((Cam.X + Far) / Big);
	const int32 Y0 = FMath::FloorToInt32((Cam.Y - Far) / Big), Y1 = FMath::FloorToInt32((Cam.Y + Far) / Big);
	for (int32 X = X0; X <= X1; ++X)
		for (int32 Y = Y0; Y <= Y1; ++Y)
		{
			const FIntPoint P(X * 2, Y * 2);
			const float Dp = Distance(P, 2);
			if (Dp > Far) continue;
			if (Dp > RingFrom[FirstBig] + Margin)
			{
				int32 K = Rings - 1;
				while (K > FirstBig && Dp < RingFrom[K] + Margin) --K;
				Add(K, P, 2);
				continue;
			}
			for (int32 i = 0; i < 4; ++i)
			{
				const FIntPoint C = P + FIntPoint(i & 1, i >> 1);
				const float Dc = Distance(C, 1);
				int32 K = FirstBig - 1;
				while (K > 0 && Dc < RingFrom[K] + Margin) --K;
				Add(K, C, 1);
			}
		}
	for (int32 K = 0; K < Rings; ++K)
	{
		Ring[K]->ClearInstances();
		if (At[K].IsEmpty()) continue;
		Ring[K]->AddInstances(At[K], false, true, false);
		Ring[K]->SetCustomData(0, At[K].Num() - 1, Data[K], false);
		Ring[K]->MarkRenderInstancesDirty();
	}
}

void AFieldGrass::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bOn || !Land.IsValid()) return;
	if (Quality() != BuiltQuality) BuildMeshes(Quality());
	const APlayerController* Pc = GetWorld()->GetFirstPlayerController();
	if (!Pc || !Pc->PlayerCameraManager) return;
	const FVector Cam = Pc->PlayerCameraManager->GetCameraLocation();
	Mat->SetVectorParameterValue(TEXT("Push"), FLinearColor(PushAt.X, PushAt.Y, PushAt.Z, PushRadius));
	Mat->SetScalarParameterValue(TEXT("Mown"), Mown);
	// high above the ground nothing of it is left to see
	const TOptional<float> G = Land->GetHeightAtLocation(FVector(Cam.X, Cam.Y, 0.f));
	const bool bSee = G.IsSet() && Cam.Z - FMath::Max(G.GetValue(), 0.f) < FarByQuality[BuiltQuality];
	for (UInstancedStaticMeshComponent* C : Ring) if (C->IsVisible() != bSee) C->SetVisibility(bSee);
	if (bSee && (bIncomplete || FVector::DistSquaredXY(Cam, BuiltAt) > FMath::Square(Margin * 0.8f))) Place(Cam);
}

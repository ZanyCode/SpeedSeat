#include "JeepCourse.h"
#include "JeepCourseBake.h"
#include "JeepCourseLook.h"
#include "JeepModel.h"
#include "JeepCourseShape.h"
#include "Async/Async.h"
#include "Async/ParallelFor.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "PhysicsEngine/BodySetup.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshResources.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

namespace
{
	typedef FJeepCourseShape FShape;
	constexpr float Cell = 0.75f;      // m between the points of the mesh
	constexpr float Coarse = 3.f;      // ... of the ground samples
	constexpr int32 TileCells = 52;
	// the visible surface
	constexpr float LookCell = 0.5f;
	constexpr int32 LookTile = 72;                       // cells, divisible by the coarsest step
	constexpr int32 LookTilesU = 9, LookTilesV = 5;
	constexpr int32 LookNu = LookTile * LookTilesU + 1, LookNv = LookTile * LookTilesV + 1;
	constexpr float LookU0 = -0.5f * (LookNu - 1) * LookCell, LookV0 = -0.5f * (LookNv - 1) * LookCell;
	// a strip along the track, fine enough for ruts; the tiles have a hole there
	constexpr int32 StripTile = 104, StripTiles = 24, StripRows = StripTile * StripTiles;      // rows of 0.25 m
	constexpr float StripHalf = 10.5f, StripFine = 3.f;                                     // 0.083 m across inside of StripFine, 0.125 m up to 8 m, 0.31 m at the edge
	constexpr int32 StripCols = 169;
	constexpr float LandCell = 2.5f;                     // of the landscape (Tools/make_island.py)

	// who and what comes to a race: figures and things of the village
	const TCHAR* const Guests[] = { TEXT("person_stand"), TEXT("person_stand_l"), TEXT("person_stand_r"), TEXT("person_stand_b"), TEXT("person_stand_b_l"), TEXT("person_stand_b_r"), TEXT("person_woman"), TEXT("person_woman_l"),
		TEXT("person_woman_r"), TEXT("person_talk"), TEXT("person_talk_b"), TEXT("person_talk_c"), TEXT("person_shopper"), TEXT("person_child"), TEXT("person_sit"), TEXT("person_sit_b"), TEXT("person_marshal"), TEXT("person_mech"),
		TEXT("person_walk"), TEXT("person_carry"), TEXT("person_porter"), TEXT("car"), TEXT("pickup"), TEXT("bin_barrel"), TEXT("cones"), TEXT("crate_stack"), TEXT("bench"), TEXT("trestles") };
	const TCHAR* const JeepParts[] = { TEXT("Body"), TEXT("Glass"), TEXT("Lamps"), TEXT("Axle"), TEXT("Wheel") };
	FString GuestPath(const TCHAR* N) { return FString::Printf(TEXT("/Game/Flight/Kit/Meshes/%s.%s"), N, N); }
	/** Where the guests park, north of the start and south of the kicker: no trees, no shrubs, the grass trodden down. */
	bool Paddock(float U, float V) { return (U > -78.f && U < -8.f && V < -62.6f && V > -84.f) || (U > 18.f && U < 76.f && V > 62.6f && V < 76.f); }

	FVector ToUe(float U, float V, float Z)
	{
		float N, E;
		FShape::ToWorld(U, V, N, E);
		return FVector(N, E, Z) * 100.f;
	}

	// a running game keeps the files it shows open: new versions are tried in a folder of their own (import_course.py)
	TAutoConsoleVariable<FString> CourseKit(TEXT("ssf.CourseKit"), TEXT("Course"), TEXT("Folder below /Game/Flight/Jeep with the materials and props of the jeep course"));

	TAutoConsoleVariable<int32> CourseLive(TEXT("ssf.CourseLive"), 0, TEXT("1: work the jeep course out when the game starts (seconds) instead of loading what bake_course.py has made"));
	constexpr double FrameShare = 0.0015;      // s for putting parts into the world, each frame

	/** Across the track, from the outside inwards. */
	float StripD(int32 C) { return C < 8 ? StripHalf - 0.3125f * C : C <= 48 ? 8.f - 0.125f * (C - 8) : C <= 120 ? StripFine - (C - 48) / 12.f : C <= 160 ? -StripFine - 0.125f * (C - 120) : -8.f - 0.3125f * (C - 160); }

	/** Metres to the middle of the track. */
	float Beside(float U, float V)
	{
		float S, D;
		FShape::Along(U, V, S, D);
		return FMath::Abs(D);
	}

	bool IsLow()
	{
		static const IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.FoliageQuality"));
		return C && C->GetInt() <= 0;
	}

	// the hill (MOUND in Tools/make_course_textures.py)
	constexpr float HillU = -75.4f, HillV = -32.4f, HillCell = 0.15f;
	constexpr int32 HillTile = 108, HillTiles = 4, HillN = HillTile * HillTiles + 1;      // cells of a tile, divisible by 12
	TArray<float> HillRelief;
	bool OnHill(float U, float V, float In = 0.f) { const float W = (HillN - 1) * HillCell - In; return U > HillU + In && V > HillV + In && U < HillU + W && V < HillV + W; }

	const TCHAR* const BoulderMesh = TEXT("/Game/Fab/Megascans/3D/Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_32_yibmaat/Medium/SM_yibmaat_tier_2/StaticMeshes/SM_yibmaat_tier_2.SM_yibmaat_tier_2");
	const TCHAR* const Boulder3Mesh = TEXT("/Game/Fab/Megascans/3D/Rock_Granite_qktcj/Medium/qktcj_tier_2/StaticMeshes/qktcj_tier_2.qktcj_tier_2");
	const TCHAR* const Boulder4Mesh = TEXT("/Game/Fab/Megascans/3D/Sharp_Rock_qlEdX/Medium/qlEdX_tier_2/StaticMeshes/qlEdX_tier_2.qlEdX_tier_2");
	const TCHAR* const Boulder2Mesh = TEXT("/Game/Fab/Megascans/3D/Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_25_yicrbes/Medium/SM_yicrbes_tier_2/StaticMeshes/SM_yicrbes_tier_2.SM_yicrbes_tier_2");
	const TCHAR* const TuftMesh = TEXT("/Game/Flight/Vegetation/Plants/SM_GC_TuftDry.SM_GC_TuftDry");
	const TCHAR* const TallMesh = TEXT("/Game/Flight/Vegetation/Plants/SM_GC_DriftDry.SM_GC_DriftDry");
}

FString AJeepCourse::KitPath(const TCHAR* Name) const { return FString::Printf(TEXT("/Game/Flight/Jeep/%s/%s.%s"), *KitName, Name, Name); }

TArray<FString> AJeepCourse::KitPaths() const
{
	TArray<FString> P = { BoulderMesh, Boulder2Mesh, Boulder3Mesh, Boulder4Mesh, TuftMesh, TallMesh };
	for (const TCHAR* N : { TEXT("M_JeepCourse"), TEXT("M_JeepStone"), TEXT("M_JeepStone_B"), TEXT("M_JeepStone_C"), TEXT("M_JeepStone_D"), TEXT("M_JeepRock"), TEXT("M_JeepRock_B"), TEXT("SM_Course_GateTop"), TEXT("SM_Course_Gravel_A"), TEXT("SM_Course_Gravel_B"), TEXT("SM_Course_Stones"), TEXT("SM_Course_Clods"), TEXT("SM_Course_Crumbs"), TEXT("SM_Course_Rubble"),
		TEXT("SM_Course_Gate"), TEXT("SM_Course_Arrow"), TEXT("SM_Course_Tyres_A"), TEXT("SM_Course_Tyres_B"), TEXT("SM_Course_Tyres_C"), TEXT("SM_Course_TyreWall"), TEXT("SM_Course_Fence"),
		TEXT("SM_Course_Banner_1"), TEXT("SM_Course_Banner_2"), TEXT("SM_Course_Banner_3"), TEXT("SM_Course_Banner_4"), TEXT("SM_Course_Banner_5"), TEXT("SM_Course_Banner_6"), TEXT("SM_Course_Banner_7"), TEXT("SM_Course_Banner_8"),
		TEXT("SM_Course_Cloth_1"), TEXT("SM_Course_Cloth_2"), TEXT("SM_Course_Cloth_3"), TEXT("SM_Course_Awning"), TEXT("SM_Course_Tape"), TEXT("SM_Course_Post"), TEXT("SM_Course_Flag_1"), TEXT("SM_Course_Flag_2") }) P.Add(KitPath(N));
	for (const TCHAR* N : Guests) P.Add(GuestPath(N));
	for (const TCHAR* N : JeepParts) P.Add(FString::Printf(TEXT("/Game/Flight/Jeep/Car/SM_Jeep_%s.SM_Jeep_%s"), N, N));
	return P;
}

void AJeepCourse::FillKit(bool bLoad)
{
	for (const FString& P : KitPaths())
	{
		UObject* O = bLoad ? StaticLoadObject(UObject::StaticClass(), nullptr, *P, nullptr, LOAD_NoWarn | LOAD_Quiet) : FSoftObjectPath(P).ResolveObject();
		if (O) Kit.Add(P, O);
		else UE_LOG(LogTemp, Warning, TEXT("JeepCourse: %s is missing"), *P);
	}
	// worked out here and now, so the relief of the hill comes from its file; the game has it in DA_CourseLook
	TArray<uint8> Bytes;
	if (FFileHelper::LoadFileToArray(Bytes, *(FPaths::ProjectDir() / TEXT("Tools/out/course/mound.f32")), FILEREAD_Silent) && Bytes.Num() == HillN * HillN * 4)
	{
		HillRelief.SetNumUninitialized(HillN * HillN);
		FMemory::Memcpy(HillRelief.GetData(), Bytes.GetData(), Bytes.Num());
	}
	else UE_LOG(LogTemp, Warning, TEXT("JeepCourse: Tools/out/course/mound.f32 is missing (Tools/make_course_textures.py mound), the hill stays plain"));
	if (Look3d) Look3d->Hill = HillRelief;
}

AJeepCourse::AJeepCourse()
{
	PrimaryActorTick.bCanEverTick = true;      // only until everything is there
	PrimaryActorTick.bStartWithTickEnabled = false;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
}

FVector AJeepCourse::StartUe(float ApproxHeight) { return ToUe(FShape::StartU, FShape::StartV, ApproxHeight * 0.01f); }

bool AJeepCourse::KeepsClear(const FVector& Ue, bool bTree)
{
	float U, V;
	FShape::FromWorld(Ue.X * 0.01f, Ue.Y * 0.01f, U, V);
	if (FMath::Abs(U) > FShape::HalfU || FMath::Abs(V) > FShape::HalfV) return false;
	// ... and nothing leafy comes through the banners of the fences (PlaceProps)
	float S, D;
	FShape::Along(U, V, S, D);
	const bool bStraight = FMath::Abs(U) < FShape::Straight;
	if (bStraight && ((D > 11.0f && D < 14.2f) || (V < 0.f && D < -11.8f && D > -14.4f))) return true;
	if (!bTree && FMath::Abs(FMath::Abs(FJeepCourseLook::Trail(U, V)) - 0.78f) < 0.45f) return true;
	if (Paddock(U, V)) return true;
	return bTree ? FShape::Inside(U, V) > 0.f : FShape::At(U, V).Cover > 0.25f;     // the grass grows into the ragged edge
}

float AJeepCourse::HillAt(float U, float V)
{
	if (HillRelief.Num() != HillN * HillN || !OnHill(U, V)) return 0.f;
	const float X = FMath::Clamp((U - HillU) / HillCell, 0.f, HillN - 1.001f), Y = FMath::Clamp((V - HillV) / HillCell, 0.f, HillN - 1.001f);
	const int32 I = int32(X), J = int32(Y);
	const float* G = &HillRelief[J * HillN + I];
	return FMath::Lerp(FMath::Lerp(G[0], G[1], X - I), FMath::Lerp(G[HillN], G[HillN + 1], X - I), Y - J);
}

float AJeepCourse::SeenAbove(const FVector& Ue)
{
	float U, V, S, D, Packed;
	FShape::FromWorld(Ue.X * 0.01f, Ue.Y * 0.01f, U, V);
	if (FMath::Abs(U) > FShape::HalfU || FMath::Abs(V) > FShape::HalfV) return 0.f;
	FShape::Along(U, V, S, D);
	return 100.f * (FJeepCourseLook::Ruts().At(S, D, Packed) + FJeepCourseLook::Relief(U, V, FShape::At(U, V)) + HillAt(U, V));
}

bool AJeepCourse::TraceLandscape(const FVector& Ue, float& HeightM) const
{
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(JeepCourse), false, this);
	TArray<FHitResult> Hits;
	GetWorld()->LineTraceMultiByObjectType(Hits, FVector(Ue.X, Ue.Y, 60000), FVector(Ue.X, Ue.Y, -5000), FCollisionObjectQueryParams(ECC_WorldStatic), Params);
	for (const FHitResult& H : Hits)
	{
		if (H.GetComponent() && H.GetComponent()->GetClass()->GetName().Contains(TEXT("Landscape"))) { HeightM = float(H.ImpactPoint.Z) * 0.01f; return true; }
	}
	return false;
}

bool AJeepCourse::SampleGround(double Until)
{
	if (NextGround == 0)
	{
		GroundU = FMath::CeilToInt32(2.f * FShape::HalfU / Coarse) + 1;
		GroundV = FMath::CeilToInt32(2.f * FShape::HalfV / Coarse) + 1;
		Ground.SetNumZeroed(GroundU * GroundV);
		LastHeight = 25.f;
	}
	while (NextGround < Ground.Num())
	{
		TraceLandscape(ToUe(-FShape::HalfU + (NextGround % GroundU) * Coarse, -FShape::HalfV + (NextGround / GroundU) * Coarse, 0.f), LastHeight);
		Ground[NextGround++] = LastHeight;
		if (NextGround % 16 == 0 && FPlatformTime::Seconds() > Until) break;
	}
	return NextGround >= Ground.Num();
}

bool AJeepCourse::SampleLand(double Until)
{
	if (NextLand == 0)
	{
		// the landscape at its own points, so that the thin edge neither floats nor sinks
		LandI = FMath::FloorToInt32((FShape::North + LookV0) / LandCell) - 1;
		LandJ = FMath::FloorToInt32((FShape::East + LookU0) / LandCell) - 1;
		LandNx = FMath::CeilToInt32(-2.f * LookV0 / LandCell) + 4;
		LandNy = FMath::CeilToInt32(-2.f * LookU0 / LandCell) + 4;
		Land.SetNumZeroed(LandNx * LandNy);
		LastHeight = 25.f;
	}
	while (NextLand < Land.Num())
	{
		TraceLandscape(FVector(LandI + NextLand % LandNx, LandJ + NextLand / LandNx, 0) * LandCell * 100.f, LastHeight);
		Land[NextLand++] = LastHeight;
		if (NextLand % 16 == 0 && FPlatformTime::Seconds() > Until) break;
	}
	return NextLand >= Land.Num();
}

float AJeepCourse::GroundAt(float U, float V) const
{
	const float X = FMath::Clamp((U + FShape::HalfU) / Coarse, 0.f, GroundU - 1.001f), Y = FMath::Clamp((V + FShape::HalfV) / Coarse, 0.f, GroundV - 1.001f);
	const int32 I = int32(X), J = int32(Y);
	auto G = [this](int32 A, int32 B) { return Ground[B * GroundU + A]; };
	return FMath::Lerp(FMath::Lerp(G(I, J), G(I + 1, J), X - I), FMath::Lerp(G(I, J + 1), G(I + 1, J + 1), X - I), Y - J);
}


float AJeepCourse::LandAt(float U, float V) const
{
	float N, E;
	FShape::ToWorld(U, V, N, E);
	const float X = FMath::Clamp(N / LandCell - LandI, 0.f, LandNx - 1.001f), Y = FMath::Clamp(E / LandCell - LandJ, 0.f, LandNy - 1.001f);
	const int32 I = int32(X), J = int32(Y);
	auto G = [this](int32 A, int32 B) { return Land[B * LandNx + A]; };
	return FMath::Lerp(FMath::Lerp(G(I, J), G(I + 1, J), X - I), FMath::Lerp(G(I, J + 1), G(I + 1, J + 1), X - I), Y - J);
}

float AJeepCourse::LookAt(float U, float V) const
{
	const float X = FMath::Clamp((U - LookU0) / LookCell, 0.f, LookNu - 1.001f), Y = FMath::Clamp((V - LookV0) / LookCell, 0.f, LookNv - 1.001f);
	const int32 I = int32(X), J = int32(Y);
	auto G = [this](int32 A, int32 B) { return Look[B * LookNu + A]; };
	return FMath::Lerp(FMath::Lerp(G(I, J), G(I + 1, J), X - I), FMath::Lerp(G(I, J + 1), G(I + 1, J + 1), X - I), Y - J);
}

FVector AJeepCourse::LookNormal(float U, float V) const
{
	constexpr float E = 0.5f;
	const float Du = (LookAt(U + E, V) - LookAt(U - E, V)) / (2.f * E), Dv = (LookAt(U, V + E) - LookAt(U, V - E)) / (2.f * E);
	return FVector(Dv, -Du, 1.f).GetSafeNormal();     // north = -V, east = +U
}

void AJeepCourse::SampleLook()
{
	Look.SetNumUninitialized(LookNu * LookNv);
	ParallelFor(LookNv, [this](int32 J)
	{
		for (int32 I = 0; I < LookNu; ++I)
		{
			const float U = LookU0 + I * LookCell, V = LookV0 + J * LookCell;
			Look[J * LookNu + I] = FJeepCourseLook::Surface(U, V, GroundAt(U, V), LandAt(U, V));
		}
	});
}

void AJeepCourse::BuildLookTile(int32 I0, int32 J0, UMaterialInterface* Mat)
{
	const float Um = LookU0 + (I0 + LookTile / 2) * LookCell, Vm = LookV0 + (J0 + LookTile / 2) * LookCell;
	const FVector Origin = ToUe(Um, Vm, LookAt(Um, Vm));
	auto Shown = [this, I0, J0](int32 I, int32 J)
	{
		const float U = LookU0 + (I0 + I) * LookCell, V = LookV0 + (J0 + J) * LookCell;
		return Look[(J0 + J) * LookNu + I0 + I] > LandAt(U, V) - 0.24f;
	};
	constexpr int32 Steps[] = { 1, 2, 4, 8 };
	// up to 50, 110 and 250 m
	constexpr float Sizes[] = { 1.f, 0.90f, 0.40f, 0.18f };
	TArray<FMeshDescription> Desc;
	Desc.SetNum(UE_ARRAY_COUNT(Steps));
	for (int32 L = 0; L < UE_ARRAY_COUNT(Steps); ++L)
	{
		const int32 Step = Steps[L], N = LookTile / Step + 1;
		FMeshDescription& M = Desc[L];
		FStaticMeshAttributes At(M);
		At.Register();
		TVertexAttributesRef<FVector3f> Pos = At.GetVertexPositions();
		TVertexInstanceAttributesRef<FVector3f> Nrm = At.GetVertexInstanceNormals(), Tan = At.GetVertexInstanceTangents();
		TVertexInstanceAttributesRef<float> Sign = At.GetVertexInstanceBinormalSigns();
		TVertexInstanceAttributesRef<FVector2f> Uv = At.GetVertexInstanceUVs();
		TVertexInstanceAttributesRef<FVector4f> Col = At.GetVertexInstanceColors();
		const FPolygonGroupID Group = M.CreatePolygonGroup();
		At.GetPolygonGroupMaterialSlotNames()[Group] = TEXT("Earth");
		TArray<FVertexInstanceID> Id, Low;
		Id.SetNum(N * N);
		Low.Init(FVertexInstanceID(INDEX_NONE), N * N);
		auto Add = [&](int32 A, int32 B, float Down)
		{
			const float U = LookU0 + (I0 + A * Step) * LookCell, V = LookV0 + (J0 + B * Step) * LookCell;
			const FVertexID P = M.CreateVertex();
			// under the edge of the strip
			const float Dive = 0.30f * (1.f - FMath::SmoothStep(StripHalf - 1.5f, StripHalf - 0.6f, Beside(U, V)));
			Pos[P] = FVector3f(ToUe(U, V, Look[(J0 + B * Step) * LookNu + I0 + A * Step] - Down - Dive) - Origin);
			const FVertexInstanceID W = M.CreateVertexInstance(P);
			Nrm[W] = FVector3f(LookNormal(U, V));       // from the shape: the same on both sides of a tile's border and in all levels
			Tan[W] = FVector3f(0, 1, 0);
			Sign[W] = 1.f;
			Uv.Set(W, 0, FVector2f(U, V));
			float Less = 0.f;
			for (const float Far : { 1.f, 2.5f }) Less = FMath::Max(Less, (0.25f * (LookAt(U - Far, V) + LookAt(U + Far, V) + LookAt(U, V - Far) + LookAt(U, V + Far)) - LookAt(U, V)) / Far);
			Col[W] = FVector4f(1.f - FMath::Clamp(3.5f * Less, 0.f, 0.55f), 1, 1, 1);
			return W;
		};
		for (int32 B = 0; B < N; ++B) for (int32 A = 0; A < N; ++A) Id[B * N + A] = Add(A, B, 0.f);
		auto Tri = [&](FVertexInstanceID A, FVertexInstanceID B, FVertexInstanceID C) { M.CreateTriangle(Group, { A, B, C }); };
		auto Under = [&](int32 A, int32 B) { FVertexInstanceID& W = Low[B * N + A]; if (W == INDEX_NONE) W = Add(A, B, 0.12f * Step); return W; };
		// a skirt round the tile hides the gaps between different levels
		auto Skirt = [&](int32 A0, int32 B0, int32 A1, int32 B1)
		{
			const FVertexInstanceID P = Id[B0 * N + A0], Q = Id[B1 * N + A1], Pl = Under(A0, B0), Ql = Under(A1, B1);
			Tri(P, Q, Pl);
			Tri(Q, Ql, Pl);
		};
		for (int32 B = 0; B < N - 1; ++B)
		{
			for (int32 A = 0; A < N - 1; ++A)
			{
				bool bSeen = false;
				for (int32 Y = 0; Y <= Step && !bSeen; ++Y) for (int32 X = 0; X <= Step && !bSeen; ++X) bSeen = Shown(A * Step + X, B * Step + Y);
				if (!bSeen) continue;
				auto Covered = [&](int32 X, int32 Y) { return Beside(LookU0 + (I0 + X * Step) * LookCell, LookV0 + (J0 + Y * Step) * LookCell) < StripHalf - 1.8f; };
				auto Hill = [&](int32 X, int32 Y) { return OnHill(LookU0 + (I0 + X * Step) * LookCell, LookV0 + (J0 + Y * Step) * LookCell, 0.5f); };
				if (Hill(A, B) && Hill(A + 1, B + 1)) continue;
				if (Covered(A, B) && Covered(A + 1, B) && Covered(A, B + 1) && Covered(A + 1, B + 1)) continue;
				const FVertexInstanceID P = Id[B * N + A], Q = Id[B * N + A + 1], R = Id[(B + 1) * N + A], T = Id[(B + 1) * N + A + 1];
				Tri(P, R, Q);
				Tri(Q, R, T);
				if (B == 0) Skirt(A, 0, A + 1, 0);
				if (B == N - 2) Skirt(A + 1, N - 1, A, N - 1);
				if (A == 0) Skirt(0, B + 1, 0, B);
				if (A == N - 2) Skirt(N - 1, B, N - 1, B + 1);
			}
		}
		if (M.Triangles().Num() == 0) return;
	}
	AddPiece(Desc, Sizes, Origin, Mat, false, false);
}

void AJeepCourse::BuildHill(UMaterialInterface* Mat)
{
	auto Base = [this](float U, float V) { return FJeepCourseLook::Surface(U, V, GroundAt(U, V), LandAt(U, V)); };
	// heights and normals of the plain shape; everything finer than that is in T_Course_Mound_N, for all levels alike
	TArray<float> H;
	H.SetNumUninitialized(HillN * HillN);
	ParallelFor(HillN, [&](int32 J) { for (int32 I = 0; I < HillN; ++I) H[J * HillN + I] = Base(HillU + I * HillCell, HillV + J * HillCell); });
	constexpr int32 Steps[] = { 1, 3, 6, 12 };
	constexpr float Sizes[] = { 2.f, 0.40f, 0.12f, 0.05f };      // up to 40, 130 and 320 m
	for (int32 T = 0; T < HillTiles * HillTiles; ++T)
	{
		const int32 I0 = (T % HillTiles) * HillTile, J0 = (T / HillTiles) * HillTile, Mi = I0 + HillTile / 2, Mj = J0 + HillTile / 2;
		const FVector Origin = ToUe(HillU + Mi * HillCell, HillV + Mj * HillCell, H[Mj * HillN + Mi]);
		TArray<FMeshDescription> Desc;
		Desc.SetNum(UE_ARRAY_COUNT(Steps));
		bool bAny = true;
		for (int32 L = 0; L < UE_ARRAY_COUNT(Steps) && bAny; ++L)
		{
			const int32 Step = Steps[L], N = HillTile / Step + 1;
			FMeshDescription& M = Desc[L];
			FStaticMeshAttributes At(M);
			At.Register();
			TVertexAttributesRef<FVector3f> Pos = At.GetVertexPositions();
			TVertexInstanceAttributesRef<FVector3f> Nrm = At.GetVertexInstanceNormals(), Tan = At.GetVertexInstanceTangents();
			TVertexInstanceAttributesRef<float> Sign = At.GetVertexInstanceBinormalSigns();
			TVertexInstanceAttributesRef<FVector2f> Uv = At.GetVertexInstanceUVs();
			TVertexInstanceAttributesRef<FVector4f> Col = At.GetVertexInstanceColors();
			const FPolygonGroupID Group = M.CreatePolygonGroup();
			At.GetPolygonGroupMaterialSlotNames()[Group] = TEXT("Earth");
			auto Add = [&](int32 A, int32 B, float Down)
			{
				const int32 I = I0 + A * Step, J = J0 + B * Step;
				const float U = HillU + I * HillCell, V = HillV + J * HillCell;
				// coarser levels take the mean of what they leave out
				float Up = 0.f;
				for (int32 Y = -1; Y <= 1; ++Y) for (int32 X = -1; X <= 1; ++X) Up += HillAt(U + X * (Step - 1) * HillCell / 3.f, V + Y * (Step - 1) * HillCell / 3.f) / 9.f;
				const FVertexID P = M.CreateVertex();
				const float Dive = 0.30f * (1.f - FMath::SmoothStep(StripHalf - 1.5f, StripHalf - 0.6f, Beside(U, V))) + (OnHill(U, V, 0.4f) ? 0.f : 0.05f);
				Pos[P] = FVector3f(ToUe(U, V, H[J * HillN + I] + Up - Down - Dive) - Origin);
				const FVertexInstanceID W = M.CreateVertexInstance(P);
				Nrm[W] = FVector3f(LookNormal(U, V));
				Tan[W] = FVector3f(0, 1, 0);
				Sign[W] = 1.f;
				Uv.Set(W, 0, FVector2f(U, V));
				Col[W] = FVector4f(1, 1, 1, 1);
				return W;
			};
			TArray<FVertexInstanceID> Id, Low;
			Id.Reserve(N * N);
			Low.Init(FVertexInstanceID(INDEX_NONE), N * N);
			for (int32 B = 0; B < N; ++B) for (int32 A = 0; A < N; ++A) Id.Add(Add(A, B, 0.f));
			auto Tri = [&](FVertexInstanceID A, FVertexInstanceID B, FVertexInstanceID X) { M.CreateTriangle(Group, { A, B, X }); };
			auto Under = [&](int32 A, int32 B) { FVertexInstanceID& W = Low[B * N + A]; if (W == INDEX_NONE) W = Add(A, B, 0.10f + 0.03f * Step); return W; };
			auto Skirt = [&](int32 A0, int32 B0, int32 A1, int32 B1)
			{
				const FVertexInstanceID P = Id[B0 * N + A0], Q = Id[B1 * N + A1], Pl = Under(A0, B0), Ql = Under(A1, B1);
				Tri(P, Q, Pl);
				Tri(Q, Ql, Pl);
			};
			for (int32 B = 0; B < N - 1; ++B)
			{
				for (int32 A = 0; A < N - 1; ++A)
				{
					// what lies below the landscape is left out
					bool bSeen = false;
					for (int32 Y = 0; Y <= Step && !bSeen; ++Y) for (int32 X = 0; X <= Step && !bSeen; ++X)
					{
						const int32 I = I0 + A * Step + X, J = J0 + B * Step + Y;
						bSeen = H[J * HillN + I] > LandAt(HillU + I * HillCell, HillV + J * HillCell) - 0.24f;
					}
					if (!bSeen) continue;
					const FVertexInstanceID P = Id[B * N + A], Q = Id[B * N + A + 1], R = Id[(B + 1) * N + A], X = Id[(B + 1) * N + A + 1];
					Tri(P, R, Q);
					Tri(Q, R, X);
					if (B == 0) Skirt(A, 0, A + 1, 0);
					if (B == N - 2) Skirt(A + 1, N - 1, A, N - 1);
					if (A == 0) Skirt(0, B + 1, 0, B);
					if (A == N - 2) Skirt(N - 1, B, N - 1, B + 1);
				}
			}
			bAny = M.Triangles().Num() > 0;
		}
		if (bAny) AddPiece(Desc, Sizes, Origin, Mat, false, true);      // (Niedrig starts at the second level)
	}
}

void AJeepCourse::AddPiece(TArray<FMeshDescription>& Desc, const float* Sizes, const FVector& Origin, UMaterialInterface* Mat, bool bDrive, bool bFine, float Reach)
{
	FRaw& R = Raw.AddDefaulted_GetRef();
	if (Sizes) R.Sizes.Append(Sizes, Desc.Num());
	R.Desc = MoveTemp(Desc);
	R.At = Origin;
	R.Mat = Mat;
	R.bDrive = bDrive;
	R.bFine = bFine;
	R.Reach = Reach;
}

void AJeepCourse::MakePiece(UJeepCourseBake* To, FRaw& R)
{
	TArray<FMeshDescription>& Desc = R.Desc;
	const float* Sizes = R.Sizes.Num() ? R.Sizes.GetData() : nullptr;
	UMaterialInterface* Mat = R.Mat;
	const bool bDrive = R.bDrive;
	UStaticMesh* Mesh = NewObject<UStaticMesh>(To, *FString::Printf(TEXT("Ground_%d"), To->Pieces.Num()));
	FStaticMaterial Slot(Mat, TEXT("Earth"));
#if WITH_EDITORONLY_DATA
	Slot.ImportedMaterialSlotName = TEXT("Earth");      // (the packaged game does not have it)
#endif
	Mesh->GetStaticMaterials().Add(Slot);
	Mesh->NeverStream = true;
	Mesh->CreateBodySetup();
	UBodySetup* Body = Mesh->GetBodySetup();
	if (bDrive) Body->CollisionTraceFlag = CTF_UseComplexAsSimple;
	else Body->bNeverNeedsCookedCollisionData = true;
#if WITH_EDITOR
	if (bToFiles)
	{
		Mesh->bGenerateMeshDistanceField = false;
		Mesh->SetAutoComputeLODScreenSize(false);
		Mesh->SetNumSourceModels(Desc.Num());
		for (int32 L = 0; L < Desc.Num(); ++L)
		{
			FStaticMeshSourceModel& M = Mesh->GetSourceModel(L);
			M.BuildSettings.bRecomputeNormals = M.BuildSettings.bRecomputeTangents = false;
			M.BuildSettings.bRemoveDegenerates = M.BuildSettings.bGenerateLightmapUVs = false;
			M.ScreenSize.Default = Sizes ? Sizes[L] : 1.f;
			Mesh->CreateMeshDescription(L, MoveTemp(Desc[L]));
			Mesh->CommitMeshDescription(L);
		}
		Mesh->Build(true);
	}
	else
#endif
	{
		UStaticMesh::FBuildMeshDescriptionsParams P;
		P.bMarkPackageDirty = false;
		P.bCommitMeshDescription = false;
		P.bFastBuild = true;
		P.bAllowCpuAccess = bDrive;       // the collision is made from it
		TArray<const FMeshDescription*> Of;
		for (const FMeshDescription& M : Desc) Of.Add(&M);
		if (!Mesh->BuildFromMeshDescriptions(Of, P)) return;
		if (Sizes && Mesh->GetRenderData()) for (int32 L = 0; L < Desc.Num(); ++L) Mesh->GetRenderData()->ScreenSize[L].Default = Sizes[L];
		if (bDrive) Body->CreatePhysicsMeshes();
	}
	if (!Mesh->GetRenderData()) return;
	FJeepCoursePiece& Q = To->Pieces.AddDefaulted_GetRef();
	Q.Mesh = Mesh;
	Q.At = R.At;
	Q.bFine = R.bFine;
	Q.Reach = R.Reach;
}

void AJeepCourse::ShowLook(const FJeepCoursePiece& P)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetStaticMesh(P.Mesh);
	C->SetupAttachment(Root);
	C->SetWorldLocation(P.At);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->bAffectDistanceFieldLighting = false;
	if (P.Reach > 0.f)
	{
		C->SetCastShadow(false);
		C->SetCullDistance(P.Reach * (bLow ? 60.f : 100.f));
	}
	if (P.bFine && bLow)
	{
		C->bOverrideMinLOD = true;
		C->MinLOD = 1;
	}
	C->RegisterComponent();
	Props.Add(C);
}

void AJeepCourse::ShowDrive(const FJeepCoursePiece& P)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetStaticMesh(P.Mesh);
	C->SetupAttachment(Root);
	C->ComponentTags.Add(TEXT("Runway"));     // ground for every vehicle, not an obstacle
	C->ComponentTags.Add(TEXT("JeepCourse"));
	C->SetWorldLocation(P.At);
	C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	C->SetCollisionObjectType(ECC_WorldStatic);
	C->SetCollisionResponseToAllChannels(ECR_Ignore);   // found by the vehicles' object traces; the plants' traces look for the landscape
	C->SetVisibility(false);           // the wheels' ground; the eye gets ShowLook
	C->SetCastShadow(false);
	C->bAffectDistanceFieldLighting = false;
	C->RegisterComponent();
	Tiles.Add(C);
}

void AJeepCourse::ShowSwarm(const FJeepCourseSwarm& S)
{
	if (!S.Mesh || S.For == (bLow ? 2 : 1)) return;
	UHierarchicalInstancedStaticMeshComponent* C = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
	C->SetStaticMesh(S.Mesh);
	if (S.Material) C->SetMaterial(0, S.Material);
	// far from what throws them the shadows of cloth read as holes in the ground, and turn the grass below it black; those of the gate's beams as cables
	const FString Name = S.Mesh->GetName();
	if (Name.Contains(TEXT("Flag")) || Name.Contains(TEXT("Banner")) || Name.Contains(TEXT("GateTop")) || Name.Contains(TEXT("Tape")) || Name.Contains(TEXT("Fence")) || !S.bShadow) C->SetCastShadow(false);
	C->SetupAttachment(Root);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCullDistances(int32(S.Reach * 65.f), int32(S.Reach * 100.f));
	C->bAffectDynamicIndirectLighting = false;
	C->bAffectDistanceFieldLighting = false;
	C->RegisterComponent();
	const bool bColours = S.Colours.Num() == S.At.Num() * 9;
	if (bColours) C->SetNumCustomDataFloats(9);
	C->AddInstances(S.At, false, true);
	for (int32 I = 0; bColours && I < S.At.Num(); ++I) C->SetCustomData(I, MakeArrayView(&S.Colours[I * 9], 9), I == S.At.Num() - 1);
	Props.Add(C);
}

void AJeepCourse::BuildStrip(UMaterialInterface* Mat)
{
	// the whole strip once, so that all chunks and levels agree
	TArray<FVector3f> At, Nrm;
	TArray<float> Rut;
	TArray<FVector4f> Tint;      // occlusion, 1 - loose, 1 - broken face (white = nothing special, as in a mesh without colours)
	const FVector Base = ToUe(0, 0, GroundAt(0, 0));
	At.SetNumUninitialized(StripRows * StripCols);
	Nrm.SetNumUninitialized(StripRows * StripCols);
	Rut.SetNumUninitialized(StripRows * StripCols);
	Tint.SetNumUninitialized(StripRows * StripCols);
	TArray<FVector2f> Place;
	Place.SetNumUninitialized(StripRows * StripCols);
	FJeepCourseLook::Ruts();
	ParallelFor(StripRows, [&](int32 I)
	{
		const float S = I * FShape::Length / StripRows;
		float Uc, Vc, Du, Dv, Packed;
		FShape::Centre(S, Uc, Vc, Du, Dv);
		for (int32 C = 0; C < StripCols; ++C)
		{
			const float D = StripD(C), U = Uc + Dv * D, V = Vc - Du * D;
			const int32 K = I * StripCols + C;
			Place[K] = FVector2f(U, V);
			At[K] = FVector3f(ToUe(U, V, FJeepCourseLook::Surface(U, V, GroundAt(U, V), LandAt(U, V))) - Base);
			// the mean over the cell: torn edges are finer than the mesh, single samples of them would be teeth
			float Mean = 0.f;
			const float Wd = FMath::Abs(D) < StripFine ? 0.028f : 0.042f, Ws = FShape::Length / StripRows / 3.f;
			for (int32 X = -1; X <= 1; ++X) for (int32 Y = -1; Y <= 1; ++Y) Mean += FJeepCourseLook::Ruts().At(S + X * Ws, D + Y * Wd, Packed) / 9.f;
			if (FMath::Abs(D) < 7.2f) Mean += FJeepCourseLook::Joins(U, V, Packed) * (1.f - FMath::SmoothStep(5.8f, 7.2f, FMath::Abs(D)));
			float Loose, Cut;
			FJeepCourseLook::Crust(S, D, Loose, Cut);
			Tint[K] = FVector4f(1.f, 1.f - Loose, 1.f - Cut, 1.f);
			Rut[K] = 100.f * (Mean - 0.15f * FMath::SmoothStep(StripHalf - 0.5f, StripHalf, FMath::Abs(D)));
		}
	});
	ParallelFor(StripRows, [&](int32 I)
	{
		const int32 A = (I + StripRows - 1) % StripRows, B = (I + 1) % StripRows;
		for (int32 C = 0; C < StripCols; ++C)
		{
			// without the ruts: those are in the maps, finer than the mesh
			const FVector3f Along = At[B * StripCols + C] - At[A * StripCols + C];
			const FVector3f In = At[I * StripCols + FMath::Min(C + 1, StripCols - 1)] - At[I * StripCols + FMath::Max(C - 1, 0)];
			FVector3f N = FVector3f::CrossProduct(Along, In).GetSafeNormal();
			Nrm[I * StripCols + C] = N.Z < 0.f ? -N : N;
			// how much higher the ground lies all round, half a metre and a metre away: that much less sky
			float Less = 0.f;
			for (const int32 Far : { 3, 6 })
			{
				const int32 Fa = (I + StripRows - Far) % StripRows, Fb = (I + Far) % StripRows, Ca = FMath::Max(C - Far, 0), Cb = FMath::Min(C + Far, StripCols - 1);
				if (Cb - Ca < 2 * Far) continue;
				const float Mean = 0.25f * (At[Fa * StripCols + C].Z + At[Fb * StripCols + C].Z + At[I * StripCols + Ca].Z + At[I * StripCols + Cb].Z);
				Less = FMath::Max(Less, (Mean - At[I * StripCols + C].Z) / (Far * 5.5f));
			}
			Tint[I * StripCols + C].X = 1.f - FMath::Clamp(1.6f * Less, 0.f, 0.60f);
		}
	});
	// Niedrig does without the finest level: 17 500 triangles for each 26 m instead of 34 900
	const int32 First = bLow && !bToFiles ? 1 : 0;
	constexpr int32 Steps[] = { 1, 1, 2, 8 }, Across[] = { 1, 2, 4, 8 };
	constexpr float Sizes[] = { 2.f, 1.4f, 0.75f, 0.24f };      // up to 30, 55 and 170 m
	for (int32 T = 0; T < StripTiles; ++T)
	{
		const FVector3f Mid = At[(T * StripTile + StripTile / 2) * StripCols + StripCols / 2];
		TArray<FMeshDescription> Desc;
		for (int32 L = First; L < UE_ARRAY_COUNT(Steps); ++L)
		{
			const int32 Step = Steps[L], Wide = Across[L], Na = StripTile / Step + 1, Nc = (StripCols - 1) / Wide + 1;
			FMeshDescription& M = Desc.AddDefaulted_GetRef();
			FStaticMeshAttributes Att(M);
			Att.Register();
			TVertexAttributesRef<FVector3f> Pos = Att.GetVertexPositions();
			TVertexInstanceAttributesRef<FVector3f> Nr = Att.GetVertexInstanceNormals(), Tan = Att.GetVertexInstanceTangents();
			TVertexInstanceAttributesRef<float> Sign = Att.GetVertexInstanceBinormalSigns();
			TVertexInstanceAttributesRef<FVector2f> Uv = Att.GetVertexInstanceUVs();
			TVertexInstanceAttributesRef<FVector4f> Col = Att.GetVertexInstanceColors();
			const FPolygonGroupID Group = M.CreatePolygonGroup();
			Att.GetPolygonGroupMaterialSlotNames()[Group] = TEXT("Earth");
			auto Add = [&](int32 A, int32 C, float Down)
			{
				const int32 K = ((T * StripTile + A * Step) % StripRows) * StripCols + C * Wide;
				const FVertexID P = M.CreateVertex();
				// coarser levels: the mean of what they leave out, so that a rut gets shallower with the distance and never jumps
				float Deep = 0.f;
				int32 N = 0;
				for (int32 X = FMath::Max(C * Wide - Wide / 2, 0); X <= FMath::Min(C * Wide + Wide / 2, StripCols - 1); ++X, ++N) Deep += Rut[K - C * Wide + X];
				Pos[P] = At[K] - Mid + FVector3f(0, 0, Deep / N - Down);
				const FVertexInstanceID W = M.CreateVertexInstance(P);
				Nr[W] = Nrm[K];
				Tan[W] = FVector3f(0, 1, 0);
				Sign[W] = 1.f;
				Uv.Set(W, 0, Place[K]);
				Col[W] = Tint[K];
				return W;
			};
			TArray<FVertexInstanceID> Id;
			Id.Reserve(Na * Nc);
			for (int32 A = 0; A < Na; ++A) for (int32 C = 0; C < Nc; ++C) Id.Add(Add(A, C, 0.f));
			for (int32 A = 0; A < Na - 1; ++A)
			{
				for (int32 C = 0; C < Nc - 1; ++C)
				{
					// outside to inside is to the right of the way: the same order as in BuildLookTile
					const FVertexInstanceID P = Id[A * Nc + C], Q = Id[(A + 1) * Nc + C], R = Id[A * Nc + C + 1], X = Id[(A + 1) * Nc + C + 1];
					M.CreateTriangle(Group, { P, R, Q });
					M.CreateTriangle(Group, { Q, R, X });
				}
			}
			// skirts at both ends, where the next piece may show another level
			for (int32 End = 0; End < 2; ++End)
			{
				const int32 A = End ? Na - 1 : 0;
				FVertexInstanceID Last;
				for (int32 C = 0; C < Nc; ++C)
				{
					const FVertexInstanceID Now = Add(A, C, 6.f * Wide);
					if (C > 0)
					{
						const FVertexInstanceID P = Id[A * Nc + C - 1], Q = Id[A * Nc + C];
						if (End) { M.CreateTriangle(Group, { P, Q, Last }); M.CreateTriangle(Group, { Q, Now, Last }); }
						else { M.CreateTriangle(Group, { P, Last, Q }); M.CreateTriangle(Group, { Q, Last, Now }); }
					}
					Last = Now;
				}
			}
		}
		AddPiece(Desc, Sizes + First, Base + FVector(Mid), Mat, false, First == 0);
	}
}

void AJeepCourse::BuildTile(int32 U0, int32 V0, int32 Nu, int32 Nv)
{
	TArray<FMeshDescription> Desc;
	FMeshDescription& M = Desc.AddDefaulted_GetRef();
	FStaticMeshAttributes At(M);
	At.Register();
	TVertexAttributesRef<FVector3f> Pos = At.GetVertexPositions();
	TVertexInstanceAttributesRef<FVector3f> Nrm = At.GetVertexInstanceNormals(), Tan = At.GetVertexInstanceTangents();
	const FPolygonGroupID Group = M.CreatePolygonGroup();
	At.GetPolygonGroupMaterialSlotNames()[Group] = TEXT("Earth");
	TArray<FVertexInstanceID> Id;
	TArray<bool> Seen;
	const FVector Origin = ToUe(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell, GroundAt(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell));
	bool bAny = false;
	for (int32 J = 0; J <= Nv; ++J)
	{
		for (int32 I = 0; I <= Nu; ++I)
		{
			const float U = -FShape::HalfU + (U0 + I) * Cell, V = -FShape::HalfV + (V0 + J) * Cell;
			const float H = FShape::At(U, V).Height;
			const FVertexID P = M.CreateVertex();
			Pos[P] = FVector3f(ToUe(U, V, GroundAt(U, V) + H) - Origin);
			Id.Add(M.CreateVertexInstance(P));
			Nrm[Id.Last()] = FVector3f(0, 0, 1);
			Tan[Id.Last()] = FVector3f(0, 1, 0);
			const bool bUp = H > -0.33f;
			Seen.Add(bUp);
			bAny |= bUp;
		}
	}
	if (!bAny) return;
	for (int32 J = 0; J < Nv; ++J)
	{
		for (int32 I = 0; I < Nu; ++I)
		{
			const int32 A = J * (Nu + 1) + I, B = A + 1, C = A + Nu + 1, D = C + 1;
			if (!Seen[A] && !Seen[B] && !Seen[C] && !Seen[D]) continue;   // all of it is under the grass
			// U = east (+Y), V = south (-X): this order faces up in Unreal
			M.CreateTriangle(Group, { Id[A], Id[C], Id[B] });
			M.CreateTriangle(Group, { Id[B], Id[C], Id[D] });
		}
	}
	if (M.Triangles().Num()) AddPiece(Desc, nullptr, Origin, nullptr, true, false);
}

void AJeepCourse::PlaceProps()
{
	// one instanced mesh for each kind: the whole venue is a dozen draw calls
	enum { Gate, GateTop, Arrow, TyresA, TyresB, TyresC, Wall, Fence, Banner1, Banner2, Banner3, Banner4, Banner5, Banner6, Banner7, Banner8, Post, Flag1, Flag2, Cloth1, Cloth2, Cloth3, Awning, Tape, Kinds };
	static const TCHAR* Names[Kinds] = { TEXT("Gate"), TEXT("GateTop"), TEXT("Arrow"), TEXT("Tyres_A"), TEXT("Tyres_B"), TEXT("Tyres_C"), TEXT("TyreWall"), TEXT("Fence"),
		TEXT("Banner_1"), TEXT("Banner_2"), TEXT("Banner_3"), TEXT("Banner_4"), TEXT("Banner_5"), TEXT("Banner_6"), TEXT("Banner_7"), TEXT("Banner_8"), TEXT("Post"), TEXT("Flag_1"), TEXT("Flag_2"),
		TEXT("Cloth_1"), TEXT("Cloth_2"), TEXT("Cloth_3"), TEXT("Awning"), TEXT("Tape") };
	static const float Reach[Kinds] = { 900.f, 900.f, 400.f, 300.f, 300.f, 300.f, 450.f, 350.f, 500.f, 500.f, 500.f, 500.f, 500.f, 500.f, 500.f, 500.f, 900.f, 500.f, 500.f, 600.f, 600.f, 600.f, 900.f, 200.f };
	TArray<FTransform> Set[Kinds];
	FRandomStream R(17);
	const float Curve = PI * FShape::Radius, South = 2.f * FShape::Straight + Curve;
	auto High = [this](float U, float V) { return FMath::Max(::Beside(U, V) < StripHalf - 1.2f ? FJeepCourseLook::Surface(U, V, GroundAt(U, V), LandAt(U, V)) : LookAt(U, V), LandAt(U, V)); };
	// what stands is upright, what lies leans with the ground
	auto Put = [&](int32 K, float U, float V, float Yaw, float Lean, float Sink = 0.f, float Scale = 1.f)
	{
		const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, FMath::Lerp(FVector::UpVector, LookNormal(U, V), Lean).GetSafeNormal()) * FRotator(0.f, Yaw, 0.f).Quaternion();
		Set[K].Add(FTransform(Q, ToUe(U, V, High(U, V) - Sink), FVector(Scale)));
	};
	auto Heading = [](float Du, float Dv) { return FMath::RadiansToDegrees(FMath::Atan2(Du, -Dv)); };
	// beside the track: S along, D across (+ = outside); the front looks at the track
	auto Beside = [&](int32 K, float S, float D, float Lean, float Sink = 0.f)
	{
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		Put(K, U + Dv * D, V - Du * D, Heading(Du, Dv) + (D > 0.f ? 0.f : 180.f), Lean, Sink);
	};
	// a stack stands on level ground: from the wished place outwards until there is some
	auto Stack = [&](float U, float V, float Ou, float Ov)
	{
		for (float D = 0.f; D < 9.f; D += 0.3f)
		{
			const float A = U + Ou * D, B = V + Ov * D;
			float Low = 1.f;
			for (int32 I = 0; I < 4; ++I) Low = FMath::Min(Low, float(LookNormal(A + (I < 2 ? 0.35f : -0.35f), B + (I % 2 ? 0.35f : -0.35f)).Z));
			if (Low < 0.991f) continue;      // 8 degrees
			// ... and even: it sinks in by what the ground falls away below it
			const float Here = High(A, B);
			float Least = Here, Most = Here;
			for (int32 I = 0; I < 8; ++I)
			{
				const float H = High(A + 0.42f * FMath::Cos(I * PI / 4.f), B + 0.42f * FMath::Sin(I * PI / 4.f));
				Least = FMath::Min(Least, H);
				Most = FMath::Max(Most, H);
			}
			if (Most - Least > 0.13f) continue;
			Put(TyresA + R.RandHelper(5) % 3, A, B, R.FRandRange(0.f, 360.f), 0.5f, Here - Least + 0.02f);
			return;
		}
	};
	// rails from post to post, 4 m each, following the ground; every other one carries a banner
	int32 Next = 0;
	auto Rails = [&](float From, float To, float D, int32 Every)
	{
		int32 N = 0;
		for (float S = From; S < To - 1.f; S += 4.f, ++N)
		{
			float U, V, Du, Dv;
			FShape::Centre(D > 0.f ? S : S + 4.f, U, V, Du, Dv);
			const float Way = D > 0.f ? 1.f : -1.f, A = U + Dv * D, B = V - Du * D, C = A + Du * 4.f * Way, E = B + Dv * 4.f * Way;
			const float H = High(A, B), Up = High(C, E) - H;
			if (FMath::Abs(Up) > 0.8f) continue;
			const FTransform T(FRotator(FMath::RadiansToDegrees(FMath::Atan2(Up, 4.f)), Heading(Du * Way, Dv * Way), 0.f).Quaternion(), ToUe(A, B, H));
			Set[Fence].Add(T);
			if (Every && N % Every == 0 && R.FRand() < 0.85f) Set[Banner1 + (Next++ * 5 + 1) % 8].Add(T);
		}
	};

	Put(Gate, FShape::GateU, -FShape::Radius, 90.f, 0.f);
	Put(GateTop, FShape::GateU, -FShape::Radius, 90.f, 0.f);
	// arrow boards on the outer edge of the curves (they point to the right, seen by the driver) and tyres on the inside
	for (const float Begin : { 2.f * FShape::Straight, 4.f * FShape::Straight + Curve })
	{
		for (int32 I = 0; I < 5; ++I)
		{
			float U, V, Du, Dv;
			FShape::Centre(Begin + Curve * (0.10f + 0.17f * I), U, V, Du, Dv);
			// outside = left of the way round
			const float Ou = Dv, Ov = -Du;
			Put(Arrow, U + Ou * 8.7f, V + Ov * 8.7f, Heading(Du, Dv) - 36.f, 0.f);
			Stack(U - Ou * 7.4f, V - Ov * 7.4f, -Ou, -Ov);
		}
		// walls of tyres on the crest where the cars push outwards
		for (float S = Begin + 0.16f * Curve; S < Begin + 0.86f * Curve; S += 2.06f * R.FRandRange(1.f, 1.03f))
		{
			// pushed about by whoever hit them; the loose earth lies against them
			const float Hit = R.FRand();
			float U, V, Du, Dv;
			FShape::Centre(S, U, V, Du, Dv);
			const float Out = 7.55f + (Hit < 0.35f ? R.FRandRange(-0.10f, 0.30f) : R.FRandRange(-0.08f, 0.08f)), Turn = R.FRandRange(-4.f, 4.f) + (Hit < 0.35f ? R.FRandRange(-9.f, 9.f) : 0.f);
			const float A = U + Dv * Out, B = V - Du * Out, Here = High(A, B);
			float Low = Here;
			for (const float X : { -0.9f, -0.45f, 0.45f, 0.9f }) Low = FMath::Min(Low, High(A + Du * X, B + Dv * X));
			Put(Wall, A, B, Heading(Du, Dv) + Turn, 0.7f, FMath::Clamp(Here - Low, 0.f, 0.08f) + 0.01f);
		}
		Beside(Post, Begin + 0.5f * Curve, -17.5f, 0.f);
		Beside(Awning, Begin + 0.44f * Curve, 20.8f, 0.f);
		for (const float A : { 0.385f, 0.635f }) Beside(Cloth1 + Next % 3, Begin + A * Curve, 8.6f, 0.f, 0.05f);
	}
	for (int32 I = 0; I < 6; ++I)
	{
		// both sides of the jumps
		static const float At[] = { 90.f, 105.f, 127.f, 17.f, 29.f, 53.f };
		float U, V, Du, Dv;
		FShape::Centre(At[I] + (I < 3 ? 0.f : South), U, V, Du, Dv);
		for (const float Side : { -1.f, 1.f }) Stack(U + Dv * Side * 7.5f, V - Du * Side * 7.5f, Dv * Side, -Du * Side);
	}
	// spectators' side: the start, the table jump, the kicker and the crest
	Rails(4.f, 64.f, 12.2f, 2);
	Rails(84.f, 136.f, 12.8f, 2);
	Rails(84.f, 132.f, -13.0f, 3);
	Rails(South + 6.f, South + 58.f, 12.2f, 2);
	Rails(South + 118.f, South + 154.f, 12.6f, 2);
	Beside(Post, 114.f, 15.4f, 0.f);
	Beside(Post, South + 32.f, 14.8f, 0.f);
	for (const float S : { 111.5f, 116.7f, South + 29.5f, South + 34.7f }) Beside(Wall, S, S < 200.f ? 11.6f : 11.0f, 0.8f, 0.03f);
	// flags: at the start, beside both take-offs and landings
	Next = 0;
	for (const float S : { 6.f, 18.f, 34.f, 48.f, 62.f, 87.f, 100.5f, 126.f, South + 12.f, South + 24.5f, South + 41.f, South + 120.f, South + 138.f, South + 153.f })
	{
		const bool bJump = S == 100.5f || S == South + 24.5f;
		Beside(!bJump && Next % 3 == 1 ? Cloth1 + Next % 2 : Next % 2 ? Flag2 : Flag1, S, bJump ? 7.6f : 11.4f, 0.f, 0.05f);
		++Next;
		if (bJump) Beside(Next % 2 ? Flag2 : Flag1, S, -7.6f, 0.f, 0.05f);
	}
	// ---- the guests: S along the way round, D across it, Turn = where they look (0 = at the track, + = to their left)
	struct FGuests { TArray<FTransform> At; TArray<float> Colours; };
	TMap<FString, FGuests> Many[2];      // ... of which the second half stays at home on Niedrig
	const FLinearColor Skins[] = { { 0.17f, 0.085f, 0.05f }, { 0.11f, 0.055f, 0.035f }, { 0.24f, 0.13f, 0.08f } };
	const FLinearColor Tops[] = { { 0.62f, 0.61f, 0.56f }, { 0.42f, 0.07f, 0.05f }, { 0.06f, 0.17f, 0.33f }, { 0.60f, 0.42f, 0.08f }, { 0.10f, 0.27f, 0.14f }, { 0.55f, 0.22f, 0.10f } };
	const FLinearColor Lows[] = { { 0.05f, 0.07f, 0.12f }, { 0.36f, 0.30f, 0.20f }, { 0.12f, 0.12f, 0.12f }, { 0.16f, 0.20f, 0.28f } };
	auto Guest = [&](const TCHAR* Name, float S, float D, float Turn, float Lean = 0.f, const FLinearColor* Paint = nullptr, bool bExtra = false)
	{
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		const float A = U + Dv * D, B = V - Du * D, Yaw = Heading(Du, Dv) + (D > 0.f ? 90.f : -90.f) + Turn;
		const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, FMath::Lerp(FVector::UpVector, LookNormal(A, B), Lean).GetSafeNormal()) * FRotator(0.f, Yaw, 0.f).Quaternion();
		FGuests& G = Many[bExtra ? 1 : 0].FindOrAdd(GuestPath(Name));
		G.At.Add(FTransform(Q, ToUe(A, B, High(A, B) - 0.02f)));
		const bool bPerson = FCString::Strncmp(Name, TEXT("person_"), 7) == 0, bOwn = FCString::Strstr(Name, TEXT("marshal")) || FCString::Strstr(Name, TEXT("mech"));
		const FLinearColor No(-1.f, -1.f, -1.f);
		const FLinearColor C[3] = { Paint ? *Paint : bPerson ? Skins[R.RandHelper(3)] : No, bPerson && !bOwn ? Tops[R.RandHelper(6)] : No, bPerson && !bOwn ? Lows[R.RandHelper(4)] : No };
		for (const FLinearColor& X : C) G.Colours.Append({ X.R, X.G, X.B });
	};
	// a few who belong together: some watch the track, some talk
	auto Party = [&](float S, float D, int32 N, bool bTalk, bool bExtra = false)
	{
		static const TCHAR* const Watch[] = { TEXT("person_stand"), TEXT("person_woman"), TEXT("person_stand_b"), TEXT("person_shopper"), TEXT("person_stand_l"), TEXT("person_stand_b_r"), TEXT("person_woman_l"), TEXT("person_child") };
		static const TCHAR* const Speak[] = { TEXT("person_talk"), TEXT("person_woman_r"), TEXT("person_stand_b_l"), TEXT("person_talk_c"), TEXT("person_talk_b"), TEXT("person_stand_r") };
		const int32 First = R.RandHelper(8);
		for (int32 I = 0; I < N; ++I)
		{
			const float W = 2.f * PI * I / N + R.FRandRange(-0.3f, 0.3f), Q = N > 2 ? 0.85f : 0.55f;
			// in a ring, looking at its middle; or side by side along the rail
			if (bTalk) Guest(Speak[(First + I) % 6], S + Q * FMath::Sin(W), D + Q * FMath::Cos(W), -FMath::RadiansToDegrees(W) + R.FRandRange(-15.f, 15.f), 0.f, nullptr, bExtra);
			else Guest(Watch[(First + I) % 8], S + 0.85f * (I - 0.5f * (N - 1)) + R.FRandRange(-0.15f, 0.15f), D + R.FRandRange(0.f, 0.45f), R.FRandRange(-22.f, 22.f), 0.f, nullptr, bExtra);
		}
	};
	const FLinearColor White(0.50f, 0.49f, 0.45f), Blue(0.05f, 0.13f, 0.27f), Red(0.33f, 0.04f, 0.03f), Sand(0.34f, 0.27f, 0.16f), Moss(0.08f, 0.14f, 0.08f);
	const float Start = FShape::GateU + FShape::Straight;
	// the start: two marshals at the gate, one more on the inside, hanging flags
	Guest(TEXT("person_marshal"), Start - 1.2f, 8.6f, 25.f);
	Guest(TEXT("person_marshal"), Start + 1.0f, -8.7f, -15.f);
	Guest(TEXT("person_talk_b"), Start - 0.6f, -10.0f, 40.f);
	for (const float D : { 9.6f, -9.8f }) Beside(D > 0.f ? Cloth1 : Cloth3, Start + 0.4f, D, 0.f, 0.05f);
	Party(Start - 7.f, -10.6f, 3, false);
	Party(Start + 9.f, -11.0f, 2, true, true);
	for (int32 I = 0; I < 5; ++I) Beside(Tape, Start - 11.f + 4.f * I, -9.2f, 0.f);
	for (const float S : { Start - 3.f, Start + 5.f }) Guest(TEXT("bin_barrel"), S, S < Start ? 9.4f : -9.7f, 30.f * S);
	// spectators at the rail
	Party(7.f, 12.9f, 3, false);
	Party(13.5f, 13.0f, 4, false);
	Party(21.f, 13.6f, 3, true);
	Party(27.f, 12.9f, 3, false, true);
	Party(35.f, 13.0f, 4, false);
	Party(44.f, 13.7f, 3, true, true);
	Party(51.f, 12.9f, 3, false);
	Party(58.f, 13.1f, 2, false, true);
	// the paddock behind them: two awnings, cars in an uneven row, two more jeeps being worked on
	for (const float S : { 12.5f, 40.f })
	{
		Beside(Awning, S, 19.2f, 0.f);
		Guest(TEXT("trestles"), S, 19.6f, 0.f);
		Guest(TEXT("crate_stack"), S + 1.9f, 20.4f, 20.f);
		Guest(TEXT("bin_barrel"), S - 1.9f, 20.6f, 0.f);
		Guest(TEXT("bin_barrel"), S - 2.4f, 20.0f, 70.f, 0.f, nullptr, true);
		Guest(TEXT("person_stand_b"), S + 0.5f, 20.8f, 5.f);
		Guest(TEXT("person_carry"), S - 0.9f, 17.4f, 160.f, 0.f, nullptr, true);
	}
	const struct { const TCHAR* Name; float S, D, Turn; const FLinearColor* Paint; } Cars[] = {
		{ TEXT("pickup"), 47.5f, 20.4f, 6.f, &Red }, { TEXT("car"), 51.6f, 20.9f, -4.f, &White }, { TEXT("car"), 54.7f, 20.2f, 3.f, &Blue }, { TEXT("pickup"), 60.4f, 21.0f, 172.f, &Sand }, { TEXT("car"), 64.0f, 20.5f, -9.f, &Moss }, { TEXT("car"), 6.0f, 21.5f, 78.f, &White },
		{ TEXT("car"), South + 12.f, 18.4f, 4.f, &Red }, { TEXT("pickup"), South + 16.f, 18.8f, -7.f, &White }, { TEXT("car"), South + 21.6f, 18.2f, 176.f, &Blue }, { TEXT("car"), South + 47.f, 18.6f, 12.f, &Sand } };
	for (const auto& X : Cars) Guest(X.Name, X.S, X.D, X.Turn, 1.f, X.Paint);
	Party(50.f, 16.6f, 3, true, true);
	Guest(TEXT("person_walk"), 56.5f, 16.9f, 80.f);
	Guest(TEXT("person_porter"), 33.0f, 17.0f, -95.f, 0.f, nullptr, true);
	for (int32 I = 0; I < 11; ++I) if (I != 4 && I != 8) Beside(Tape, 16.f + 4.f * I, 15.4f, 0.f);
	for (const float S : { 9.f, 30.f, 62.f }) Beside(Cloth1 + int32(S) % 3, S, 16.0f, 0.f, 0.05f);
	const UStaticMesh* Tyre = Part<UStaticMesh>(TEXT("/Game/Flight/Jeep/Car/SM_Jeep_Wheel.SM_Jeep_Wheel"));
	for (int32 I = 0; Tyre && I < 3; ++I)
	{
		const float S = I == 2 ? South + 34.f : 22.8f + 4.6f * I, D = I == 2 ? 18.6f : 20.1f, Turn = I == 0 ? 8.f : I == 1 ? -5.f : 160.f;
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		const float A = U + Dv * D, B = V - Du * D, Radius = float(Tyre->GetBoundingBox().Max.Z) * 0.01f, X = FJeepModel::AxleX * 100.f, Y = FJeepModel::TrackY * 100.f, Hub = -(FJeepModel::HubTop + 0.10f) * 100.f;
		const FTransform Car(FQuat::FindBetweenNormals(FVector::UpVector, LookNormal(A, B)) * FRotator(0.f, Heading(Du, Dv) + 90.f + Turn, 0.f).Quaternion(), ToUe(A, B, High(A, B) + Radius - 0.015f + FJeepModel::HubTop + 0.10f));
		auto Fit = [&](const TCHAR* N, const FTransform& T) { Many[I == 1 ? 1 : 0].FindOrAdd(FString::Printf(TEXT("/Game/Flight/Jeep/Car/SM_Jeep_%s.SM_Jeep_%s"), N, N)).At.Add(T * Car); };
		for (const TCHAR* N : { TEXT("Body"), TEXT("Glass"), TEXT("Lamps") }) Fit(N, FTransform::Identity);
		for (int32 W = 0; W < 4; ++W) Fit(TEXT("Wheel"), FTransform(FRotator(0.f, (W % 2 ? 180.f : 0.f) + (W < 2 && I == 0 ? 18.f : 0.f), 0.f), FVector(W < 2 ? X : -X, W % 2 ? Y : -Y, Hub)));
		for (int32 W = 0; W < 2; ++W) Fit(TEXT("Axle"), FTransform(FRotator(0.f, W ? 180.f : 0.f, 0.f), FVector(W ? -X : X, 0.f, Hub)));
		Guest(TEXT("person_mech"), S - 1.7f, D - 0.9f, 118.f);
		if (I != 1) Guest(TEXT("person_talk"), S + 1.8f, D - 1.4f, -140.f, 0.f, nullptr, I == 2);
	}
	// marshals at their posts; spectators at the jumps and in the south
	for (const float S : { 111.3f, South + 29.2f }) Guest(TEXT("person_marshal"), S, S < 200.f ? 14.0f : 13.4f, 12.f);
	for (const float C : { 2.f * FShape::Straight, 4.f * FShape::Straight + Curve }) Guest(TEXT("person_marshal"), C + 0.5f * Curve + 2.1f, -15.6f, -10.f);
	for (const float C : { 2.f * FShape::Straight, 4.f * FShape::Straight + Curve })
	{
		const float M = C + 0.51f * Curve;
		Party(M - 15.f, 8.4f, 4, false);
		Party(M - 5.f, 8.45f, 3, false, true);
		Party(M + 2.f, 8.4f, 4, false);
		Party(M + 11.f, 8.45f, 3, false, true);
		Guest(TEXT("person_marshal"), M + 18.5f, 8.5f, 10.f);
		Guest(C < 200.f ? TEXT("pickup") : TEXT("car"), M - 2.5f, 20.6f, 8.f, 1.f, C < 200.f ? &White : &Red);
		Guest(TEXT("car"), M + 3.5f, 21.2f, 174.f, 1.f, C < 200.f ? &Blue : &Sand);
		Guest(TEXT("crate_stack"), M - 9.f, 20.f, 30.f);
		Guest(TEXT("bin_barrel"), M - 7.2f, 19.6f, 0.f);
		Party(M - 7.5f, 21.5f, 3, true, true);
	}
	Party(93.f, 13.5f, 3, false);
	Party(103.f, 13.6f, 4, false, true);
	Party(122.f, 13.6f, 2, true);
	Party(South + 12.f, 12.9f, 3, false);
	Party(South + 20.f, 13.4f, 3, true, true);
	Party(South + 40.f, 12.9f, 4, false);
	Party(South + 50.f, 13.0f, 2, false, true);
	Beside(Awning, South + 27.f, 17.6f, 0.f);
	Guest(TEXT("bench"), South + 27.f, 17.8f, 0.f);
	for (int32 I = 0; I < 2; ++I)
	{
		for (auto& G : Many[I])
		{
			FJeepCourseSwarm S;
			S.Mesh = Part<UStaticMesh>(G.Key);
			if (!S.Mesh) { UE_LOG(LogTemp, Warning, TEXT("JeepCourse: %s is missing"), *G.Key); continue; }
			const bool bJeep = G.Key.Contains(TEXT("SM_Jeep_"));
			S.Reach = G.Key.Contains(TEXT("person_")) ? 300.f : bJeep || G.Key.Contains(TEXT("car")) || G.Key.Contains(TEXT("pickup")) ? 700.f : 250.f;
			S.For = I ? 2 : 0;
			S.At = MoveTemp(G.Value.At);
			if (!bJeep) S.Colours = MoveTemp(G.Value.Colours);
			RawSwarms.Add(MoveTemp(S));
		}
	}
	for (int32 K = 0; K < Kinds; ++K)
	{
		if (Set[K].Num() == 0) continue;
		FJeepCourseSwarm S;
		S.Mesh = Part<UStaticMesh>(KitPath(*(FString(TEXT("SM_Course_")) + Names[K])));
		S.Reach = Reach[K];
		S.At = MoveTemp(Set[K]);
		if (S.Mesh) RawSwarms.Add(MoveTemp(S));
	}
}

void AJeepCourse::Dress(int32 For)
{
	FRandomStream R(41);
	TArray<FTransform> At[12];
	TArray<FShape::FBoulder> Big;
	// the surface as it is drawn: the strip along the track is finer than the samples of the tiles
	auto Skin = [this](float U, float V)
	{
		return FMath::Max(Beside(U, V) < StripHalf - 1.2f ? FJeepCourseLook::Surface(U, V, GroundAt(U, V), LandAt(U, V)) : (OnHill(U, V, 0.4f) ? FJeepCourseLook::Surface(U, V, GroundAt(U, V), LandAt(U, V)) + HillAt(U, V) : LookAt(U, V)), LandAt(U, V));
	};
	auto Leaning = [&](float U, float V)
	{
		if (Beside(U, V) > StripHalf - 1.6f && !OnHill(U, V)) return LookNormal(U, V);
		const float E = 0.22f, Du = (Skin(U + E, V) - Skin(U - E, V)) / (2.f * E), Dv = (Skin(U, V + E) - Skin(U, V - E)) / (2.f * E);
		return FVector(Dv, -Du, 1.0).GetSafeNormal();
	};
	// how far the ground falls away below something flat of radius R (m) that lies there: by that much it has to sink in
	auto Hollow = [&](float U, float V, float R)
	{
		const FVector N = Leaning(U, V);
		const float H = Skin(U, V), Du = -float(N.Y / N.Z), Dv = float(N.X / N.Z);
		float Least = 0.f;
		for (int32 I = 0; I < 6; ++I)
		{
			const float X = R * FMath::Cos(I * PI / 3.f), Y = R * FMath::Sin(I * PI / 3.f);
			Least = FMath::Min(Least, Skin(U + X, V + Y) - H - Du * X - Dv * Y);
		}
		return FMath::Min(-Least, OnHill(U, V) ? 0.30f : 0.12f);
	};
	enum { GravelA, GravelB, Stones, Clods, Boulder, Tuft, Tall, Crumbs, Rubble, Kinds };
	// broken earth, small enough to lie on the edge of a rut or in a gully: exactly on the ground there, a third in it
	auto Drop = [&](int32 K, float U, float V, float Scale)
	{
		float S, D, Packed;
		FShape::Along(U, V, S, D);
		const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, Leaning(U, V)) * FRotator(R.FRandRange(-12.f, 12.f), R.FRandRange(0.f, 360.f), R.FRandRange(-12.f, 12.f)).Quaternion();
		// the strip is drawn with the mean over a cell (BuildStrip): the lowest of that under the crumbs, so that none hangs in the air
		float Rut = 1.f, Middle = 0.f;
		for (int32 I = -1; I <= 1; ++I)
		{
			float Mean = 0.f;
			for (int32 X = -1; X <= 1; ++X) for (int32 Y = -1; Y <= 1; ++Y) Mean += FJeepCourseLook::Ruts().At(S + X * 0.045f, D + 0.05f * I * Scale + Y * 0.035f, Packed) / 9.f;
			Rut = FMath::Min(Rut, Mean);
			if (I == 0) Middle = Mean;
		}
		Rut = FMath::Max(0.5f * (Rut + Middle), Middle - 0.012f);
		const float Down = K == Rubble ? 0.9f * Hollow(U, V, 0.18f * Scale) + 0.015f * Scale : 0.001f * Scale;
		At[K].Add(FTransform(Q, ToUe(U, V, Skin(U, V) + Rut - Down), FVector(Scale)));
	};
	// lies on the ground and leans with it; Sink in m
	auto Lay = [&](int32 K, float U, float V, float Scale, float Sink, float Tilt)
	{
		if (K == Tuft || K == Tall)
		{
			// a drift is two metres wide: only where the ground is even, else single tufts
			if (K == 6 && (OnHill(U, V) || Hollow(U, V, 0.95f * Scale) > 0.035f)) { K = 5; Scale = FMath::Min(1.35f * Scale, 1.2f); }
			Sink += FMath::Min(Hollow(U, V, (K == 6 ? 0.8f : 0.25f) * Scale), 0.10f);
		}
		const float Soft = OnHill(U, V) ? 0.45f : 1.f;      // (the clods of the hill are as big as they: they lean on them)
		float S, D, Packed;
		FShape::Along(U, V, S, D);
		// a handful of stones lies across several ruts: as low as the lowest of them, so that none hangs in the air
		float Rut = FJeepCourseLook::Ruts().At(S, D, Packed);
		for (int32 I = -4; I <= 4; ++I) Rut = FMath::Min(Rut, FJeepCourseLook::Ruts().At(S, D + 0.125f * I * Scale, Packed) + 0.004f * FMath::Abs(I));
		const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, Leaning(U, V)) * FRotator(R.FRandRange(-Tilt, Tilt), R.FRandRange(0.f, 360.f), R.FRandRange(-Tilt, Tilt)).Quaternion();
		At[K].Add(FTransform(Q, ToUe(U, V, Skin(U, V) + Rut - Sink - (K == 2 || K == 3 ? 0.8f * Soft * Hollow(U, V, 0.32f * Scale) + 0.010f * Scale : K < 2 ? (0.72f * Soft * Hollow(U, V, 0.5f * Scale) + 0.002f * Scale) : K == 4 ? 0.31f * Scale + 0.4f * Soft * Hollow(U, V, 0.4f * Scale) : 0.02f * Scale)
			// on a slope the lower side of it would hang in the air
			- (K == 4 ? 0.f : (K > 4 ? 0.16f : K > 1 ? 0.065f : 0.055f) * Scale * FMath::Min(1.f, float(FVector2D(Leaning(U, V)).Size())))), FVector(Scale)));
	};
	// the berm on both sides (FJeepCourseLook::Crust) is made of what lies on it: crumbs, clods and stones in three sizes, thick where it is loose, some of
	// them rolled off it; grass grows into it from behind
	for (int32 I = 0; I < (For == 1 ? 12000 : 64000); ++I)
	{
		const float S = R.FRandRange(0.f, FShape::Length), Side = R.FRand() < 0.5f ? -1.f : 1.f, D = Side * R.FRandRange(4.6f, 9.6f);
		float Loose, Cut, U, V, Du, Dv;
		FJeepCourseLook::Crust(S, D, Loose, Cut);
		if (R.FRand() > 0.05f + 0.95f * Loose) continue;
		FShape::Centre(S, U, V, Du, Dv);
		const float A = U + Dv * D, B = V - Du * D, P = R.FRand(), Size = R.FRand();
		if (P < 0.58f) Lay(Clods, A, B, Size < 0.72f ? R.FRandRange(0.35f, 0.6f) : Size < 0.94f ? R.FRandRange(0.6f, 1.f) : R.FRandRange(1.f, 1.7f), 0.012f, 8.f);
		else if (P < 0.86f) Lay(P < 0.72f ? GravelA : GravelB, A, B, R.FRandRange(0.3f, 0.65f), 0.008f, 3.f);
		else if (P < 0.93f) Lay(Stones, A, B, Size < 0.8f ? R.FRandRange(0.25f, 0.55f) : R.FRandRange(0.55f, 1.1f), 0.01f, 10.f);
		else Lay(Boulder, A, B, Size < 0.85f ? R.FRandRange(0.04f, 0.12f) : R.FRandRange(0.13f, 0.32f), 0.f, 25.f);
	}
	for (int32 I = 0; I < (For == 1 ? 9000 : 26000); ++I)
	{
		const float S = R.FRandRange(0.f, FShape::Length), Side = R.FRand() < 0.5f ? -1.f : 1.f, Bank = Side > 0.f ? FJeepCourseLook::Curve(S, 20.f) : 0.f;
		const float D = Side * (FMath::Lerp(6.7f, 8.4f, Bank) + 3.2f * FMath::Sqrt(R.FRand()));
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		const float A = U + Dv * D, B = V - Du * D;
		// in clumps that get closer together outwards
		if (FJeepCourseLook::Noise(A / 1.4f, B / 1.4f, 54) + 0.5f * FJeepCourseLook::Noise(A / 5.f, B / 5.f, 55) < 0.72f - 0.27f * (FMath::Abs(D) - FMath::Lerp(6.7f, 8.4f, Bank)) || FMath::Abs(FJeepCourseLook::Trail(A, B)) < 1.5f) continue;
		Lay(R.FRand() < 0.35f ? Tuft : Tall, A, B, 0.35f + 0.65f * R.FRand(), 0.01f, 6.f);
	}
	// further out the savanna closes in: tufts in clumps, more of them the further from the track, with lanes trodden along it where people walk
	for (int32 I = 0; For != 1 && I < 22000; ++I)
	{
		const float S = R.FRandRange(0.f, FShape::Length), Side = R.FRand() < 0.5f ? -1.f : 1.f, Out = R.FRand(), D = Side * (9.2f + 10.f * Out);
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		const float A = U + Dv * D, B = V - Du * D;
		if (Paddock(A, B) || (Side > 0.f && FMath::Abs(D - 13.2f) < 1.5f) || Beside(A, B) < 9.f || FMath::Abs(FJeepCourseLook::Trail(A, B)) < 1.7f) continue;
		const FShape::FSample G = FShape::At(A, B);
		if (G.Heap > 0.05f || G.Rock > 0.f) continue;
		const float Trodden = FMath::SmoothStep(0.45f, 0.9f, 1.f - FMath::Abs(FJeepCourseLook::Noise(S / 14.f, D / 2.6f, 58)) * 2.2f);
		if (FJeepCourseLook::Noise(A / 1.7f, B / 1.7f, 56) + 0.6f * FJeepCourseLook::Noise(A / 6.f, B / 6.f, 55) < 0.62f - 0.75f * Out + 0.8f * Trodden) continue;
		Lay(R.FRand() < 0.4f ? Tuft : Tall, A, B, 0.35f + 0.6f * R.FRand(), 0.02f, 6.f);
	}
	// what has fallen beside the trail
	for (int32 I = 0; I < (For == 1 ? 1500 : 4000); ++I)
	{
		const float U = R.FRandRange(-90.f, 106.f), V = R.FRandRange(-44.f, 44.f), D = FMath::Abs(FJeepCourseLook::Trail(U, V));
		if (D < 1.05f || D > 1.7f || Beside(U, V) < FShape::HalfWidth || FShape::At(U, V).Rock > 0.f) continue;
		Lay(R.FRand() < 0.5f ? Clods : R.FRand() < 0.5f ? GravelA : GravelB, U, V, R.FRandRange(0.4f, 0.9f), 0.01f, 5.f);
	}
	for (float S = 0.f; S < FShape::Length; S += For == 1 ? 0.17f : 0.11f)
	{
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		const float Side = R.FRand() < 0.5f ? -1.f : 1.f, Pick = R.FRand();
		const float Q = R.FRand(), D = Side * (Pick < 0.16f ? 2.2f + 3.6f * Q : FShape::HalfWidth - 0.5f + 4.6f * Q * FMath::Sqrt(Q));
		const float A = U + Dv * D, B = V - Du * D;
		// in drifts, not evenly
		if (FJeepCourseLook::Noise(A / 3.1f, B / 3.1f, 51) + 0.9f < 1.6f * R.FRand()) continue;
		Lay(R.FRand() < 0.5f ? GravelA : GravelB, A, B, R.FRandRange(0.7f, 1.25f), 0.010f, 0.f);
		if (R.FRand() < 0.30f && FMath::Abs(D) > FShape::HalfWidth - 0.2f) Lay(Stones, A + R.FRandRange(-0.6f, 0.6f), B + R.FRandRange(-0.6f, 0.6f), 0.5f + 1.0f * FMath::Square(R.FRand()), 0.01f, 8.f);
		if (R.FRand() < 0.22f && FMath::Abs(D) > FShape::HalfWidth + 0.2f) Lay(Clods, A, B, 0.5f + 0.8f * R.FRand(), 0.015f, 6.f);
		if (R.FRand() < 0.035f && FMath::Abs(D) > FShape::HalfWidth + 0.8f) Lay(Boulder, A, B, 0.10f + 0.28f * FMath::Square(R.FRand()), 0.03f, 25.f);
		if (R.FRand() < 0.50f)
		{
			// the savanna's grass comes in from outside
			const float G = Side * (FShape::HalfWidth + 1.2f + 4.6f * R.FRand());
			const float Gu = U + Dv * G, Gv = V - Du * G;
			// thins out in clumps: a few plants stand close together, then there is bare earth again
			if (FJeepCourseLook::Noise(Gu / 1.9f, Gv / 1.9f, 52) > 0.75f - 0.24f * (FMath::Abs(G) - FShape::HalfWidth) && FMath::Abs(FJeepCourseLook::Trail(Gu, Gv)) > 1.4f)
				for (int32 I = 0; I < 3; ++I) Lay(R.FRand() < 0.35f ? Tuft : Tall, Gu + R.FRandRange(-0.45f, 0.45f), Gv + R.FRandRange(-0.45f, 0.45f), 0.40f + 0.60f * R.FRand(), 0.01f, 5.f);
		}
	}
	// what the wheels have thrown up lies on the ridges between the ruts, not in them
	for (int32 I = 0; I < (For == 1 ? 11000 : 260000); ++I)
	{
		float U, V, Du, Dv, Packed;
		const float S = R.FRandRange(0.f, FShape::Length), D = R.FRandRange(-6.2f, 6.2f);
		const float H = FJeepCourseLook::Ruts().At(S, D, Packed);
		float Left, Right;
		FJeepCourseLook::Ruts().At(S, D - 0.2f, Left);
		FJeepCourseLook::Ruts().At(S, D + 0.2f, Right);
		// most of it along the broken edges, in heaps and gaps
		if (For != 1 && Packed < 0.3f && FMath::Max(Left, Right) > 0.35f && R.FRand() < 0.55f + 0.6f * FJeepCourseLook::Noise(S / 0.8f, D / 0.8f, 86))
		{
			FShape::Centre(S, U, V, Du, Dv);
			Drop(Crumbs, U + Dv * D, V - Du * D, 0.6f + 1.2f * FMath::Cube(R.FRand()));
			continue;
		}
		if (Packed > 0.25f || R.FRand() > (For == 1 ? 0.05f : 0.012f) + 24.f * FMath::Max(H, 0.f)) continue;
		FShape::Centre(S, U, V, Du, Dv);
		const float A = U + Dv * D, B = V - Du * D, P = R.FRand();
		if (For != 1 && P < 0.80f) Drop(Crumbs, A, B, 0.55f + 1.7f * FMath::Cube(R.FRand()));
		else if (P < 0.45f) Lay(Clods, A, B, 0.26f + 0.50f * FMath::Cube(R.FRand()), 0.006f, 8.f);
		else if (P < 0.92f) Lay(P < 0.7f ? GravelA : GravelB, A, B, R.FRandRange(0.45f, 0.9f), 0.008f, 0.f);
		else Lay(Stones, A, B, 0.30f + 0.35f * R.FRand(), 0.01f, 8.f);
	}
	// loose soil on the banks: a band of clods where the wheels throw it, some of it rolled back down
	for (int32 I = 0; I < (For == 1 ? 1500 : 4200); ++I)
	{
		const float Curve = PI * FShape::Radius, S = (I % 2 ? 2.f : 4.f) * FShape::Straight + (I % 2 ? 0.f : Curve) + R.FRandRange(16.f, Curve - 16.f);
		const float P = R.FRand(), D = P < 0.60f ? 6.8f + 1.5f * (R.FRand() + R.FRand() - 1.f) : P < 0.88f ? R.FRandRange(7.8f, 10.5f) : R.FRandRange(4.2f, 6.f);
		if (FJeepCourseLook::Noise(S / 2.3f, 2.f, 67) + 0.75f < 1.5f * R.FRand()) continue;
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		const float Q = R.FRand();
		Lay(Q < 0.62f ? Clods : Q < 0.80f ? GravelA : Q < 0.95f ? GravelB : Stones, U + Dv * D, V - Du * D, (D > 6.1f ? 0.70f : 0.40f) + 0.95f * FMath::Square(R.FRand()), 0.015f, 8.f);
	}
	// the boulders one climbs over: scanned stones sunk into the earth, as high as the ground the wheels feel there
	for (int32 A = 8; A <= 17; ++A)
	{
		for (int32 B = -6; B <= 5; ++B)
		{
			FShape::FBoulder O;
			if (!FShape::Boulder(A, B, O)) continue;
			Big.Add(O);
			// what has broken off lies round it
			for (int32 I = 0; I < (For == 1 ? 7 : 12); ++I)
			{
				const float W = R.FRandRange(0.f, 6.283f), Q = R.FRandRange(0.72f, 1.5f), U = O.U + O.Long * Q * FMath::Cos(W), V = O.V + O.Long * Q * FMath::Sin(W), P = R.FRand();
				if (P < 0.42f) Lay(Boulder, U, V, 0.18f + 0.75f * FMath::Square(R.FRand()), 0.05f, 25.f);
				else Lay(P < 0.55f ? Stones : P < 0.8f ? Clods : GravelA, U, V, 0.7f + 0.8f * R.FRand(), 0.015f, 8.f);
			}
		}
	}
	for (int32 I = 0; I < (For == 1 ? 2600 : 11000); ++I)
	{
		const float U = R.FRandRange(-74.f, 92.f), V = R.FRandRange(-38.f, 38.f);
		const FShape::FSample S = FShape::At(U, V);
		if (S.Heap > 0.12f || S.Track > 0.f || S.Rock > 0.05f || FMath::Abs(Beside(U, V)) < FShape::HalfWidth + 6.f) continue;
		if (FJeepCourseLook::Noise(U / 6.f, V / 6.f, 53) + 0.6f < 1.3f * R.FRand()) continue;
		Lay(R.FRand() < 0.6f ? Tall : Tuft, U, V, 0.7f + 0.7f * R.FRand(), 0.01f, 4.f);
	}
	// the meadow climbs the foot of hill and crater in tongues
	for (int32 I = 0; I < (For == 1 ? 5000 : 15000); ++I)
	{
		const float U = R.FRandRange(-74.f, 38.f), V = R.FRandRange(-36.f, 36.f);
		const FShape::FSample S = FShape::At(U, V);
		if (S.Heap < 0.02f || S.Track > 0.f || R.FRand() > FJeepCourseLook::Grass(U, V, S) || FMath::Abs(FJeepCourseLook::Trail(U, V)) < 1.4f) continue;
		Lay(R.FRand() < 0.15f ? Tuft : Tall, U, V, 0.5f + 0.7f * R.FRand(), 0.01f, 5.f);
	}
	// at the foot of the hill lies what has rolled down: thick below the slides, thinning out into the meadow, up to half a metre thick
	for (int32 I = 0; I < (For == 1 ? 3500 : 170000); ++I)
	{
		const float U = R.FRandRange(-82.f, 36.f), V = R.FRandRange(-40.f, 40.f);
		const FShape::FSample S = FShape::At(U, V);
		if (S.Heap < 0.04f || S.Track > 0.01f || S.Rock > 0.f || FMath::Abs(FJeepCourseLook::Trail(U, V)) < 1.3f) continue;
		float Fresh;
		FJeepCourseLook::Dumped(U, V, S, Fresh);
		const float Foot = FMath::SmoothStep(0.03f, 0.25f, S.Heap) * (1.f - FMath::SmoothStep(0.8f, 2.4f, S.Heap));
		// in the gullies it gathers
		const float Pit = FMath::Clamp((0.25f * (HillAt(U + 0.6f, V) + HillAt(U - 0.6f, V) + HillAt(U, V + 0.6f) + HillAt(U, V - 0.6f)) - HillAt(U, V)) / 0.09f, 0.f, 1.f);
		if (R.FRand() > 0.05f + 0.9f * FMath::Max3(Pit, Fresh, Foot * FMath::Clamp(0.55f + 0.9f * FJeepCourseLook::Noise(U / 3.4f, V / 3.4f, 57), 0.f, 1.f))) continue;
		const float P = R.FRand(), Q = R.FRand();
		if (For != 1 && P < 0.24f) Drop(Rubble, U, V, 0.45f + 1.5f * Q * Q * Q);
		else if (P < 0.40f) Lay(Clods, U, V, 0.4f + 1.1f * Q * Q, 0.005f, 8.f);
		else if (P < 0.58f) Lay(P < 0.49f ? GravelA : GravelB, U, V, 0.5f + 0.5f * Q, 0.006f, 3.f);
		else if (P < 0.70f) Lay(Stones, U, V, 0.5f + 0.8f * Q * Q, 0.015f, 6.f);
		else Lay(Boulder, U, V, 0.09f + 0.60f * Q * Q * Q * (0.4f + 0.6f * FMath::Max(Pit, Foot)), 0.f, 25.f);
	}
	for (int32 I = 0; I < 16000; ++I)
	{
		const float U = R.FRandRange(-150.f, 150.f), V = R.FRandRange(-76.f, 76.f);
		const FShape::FSample S = FShape::At(U, V);
		if (S.Heap < 0.12f || S.Track > 0.01f || S.Rock > 0.f) continue;
		const float Grass = FJeepCourseLook::Grass(U, V, S), Foot = 1.f - FMath::SmoothStep(0.5f, 2.6f, S.Heap);
		if (R.FRand() < Grass) { Lay(R.FRand() < 0.75f ? Tuft : Tall, U, V, 0.40f + 0.75f * FMath::Square(R.FRand()), 0.02f, 6.f); continue; }
		const float P = R.FRand();
		if (P < 0.16f + 0.40f * Foot) Lay(Clods, U, V, 0.6f + 1.1f * FMath::Square(R.FRand()), 0.03f, 10.f);
		else if (P < 0.34f + 0.45f * Foot) Lay(R.FRand() < 0.5f ? GravelA : GravelB, U, V, R.FRandRange(0.8f, 1.4f), 0.004f, 0.f);
		else if (P < 0.42f + 0.45f * Foot) Lay(Stones, U, V, 0.6f + 1.2f * R.FRand(), 0.02f, 10.f);
		else if (P < 0.435f + 0.47f * Foot) Lay(Boulder, U, V, 0.12f + 0.35f * FMath::Square(R.FRand()), 0.04f, 25.f);
	}
	const FString Path[Kinds] = {
		KitPath(TEXT("SM_Course_Gravel_A")), KitPath(TEXT("SM_Course_Gravel_B")),
		KitPath(TEXT("SM_Course_Stones")), KitPath(TEXT("SM_Course_Clods")),
		BoulderMesh, TuftMesh, TallMesh, KitPath(TEXT("SM_Course_Crumbs")), KitPath(TEXT("SM_Course_Rubble")) };
	const float Reach[Kinds] = { 45.f, 45.f, 70.f, 90.f, 240.f, 80.f, 200.f, 26.f, 110.f };
	int32 Total = 0;
	for (int32 K = 0; K < Kinds; ++K)
	{
		FJeepCourseSwarm S;
		S.Mesh = At[K].Num() ? Part<UStaticMesh>(Path[K]) : nullptr;
		if (!S.Mesh) continue;
		S.Reach = Reach[K];
		S.For = For;
		if (K == Tuft || K == Tall)
		{
			// rooted, with the dark foot still in sight
			const double Foot = S.Mesh->GetBoundingBox().Max.Z * 0.17;
			for (FTransform& T : At[K]) T.AddToTranslation(FVector(0, 0, -Foot * T.GetScale3D().Z));
		}
		if (K == Boulder)
		{
			// a scan of a metre and a half: Scale above is its size in metres
			// four different stones, none of them round, in the colour of the earth
			static const TCHAR* const Shape[] = { BoulderMesh, Boulder2Mesh, Boulder3Mesh, Boulder4Mesh };
			static const TCHAR* const Skins[] = { TEXT("M_JeepStone"), TEXT("M_JeepStone_B"), TEXT("M_JeepStone_C"), TEXT("M_JeepStone_D") };
			TArray<FTransform> All = MoveTemp(At[K]);
			At[K].Reset();
			for (int32 Kind = 0; Kind < 4; ++Kind)
			{
				UStaticMesh* Mesh = Part<UStaticMesh>(Shape[Kind]);
				if (!Mesh) continue;
				const float Size = FMath::Max(float(Mesh->GetBounds().BoxExtent.GetMax()) * 0.02f, 0.01f), Low = float(Mesh->GetBoundingBox().Min.Z);
				FJeepCourseSwarm Part4;
				for (int32 I = Kind; I < All.Num(); I += 4)
				{
					FTransform T = All[I];
					const double Now = T.GetScale3D().X / Size;
					T.SetScale3D(FVector(Now, Now * R.FRandRange(0.75f, 1.1f), Now * R.FRandRange(0.6f, 0.95f)));
					T.AddToTranslation(FVector(0, 0, -Low * Now * 0.35f));
					if (Kind == 0) At[K].Add(T);
					else Part4.At.Add(T);
				}
				if (Kind == 0 || Part4.At.Num() == 0) continue;
				Part4.Mesh = Mesh;
				Part4.Material = Part<UMaterialInterface>(KitPath(Skins[Kind]));
				Part4.Reach = Reach[K];
				Part4.For = For;
				Total += Part4.At.Num();
				RawSwarms.Add(MoveTemp(Part4));
			}
			FJeepCourseSwarm Large, Other;
			Other.Mesh = Part<UStaticMesh>(Boulder2Mesh);
			// each of the humps one climbs over is a group: one or two big stones and smaller ones leaning on them, half buried, with earth between
			TArray<FShape::FBoulder> Group;
			for (const FShape::FBoulder& O : Big)
			{
				const int32 N = 2 + int32(O.Long * (For == 1 ? 0.7f : 1.2f));
				const float Cs = FMath::Cos(O.Turn), Sn = FMath::Sin(O.Turn);
				for (int32 I = 0; I < N; ++I)
				{
					const float W = R.FRandRange(0.f, 6.283f), Q = I == 0 ? R.FRandRange(0.f, 0.22f) : R.FRandRange(0.45f, 0.85f), X = O.Long * Q * FMath::Cos(W), Y = O.Wide * Q * FMath::Sin(W);
					FShape::FBoulder& G = Group.AddDefaulted_GetRef();
					G.U = O.U + X * Cs - Y * Sn;
					G.V = O.V + X * Sn + Y * Cs;
					G.Long = O.Long * (I == 0 ? R.FRandRange(0.62f, 0.85f) : R.FRandRange(0.20f, 0.48f));
					G.Wide = G.Long * R.FRandRange(0.6f, 0.95f);
					// never below what the wheels feel in its middle, the small ones a good deal above it
					G.Tall = O.Tall * FMath::Pow(1.f - Q * Q, 1.5f) + (I == 0 ? 0.14f : 0.12f + 0.30f * R.FRand());
					G.Turn = R.FRandRange(0.f, 3.1416f);
				}
			}
			for (int32 I = 0; I < Group.Num(); ++I)
			{
				const FShape::FBoulder& O = Group[I];
				constexpr float Less = 1.f;
				// 0.55 of its height is above the ground; a hand higher than what the wheels feel, never lower
				// two different stones in turn, leaning, none as round as the ground below it
				const bool bOther = Other.Mesh && I % 2 == 1;
				const FBox Box = (bOther ? Other.Mesh : S.Mesh)->GetBoundingBox();
				const float Fit = R.FRandRange(0.80f, 0.98f), Slim = R.FRandRange(0.72f, 0.98f);
				const FVector Now(200.f * O.Long * Fit / Box.GetSize().X, 200.f * O.Wide * Slim / Box.GetSize().Y, (O.Tall * Less + 0.05f) * 100.f / 0.55f / Box.GetSize().Z);
				const FQuat Q = FRotator(R.FRandRange(-9.f, 9.f), 0.f, R.FRandRange(-9.f, 9.f)).Quaternion() * FQuat(FVector::UpVector, HALF_PI + O.Turn + R.FRandRange(0.f, 2.f * PI));
				const FVector Foot = ToUe(O.U, O.V, GroundAt(O.U, O.V) + 0.03f) - Q.RotateVector(FVector(Box.GetCenter().X * Now.X, Box.GetCenter().Y * Now.Y, 0.f));
				(bOther ? Other : Large).At.Add(FTransform(Q, Foot - FVector(0, 0, (Box.Min.Z + 0.45f * Box.GetSize().Z) * Now.Z), Now));
			}
			S.Material = Part<UMaterialInterface>(KitPath(TEXT("M_JeepStone")));
			Large.Mesh = S.Mesh;
			Large.Material = Part<UMaterialInterface>(KitPath(TEXT("M_JeepRock")));
			Large.Reach = 450.f;
			Large.For = For;
			Other.Material = Part<UMaterialInterface>(KitPath(TEXT("M_JeepRock_B")));
			Other.Reach = Large.Reach;
			Other.For = For;
			RawSwarms.Add(MoveTemp(Large));
			if (Other.Mesh && Other.At.Num()) RawSwarms.Add(MoveTemp(Other));
		}
		Total += At[K].Num();
		S.At = At[K];
		RawSwarms.Add(MoveTemp(S));
	}
	UE_LOG(LogTemp, Display, TEXT("JeepCourse: %d stones, clods and tufts (gravel %d + %d, stones %d, clods %d, boulders %d, grass %d + %d)"), Total,
		At[0].Num(), At[1].Num(), At[2].Num(), At[3].Num(), At[4].Num(), At[5].Num(), At[6].Num());
}

bool AJeepCourse::BuildNextTile()
{
	const int32 Nu = FMath::RoundToInt32(2.f * FShape::HalfU / Cell), Nv = FMath::RoundToInt32(2.f * FShape::HalfV / Cell);
	const int32 Wide = FMath::DivideAndRoundUp(Nu, TileCells), High = FMath::DivideAndRoundUp(Nv, TileCells);
	if (NextTile >= Wide * High) return false;
	const int32 U = (NextTile % Wide) * TileCells, V = (NextTile / Wide) * TileCells;
	++NextTile;
	BuildTile(U, V, FMath::Min(TileCells, Nu - U), FMath::Min(TileCells, Nv - V));
	return true;
}

void AJeepCourse::WorkOut()
{
	SampleLook();
	UMaterialInterface* Mat = Part<UMaterialInterface>(KitPath(TEXT("M_JeepCourse")));
	BuildStrip(Mat);
	BuildHill(Mat);
	for (int32 J = 0; J < LookTilesV; ++J) for (int32 I = 0; I < LookTilesU; ++I) BuildLookTile(I * LookTile, J * LookTile, Mat);
	PlaceProps();
	if (bToFiles) { Dress(1); Dress(2); }
	else Dress(bLow ? 1 : 2);
}

void AJeepCourse::Compose(UJeepCourseBake* D, UJeepCourseBake* L)
{
	Drive = D;
	Look3d = L;
	const double T0 = FPlatformTime::Seconds();
	bLow = IsLow();
	FillKit(true);
	SampleGround(MAX_dbl);
	SampleLand(MAX_dbl);
	for (int32 K = 0; K < 60; ++K)
	{
		// anywhere under the course; heights as the vehicles' and the course's own traces find them
		const FVector P = ToUe(-FShape::HalfU + 2.f * FShape::HalfU * FMath::Frac(K * 0.754877f + 0.5f), -FShape::HalfV + 2.f * FShape::HalfV * FMath::Frac(K * 0.569840f + 0.5f), 0.f);
		float H;
		if (TraceLandscape(P, H)) Drive->Probes.Add(FVector(P.X, P.Y, H * 100.f));
	}
	while (BuildNextTile()) {}
	for (FRaw& R : Raw) MakePiece(Drive, R);
	Raw.Reset();
	WorkOut();
	for (FRaw& R : Raw) MakePiece(Look3d, R);
	Raw.Empty();
	Look3d->Swarms = MoveTemp(RawSwarms);
	int32 Tris = 0;
	for (const FJeepCoursePiece& P : Look3d->Pieces) Tris += P.Mesh->GetNumTriangles(0);
	UE_LOG(LogTemp, Display, TEXT("JeepCourse: worked out %d tiles to drive on, %d to look at (%d triangles in the finest level), ground %.1f m at the start, %.0f ms"),
		Drive->Pieces.Num(), Look3d->Pieces.Num(), Tris, GroundAt(FShape::StartU, FShape::StartV), (FPlatformTime::Seconds() - T0) * 1000.0);
}

bool AJeepCourse::LiveStep(double Until)
{
	if (!SampleGround(Until)) return false;
	if (BuildNextTile())
	{
		for (FRaw& R : Raw) { MakePiece(Drive, R); ShowDrive(Drive->Pieces.Last()); ++InWorld[0]; }
		Raw.Reset();
		return false;
	}
	if (!SampleLand(Until)) return false;
	if (!Working.IsValid())
	{
		if (Coming[1].IsValid() && !Coming[1]->HasLoadCompleted()) return false;
		FillKit(false);
		Coming[1].Reset();
		// the actor waits for it in EndPlay; until it is ready nobody else touches Raw, Look and the heights
		Working = Async(EAsyncExecution::ThreadPool, [this]() { WorkOut(); });
		return false;
	}
	if (!bWorked)
	{
		if (!Working.IsReady()) return false;
		bWorked = true;
		Look3d->Swarms = MoveTemp(RawSwarms);
		NextRaw = 0;
	}
	if (NextRaw < Raw.Num())
	{
		const int32 Before = Look3d->Pieces.Num();
		MakePiece(Look3d, Raw[NextRaw]);
		Raw[NextRaw++].Desc.Empty();
		if (Look3d->Pieces.Num() > Before) { ShowLook(Look3d->Pieces.Last()); ++InWorld[1]; }
		return false;
	}
	Raw.Empty();
	return ShowSome(1, Until);
}

void AJeepCourse::Clear()
{
	for (UStaticMeshComponent* C : Tiles) if (C) C->DestroyComponent();
	for (UStaticMeshComponent* C : Props) if (C) C->DestroyComponent();
	Tiles.Reset();
	Props.Reset();
	Drive = Look3d = nullptr;
	InWorld[0] = InWorld[1] = 0;
	NextGround = NextLand = NextTile = NextRaw = 0;
	Raw.Reset();
	RawSwarms.Reset();
	Kit.Reset();
	KitName = CourseKit.GetValueOnGameThread();
	bLive = bWorked = false;
}

void AJeepCourse::Build()
{
	Clear();
	Compose(NewObject<UJeepCourseBake>(this), NewObject<UJeepCourseBake>(this));
	ShowSome(0, MAX_dbl);
	ShowSome(1, MAX_dbl);
}

bool AJeepCourse::Bake(const FString& Folder)
{
#if WITH_EDITOR
	Clear();
	float H;
	if (!TraceLandscape(StartUe(), H)) { UE_LOG(LogTemp, Error, TEXT("JeepCourse: no landscape here, load the island first")); return false; }
	static const TCHAR* Names[2] = { TEXT("DA_CourseDrive"), TEXT("DA_CourseLook") };
	UJeepCourseBake* Of[2];
	for (int32 K = 0; K < 2; ++K)
	{
		const FString Path = Folder / Names[K];
		if (FPackageName::DoesPackageExist(Path)) LoadPackage(nullptr, *Path, LOAD_None);
		UPackage* Pack = CreatePackage(*Path);
		Pack->FullyLoad();
		// the last one steps aside with all its meshes
		if (UObject* Old = StaticFindObjectFast(nullptr, Pack, Names[K]))
		{
			Old->ClearFlags(RF_Public | RF_Standalone);
			Old->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional);
		}
		Of[K] = NewObject<UJeepCourseBake>(Pack, Names[K], RF_Public | RF_Standalone);
	}
	bToFiles = true;
	Compose(Of[0], Of[1]);
	bToFiles = false;
	bool bAll = true;
	for (int32 K = 0; K < 2; ++K)
	{
		UPackage* Pack = Of[K]->GetPackage();
		Pack->MarkPackageDirty();
		FSavePackageArgs Args;
		Args.TopLevelFlags = RF_Public | RF_Standalone;
		const FString File = FPackageName::LongPackageNameToFilename(Pack->GetName(), FPackageName::GetAssetPackageExtension());
		const bool bSaved = UPackage::SavePackage(Pack, Of[K], *File, Args);
		if (bSaved) { UE_LOG(LogTemp, Display, TEXT("JeepCourse: %s saved, %d pieces, %d swarms, %.1f MB"), *File, Of[K]->Pieces.Num(), Of[K]->Swarms.Num(), IFileManager::Get().FileSize(*File) / 1048576.0); }
		else { UE_LOG(LogTemp, Error, TEXT("JeepCourse: %s was not saved"), *File); }
		bAll &= bSaved;
	}
	return bAll;
#else
	return false;
#endif
}

void AJeepCourse::BeginPlay()
{
	Super::BeginPlay();
	bLow = IsLow();
	const double T0 = FPlatformTime::Seconds();
	static const TCHAR* Files[2] = { TEXT("/Game/Flight/Jeep/Ground/DA_CourseDrive"), TEXT("/Game/Flight/Jeep/Ground/DA_CourseLook") };
	const bool bMade = FPackageName::DoesPackageExist(Files[0]) && FPackageName::DoesPackageExist(Files[1]);
	FString Shots;
	const bool bShots = FParse::Value(FCommandLine::Get(), TEXT("shotlist="), Shots);      // pictures: nothing may be missing in the first one
	if (!bMade || CourseLive.GetValueOnGameThread() || CourseKit.GetValueOnGameThread() != TEXT("Course"))
	{
		if (!bMade) UE_LOG(LogTemp, Display, TEXT("JeepCourse: not baked (Content/Python/bake_course.py), the game works it out"));
		if (bShots) { Build(); return; }
		Clear();
		bLive = true;
		Drive = NewObject<UJeepCourseBake>(this);
		Look3d = NewObject<UJeepCourseBake>(this);
		TArray<FSoftObjectPath> Paths;
		for (const FString& P : KitPaths()) Paths.Add(FSoftObjectPath(P));
		Coming[1] = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths);
		SetActorTickEnabled(true);
		Spent = Longest = FPlatformTime::Seconds() - T0;
		return;
	}
	for (int32 K = 0; K < 2; ++K)
	{
		const FString Path = FString(Files[K]) + TEXT(".") + FPackageName::GetShortName(Files[K]);
		Coming[K] = UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(Path), FStreamableDelegate(), K ? FStreamableManager::DefaultAsyncLoadPriority : FStreamableManager::AsyncLoadHighPriority);
	}
	SetActorTickEnabled(true);
	// the table of the ruts, for the tyre prints
	Async(EAsyncExecution::ThreadPool, []() { FJeepCourseLook::Ruts(); });
	if (bShots)
	{
		for (int32 K = 0; K < 2; ++K) if (Loaded(K, true)) ShowSome(K, MAX_dbl);
	}
	Spent = FPlatformTime::Seconds() - T0;
}

void AJeepCourse::EndPlay(const EEndPlayReason::Type Why)
{
	if (Working.IsValid()) Working.Wait();
	for (TSharedPtr<FStreamableHandle>& H : Coming)
	{
		if (H.IsValid()) H->CancelHandle();
		H.Reset();
	}
	Super::EndPlay(Why);
}

bool AJeepCourse::Loaded(int32 Which, bool bWait)
{
	TObjectPtr<UJeepCourseBake>& To = Which ? Look3d : Drive;
	if (To) return true;
	TSharedPtr<FStreamableHandle>& H = Coming[Which];
	if (!H.IsValid()) return false;
	if (bWait) H->WaitUntilComplete();
	if (!H->HasLoadCompleted()) return false;
	To = Cast<UJeepCourseBake>(H->GetLoadedAsset());
	H.Reset();
	if (!To) UE_LOG(LogTemp, Error, TEXT("JeepCourse: %s cannot be read"), Which ? TEXT("DA_CourseLook") : TEXT("DA_CourseDrive"));
	return To != nullptr;
}

bool AJeepCourse::Fits() const
{
	float Worst = 0.f;
	for (const FVector& P : Drive->Probes)
	{
		float H = -1000.f;
		TraceLandscape(P, H);
		Worst = FMath::Max(Worst, FMath::Abs(H * 100.f - float(P.Z)));
	}
	if (Worst > 3.f) UE_LOG(LogTemp, Warning, TEXT("JeepCourse: the landscape under the course has moved by up to %.0f cm since it was baked: run Content/Python/bake_course.py"), Worst);
	return Worst <= 3.f;
}

bool AJeepCourse::ShowSome(int32 Which, double Until)
{
	const UJeepCourseBake* B = Which ? Look3d : Drive;
	const int32 All = B->Pieces.Num() + B->Swarms.Num();
	int32& N = InWorld[Which];
	if (Which && N == 0 && B->Hill.Num()) HillRelief = B->Hill;
	while (N < All)
	{
		if (N >= B->Pieces.Num()) ShowSwarm(B->Swarms[N - B->Pieces.Num()]);
		else if (Which) ShowLook(B->Pieces[N]);
		else ShowDrive(B->Pieces[N]);
		++N;
		if (FPlatformTime::Seconds() > Until) break;
	}
	return N >= All;
}

void AJeepCourse::NeedGround(const UWorld* World)
{
	for (TActorIterator<AJeepCourse> It(World); It; ++It)
	{
		const double T0 = FPlatformTime::Seconds();
		if (It->bLive)
		{
			if (It->bWorked || It->Working.IsValid()) continue;
			It->SampleGround(MAX_dbl);
			bool bMore = false;
			while (It->BuildNextTile())
			{
				for (FRaw& R : It->Raw) { It->MakePiece(It->Drive, R); It->ShowDrive(It->Drive->Pieces.Last()); ++It->InWorld[0]; }
				It->Raw.Reset();
				bMore = true;
			}
			if (!bMore) continue;
		}
		else
		{
			if (It->Drive && It->InWorld[0] >= It->Drive->Pieces.Num()) continue;
			if (It->Loaded(0, true)) It->ShowSome(0, MAX_dbl);
		}
		UE_LOG(LogTemp, Display, TEXT("JeepCourse: ground needed at once, %.1f ms"), (FPlatformTime::Seconds() - T0) * 1000.0);
	}
}

void AJeepCourse::Tick(float Dt)
{
	Super::Tick(Dt);
	const double T0 = FPlatformTime::Seconds();
	bool bDone = false;
	if (bLive) bDone = LiveStep(T0 + 2.0 * FrameShare);
	else if (Loaded(0, false) && ShowSome(0, T0 + FrameShare) && Loaded(1, false)) bDone = ShowSome(1, T0 + FrameShare);
	else bDone = !Drive && !Coming[0].IsValid();      // unreadable, already in the log
	const double Took = FPlatformTime::Seconds() - T0;
	Spent += Took;
	Longest = FMath::Max(Longest, Took);
	if (!bDone) return;
	SetActorTickEnabled(false);
	if (!Drive || !Look3d) return;
	UE_LOG(LogTemp, Display, TEXT("JeepCourse: %d tiles to drive on, %d to look at, %.1f ms of the game's time, at most %.1f ms in one frame"), Tiles.Num(), Look3d->Pieces.Num(), Spent * 1000.0, Longest * 1000.0);
	if (bLive) return;
	const bool bFits = Fits();
#if WITH_EDITOR
	if (!bFits) Build();      // slow, but right; the packaged game keeps what it has
#endif
}

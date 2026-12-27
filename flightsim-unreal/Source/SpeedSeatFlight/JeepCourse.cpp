#include "JeepCourse.h"
#include "JeepCourseLook.h"
#include "JeepCourseShape.h"
#include "Async/ParallelFor.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "ProceduralMeshComponent.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshResources.h"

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
	constexpr float LandCell = 2.5f;                     // of the landscape (Tools/make_island.py)

	FVector ToUe(float U, float V, float Z)
	{
		float N, E;
		FShape::ToWorld(U, V, N, E);
		return FVector(N, E, Z) * 100.f;
	}

	// a running game keeps the files it shows open: new versions are tried in a folder of their own (import_course.py)
	TAutoConsoleVariable<FString> CourseKit(TEXT("ssf.CourseKit"), TEXT("Course"), TEXT("Folder below /Game/Flight/Jeep with the materials and props of the jeep course"));

	FString KitPath(const TCHAR* Name)
	{
		return FString::Printf(TEXT("/Game/Flight/Jeep/%s/%s.%s"), *CourseKit.GetValueOnGameThread(), Name, Name);
	}
}

AJeepCourse::AJeepCourse()
{
	PrimaryActorTick.bCanEverTick = false;
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
}

FVector AJeepCourse::StartUe(float ApproxHeight) { return ToUe(FShape::StartU, FShape::StartV, ApproxHeight * 0.01f); }

bool AJeepCourse::KeepsClear(const FVector& Ue, bool bTree)
{
	float U, V;
	FShape::FromWorld(Ue.X * 0.01f, Ue.Y * 0.01f, U, V);
	if (FMath::Abs(U) > FShape::HalfU || FMath::Abs(V) > FShape::HalfV) return false;
	return bTree ? FShape::Inside(U, V) > 0.f : FShape::At(U, V).Cover > 0.45f;     // the grass grows into the ragged edge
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

void AJeepCourse::SampleGround()
{
	GroundU = FMath::CeilToInt32(2.f * FShape::HalfU / Coarse) + 1;
	GroundV = FMath::CeilToInt32(2.f * FShape::HalfV / Coarse) + 1;
	Ground.SetNumZeroed(GroundU * GroundV);
	float Last = 25.f;
	for (int32 J = 0; J < GroundV; ++J)
	{
		for (int32 I = 0; I < GroundU; ++I)
		{
			TraceLandscape(ToUe(-FShape::HalfU + I * Coarse, -FShape::HalfV + J * Coarse, 0.f), Last);
			Ground[J * GroundU + I] = Last;
		}
	}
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
	// the landscape at its own points, so that the thin edge neither floats nor sinks
	LandI = FMath::FloorToInt32((FShape::North + LookV0) / LandCell) - 1;
	LandJ = FMath::FloorToInt32((FShape::East + LookU0) / LandCell) - 1;
	LandNx = FMath::CeilToInt32(-2.f * LookV0 / LandCell) + 4;
	LandNy = FMath::CeilToInt32(-2.f * LookU0 / LandCell) + 4;
	Land.SetNumZeroed(LandNx * LandNy);
	float Last = 25.f;
	for (int32 J = 0; J < LandNy; ++J)
	{
		for (int32 I = 0; I < LandNx; ++I)
		{
			TraceLandscape(FVector(LandI + I, LandJ + J, 0) * LandCell * 100.f, Last);
			Land[J * LandNx + I] = Last;
		}
	}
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
			Pos[P] = FVector3f(ToUe(U, V, Look[(J0 + B * Step) * LookNu + I0 + A * Step] - Down) - Origin);
			const FVertexInstanceID W = M.CreateVertexInstance(P);
			Nrm[W] = FVector3f(LookNormal(U, V));       // from the shape: the same on both sides of a tile's border and in all levels
			Tan[W] = FVector3f(0, 1, 0);
			Sign[W] = 1.f;
			Uv.Set(W, 0, FVector2f(U, V));
			Col[W] = FVector4f(1, 1, 1, 1);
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
	UStaticMesh* Mesh = NewObject<UStaticMesh>(this);
	FStaticMaterial Slot(Mat, TEXT("Earth"));
#if WITH_EDITORONLY_DATA
	Slot.ImportedMaterialSlotName = TEXT("Earth");      // (the packaged game does not have it)
#endif
	Mesh->GetStaticMaterials().Add(Slot);
	UStaticMesh::FBuildMeshDescriptionsParams P;
	P.bMarkPackageDirty = false;
	P.bCommitMeshDescription = false;
	P.bFastBuild = true;
	TArray<const FMeshDescription*> Of;
	for (const FMeshDescription& M : Desc) Of.Add(&M);
	if (!Mesh->BuildFromMeshDescriptions(Of, P) || !Mesh->GetRenderData()) return;
	for (int32 L = 0; L < UE_ARRAY_COUNT(Sizes); ++L) Mesh->GetRenderData()->ScreenSize[L].Default = Sizes[L];
	LookMeshes.Add(Mesh);
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetStaticMesh(Mesh);
	C->SetupAttachment(Root);
	C->SetWorldLocation(Origin);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->bAffectDistanceFieldLighting = false;
	C->RegisterComponent();
	Props.Add(C);
}

void AJeepCourse::BuildTile(int32 U0, int32 V0, int32 Nu, int32 Nv)
{
	TArray<FVector> Verts;
	TArray<int32> Tris;
	Verts.Reserve((Nu + 1) * (Nv + 1));
	TArray<bool> Seen;
	const FVector Origin = ToUe(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell, GroundAt(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell));
	bool bAny = false;
	for (int32 J = 0; J <= Nv; ++J)
	{
		for (int32 I = 0; I <= Nu; ++I)
		{
			const float U = -FShape::HalfU + (U0 + I) * Cell, V = -FShape::HalfV + (V0 + J) * Cell;
			const float H = FShape::At(U, V).Height;
			Verts.Add(ToUe(U, V, GroundAt(U, V) + H) - Origin);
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
			Tris.Append({ A, C, B, B, C, D });
		}
	}
	UProceduralMeshComponent* M = NewObject<UProceduralMeshComponent>(this);
	M->SetupAttachment(Root);
	M->bUseComplexAsSimpleCollision = true;
	M->bUseAsyncCooking = false;       // the jeep stands on it in the first frame
	M->ComponentTags.Add(TEXT("Runway"));     // ground for every vehicle, not an obstacle
	M->ComponentTags.Add(TEXT("JeepCourse"));
	M->SetWorldLocation(Origin);
	M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	M->SetCollisionObjectType(ECC_WorldStatic);
	M->SetCollisionResponseToAllChannels(ECR_Ignore);   // found by the vehicles' object traces; the plants' traces look for the landscape
	M->SetVisibility(false);           // the wheels' ground; the eye gets BuildLookTile
	M->SetCastShadow(false);
	M->RegisterComponent();
	M->CreateMeshSection_LinearColor(0, Verts, Tris, TArray<FVector>(), TArray<FVector2D>(), TArray<FLinearColor>(), TArray<FProcMeshTangent>(), true, false);
	Tiles.Add(M);
}

void AJeepCourse::PlaceProps()
{
	auto Load = [](const TCHAR* N) { return LoadObject<UStaticMesh>(nullptr, *KitPath(N), nullptr, LOAD_NoWarn | LOAD_Quiet); };
	UStaticMesh *Gate = Load(TEXT("SM_Jeep_Gate")), *Arrow = Load(TEXT("SM_Jeep_Arrow"));
	UStaticMesh* Tyres[] = { Load(TEXT("SM_Course_Tyres_A")), Load(TEXT("SM_Course_Tyres_B")), Load(TEXT("SM_Course_Tyres_C")) };
	// what stands is upright, what lies leans with the ground
	auto Put = [this](UStaticMesh* Mesh, float U, float V, float Yaw, float Lean)
	{
		if (!Mesh) return;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(Mesh);
		C->SetupAttachment(Root);
		const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, FMath::Lerp(FVector::UpVector, LookNormal(U, V), Lean).GetSafeNormal()) * FRotator(0.f, Yaw, 0.f).Quaternion();
		C->SetWorldLocationAndRotation(ToUe(U, V, FMath::Max(LookAt(U, V), LandAt(U, V))), Q);
		C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		C->SetCollisionObjectType(ECC_WorldStatic);
		C->SetCollisionResponseToAllChannels(ECR_Ignore);
		C->RegisterComponent();
		Props.Add(C);
	};
	FRandomStream R(17);
	// a stack stands on level ground: from the wished place outwards until there is some
	auto Stack = [&](float U, float V, float Ou, float Ov)
	{
		for (float D = 0.f; D < 9.f; D += 0.3f)
		{
			const float A = U + Ou * D, B = V + Ov * D;
			float Low = 1.f;
			for (int32 I = 0; I < 4; ++I) Low = FMath::Min(Low, float(LookNormal(A + (I < 2 ? 0.35f : -0.35f), B + (I % 2 ? 0.35f : -0.35f)).Z));
			if (Low < 0.988f) continue;      // 9 degrees
			Put(Tyres[R.RandHelper(5) % 3], A, B, R.FRandRange(0.f, 360.f), 1.f);
			return;
		}
	};
	Put(Gate, FShape::GateU, -FShape::Radius, 90.f, 0.f);
	// arrow boards on the outer edge of the curves (they point to the right, seen by the driver) and tyres on the inside
	const float Curve = PI * FShape::Radius;
	for (const float Begin : { 2.f * FShape::Straight, 4.f * FShape::Straight + Curve })
	{
		for (int32 I = 0; I < 5; ++I)
		{
			float U, V, Du, Dv;
			FShape::Centre(Begin + Curve * (0.10f + 0.17f * I), U, V, Du, Dv);
			const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Du, -Dv));       // driving direction as a heading
			// outside = left of the way round
			const float Ou = Dv, Ov = -Du;
			Put(Arrow, U + Ou * 9.5f, V + Ov * 9.5f, Yaw - 36.f, 0.f);
			Stack(U - Ou * 7.4f, V - Ov * 7.4f, -Ou, -Ov);
		}
	}
	for (int32 I = 0; I < 6; ++I)
	{
		// both sides of the jumps
		static const float At[] = { 90.f, 105.f, 127.f, 17.f, 29.f, 53.f };
		float U, V, Du, Dv;
		FShape::Centre(At[I] + (I < 3 ? 0.f : 2.f * FShape::Straight + Curve), U, V, Du, Dv);
		for (const float Side : { -1.f, 1.f }) Stack(U + Dv * Side * 7.5f, V - Du * Side * 7.5f, Dv * Side, -Du * Side);
	}
}

void AJeepCourse::Dress()
{
	auto Load = [](const TCHAR* Path) { return LoadObject<UStaticMesh>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet); };
	FRandomStream R(41);
	// one instanced mesh for each kind; Reach = where the last ones disappear, m
	auto Kind = [&](const TCHAR* Path, float Reach, bool bShadow) -> UHierarchicalInstancedStaticMeshComponent*
	{
		UStaticMesh* Mesh = Load(Path);
		if (!Mesh) return nullptr;
		UHierarchicalInstancedStaticMeshComponent* C = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
		C->SetStaticMesh(Mesh);
		C->SetupAttachment(Root);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCullDistances(int32(Reach * 65.f), int32(Reach * 100.f));
		C->SetCastShadow(bShadow);
		C->bAffectDynamicIndirectLighting = false;
		C->bAffectDistanceFieldLighting = false;
		C->RegisterComponent();
		return C;
	};
	TArray<FTransform> At[8];
	// lies on the ground and leans with it; Sink in m
	auto Lay = [&](int32 K, float U, float V, float Scale, float Sink, float Tilt)
	{
		const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, LookNormal(U, V)) * FRotator(R.FRandRange(-Tilt, Tilt), R.FRandRange(0.f, 360.f), R.FRandRange(-Tilt, Tilt)).Quaternion();
		At[K].Add(FTransform(Q, ToUe(U, V, FMath::Max(LookAt(U, V), LandAt(U, V)) - Sink), FVector(Scale)));
	};
	enum { GravelA, GravelB, Stones, Clods, Boulder, Tuft, Tall, Kinds };
	for (float S = 0.f; S < FShape::Length; S += 0.20f)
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
			const float G = Side * (FShape::HalfWidth + 1.6f + 4.2f * R.FRand());
			const float Gu = U + Dv * G, Gv = V - Du * G;
			if (FJeepCourseLook::Noise(Gu / 4.f, Gv / 4.f, 52) > 0.1f - 0.12f * (FMath::Abs(G) - FShape::HalfWidth)) Lay(R.FRand() < 0.7f ? Tuft : Tall, Gu, Gv, 0.40f + 0.75f * FMath::Square(R.FRand()), 0.01f, 5.f);
		}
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
		TEXT("/Game/Fab/Megascans/3D/Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_32_yibmaat/Medium/SM_yibmaat_tier_2/StaticMeshes/SM_yibmaat_tier_2.SM_yibmaat_tier_2"),
		TEXT("/Game/Flight/Vegetation/Plants/SM_GC_TuftDry.SM_GC_TuftDry"), TEXT("/Game/Flight/Vegetation/Plants/SM_GC_TuftTall.SM_GC_TuftTall") };
	const float Reach[Kinds] = { 45.f, 45.f, 70.f, 90.f, 160.f, 80.f, 90.f };
	int32 Total = 0;
	for (int32 K = 0; K < Kinds; ++K)
	{
		UHierarchicalInstancedStaticMeshComponent* C = At[K].Num() ? Kind(*Path[K], Reach[K], true) : nullptr;
		if (!C) continue;
		if (K == Boulder)
		{
			// a scan of a metre and a half: Scale above is its size in metres
			const float Size = FMath::Max(float(C->GetStaticMesh()->GetBounds().BoxExtent.GetMax()) * 0.02f, 0.01f), Low = float(C->GetStaticMesh()->GetBoundingBox().Min.Z);
			for (FTransform& T : At[K])
			{
				const double Now = T.GetScale3D().X / Size;
				T.SetScale3D(FVector(Now, Now, Now * R.FRandRange(0.6f, 0.95f)));
				T.AddToTranslation(FVector(0, 0, -Low * Now * 0.35f));
			}
			if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *KitPath(TEXT("M_JeepStone")), nullptr, LOAD_NoWarn | LOAD_Quiet)) C->SetMaterial(0, Mat);
		}
		C->AddInstances(At[K], false, true);
		Total += At[K].Num();
	}
	UE_LOG(LogTemp, Display, TEXT("JeepCourse: %d stones, clods and tufts (gravel %d + %d, stones %d, clods %d, boulders %d, grass %d + %d)"), Total,
		At[0].Num(), At[1].Num(), At[2].Num(), At[3].Num(), At[4].Num(), At[5].Num(), At[6].Num());
}

void AJeepCourse::BeginPlay()
{
	Super::BeginPlay();
	Build();
}

void AJeepCourse::Build()
{
	const double T0 = FPlatformTime::Seconds();
	SampleGround();
	const int32 Nu = FMath::RoundToInt32(2.f * FShape::HalfU / Cell), Nv = FMath::RoundToInt32(2.f * FShape::HalfV / Cell);
	for (int32 V = 0; V < Nv; V += TileCells)
	{
		for (int32 U = 0; U < Nu; U += TileCells) BuildTile(U, V, FMath::Min(TileCells, Nu - U), FMath::Min(TileCells, Nv - V));
	}
	const double T1 = FPlatformTime::Seconds();
	SampleLook();
	UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *KitPath(TEXT("M_JeepCourse")), nullptr, LOAD_NoWarn | LOAD_Quiet);
	const double T2 = FPlatformTime::Seconds();
	for (int32 J = 0; J < LookTilesV; ++J) for (int32 I = 0; I < LookTilesU; ++I) BuildLookTile(I * LookTile, J * LookTile, Mat);
	const double T3 = FPlatformTime::Seconds();
	PlaceProps();
	Dress();
	int32 Tris = 0;
	for (const UStaticMesh* M : LookMeshes) Tris += M->GetNumTriangles(0);
	UE_LOG(LogTemp, Display, TEXT("JeepCourse: %d tiles to drive on, %d to look at (%d triangles in the finest level), ground %.1f m at the start, %.0f ms (ground %.0f, heights %.0f, tiles %.0f, dressing %.0f)"),
		Tiles.Num(), LookMeshes.Num(), Tris, GroundAt(FShape::StartU, FShape::StartV), (FPlatformTime::Seconds() - T0) * 1000.0,
		(T1 - T0) * 1000.0, (T2 - T1) * 1000.0, (T3 - T2) * 1000.0, (FPlatformTime::Seconds() - T3) * 1000.0);
}

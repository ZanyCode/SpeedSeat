#include "JeepCourse.h"
#include "JeepCourseShape.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

namespace
{
	typedef FJeepCourseShape FShape;
	constexpr float Cell = 0.75f;      // m between the points of the mesh
	constexpr float Coarse = 3.f;      // ... of the ground samples
	constexpr int32 TileCells = 52;

	FVector ToUe(float U, float V, float Z)
	{
		float N, E;
		FShape::ToWorld(U, V, N, E);
		return FVector(N, E, Z) * 100.f;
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

void AJeepCourse::SampleGround()
{
	GroundU = FMath::CeilToInt32(2.f * FShape::HalfU / Coarse) + 1;
	GroundV = FMath::CeilToInt32(2.f * FShape::HalfV / Coarse) + 1;
	Ground.SetNumZeroed(GroundU * GroundV);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(JeepCourse), false, this);
	float Last = 25.f;
	TArray<FHitResult> Hits;
	for (int32 J = 0; J < GroundV; ++J)
	{
		for (int32 I = 0; I < GroundU; ++I)
		{
			const FVector P = ToUe(-FShape::HalfU + I * Coarse, -FShape::HalfV + J * Coarse, 0.f);
			Hits.Reset();
			GetWorld()->LineTraceMultiByObjectType(Hits, P + FVector(0, 0, 60000), P - FVector(0, 0, 5000), FCollisionObjectQueryParams(ECC_WorldStatic), Params);
			for (const FHitResult& H : Hits)
			{
				if (H.GetComponent() && H.GetComponent()->GetClass()->GetName().Contains(TEXT("Landscape"))) { Last = float(H.ImpactPoint.Z) * 0.01f; break; }
			}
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

float AJeepCourse::SurfaceAt(float U, float V) const { return GroundAt(U, V) + FShape::At(U, V).Height; }

void AJeepCourse::BuildTile(int32 U0, int32 V0, int32 Nu, int32 Nv, UMaterialInterface* Mat)
{
	TArray<FVector> Verts, Normals;
	TArray<FVector2D> Uv, Along;
	TArray<FLinearColor> Colors;
	TArray<FProcMeshTangent> Tangents;
	TArray<int32> Tris;
	const int32 Num = (Nu + 1) * (Nv + 1);
	Verts.Reserve(Num); Normals.Reserve(Num); Uv.Reserve(Num); Along.Reserve(Num); Colors.Reserve(Num); Tangents.Reserve(Num);
	TArray<bool> Seen;
	const FVector Origin = ToUe(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell, GroundAt(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell));
	// the picture of the ruts runs along the track without a seam: a whole number of repeats, counted from the middle of the tile
	const float Repeats = FMath::RoundToFloat(FShape::Length / 16.f) / FShape::Length;
	float MidS, MidD;
	FShape::Along(-FShape::HalfU + (U0 + Nu * 0.5f) * Cell, -FShape::HalfV + (V0 + Nv * 0.5f) * Cell, MidS, MidD);
	bool bAny = false;
	for (int32 J = 0; J <= Nv; ++J)
	{
		for (int32 I = 0; I <= Nu; ++I)
		{
			const float U = -FShape::HalfU + (U0 + I) * Cell, V = -FShape::HalfV + (V0 + J) * Cell;
			const FShape::FSample S = FShape::At(U, V);
			Verts.Add(ToUe(U, V, GroundAt(U, V) + S.Height) - Origin);
			// the same normals on both sides of a tile border: from the shape, not from the triangles
			constexpr float E = 0.4f;
			const float Du = (SurfaceAt(U + E, V) - SurfaceAt(U - E, V)) / (2.f * E), Dv = (SurfaceAt(U, V + E) - SurfaceAt(U, V - E)) / (2.f * E);
			Normals.Add(FVector(Dv, -Du, 1.f).GetSafeNormal());     // north = -V, east = +U
			Uv.Add(FVector2D(U, V) * 0.25f);
			Colors.Add(FLinearColor(S.Track, S.Rock, S.Soil, S.Cover));
			float Ts, Td, Cu, Cv, Du1, Dv1;
			FShape::Along(U, V, Ts, Td);
			FShape::Centre(Ts, Cu, Cv, Du1, Dv1);
			if (Ts - MidS > FShape::Length * 0.5f) Ts -= FShape::Length;
			else if (MidS - Ts > FShape::Length * 0.5f) Ts += FShape::Length;
			Along.Add(FVector2D(Ts * Repeats, Td / 14.f + 0.5f));
			if (S.Track > 0.02f)
			{
				const FVector T(-Dv1, Du1, 0.f), Out(Du1, Dv1, 0.f);      // driving direction and outwards (left of it), north = -V, east = +U
				Tangents.Add(FProcMeshTangent(T, (FVector::CrossProduct(FVector::UpVector, T) | Out) < 0.f));
			}
			else Tangents.Add(FProcMeshTangent(FVector(1, 0, 0), false));
			const bool bUp = S.Height > -0.33f;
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
	M->RegisterComponent();
	M->CreateMeshSection_LinearColor(0, Verts, Tris, Normals, Uv, Along, TArray<FVector2D>(), TArray<FVector2D>(), Colors, Tangents, true, false);
	if (Mat) M->SetMaterial(0, Mat);
	Tiles.Add(M);
}

void AJeepCourse::PlaceProps()
{
	auto Load = [](const TCHAR* N) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Jeep/Kit/SM_Jeep_%s.SM_Jeep_%s"), N, N), nullptr, LOAD_NoWarn | LOAD_Quiet); };
	UStaticMesh *Gate = Load(TEXT("Gate")), *Tyres = Load(TEXT("TyreStack")), *Arrow = Load(TEXT("Arrow"));
	auto Put = [this](UStaticMesh* Mesh, float U, float V, float Yaw)
	{
		if (!Mesh) return;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(Mesh);
		C->SetupAttachment(Root);
		C->SetWorldLocationAndRotation(ToUe(U, V, FMath::Max(SurfaceAt(U, V), GroundAt(U, V))), FRotator(0.f, Yaw, 0.f));
		C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		C->SetCollisionObjectType(ECC_WorldStatic);
		C->SetCollisionResponseToAllChannels(ECR_Ignore);
		C->RegisterComponent();
		Props.Add(C);
	};
	Put(Gate, FShape::GateU, -FShape::Radius, 90.f);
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
			Put(Arrow, U + Ou * 9.5f, V + Ov * 9.5f, Yaw - 36.f);
			Put(Tyres, U - Ou * 7.2f, V - Ov * 7.2f, I * 40.f);
		}
	}
	for (int32 I = 0; I < 6; ++I)
	{
		// both sides of the jumps
		static const float At[] = { 91.f, 101.f, 125.f, 17.f, 29.f, 53.f };
		float U, V, Du, Dv;
		FShape::Centre(At[I] + (I < 3 ? 0.f : 2.f * FShape::Straight + Curve), U, V, Du, Dv);
		for (const float Side : { -7.4f, 7.4f }) Put(Tyres, U + Dv * Side, V - Du * Side, I * 25.f + Side);
	}
}

void AJeepCourse::PlaceStones()
{
	// thrown out stones along both edges and at the foot of the mounds, one instanced mesh
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Fab/Megascans/3D/Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_32_yibmaat/Medium/SM_yibmaat_tier_2/StaticMeshes/SM_yibmaat_tier_2.SM_yibmaat_tier_2"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Mesh) return;
	UHierarchicalInstancedStaticMeshComponent* C = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, TEXT("Stones"));
	C->SetStaticMesh(Mesh);
	C->SetupAttachment(Root);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCullDistances(7000, 11000);
	C->bAffectDynamicIndirectLighting = false;
	C->bAffectDistanceFieldLighting = false;
	C->RegisterComponent();
	if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Jeep/Kit/M_JeepStone.M_JeepStone"), nullptr, LOAD_NoWarn | LOAD_Quiet)) C->SetMaterial(0, Mat);
	const float Size = FMath::Max(float(Mesh->GetBounds().BoxExtent.GetMax()) * 2.f, 1.f), Low = float(Mesh->GetBoundingBox().Min.Z);
	FRandomStream R(41);
	TArray<FTransform> At;
	auto Stone = [&](float U, float V, float Cm)
	{
		const float K = Cm / Size;
		const FQuat Q = FRotator(R.FRandRange(-25.f, 25.f), R.FRandRange(0.f, 360.f), R.FRandRange(-25.f, 25.f)).Quaternion();
		At.Add(FTransform(Q, ToUe(U, V, FMath::Max(SurfaceAt(U, V), GroundAt(U, V))) - FVector(0, 0, Low * K + Cm * 0.28f), FVector(K, K, K * R.FRandRange(0.6f, 0.95f))));
	};
	for (float S = 0.f; S < FShape::Length; S += R.FRandRange(0.5f, 1.5f))
	{
		float U, V, Du, Dv;
		FShape::Centre(S, U, V, Du, Dv);
		const float D = (R.FRand() < 0.5f ? -1.f : 1.f) * (FShape::HalfWidth + 0.2f + 2.6f * R.FRand() * R.FRand());
		// a big one now and then, most are the size of a fist
		Stone(U + Dv * D, V - Du * D, 5.f + 34.f * FMath::Pow(R.FRand(), 5.f));
	}
	for (int32 I = 0; I < 1500; ++I)
	{
		const float U = R.FRandRange(-75.f, 90.f), V = R.FRandRange(-38.f, 38.f);
		const FShape::FSample S = FShape::At(U, V);
		if (S.Soil > 0.05f && S.Track < 0.01f && (S.Soil < 0.9f || R.FRand() < 0.2f)) Stone(U, V, 6.f + 40.f * FMath::Pow(R.FRand(), 4.f));
	}
	C->AddInstances(At, false, true);
}

void AJeepCourse::BeginPlay()
{
	Super::BeginPlay();
	const double T0 = FPlatformTime::Seconds();
	SampleGround();
	UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Jeep/Kit/M_JeepCourse.M_JeepCourse"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	const int32 Nu = FMath::RoundToInt32(2.f * FShape::HalfU / Cell), Nv = FMath::RoundToInt32(2.f * FShape::HalfV / Cell);
	for (int32 V = 0; V < Nv; V += TileCells)
	{
		for (int32 U = 0; U < Nu; U += TileCells) BuildTile(U, V, FMath::Min(TileCells, Nu - U), FMath::Min(TileCells, Nv - V), Mat);
	}
	PlaceProps();
	PlaceStones();
	UE_LOG(LogTemp, Display, TEXT("JeepCourse: %d tiles, %d props, ground %.1f m at the start, %.0f ms"), Tiles.Num(), Props.Num(), GroundAt(FShape::StartU, FShape::StartV), (FPlatformTime::Seconds() - T0) * 1000.0);
}

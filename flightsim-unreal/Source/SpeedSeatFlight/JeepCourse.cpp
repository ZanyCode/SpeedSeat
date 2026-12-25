#include "JeepCourse.h"
#include "JeepCourseShape.h"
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
	return bTree ? FShape::Inside(U, V) > 0.f : FShape::At(U, V).Height > -0.2f;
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
	TArray<FVector2D> Uv;
	TArray<FLinearColor> Colors;
	TArray<FProcMeshTangent> Tangents;
	TArray<int32> Tris;
	const int32 Num = (Nu + 1) * (Nv + 1);
	Verts.Reserve(Num); Normals.Reserve(Num); Uv.Reserve(Num); Colors.Reserve(Num); Tangents.Reserve(Num);
	TArray<bool> Seen;
	const FVector Origin = ToUe(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell, GroundAt(-FShape::HalfU + U0 * Cell, -FShape::HalfV + V0 * Cell));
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
			Tangents.Add(FProcMeshTangent(FVector(1, 0, 0), false));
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
	M->CreateMeshSection_LinearColor(0, Verts, Tris, Normals, Uv, Colors, Tangents, true, false);
	if (Mat) M->SetMaterial(0, Mat);
	Tiles.Add(M);
}

void AJeepCourse::PlaceProps()
{
	auto Load = [](const TCHAR* N) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Jeep/SM_Jeep_%s.SM_Jeep_%s"), N, N), nullptr, LOAD_NoWarn | LOAD_Quiet); };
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

void AJeepCourse::BeginPlay()
{
	Super::BeginPlay();
	const double T0 = FPlatformTime::Seconds();
	SampleGround();
	UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Jeep/M_JeepCourse.M_JeepCourse"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	const int32 Nu = FMath::RoundToInt32(2.f * FShape::HalfU / Cell), Nv = FMath::RoundToInt32(2.f * FShape::HalfV / Cell);
	for (int32 V = 0; V < Nv; V += TileCells)
	{
		for (int32 U = 0; U < Nu; U += TileCells) BuildTile(U, V, FMath::Min(TileCells, Nu - U), FMath::Min(TileCells, Nv - V), Mat);
	}
	PlaceProps();
	UE_LOG(LogTemp, Display, TEXT("JeepCourse: %d tiles, %d props, ground %.1f m at the start, %.0f ms"), Tiles.Num(), Props.Num(), GroundAt(FShape::StartU, FShape::StartV), (FPlatformTime::Seconds() - T0) * 1000.0);
}

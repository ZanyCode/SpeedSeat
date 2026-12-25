#include "FlightObstacles.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"

int32 FFlightObstacles::PlantVersion = 0;

namespace
{
	constexpr float CellCm = 3200.f;

	/** Trunk and crown of the plants from Tools/build_vegetation.py (m at scale 1, UE axes). */
	struct FTreeShape
	{
		const TCHAR* Mesh;
		float TrunkTop, TrunkR;      // height of the trunk (with the thick limbs in the crown), mean radius
		float LeanX, LeanY;          // sideways offset of its top; grows with (height / top)^1.7
		float CrownZ, CrownR, CrownH, Leaves;   // crown centre, radius, half height, density
	};
	const FTreeShape Shapes[] = {
		{ TEXT("SM_Palm_A"), 16.0f, 0.25f, 1.91f, -2.15f, 15.5f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_Palm_B"), 19.0f, 0.25f, 5.85f, 1.66f, 18.5f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_Palm_C"), 12.5f, 0.25f, 0.08f, -1.00f, 12.0f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_Palm_D"), 22.0f, 0.25f, 0.87f, -9.86f, 21.5f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_RainTree_A"), 14.0f, 0.42f, 0.f, 0.f, 14.2f, 8.5f, 6.0f, 0.9f },
		{ TEXT("SM_RainTree_B"), 11.5f, 0.34f, 0.f, 0.f, 11.7f, 7.0f, 5.0f, 0.9f },
		{ TEXT("SM_RainTree_C"), 16.5f, 0.48f, 0.f, 0.f, 16.4f, 9.5f, 6.8f, 0.9f },
		{ TEXT("SM_Kapok"), 28.0f, 0.75f, 0.f, 0.f, 26.8f, 12.5f, 5.5f, 0.9f },
		{ TEXT("SM_FlameTree"), 8.0f, 0.21f, 0.f, 0.f, 8.4f, 6.2f, 2.8f, 0.8f },
		{ TEXT("SM_TreeFern_A"), 4.6f, 0.13f, 0.1f, -0.25f, 4.8f, 2.2f, 1.0f, 0.3f },
		{ TEXT("SM_TreeFern_B"), 4.6f, 0.13f, 0.1f, -0.25f, 4.8f, 2.2f, 1.0f, 0.3f },
		// red mangroves: the "trunk" is the stilt-root tangle around the stems
		{ TEXT("SM_Mangrove_A"), 3.6f, 1.2f, 0.f, 0.f, 5.1f, 4.5f, 1.4f, 0.95f },
		{ TEXT("SM_Mangrove_B"), 4.5f, 1.4f, 0.f, 0.f, 6.2f, 5.2f, 1.7f, 0.95f },
		{ TEXT("SM_Mangrove_C"), 2.8f, 1.0f, 0.f, 0.f, 3.9f, 3.6f, 1.1f, 0.95f },
		{ TEXT("SM_MangroveFringe"), 2.2f, 0.8f, 0.f, 0.f, 2.5f, 1.5f, 0.5f, 0.6f },
		// dead mangrove still standing in the swamp: trunk on its stilt roots, a few bare limbs, no leaves
		{ TEXT("SM_DeadSnag"), 4.7f, 0.9f, 0.f, 0.f, 4.0f, 1.2f, 0.6f, 0.f },
	};

	int32 ShapeOf(const UStaticMesh* M)
	{
		if (M)
		{
			const FString N = M->GetName();
			for (int32 i = 0; i < UE_ARRAY_COUNT(Shapes); ++i) if (N == Shapes[i].Mesh) return i;
		}
		return INDEX_NONE;
	}

	FVector ToUe(const FVector& Ned) { return FVector(Ned.X, Ned.Y, -Ned.Z) * 100.f; }
	FVector ToNed(const FVector& Ue) { return FVector(Ue.X, Ue.Y, -Ue.Z) * 0.01f; }
	FVector DirToNed(const FVector& Ue) { return FVector(Ue.X, Ue.Y, -Ue.Z); }

	bool IsGround(const FHitResult& H)
	{
		const AActor* A = H.GetActor();
		const UPrimitiveComponent* C = H.GetComponent();
		return !C || C->GetClass()->GetName().Contains(TEXT("Landscape")) || C->ComponentHasTag(TEXT("Runway")) || (A && (A->ActorHasTag(TEXT("Runway")) || A->ActorHasTag(TEXT("Ocean"))));
	}

	/** How much (N s) the thing can take: 0 = too small to matter, 1e9 = a wall. bPole: thin and upright. */
	float ToughnessOf(const FHitResult& H, bool& bPole)
	{
		bPole = false;
		const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(H.GetComponent());
		const UStaticMesh* M = C ? C->GetStaticMesh() : nullptr;
		if (!M) return 1e9f;
		FTransform T = C->GetComponentTransform();
		if (const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C)) I->GetInstanceTransform(H.Item, T, true);
		const FVector E = FVector(M->GetBounds().BoxExtent) * T.GetScale3D().GetAbs() * 0.01f;   // half size, m
		const FString N = M->GetName();
		if (N.StartsWith(TEXT("SM_Jeep_"))) return 1e9f;                                       // gate, boards and tyres of the jeep course
		if (N.Contains(TEXT("fence"))) return 2000.f;
		if (N.Contains(TEXT("windsock"))) { bPole = true; return 9000.f; }
		if (N.StartsWith(TEXT("SM_Cessna"))) return 25000.f;                                     // the parked ones
		if (FMath::Max(E.X, E.Y) < 0.5f && E.Z > 1.5f) { bPole = true; return 9000.f; }          // lamp posts, masts
		const float R = float(E.Size());
		return R < 0.45f ? 0.f : R < 1.3f ? 1500.f : R < 3.2f ? 20000.f : 1e9f;
	}
}

bool FFlightObstacles::IsPlant(const UStaticMesh* Mesh)
{
	return Mesh && Mesh->GetPathName().Contains(TEXT("/Flight/Vegetation/"));
}

void FFlightObstacles::BuildTrees(UWorld* W)
{
	const double T0 = FPlatformTime::Seconds();
	BuiltVersion = PlantVersion;
	Trees.Reset();
	Grid.Reset();
	NearTrees.Reset();
	for (TActorIterator<AActor> It(W); It; ++It)
	{
		TInlineComponentArray<UInstancedStaticMeshComponent*> Comps(*It);
		for (UInstancedStaticMeshComponent* C : Comps)
		{
			if (!IsPlant(C->GetStaticMesh())) continue;
			// the leaves would otherwise count as ground and walls in the exact traces
			if (C->GetCollisionEnabled() != ECollisionEnabled::NoCollision) C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			const int32 Shape = ShapeOf(C->GetStaticMesh());
			if (Shape == INDEX_NONE) continue;
			const int32 N = C->GetInstanceCount();
			Trees.Reserve(Trees.Num() + N);
			for (int32 i = 0; i < N; ++i)
			{
				FTransform T;
				if (!C->GetInstanceTransform(i, T, true)) continue;
				const FVector L = T.GetLocation();
				Grid.FindOrAdd(FIntPoint(FMath::FloorToInt32(L.X / CellCm), FMath::FloorToInt32(L.Y / CellCm))).Add(Trees.Num());
				Trees.Add({ FVector3f(L), FQuat4f(T.GetRotation()), float(T.GetScale3D().Z), Shape });
			}
		}
	}
	UE_LOG(LogTemp, Display, TEXT("FlightObstacles: %d trees in %d cells, %.0f ms"), Trees.Num(), Grid.Num(), (FPlatformTime::Seconds() - T0) * 1000.0);
}

void FFlightObstacles::Gather(UWorld* W, const AActor* InSelf, const FVector& PosNed, float Reach)
{
	World = W;
	Self = InSelf;
	if (BuiltVersion != PlantVersion) BuildTrees(W);

	const FVector P = ToUe(PosNed);
	const float R = Reach * 100.f;
	NearTrees.Reset();
	const float Side = R + 2200.f;   // the widest crown and the strongest lean at the largest scale
	const FIntPoint C0(FMath::FloorToInt32((P.X - Side) / CellCm), FMath::FloorToInt32((P.Y - Side) / CellCm));
	const FIntPoint C1(FMath::FloorToInt32((P.X + Side) / CellCm), FMath::FloorToInt32((P.Y + Side) / CellCm));
	for (int32 X = C0.X; X <= C1.X; ++X)
	{
		for (int32 Y = C0.Y; Y <= C1.Y; ++Y)
		{
			const TArray<int32>* Cell = Grid.Find(FIntPoint(X, Y));
			if (!Cell) continue;
			for (const int32 I : *Cell)
			{
				const FTree& T = Trees[I];
				const FTreeShape& S = Shapes[T.Shape];
				const float Top = (S.CrownZ + S.CrownH) * T.Scale * 100.f;
				const float Wide = (S.CrownR + FMath::Abs(S.LeanX) + FMath::Abs(S.LeanY)) * T.Scale * 100.f + R;
				if (P.Z - R > T.Loc.Z + Top || P.Z + R < T.Loc.Z - 300.f) continue;
				if (FMath::Square(P.X - T.Loc.X) + FMath::Square(P.Y - T.Loc.Y) < FMath::Square(Wide)) NearTrees.Add(I);
			}
		}
	}

	bSolidNear = false;
	TArray<FOverlapResult> Over;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FlightObstaclesNear), true, InSelf);
	FCollisionObjectQueryParams Types;
	Types.AddObjectTypesToQuery(ECC_WorldStatic);
	Types.AddObjectTypesToQuery(ECC_WorldDynamic);
	W->OverlapMultiByObjectType(Over, P, FQuat::Identity, Types, FCollisionShape::MakeSphere(R), Params);
	for (const FOverlapResult& O : Over)
	{
		const UPrimitiveComponent* C = O.GetComponent();
		const AActor* A = O.GetActor();
		if (!C || C->GetClass()->GetName().Contains(TEXT("Landscape")) || C->ComponentHasTag(TEXT("Runway")) || (A && A->ActorHasTag(TEXT("Runway")))) continue;
		bSolidNear = true;
		break;
	}
}

bool FFlightObstacles::Query(const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit) const
{
	return QueryTrees(A, B, V, Radius, Hit) || (bSolidNear && QuerySolids(A, B, V, Hit));
}

bool FFlightObstacles::QueryTrees(const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit) const
{
	for (const int32 I : NearTrees)
	{
		const FTree& T = Trees[I];
		const FTreeShape& S = Shapes[T.Shape];
		const FTransform Tf(FQuat(T.Rot), FVector(T.Loc), FVector(T.Scale));
		// the part in the tree's own frame (m), so that lean and tilt come for free
		const FVector La = Tf.InverseTransformPosition(ToUe(A)) * 0.01f, Lb = Tf.InverseTransformPosition(ToUe(B)) * 0.01f;
		const float R = S.TrunkR + Radius / T.Scale;
		if (FMath::Min(La.Z, Lb.Z) > S.TrunkTop + R || FMath::Max(La.Z, Lb.Z) < -1.f) continue;
		auto Trunk = [&S](float K) { const float L = FMath::Pow(K, 1.7f); return FVector(S.LeanX * L, S.LeanY * L, S.TrunkTop * K); };
		constexpr int32 Pieces = 5;
		for (int32 K = 0; K < Pieces; ++K)
		{
			FVector OnPart, OnTrunk;
			FMath::SegmentDistToSegmentSafe(La, Lb, Trunk(float(K) / Pieces), Trunk(float(K + 1) / Pieces), OnPart, OnTrunk);
			const FVector D = OnPart - OnTrunk;
			if (D.SizeSquared() > R * R) continue;
			Hit.Point = ToNed(Tf.TransformPosition(OnPart * 100.f));
			FVector N = DirToNed(Tf.TransformVectorNoScale(D.GetSafeNormal()));
			// dead centre, or already past the middle within one step: straight back
			if (D.SizeSquared() < 1e-6f || FVector::DotProduct(N, V) > 0.3f * V.Size()) N = -V.GetSafeNormal();
			Hit.Normal = N.IsNearlyZero() ? FVector(0, 0, -1) : N;
			Hit.MaxImpulse = 3.3e5f * FMath::Square(S.TrunkR * T.Scale);   // a palm costs ~20 m/s, a rain tree stops the aircraft
			Hit.Id = uint64(I) + 1;
			return true;
		}
	}
	return false;
}

bool FFlightObstacles::QuerySolids(const FVector& A, const FVector& B, const FVector& V, FObstacleHit& Hit) const
{
	const UWorld* W = World.Get();
	if (!W) return false;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FlightObstacles), true, Self.Get());   // the real triangles: gates and hangars stay open
	FCollisionObjectQueryParams Types;
	Types.AddObjectTypesToQuery(ECC_WorldStatic);
	Types.AddObjectTypesToQuery(ECC_WorldDynamic);
	TArray<FHitResult> Hits;
	const FVector Dir = V.GetSafeNormal();

	auto Take = [&](const FVector& From, const FVector& To, bool bAlongPart)
	{
		Hits.Reset();
		W->LineTraceMultiByObjectType(Hits, ToUe(From), ToUe(To), Types, Params);
		for (const FHitResult& H : Hits)
		{
			if (IsGround(H)) continue;
			bool bPole = false;
			const float Tough = ToughnessOf(H, bPole);
			if (Tough <= 0.f) continue;
			FVector N = DirToNed(FVector(H.ImpactNormal));
			const FVector P = ToNed(FVector(H.ImpactPoint));
			if (bAlongPart && FMath::Abs(FVector::DotProduct(N, Dir)) < 0.3f)
			{
				// the part reaches into it from the side: a mast or the corner of a house stops it, a wall that the
				// wing tip only scrapes pushes it away
				if (bPole || FVector::Dist(P, To) > 0.3f) N = -Dir;
			}
			Hit.Point = P;
			Hit.Normal = N.GetSafeNormal();
			Hit.MaxImpulse = Tough;
			Hit.Id = (uint64(H.GetComponent()->GetUniqueID()) << 32) | uint64(uint32(H.Item + 1)) | (1ull << 63);
			return true;
		}
		return false;
	};
	// where the ends and the middle of the part go in this step, then along the part
	const FVector Back = V * 0.008f + Dir * 0.05f, Ahead = V * 0.004f + Dir * 0.05f;
	for (const float K : { 0.f, 0.5f, 1.f })
	{
		const FVector P = FMath::Lerp(A, B, K);
		if (Take(P - Back, P + Ahead, false)) return true;
	}
	return Take(A, B, true);
}

float FFlightObstacles::Foliage(const FVector& P) const
{
	const FVector Pu = ToUe(P);
	for (const int32 I : NearTrees)
	{
		const FTree& T = Trees[I];
		const FTreeShape& S = Shapes[T.Shape];
		const FVector L = FTransform(FQuat(T.Rot), FVector(T.Loc), FVector(T.Scale)).InverseTransformPosition(Pu) * 0.01f - FVector(S.LeanX, S.LeanY, S.CrownZ);
		if (FMath::Square(L.X / S.CrownR) + FMath::Square(L.Y / S.CrownR) + FMath::Square(L.Z / S.CrownH) < 1.f) return S.Leaves;
	}
	return 0.f;
}

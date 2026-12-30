#include "FlightObstacles.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"

int32 FFlightObstacles::PlantVersion = 0;
TArray<TWeakObjectPtr<ULevel>> FFlightObstacles::Added;

namespace
{
	constexpr float CellCm = 3200.f;
	constexpr float WidestCm = 3800.f;      // the widest crown (kapok) and the strongest lean at the largest scale of the scatter rules

	/** Trunk and crown of the plants from Tools/build_vegetation.py (m at scale 1, UE axes). */
	struct FTreeShape
	{
		const TCHAR* Mesh;
		float TrunkTop, TrunkR;      // height of the trunk (with the thick limbs in the crown), mean radius
		float LeanX, LeanY;          // sideways offset of its top; grows with (height / top)^1.7
		float CrownZ, CrownR, CrownH, Leaves;   // crown centre, radius, half height, density
	};
	const FTreeShape Shapes[] = {
		{ TEXT("SM_Palm_A"), 16.0f, 0.17f, 1.06f, -1.19f, 15.5f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_Palm_B"), 19.0f, 0.17f, 4.02f, 1.14f, 18.5f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_Palm_C"), 12.5f, 0.17f, 0.30f, -3.75f, 12.0f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_Palm_D"), 22.0f, 0.17f, 0.31f, -3.51f, 21.5f, 5.5f, 2.2f, 0.35f },
		{ TEXT("SM_PalmYoung_B"), 0.95f, 0.25f, 0.f, 0.f, 2.6f, 2.5f, 1.9f, 0.35f },      // SM_PalmYoung_A has no trunk, only leaves
		{ TEXT("SM_RainTree_A"), 10.0f, 0.42f, 0.3f, 0.4f, 14.5f, 10.0f, 7.2f, 0.9f },
		{ TEXT("SM_RainTree_B"), 10.0f, 0.36f, 0.f, 0.f, 13.0f, 10.0f, 3.8f, 0.9f },
		{ TEXT("SM_RainTree_C"), 14.0f, 0.42f, 0.2f, -0.2f, 19.5f, 8.0f, 8.5f, 0.9f },
		{ TEXT("SM_Kapok"), 30.0f, 0.70f, 0.f, 0.f, 32.5f, 13.5f, 5.5f, 0.9f },
		{ TEXT("SM_FlameTree"), 6.0f, 0.23f, 0.f, 0.f, 8.2f, 7.3f, 2.8f, 0.8f },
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

	/** Trunks, branches and roots one by one, for the model plane (m at scale 1, UE axes). */
	struct FLimb { float Ax, Ay, Az, Bx, By, Bz, Ra, Rb; };
	struct FLimbSet { const TCHAR* Mesh; const FLimb* Limbs; int32 Num; };
#include "TreeLimbs.inl"

	/** Ball around all limbs of a set, m at scale 1. */
	const TArray<FVector4f>& LimbBounds()
	{
		static const TArray<FVector4f> B = []
		{
			TArray<FVector4f> Out;
			for (const FLimbSet& S : LimbSets)
			{
				FBox3f Box(ForceInit);
				for (int32 i = 0; i < S.Num; ++i)
				{
					const FLimb& L = S.Limbs[i];
					Box += FBox3f::BuildAABB(FVector3f(L.Ax, L.Ay, L.Az), FVector3f(L.Ra));
					Box += FBox3f::BuildAABB(FVector3f(L.Bx, L.By, L.Bz), FVector3f(L.Rb));
				}
				const FVector3f C = Box.GetCenter();
				Out.Add(FVector4f(C.X, C.Y, C.Z, Box.GetExtent().Size()));
			}
			return Out;
		}();
		return B;
	}

	int32 LimbsOf(const UStaticMesh* M)
	{
		const FString N = M ? M->GetName() : FString();
		for (int32 i = 0; i < UE_ARRAY_COUNT(LimbSets); ++i) if (N == LimbSets[i].Mesh) return i;
		return INDEX_NONE;
	}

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

FCollisionObjectQueryParams FFlightObstacles::Solid()
{
	FCollisionObjectQueryParams Types;
	Types.AddObjectTypesToQuery(ECC_WorldStatic);
	Types.AddObjectTypesToQuery(ECC_WorldDynamic);
	return Types;
}

bool FFlightObstacles::TraceGround(const UWorld* W, FHitResult& Hit, const FVector& From, const FVector& To, FCollisionQueryParams Params)
{
	for (int32 i = 0; i < 3; ++i)
	{
		if (!W->LineTraceSingleByObjectType(Hit, From, To, Solid(), Params)) return false;
		const UInstancedStaticMeshComponent* C = Cast<UInstancedStaticMeshComponent>(Hit.GetComponent());
		if (!C || !C->GetStaticMesh() || C->GetStaticMesh()->GetBounds().SphereRadius > 60.f) return true;
		Params.AddIgnoredComponent(C);
	}
	return true;
}

bool FFlightObstacles::TrunkPoint(const UStaticMesh* Mesh, float Share, FVector& Local)
{
	if (!Mesh) return false;
	for (const FTreeShape& S : Shapes)
	{
		if (Mesh->GetName() != S.Mesh) continue;
		const float L = FMath::Pow(Share, 1.7f);
		Local = FVector(S.LeanX * L, S.LeanY * L, S.TrunkTop * Share) * 100.f;
		return true;
	}
	return false;
}

bool FFlightObstacles::IsPlant(const UStaticMesh* Mesh)
{
	return Mesh && Mesh->GetPathName().Contains(TEXT("/Flight/Vegetation/"));
}

int32 FFlightObstacles::AddTrees(UStaticMeshComponent* C, int32 From, int32 Most)
{
	if (!C || !IsPlant(C->GetStaticMesh())) return 0;
	const UInstancedStaticMeshComponent* Many = Cast<UInstancedStaticMeshComponent>(C);
	// the leaves would otherwise count as ground and walls in the exact traces
	if (C->GetCollisionEnabled() != ECollisionEnabled::NoCollision) C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	const int32 Shape = ShapeOf(C->GetStaticMesh());
	const int32 Limbs = LimbsOf(C->GetStaticMesh());
	if (Shape == INDEX_NONE && Limbs == INDEX_NONE) return 0;
	const int32 End = FMath::Min(Many ? Many->GetInstanceCount() : 1, Most < MAX_int32 - From ? From + Most : MAX_int32);
	if (From == 0) Trees.Reserve(Trees.Num() + (Many ? Many->GetInstanceCount() : 1));
	for (int32 i = From; i < End; ++i)
	{
		FTransform T = C->GetComponentTransform();
		if (Many && !Many->GetInstanceTransform(i, T, true)) continue;
		const FVector L = T.GetLocation();
		Grid.FindOrAdd(FIntPoint(FMath::FloorToInt32(L.X / CellCm), FMath::FloorToInt32(L.Y / CellCm))).Add(Trees.Num());
		Trees.Add({ FVector3f(L), FQuat4f(T.GetRotation()), float(T.GetScale3D().Z), Shape, Limbs });
	}
	return FMath::Max(End - From, 0);
}

void FFlightObstacles::UpdateTrees(UWorld* W)
{
	if (BuiltVersion != PlantVersion) { BuildTrees(W); return; }
	for (; AddedSeen < Added.Num(); ++AddedSeen)
	{
		const ULevel* L = Added[AddedSeen].Get();
		if (!L || L->GetWorld() != W) continue;
		for (AActor* A : L->Actors)
		{
			if (!A) continue;
			TInlineComponentArray<UStaticMeshComponent*> Comps(A);
			for (UStaticMeshComponent* C : Comps)
			{
				if (IsPlant(C->GetStaticMesh())) Pending.Add(C);
			}
		}
	}
	for (int32 Left = 1000; Left > 0 && Pending.Num() > 0;)
	{
		const int32 N = AddTrees(Pending.Last().Get(), PendingAt, Left);
		PendingAt += N;
		Left -= FMath::Max(N, 1);
		if (Left > 0) { Pending.Pop(); PendingAt = 0; }          // fewer than allowed: this one is complete
	}
}

void FFlightObstacles::BuildTrees(UWorld* W)
{
	const double T0 = FPlatformTime::Seconds();
	BuiltVersion = PlantVersion;
	AddedSeen = Added.Num();
	Pending.Reset();
	PendingAt = 0;
	Trees.Reset();
	Grid.Reset();
	NearTrees.Reset();
	NearLimbs.Reset();
	for (TActorIterator<AActor> It(W); It; ++It)
	{
		TInlineComponentArray<UStaticMeshComponent*> Comps(*It);      // most are instances, a few stand alone (the palms of the hammock)
		for (UStaticMeshComponent* C : Comps)
		{
			AddTrees(C, 0, MAX_int32);
		}
	}
	UE_LOG(LogTemp, Display, TEXT("FlightObstacles: %d trees in %d cells, %.0f ms"), Trees.Num(), Grid.Num(), (FPlatformTime::Seconds() - T0) * 1000.0);
}

void FFlightObstacles::Gather(UWorld* W, const AActor* InSelf, const FVector& PosNed, float Reach)
{
	World = W;
	Self = InSelf;
	UpdateTrees(W);

	const FVector P = ToUe(PosNed);
	const float R = Reach * 100.f;
	NearTrees.Reset();
	const float Side = R + WidestCm;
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
				if (T.Shape == INDEX_NONE) continue;
				const FTreeShape& S = Shapes[T.Shape];
				const float Top = (S.CrownZ + S.CrownH) * T.Scale * 100.f;
				const float Wide = (S.CrownR + FMath::Abs(S.LeanX) + FMath::Abs(S.LeanY)) * T.Scale * 100.f + R;
				if (P.Z - R > T.Loc.Z + Top || P.Z + R < T.Loc.Z - 300.f) continue;
				if (FMath::Square(P.X - T.Loc.X) + FMath::Square(P.Y - T.Loc.Y) < FMath::Square(Wide)) NearTrees.Add(I);
			}
		}
	}

	FindSolids(W, P, R);
}

void FFlightObstacles::FindSolids(UWorld* W, const FVector& P, float R)
{
	bSolidNear = false;
	TArray<FOverlapResult> Over;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FlightObstaclesNear), true, Self.Get());
	const FCollisionObjectQueryParams Types = Solid();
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
			Hit.MaxImpulse = 3.3e5f * FMath::Square(FMath::Max(S.TrunkR, 0.25f) * T.Scale);   // a palm costs ~20 m/s, a rain tree stops the aircraft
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
	const FCollisionObjectQueryParams Types = Solid();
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

// ------------------------------------------------------------------------------------------------ model plane ---

void FFlightObstacles::GatherSmall(UWorld* W, const AActor* InSelf, const FVector& PosNed, float Reach)
{
	World = W;
	Self = InSelf;
	UpdateTrees(W);
	const FVector P = ToUe(PosNed);
	const float R = Reach * 100.f;
	NearTrees.Reset();      // Foliage() looks at these
	NearLimbs.Reset();
	const float Side = R + WidestCm;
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
				const FVector D = P - FVector(T.Loc);
				if (T.Shape != INDEX_NONE)
				{
					const FTreeShape& S = Shapes[T.Shape];
					const float Wide = (S.CrownR + FMath::Abs(S.LeanX) + FMath::Abs(S.LeanY)) * T.Scale * 100.f + R;
					if (FMath::Square(D.X) + FMath::Square(D.Y) < FMath::Square(Wide)) NearTrees.Add(I);
				}
				if (T.Limbs != INDEX_NONE)
				{
					const FVector4f& B = LimbBounds()[T.Limbs];
					const FVector C = FVector(FQuat4f(T.Rot).RotateVector(FVector3f(B.X, B.Y, B.Z))) * (T.Scale * 100.f);
					if (FVector::DistSquared(D, C) < FMath::Square(B.W * T.Scale * 100.f + R)) NearLimbs.Add(I);
				}
			}
		}
	}
	FindSolids(W, P, R);
}

bool FFlightObstacles::QueryLimbs(const FVector& P, float Radius, FObstacleHit& Hit, float Thinnest) const
{
	const FVector Pu = ToUe(P);
	float Best = 0.f;
	for (const int32 I : NearLimbs)
	{
		const FTree& T = Trees[I];
		const FTransform Tf(FQuat(T.Rot), FVector(T.Loc), FVector(T.Scale));
		const FVector3f L(Tf.InverseTransformPosition(Pu) * 0.01);      // the ball in the tree's own frame, m
		const float R = Radius / T.Scale;
		const FVector4f& Bd = LimbBounds()[T.Limbs];
		if (FVector3f::DistSquared(L, FVector3f(Bd.X, Bd.Y, Bd.Z)) > FMath::Square(Bd.W + R)) continue;
		const FLimbSet& Set = LimbSets[T.Limbs];
		for (int32 K = 0; K < Set.Num; ++K)
		{
			const FLimb& M = Set.Limbs[K];
			if (FMath::Max(M.Ra, M.Rb) * T.Scale < Thinnest) continue;
			const FVector3f A(M.Ax, M.Ay, M.Az), AB(M.Bx - M.Ax, M.By - M.Ay, M.Bz - M.Az);
			const float U = FMath::Clamp(FVector3f::DotProduct(L - A, AB) / FMath::Max(AB.SizeSquared(), 1e-6f), 0.f, 1.f);
			const FVector3f D = L - (A + AB * U);
			const float Touch = FMath::Lerp(M.Ra, M.Rb, U) + R, D2 = D.SizeSquared();
			if (D2 >= Touch * Touch) continue;
			const float Dist = FMath::Sqrt(D2), Deep = (Touch - Dist) * T.Scale;
			if (Deep <= Best) continue;
			Best = Deep;
			// dead centre: out to any side of the limb
			FVector3f N = Dist > 1e-4f ? D / Dist : FVector3f::CrossProduct(AB, FMath::Abs(AB.Z) > 0.7f * AB.Size() ? FVector3f(1, 0, 0) : FVector3f(0, 0, 1)).GetSafeNormal();
			Hit.Normal = DirToNed(Tf.TransformVectorNoScale(FVector(N)));
			Hit.Point = P - Hit.Normal * Radius;
			Hit.Depth = Deep;
			Hit.MaxImpulse = 1e9f;
			Hit.Id = uint64(I) + 1;
		}
	}
	return Best > 0.f;
}

bool FFlightObstacles::IsFree(UWorld* W, const AActor* InSelf, const FVector& P, float Radius, bool bOpenSky)
{
	UpdateTrees(W);
	const FVector Pu = ToUe(P);
	const FIntPoint Mid(FMath::FloorToInt32(Pu.X / CellCm), FMath::FloorToInt32(Pu.Y / CellCm));
	for (int32 K = 0; K < 9; ++K)
	{
		const TArray<int32>* Cell = Grid.Find(Mid + FIntPoint(K % 3 - 1, K / 3 - 1));
		if (!Cell) continue;
		for (const int32 I : *Cell)
		{
			const FTree& T = Trees[I];
			if (T.Shape == INDEX_NONE) continue;
			const FTreeShape& S = Shapes[T.Shape];
			const FVector L = FQuat(T.Rot).UnrotateVector(Pu - FVector(T.Loc)) * 0.01 / T.Scale;
			if (L.Z < -1.0 || L.Z > S.TrunkTop) continue;
			const double Lean = FMath::Pow(FMath::Max(L.Z, 0.0) / S.TrunkTop, 1.7);
			if (FVector2D(L.X - S.LeanX * Lean, L.Y - S.LeanY * Lean).Size() < S.TrunkR + Radius / T.Scale) return false;
		}
	}
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(FlightObstaclesFree), true, InSelf);
	auto Counts = [](const FHitResult& H) { bool bPole = false; return IsGround(H) || ToughnessOf(H, bPole) >= 5000.f; };
	TArray<FHitResult> Touch, In, Out;
	W->SweepMultiByObjectType(Touch, Pu, Pu + FVector(0, 0, 1), FQuat::Identity, Solid(), FCollisionShape::MakeSphere(Radius * 100.f), Params);
	for (const FHitResult& H : Touch) if (!IsGround(H) && Counts(H)) return false;      // the wheels stand on the ground, the ball may be close to it
	// deep inside no face is near: a ray from the sky gets in, but none gets out, as faces only count from outside
	const FVector Sky = Pu + FVector(0, 0, 30000);
	W->LineTraceMultiByObjectType(In, Sky, Pu, Solid(), Params);
	if (In.Num() > 0 && !bOpenSky) W->LineTraceMultiByObjectType(Out, Pu, Sky, Solid(), Params);
	for (const FHitResult& H : In)
	{
		if (!Counts(H) || (H.GetActor() && H.GetActor()->ActorHasTag(TEXT("Ocean")))) continue;
		if (!Out.ContainsByPredicate([&](const FHitResult& O) { return O.GetComponent() == H.GetComponent() && O.Item == H.Item; })) return false;
	}
	return true;
}

bool FFlightObstacles::QueryBall(const FVector& P, const FVector& V, float Radius, FObstacleHit& Hit, float Thinnest, float MinTough) const
{
	if (QueryLimbs(P, Radius, Hit, Thinnest)) return true;
	const UWorld* W = World.Get();
	if (!bSolidNear || !W) return false;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(FlightObstaclesBall), true, Self.Get());   // the real triangles
	const FCollisionObjectQueryParams Types = Solid();
	const FVector Dir = V.SizeSquared() > 1e-4 ? V.GetSafeNormal() : FVector(0, 0, 1);
	const FVector From = P - (V * 0.005 + Dir * 0.02), To = P + Dir * 0.005;
	TArray<FHitResult> Hits;
	W->SweepMultiByObjectType(Hits, ToUe(From), ToUe(To), FQuat::Identity, Types, FCollisionShape::MakeSphere(Radius * 100.f), Params);
	for (const FHitResult& H : Hits)
	{
		if (IsGround(H)) continue;      // the ground is the flight model's own business
		bool bPole = false;
		if (MinTough > 0.f && ToughnessOf(H, bPole) < MinTough) continue;
		const FVector N = DirToNed(FVector(H.bStartPenetrating ? H.Normal : H.ImpactNormal)).GetSafeNormal();
		if (N.IsNearlyZero() || (!H.bStartPenetrating && FVector::DotProduct(N, V) >= 0.0)) continue;
		// a floor (roof, pier, rock) it can roll on: the ground query sees it too and lets the wheels down to it
		const double Above = H.bStartPenetrating ? Radius - H.PenetrationDepth * 0.01 : FVector::DotProduct(N, P - ToNed(FVector(H.ImpactPoint)));
		// (not the jeep, which asks with MinTough: its wheels may stand beside a flat boulder, which then came up into the body)
		if (MinTough <= 0.f && N.Z < -0.7 && Above > 0.03) continue;
		Hit.Point = ToNed(FVector(H.ImpactPoint));
		Hit.Normal = N;
		Hit.Depth = H.bStartPenetrating ? H.PenetrationDepth * 0.01f : 0.f;
		Hit.MaxImpulse = 1e9f;
		Hit.Id = 1ull << 63;
		return true;
	}
	return false;
}

bool FFlightObstacles::FindForestEdge(UWorld* W, const FVector& From, TFunctionRef<FGroundSample(const FVector&)> Ground, FVector& Out, float& HeadingDeg)
{
	UpdateTrees(W);
	const FVector F = ToUe(From);
	auto IsTree = [this](int32 I) { return Trees[I].Shape != INDEX_NONE && Shapes[Trees[I].Shape].TrunkTop > 7.f; };
	// woods: cells of 32 m with at least 5 real trees, the nearest ones first, not right beside the runway
	struct FCell { FIntPoint C; double D; };
	TArray<FCell> Cells;
	for (const TPair<FIntPoint, TArray<int32>>& C : Grid)
	{
		int32 N = 0;
		for (const int32 I : C.Value) N += IsTree(I) ? 1 : 0;
		const double D = FVector2D((C.Key.X + 0.5) * CellCm - F.X, (C.Key.Y + 0.5) * CellCm - F.Y).Size();
		if (N >= 5 && D > 8000.0) Cells.Add({ C.Key, D });
	}
	Cells.Sort([](const FCell& A, const FCell& B) { return A.D < B.D; });
	float BestScore = -1e9f;
	for (int32 k = 0; k < FMath::Min(Cells.Num(), 24); ++k)
	{
		for (int32 q = 0; q < 64; ++q)
		{
			const FVector2D P((Cells[k].C.X + (q % 8 + 0.5) / 8.0) * CellCm, (Cells[k].C.Y + (q / 8 + 0.5) / 8.0) * CellCm);
			float Clear = 1e9f;
			int32 Around = 0;
			TArray<FVector2D, TInlineAllocator<256>> Near;
			FVector2D Sum = FVector2D::ZeroVector;
			for (int32 X = -1; X <= 1; ++X)
			{
				for (int32 Y = -1; Y <= 1; ++Y)
				{
					const TArray<int32>* Cell = Grid.Find(Cells[k].C + FIntPoint(X, Y));
					if (!Cell) continue;
					for (const int32 I : *Cell)
					{
						const FVector2D D = FVector2D(Trees[I].Loc.X, Trees[I].Loc.Y) - P;
						const float Dist = float(D.Size());
						Clear = FMath::Min(Clear, Dist);
						if (Dist < 2400.f) Near.Add(D);
						if (Dist < 3000.f && IsTree(I)) { ++Around; Sum += D / FMath::Max(Dist, 1.f); }
					}
				}
			}
			// free of trunks and roots for 5 m, many trees, most of them on one side
			if (Clear < 500.f || Around < 5) continue;
			// rather out of the shade of the crowns: 10 m to the next trunk if there is such a place
			const float Score = FMath::Min(Around, 25) + float(Sum.Size()) - float(Cells[k].D) / 6000.f - FMath::Max(0.f, 1000.f - Clear) * 0.04f;
			if (Score <= BestScore) continue;
			const FVector Ned(P.X * 0.01, P.Y * 0.01, From.Z - 300.0);
			const FGroundSample G = Ground(Ned);
			if (G.bWater || G.bSolid || G.bRunway || G.GroundDown > -0.6f || G.Normal.Z > -0.94) continue;
			// the take-off run: 22 m long and 3 m wide without a plant, as close to the direction of the wood as there is one
			const float Wood = FMath::RadiansToDegrees(FMath::Atan2(float(Sum.Y), float(Sum.X)));
			float Run = 1e9f;
			for (int32 a = 0; a < 36 && Run > 1e8f; ++a)
			{
				const float H = Wood + ((a & 1) ? -5.f : 5.f) * ((a + 1) / 2);
				const FVector2D Dir(FMath::Cos(FMath::DegreesToRadians(H)), FMath::Sin(FMath::DegreesToRadians(H)));
				if (Near.ContainsByPredicate([&](const FVector2D& D) { const double Al = D.X * Dir.X + D.Y * Dir.Y; return Al > 0.0 && Al < 2200.0 && FMath::Abs(D.X * Dir.Y - D.Y * Dir.X) < 150.0; })) continue;
				// not uphill, into water or over something solid
				const FGroundSample End = Ground(Ned + FVector(Dir.X, Dir.Y, 0) * 11.0);
				if (End.bWater || End.bSolid || G.GroundDown - End.GroundDown > 0.9f) continue;
				Run = H;
			}
			if (Run > 1e8f) continue;
			BestScore = Score;
			Out = FVector(Ned.X, Ned.Y, G.GroundDown);
			HeadingDeg = Run;
		}
	}
	return BestScore > -1e8f;
}

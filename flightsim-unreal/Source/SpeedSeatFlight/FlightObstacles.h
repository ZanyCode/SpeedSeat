#pragma once

#include "CoreMinimal.h"
#include "FlightModel.h"

class UStaticMesh;
class UPrimitiveComponent;

/**
 * What the Cessna can fly into. Trees and palms are far too many for the physics scene (their meshes have no collision),
 * so their trunks and crowns are simple shapes in a grid that is only looked at around the aircraft. Everything else
 * (buildings, ships, rocks, masts) is traced against the real mesh, and only while something is close.
 * All positions in the interface are the flight model's (NED, m).
 */
class FFlightObstacles
{
public:
	/** Once per frame before the flight model steps; Reach = radius (m) the aircraft can touch during this frame. */
	void Gather(UWorld* World, const AActor* Self, const FVector& PosNed, float Reach);
	bool AnyNear() const { return NearTrees.Num() > 0 || bSolidNear; }
	bool Query(const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit) const;
	float Foliage(const FVector& P) const;

	// ---- model plane: the real branches and roots (TreeLimbs.inl) and every solid thing, however small ----
	/** Like Gather, for a ball: Reach (m) also covers the camera behind it. */
	void GatherSmall(UWorld* World, const AActor* Self, const FVector& PosNed, float Reach);
	bool AnySmallNear() const { return NearLimbs.Num() > 0 || bSolidNear; }
	bool QueryBall(const FVector& P, const FVector& V, float Radius, FObstacleHit& Hit, float Thinnest = 0.f) const;
	/** Only wood, no buildings or ground. */
	bool QueryLimbs(const FVector& P, float Radius, FObstacleHit& Hit, float Thinnest = 0.f) const;
	/** A clearing at the edge of a wood near From (NED, m), and the heading towards the trees. */
	bool FindForestEdge(UWorld* World, const FVector& From, TFunctionRef<FGroundSample(const FVector&)> Ground, FVector& Out, float& HeadingDeg);

	/** Plants are handled here, never by the physics scene. */
	static bool IsPlant(const UStaticMesh* Mesh);
	/** IslandScatter calls this when it has placed its plants anew. */
	static void PlantsChanged() { ++PlantVersion; }

private:
	struct FTree { FVector3f Loc; FQuat4f Rot; float Scale; int32 Shape; int32 Limbs; };   // UE axes, cm
	TArray<FTree> Trees;
	TMap<FIntPoint, TArray<int32>> Grid;
	TArray<int32> NearTrees, NearLimbs;
	bool bSolidNear = false;
	int32 BuiltVersion = -1;
	static int32 PlantVersion;
	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<const AActor> Self;

	void BuildTrees(UWorld* InWorld);
	void FindSolids(UWorld* InWorld, const FVector& P, float R);   // UE, cm
	bool QueryTrees(const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit) const;
	bool QuerySolids(const FVector& A, const FVector& B, const FVector& V, FObstacleHit& Hit) const;
};

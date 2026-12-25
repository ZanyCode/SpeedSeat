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

	/** Plants are handled here, never by the physics scene. */
	static bool IsPlant(const UStaticMesh* Mesh);
	/** IslandScatter calls this when it has placed its plants anew. */
	static void PlantsChanged() { ++PlantVersion; }

private:
	struct FTree { FVector3f Loc; FQuat4f Rot; float Scale; int32 Shape; };   // UE axes, cm
	TArray<FTree> Trees;
	TMap<FIntPoint, TArray<int32>> Grid;
	TArray<int32> NearTrees;
	bool bSolidNear = false;
	int32 BuiltVersion = -1;
	static int32 PlantVersion;
	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<const AActor> Self;

	void BuildTrees(UWorld* InWorld);
	bool QueryTrees(const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit) const;
	bool QuerySolids(const FVector& A, const FVector& B, const FVector& V, FObstacleHit& Hit) const;
};

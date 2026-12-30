#pragma once

#include "CoreMinimal.h"
#include "CollisionQueryParams.h"
#include "FlightModel.h"

class ULevel;
class UStaticMesh;
class UStaticMeshComponent;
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
	/** MinTough: goes through everything that can take less (N s), e.g. fences. */
	bool QueryBall(const FVector& P, const FVector& V, float Radius, FObstacleHit& Hit, float Thinnest = 0.f, float MinTough = 0.f) const;
	/** No rock, house, trunk or earth within Radius of P, nor P inside of one; bOpenSky: nothing above it either. Fences and other small things do not count. */
	bool IsFree(UWorld* World, const AActor* Self, const FVector& P, float Radius, bool bOpenSky);
	/** Only wood, no buildings or ground. */
	bool QueryLimbs(const FVector& P, float Radius, FObstacleHit& Hit, float Thinnest = 0.f) const;
	/** A clearing at the edge of a wood near From (NED, m), and the heading towards the trees. */
	bool FindForestEdge(UWorld* World, const FVector& From, TFunctionRef<FGroundSample(const FVector&)> Ground, FVector& Out, float& HeadingDeg);

	/** Everything one can stand on or fly into: what places.py puts down (houses, piers, boats, fences) is WorldDynamic, although it
	 *  never moves; rocks, ruins and the terrain are WorldStatic. */
	static FCollisionObjectQueryParams Solid();
	/** First ground or solid thing on the way down for the wheels of an aircraft or the jeep: goes through things that are too small
	 *  to matter (runway lights), which would be a step of 0.3 m at take-off speed. */
	static bool TraceGround(const UWorld* World, FHitResult& Hit, const FVector& From, const FVector& To, FCollisionQueryParams Params);
	/** Plants are handled here, never by the physics scene. */
	/** Middle of the trunk of a plant at a share of its height, in the space of the mesh (cm); false: no plant with a trunk. */
	static bool TrunkPoint(const UStaticMesh* Mesh, float Share, FVector& Local);
	static bool IsPlant(const UStaticMesh* Mesh);
	/** IslandScatter calls this when it has placed its plants anew. */
	static void PlantsChanged() { ++PlantVersion; }
	/** A level has come during the game: its plants are added a few at a time (all at once would be a jerk of 0.2 s). */
	static void PlantsAdded(ULevel* Level) { Added.Add(Level); }

private:
	struct FTree { FVector3f Loc; FQuat4f Rot; float Scale; int32 Shape; int32 Limbs; };   // UE axes, cm
	TArray<FTree> Trees;
	TMap<FIntPoint, TArray<int32>> Grid;
	TArray<int32> NearTrees, NearLimbs;
	bool bSolidNear = false;
	int32 BuiltVersion = -1;
	static int32 PlantVersion;
	static TArray<TWeakObjectPtr<ULevel>> Added;
	int32 AddedSeen = 0, PendingAt = 0;
	TArray<TWeakObjectPtr<UStaticMeshComponent>> Pending;      // components of a level that came later; the first one from PendingAt on
	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<const AActor> Self;

	void UpdateTrees(UWorld* InWorld);
	void BuildTrees(UWorld* InWorld);
	int32 AddTrees(UStaticMeshComponent* C, int32 From, int32 Most);      // returns how many it looked at
	void FindSolids(UWorld* InWorld, const FVector& P, float R);   // UE, cm
	bool QueryTrees(const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit) const;
	bool QuerySolids(const FVector& A, const FVector& B, const FVector& V, FObstacleHit& Hit) const;
};

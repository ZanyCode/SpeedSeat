#include "FlightObstacles.h"
#include "PlayerModel.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Checks with the real island, no renderer needed:
//   python Tools/dev/ssf.py run -- "-ExecCmds=Automation RunTests SpeedSeat.Level;Quit" -nullrhi
namespace LevelTest
{
	struct FThing { FString Name; FVector Centre, Half, Aim; };      // UE, cm

	UWorld* Island()
	{
		for (const FWorldContext& C : GEngine->GetWorldContexts()) if (C.World() && C.World()->IsGameWorld() && C.World()->GetMapName().Contains(TEXT("Island"))) return C.World();
		return nullptr;
	}

	/** Up to Most of each mesh whose name starts with one of Names. */
	TArray<FThing> Find(UWorld* W, TConstArrayView<const TCHAR*> Names, int32 Most)
	{
		TArray<FThing> Out;
		for (TActorIterator<AActor> It(W); It; ++It)
		{
			TInlineComponentArray<UStaticMeshComponent*> Comps(*It);
			for (UStaticMeshComponent* C : Comps)
			{
				const UStaticMesh* M = C->GetStaticMesh();
				if (!M) continue;
				const FString N = M->GetName();
				bool bWanted = false;
				for (const TCHAR* Name : Names) bWanted |= N.StartsWith(Name);
				if (!bWanted) continue;
				const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C);
				const int32 Num = I ? I->GetInstanceCount() : 1;
				for (int32 k = 0; k < FMath::Min(Num, Most); ++k)
				{
					FTransform T = C->GetComponentTransform();
					if (I) I->GetInstanceTransform(k * FMath::Max(Num / Most, 1), T, true);
					const FBox B = M->GetBoundingBox().TransformBy(T);
					// lower half: the walls of a house, the trunk of a tree (a leaning palm does not stand in the middle of its box)
					FVector Aim = B.GetCenter() - FVector(0, 0, 0.5 * B.GetExtent().Z), Trunk;
					if (FFlightObstacles::TrunkPoint(M, 0.35f, Trunk)) Aim = T.TransformPosition(Trunk);
					Out.Add({ N, B.GetCenter(), B.GetExtent(), Aim });
				}
			}
		}
		return Out;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLevelGroundTest, "SpeedSeat.Level.HousesAndPiersAreGround", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FLevelGroundTest::RunTest(const FString&)
{
	UWorld* W = LevelTest::Island();
	if (!W) { AddInfo(TEXT("skipped: needs the island as the running level")); return true; }
	const TCHAR* const Names[] = { TEXT("pier"), TEXT("house_"), TEXT("church"), TEXT("hangar"), TEXT("hotel"), TEXT("boat_"), TEXT("warehouse"), TEXT("terminal") };
	int32 Total = 0, StaticOnly = 0;
	for (const LevelTest::FThing& T : LevelTest::Find(W, Names, 6))
	{
		// from above onto five points: at least one of them has to meet the thing itself
		auto Meets = [&](const FCollisionObjectQueryParams& Types)
		{
			for (const FVector2D& O : { FVector2D(0, 0), FVector2D(0.3, 0.3), FVector2D(-0.3, 0.3), FVector2D(0.3, -0.3), FVector2D(-0.3, -0.3) })
			{
				const FVector P = T.Centre + FVector(O.X * T.Half.X, O.Y * T.Half.Y, T.Half.Z + 50.0);
				FHitResult Hit;
				if (!W->LineTraceSingleByObjectType(Hit, P, P - FVector(0, 0, 20000), Types, FCollisionQueryParams(NAME_None, true))) continue;
				const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(Hit.GetComponent());
				if (C && C->GetStaticMesh() && C->GetStaticMesh()->GetName() == T.Name) return true;
			}
			return false;
		};
		++Total;
		StaticOnly += Meets(FCollisionObjectQueryParams(ECC_WorldStatic)) ? 1 : 0;
		TestTrue(FString::Printf(TEXT("one can stand on %s at %s m"), *T.Name, *(T.Centre * 0.01).ToCompactString()), Meets(FFlightObstacles::Solid()));
	}
	UE_LOG(LogTemp, Display, TEXT("LevelPhysics: %d houses, piers and boats, %d of them WorldStatic"), Total, StaticOnly);
	TestTrue(TEXT("found some"), Total > 20);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLevelJetTest, "SpeedSeat.Level.EurofighterHitsHousesAndPalms", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FLevelJetTest::RunTest(const FString&)
{
	UWorld* W = LevelTest::Island();
	if (!W) { AddInfo(TEXT("skipped: needs the island as the running level")); return true; }
	const TCHAR* const Names[] = { TEXT("house_"), TEXT("church"), TEXT("hangar"), TEXT("hotel"), TEXT("tower"), TEXT("SM_Palm_A"), TEXT("SM_Palm_B"), TEXT("SM_RainTree_A") };
	FFlightObstacles Obstacles;
	int32 Runs = 0, Through = 0, Frames = 0;
	double Seconds = 0.0;
	for (const LevelTest::FThing& T : LevelTest::Find(W, Names, 3))
	{
		for (const float Speed : { 90.f, 340.f })
		{
			FPlayerModel M;
			M.SetCraft(ECraft::Jet);
			M.GustStrength = 0.f;
			M.WindNed = FVector::ZeroVector;
			M.GroundQuery = [](const FVector&) { FGroundSample G; G.GroundDown = 1e5f; return G; };      // only the obstacles count here
			M.ObstacleQuery = [&](const FVector& A, const FVector& B, const FVector& V, float R, FObstacleHit& Hit) { return Obstacles.Query(A, B, V, R, Hit); };
			// through the lower half of it: walls, or the trunk below the crown
			const FVector Aim(T.Aim.X * 0.01, T.Aim.Y * 0.01, -T.Aim.Z * 0.01);
			M.ResetAirborne(Aim - FVector(150, 0, 0), 0.f, Speed);
			M.Controls.Throttle = 0.6f;
			const double Beyond = Aim.X + T.Half.X * 0.01 + 15.0;
			for (int32 i = 0; i < 400 && !M.bCrashed && M.PosNed.X < Beyond; ++i)
			{
				const double T0 = FPlatformTime::Seconds();
				Obstacles.Gather(W, nullptr, M.PosNed, 11.f + float(M.VelBody.Size()) / 40.f);
				M.bObstaclesNear = Obstacles.AnyNear();
				M.Step(1.f / 40.f);
				if (i > 0) { Seconds += FPlatformTime::Seconds() - T0; ++Frames; }
			}
			++Runs;
			if (!M.bCrashed) ++Through;
			TestTrue(FString::Printf(TEXT("at %.0f m/s not through %s at %s m"), Speed, *T.Name, *(T.Centre * 0.01).ToCompactString()), M.bCrashed);
		}
	}
	UE_LOG(LogTemp, Display, TEXT("LevelPhysics: jet flew at %d things, through %d; %.2f ms per frame for obstacles and model"), Runs, Through, Seconds * 1000.0 / FMath::Max(Frames, 1));
	return true;
}

#endif

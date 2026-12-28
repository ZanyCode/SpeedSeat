#include "FlightObstacles.h"
#include "JeepCourse.h"
#include "PhysicsScenarios.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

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

namespace LevelTest
{
	FVector Ue(const FVector& Ned) { return FVector(Ned.X, Ned.Y, -Ned.Z) * 100.0; }

	/** What the pawn tells the wheels, without the bumps in the grass. Up: how far above the point it looks (m). */
	FGroundSample Ground(const UWorld* W, const FVector& Ned, float Up)
	{
		FGroundSample S;
		const FVector P = Ue(Ned);
		FHitResult Hit;
		const bool bHit = FFlightObstacles::TraceGround(W, Hit, P + FVector(0, 0, Up * 100.0), FVector(P.X, P.Y, -100000.0), FCollisionQueryParams(NAME_None, true));
		if (!bHit || Hit.ImpactPoint.Z < 0.0) { S.GroundDown = 0.f; S.bWater = true; return S; }
		const UPrimitiveComponent* C = Hit.GetComponent();
		S.bRunway = (C && C->ComponentHasTag(TEXT("Runway"))) || (Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("Runway")));
		S.bSolid = !S.bRunway && !(C && C->GetClass()->GetName().Contains(TEXT("Landscape")));
		S.Normal = FVector(Hit.ImpactNormal.X, Hit.ImpactNormal.Y, -Hit.ImpactNormal.Z);
		S.GroundDown = -float(Hit.ImpactPoint.Z) * 0.01f;
		return S;
	}

	// the runway of Tools/out/island_meta.json
	const FVector2D RunwayMid(-650.0, -2700.0), RunwayDir(0.8660254, 0.5);
	FVector OnRunway(double Along, double Across) { return FVector(RunwayMid + RunwayDir * Along + FVector2D(-RunwayDir.Y, RunwayDir.X) * Across, 0.0); }

	/** How deep (m) a point is inside of rock or earth; 0 under an overhang, where there is a way up. Faces only count from outside. */
	float Inside(const UWorld* W, const FVector& Ned, FString& What)
	{
		const FVector P = Ue(Ned), Sky = P + FVector(0, 0, 6000);
		const FCollisionQueryParams Params(NAME_None, true);
		TArray<FHitResult> Down, Up;
		W->LineTraceMultiByObjectType(Down, Sky, P, FFlightObstacles::Solid(), Params);
		W->LineTraceMultiByObjectType(Up, P, Sky, FFlightObstacles::Solid(), Params);
		float Deep = 0.f;
		for (const FHitResult& D : Down)
		{
			if (Up.ContainsByPredicate([&](const FHitResult& U) { return U.GetComponent() == D.GetComponent() && U.Item == D.Item; })) continue;
			const float Z = float(D.ImpactPoint.Z - P.Z) * 0.01f;
			if (Z <= Deep) continue;
			Deep = Z;
			const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(D.GetComponent());
			What = C && C->GetStaticMesh() ? C->GetStaticMesh()->GetName() : GetNameSafe(D.GetActor());
		}
		return Deep;
	}

	void Connect(PhysicsScenarios::FRun& R, UWorld* W, FFlightObstacles& Obstacles, float Up)
	{
		R.M.GroundQuery = [W, Up](const FVector& P) { return Ground(W, P, Up); };
		R.M.ObstacleQuery = [&Obstacles](const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit) { return Obstacles.Query(A, B, V, Radius, Hit); };
		R.M.CoreQuery = [&Obstacles](const FVector& P, const FVector& V, float Radius, FObstacleHit& Hit) { return Obstacles.QueryBall(P, V, Radius, Hit, 0.f, 5000.f); };
		R.M.FreeQuery = [W, &Obstacles](const FVector& P, float Radius, bool bOpenSky) { return Obstacles.IsFree(W, nullptr, P, Radius, bOpenSky); };
		R.M.OnSetDown = [&R](const TCHAR* Why, const FVector& From, float Away)
		{
			UE_LOG(LogTemp, Display, TEXT("LevelPhysics:   set down (%s) after %.2f s: from %s to %s, looked %.1f m around"), Why, R.T, *From.ToCompactString(), *R.M.PosNed.ToCompactString(), Away);
		};
	}
	void Near(PhysicsScenarios::FRun& R, UWorld* W, FFlightObstacles& Obstacles, float Dt)
	{
		Obstacles.Gather(W, nullptr, R.M.PosNed, 8.f + float(R.M.VelBody.Size()) * Dt);
		R.M.bObstaclesNear = Obstacles.AnyNear();
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLevelClearTest, "SpeedSeat.Level.RunwayCourseAndStripAreClear", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FLevelClearTest::RunTest(const FString&)
{
	using namespace LevelTest;
	UWorld* W = Island();
	if (!W) { AddInfo(TEXT("skipped: needs the island as the running level")); return true; }
	int32 Trees = 0, Scattered = 0, OnField = 0, OnCourse = 0, Alone = 0;
	for (TActorIterator<AActor> It(W); It; ++It)
	{
		TInlineComponentArray<UStaticMeshComponent*> Comps(*It);
		for (UStaticMeshComponent* C : Comps)
		{
			FVector Trunk;
			if (!FFlightObstacles::IsPlant(C->GetStaticMesh()) || !FFlightObstacles::TrunkPoint(C->GetStaticMesh(), 0.f, Trunk)) continue;
			const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C);
			const int32 Num = I ? I->GetInstanceCount() : 1;
			Trees += Num;
			Alone += I ? 0 : 1;
			if (It->GetClass()->GetName().Contains(TEXT("Scatter"))) Scattered += Num;
			for (int32 k = 0; k < Num; ++k)
			{
				FTransform T = C->GetComponentTransform();
				if (I) I->GetInstanceTransform(k, T, true);
				const FVector P = T.GetLocation();
				const FVector2D Q = FVector2D(P.X, P.Y) * 0.01 - RunwayMid;
				const double Along = Q | RunwayDir, Across = Q | FVector2D(-RunwayDir.Y, RunwayDir.X);
				// the mown field: beside the runway, and the apron with the taxiway (Content/Python/mown_strip.py)
				if ((FMath::Abs(Across) < 50.0 && FMath::Abs(Along) < 700.0) || (FMath::Abs(Along + 352.5) < 160.0 && FMath::Abs(Across + 100.0) < 60.0))
				{
					if (++OnField <= 20) AddError(FString::Printf(TEXT("%s on the airfield, %.0f m along and %.0f m beside the runway"), *C->GetStaticMesh()->GetName(), Along, Across));
				}
				if (AJeepCourse::KeepsClear(P, true) && ++OnCourse <= 20) AddError(FString::Printf(TEXT("%s on the jeep course at %s m"), *C->GetStaticMesh()->GetName(), *(P * 0.01).ToCompactString()));
			}
		}
	}
	TestTrue(TEXT("the plants of the island are there"), Scattered > 1000);

	// anything solid that stands on the runway itself
	TSet<FString> Things;
	for (double Across = -14.0; Across <= 14.0; Across += 1.0)
	{
		const double Z = 700.0;
		TArray<FHitResult> Hits;
		W->LineTraceMultiByObjectType(Hits, OnRunway(-640, Across) * 100.0 + FVector(0, 0, Z), OnRunway(640, Across) * 100.0 + FVector(0, 0, Z), FFlightObstacles::Solid(), FCollisionQueryParams(NAME_None, true));
		for (const FHitResult& H : Hits)
		{
			const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(H.GetComponent());
			Things.Add(FString::Printf(TEXT("%s at %s m"), C && C->GetStaticMesh() ? *C->GetStaticMesh()->GetName() : *GetNameSafe(H.GetActor()), *(FVector(H.ImpactPoint) * 0.01).ToCompactString()));
		}
	}
	for (const FString& T : Things) AddError(TEXT("on the runway: ") + T);

	// the model plane's take-off run
	FFlightObstacles Obstacles;
	FVector Start;
	float Heading = 0.f;
	const bool bFound = Obstacles.FindForestEdge(W, OnRunway(0, 0) - FVector(0, 0, 6), [W](const FVector& P) { return Ground(W, P, 300.f); }, Start, Heading);
	TestTrue(TEXT("the model plane finds its place"), bFound);
	int32 InTheWay = 0;
	if (bFound)
	{
		const FVector Dir(FMath::Cos(FMath::DegreesToRadians(Heading)), FMath::Sin(FMath::DegreesToRadians(Heading)), 0);
		for (float D = 0.f; D < 22.f; D += 0.2f)
		{
			FVector P = Start + Dir * D;
			P.Z = Ground(W, P, 2.f).GroundDown - 0.45;
			Obstacles.GatherSmall(W, nullptr, P, 1.5f);
			FObstacleHit Hit;
			if (Obstacles.QueryBall(P, Dir * 8.f, 0.3f, Hit)) ++InTheWay;
		}
	}
	TestEqual(TEXT("things in the model plane's take-off run"), InTheWay, 0);
	UE_LOG(LogTemp, Display, TEXT("LevelPhysics: %d trees (%d scattered, %d single), %d on the airfield, %d on the course, %d things on the runway, model plane at %s heading %.0f, %d in its way"),
		Trees, Scattered, Alone, OnField, OnCourse, Things.Num(), *Start.ToCompactString(), Heading, InTheWay);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLevelRescueTest, "SpeedSeat.Level.JeepIsSetDownWhereItIsFree", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FLevelRescueTest::RunTest(const FString&)
{
	using namespace LevelTest;
	using namespace PhysicsScenarios;
	UWorld* W = Island();
	if (!W) { AddInfo(TEXT("skipped: needs the island as the running level")); return true; }
	FFlightObstacles Obstacles;
	// where it lies when it is put upright: all over the lava, on and in the rock; in, on and against houses
	TArray<TPair<FString, FVector>> Spots;
	for (double X = 935; X <= 1030; X += 9.5)
	{
		for (double Y = 865; Y <= 955; Y += 10.0)
		{
			const float Top = Ground(W, FVector(X, Y, -700), 300.f).GroundDown;
			for (const float Down : { -0.5f, 0.8f, 3.f }) Spots.Emplace(TEXT("lava"), FVector(X, Y, Top + Down));
		}
	}
	const TCHAR* const Names[] = { TEXT("house_"), TEXT("church"), TEXT("hotel"), TEXT("hangar"), TEXT("shop"), TEXT("school"), TEXT("lighthouse") };
	for (const FThing& T : Find(W, Names, 2))
	{
		const FVector C(T.Centre.X * 0.01, T.Centre.Y * 0.01, -(T.Centre.Z - T.Half.Z) * 0.01 - 1.2), H = T.Half * 0.01;
		for (const FVector2D& O : { FVector2D(0, 0), FVector2D(0.5, 0.4), FVector2D(1, 0), FVector2D(0, 1), FVector2D(-1, 0), FVector2D(0, -1) }) Spots.Emplace(T.Name, C + FVector(O.X * H.X, O.Y * H.Y, 0));
		Spots.Emplace(T.Name + TEXT(" (roof)"), C - FVector(0, 0, 2.0 * H.Z));
	}
	int32 Same = 0, Moved = 0, Back = 0, Bad = 0, Restless = 0;
	double Longest = 0.0;
	for (const TPair<FString, FVector>& S : Spots)
	{
		FRun R(TEXT("jeep_set_down"), 30.f, ECraft::Jeep, nullptr);
		Connect(R, W, Obstacles, 0.8f);
		R.M.ResetOnRunway(OnRunway(0, 0) + FVector(0, 0, Ground(W, OnRunway(0, 0), 300.f).GroundDown), 30.f);      // its last good place
		float Looked = 0.f;
		R.M.OnSetDown = [&Looked](const TCHAR*, const FVector&, float Away) { Looked = Away; };
		R.M.PosNed = S.Value;
		const double T0 = FPlatformTime::Seconds();
		R.M.PutUpright();
		Longest = FMath::Max(Longest, FPlatformTime::Seconds() - T0);
		(Looked == 0.f ? Same : Looked > 0.f ? Moved : Back)++;
		const FVector At = R.M.PosNed;
		FString What;
		float In = 0.f, Fast = 0.f, When = 0.f;
		for (const float X : { -1.f, 0.f, 1.f }) In = FMath::Max(In, Inside(W, At + R.M.Attitude.RotateVector(FVector(X, 0, -0.2)), What));
		R.M.Controls = FFlightControls();
		R.M.Controls.bParkingBrake = true;
		R.For(1.5f, [&](float Dt) { Near(R, W, Obstacles, Dt); const float Now = Inside(W, R.M.PosNed, What); if (Now > In) { In = Now; When = R.T; } Fast = FMath::Max(Fast, float(R.M.VelBody.Size())); });
		if (In > 0.1f) { ++Bad; if (Bad <= 12) AddError(FString::Printf(TEXT("jeep: put upright at %s (%s), %.2f m inside %s %.2f s after it was put down at %s, looked %.1f m around"), *S.Value.ToCompactString(), *S.Key, In, *What, When, *At.ToCompactString(), Looked)); }
		if (Fast > 5.f) { ++Restless; UE_LOG(LogTemp, Display, TEXT("LevelPhysics:   %.1f m/s after it was set down at %s (%s)"), Fast, *At.ToCompactString(), *S.Key); }
	}
	UE_LOG(LogTemp, Display, TEXT("LevelPhysics: jeep put upright at %d places: %d there, %d beside, %d back to the last good place, %d inside something, %d faster than 5 m/s afterwards, at most %.1f ms"), Spots.Num(), Same, Moved, Back, Bad, Restless, Longest * 1000.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLevelPlankTest, "SpeedSeat.Level.PlankRootsAreSolid", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FLevelPlankTest::RunTest(const FString&)
{
	using namespace LevelTest;
	using namespace PhysicsScenarios;
	UWorld* W = Island();
	if (!W) { AddInfo(TEXT("skipped: needs the island as the running level")); return true; }
	FFlightObstacles Obstacles;
	for (const TCHAR* Name : { TEXT("SM_Kapok"), TEXT("SM_RainTree_C") })
	{
		int32 Tried = 0, Through = 0, Touched = 0, Open = 0;
		for (TActorIterator<AActor> It(W); It && Tried < 12; ++It)
		{
			TInlineComponentArray<UInstancedStaticMeshComponent*> Comps(*It);
			for (const UInstancedStaticMeshComponent* C : Comps)
			{
				if (!C->GetStaticMesh() || C->GetStaticMesh()->GetName() != Name) continue;
				for (int32 k = 0; k < C->GetInstanceCount() && Tried < 12; k += 7)
				{
					FTransform T;
					C->GetInstanceTransform(k, T, true);
					const double Size = T.GetScale3D().Z, Far = 1.25 * Size;      // clear of the trunk itself
					const FVector Foot(T.GetLocation().X * 0.01, T.GetLocation().Y * 0.01, -T.GetLocation().Z * 0.01);
					Obstacles.GatherSmall(W, nullptr, Foot, 8.f);
					FObstacleHit Hit;
					auto Wood = [&](const FVector& Out, const FVector& Side, double Beside, float R)
					{
						for (const double Up : { 0.75, 1.0, 1.2 }) if (Obstacles.QueryLimbs(Foot + Out * Far + Side * Beside - FVector(0, 0, Up), R, Hit, 0.f)) return true;
						return false;
					};
					// a direction in which a plank root stands, with room for a run-up on one side and beyond it on the other
					for (int32 a = 0; a < 120; ++a)
					{
						const float Deg = a * 3.f, Rad = FMath::DegreesToRadians(Deg);
						const FVector Out(FMath::Cos(Rad), FMath::Sin(Rad), 0), Side(-Out.Y, Out.X, 0);
						if (!Obstacles.QueryLimbs(Foot + Out * Far - FVector(0, 0, 0.75), 0.02f, Hit, 0.f) || !Obstacles.QueryLimbs(Foot + Out * Far - FVector(0, 0, 1.2), 0.02f, Hit, 0.f)) continue;
						if (Wood(Out, Side, -1.0, 0.3f) || Wood(Out, Side, -1.4, 0.3f) || Wood(Out, Side, 1.0, 0.3f)) continue;
						++Tried;
						for (const ECraft Craft : { ECraft::Walker, ECraft::Toy })
						{
							for (const bool bSolid : { true, false })
							{
								FRun R(TEXT("plank_root"), 60.f, Craft, nullptr);
								R.M.GroundQuery = [Foot](const FVector&) { FGroundSample G; G.GroundDown = float(Foot.Z); return G; };
								R.M.BallQuery = [&Obstacles, bSolid](const FVector& P, const FVector& V, float Radius, FObstacleHit& H) { return bSolid && Obstacles.QueryLimbs(P, Radius, H, 0.f); };
								const FVector From = Foot + Out * Far - Side * 1.4;
								if (Craft == ECraft::Walker) R.M.ResetOnRunway(From, Deg + 90.f);
								else R.M.ResetAirborne(From - FVector(0, 0, 1.0), Deg + 90.f, 8.f);
								R.M.Walk.HeadingDeg = Deg + 90.f;
								R.M.Walk.Forward = 1.f;
								R.M.Controls.Throttle = 0.6f;
								bool bCrossed = false;
								double Was = -1.4;
								R.For(Craft == ECraft::Walker ? 1.5f : 0.4f, [&](float)
								{
									R.M.bObstaclesNear = true;
									const FVector D = R.M.PosNed - Foot;
									const double Along = FVector::DotProduct(D, Side), Reach = FVector::DotProduct(D, Out);
									// over the line of the root, and not around its end or over it
									if (Was <= 0.35 && Along > 0.35 && Reach < Far + 0.3) bCrossed = true;
									Was = Along;
								});
								if (!bSolid) { Open += bCrossed ? 1 : 0; continue; }
								Touched += bCrossed ? 0 : 1;
								Through += bCrossed ? 1 : 0;
								TestFalse(FString::Printf(TEXT("%s goes through a plank root of %s at %s, direction %.0f"), Craft == ECraft::Walker ? TEXT("person") : TEXT("model plane"), Name, *Foot.ToCompactString(), Deg), bCrossed);
							}
						}
						break;
					}
				}
			}
		}
		UE_LOG(LogTemp, Display, TEXT("LevelPhysics: plank roots of %d %s: person and model plane stopped %d times, through %d times; without collision through %d times"), Tried, Name, Touched, Through, Open);
		TestTrue(FString::Printf(TEXT("found plank roots of %s"), Name), Tried > 3);
		TestTrue(FString::Printf(TEXT("the way through the roots of %s is open without them"), Name), Open >= 2 * Tried - 1);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLevelRocksTest, "SpeedSeat.Level.DriveAndLand", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)
bool FLevelRocksTest::RunTest(const FString&)
{
	using namespace LevelTest;
	using namespace PhysicsScenarios;
	UWorld* W = Island();
	if (!W) { AddInfo(TEXT("skipped: needs the island as the running level")); return true; }
	FFlightObstacles Obstacles;

	// The lava in front of the look-out (Tools/build_crags.py) at jogging pace: among boulders, over the plates, down flanks of 45 degrees and
	// against walls. It may turn over there, but it must not get inside the rock or be thrown.
	const FVector2D Ways[][2] = { { { 1029, 894 }, { 987, 883 } }, { { 975, 867 }, { 975, 911 } }, { { 940, 885 }, { 1025, 945 } }, { { 1030, 900 }, { 935, 915 } }, { { 960, 955 }, { 1000, 865 } }, { { 1015, 870 }, { 945, 945 } } };
	for (int32 w = 0; w < UE_ARRAY_COUNT(Ways); ++w)
	{
		const auto& Way = Ways[w];
		// -jeepcompare: also as it was without the balls inside the body
		for (int32 Old = FParse::Param(FCommandLine::Get(), TEXT("jeepcompare")) ? 1 : 0; Old >= 0; --Old)
		for (const float Fps : { 30.f, 60.f })
		{
			FRun R(TEXT("jeep_lava"), Fps, ECraft::Jeep, nullptr);
			Connect(R, W, Obstacles, 0.8f);
			if (Old) R.M.CoreQuery = nullptr;
			const FVector2D Dir = (Way[1] - Way[0]).GetSafeNormal();
			FVector P(Way[0].X, Way[0].Y, -700.0);
			P.Z = Ground(W, P, 300.f).GroundDown;
			R.M.ResetOnRunway(P, FMath::RadiansToDegrees(FMath::Atan2(float(Dir.Y), float(Dir.X))));
			float Deep = -100.f, Fast = 0.f, G = 0.f, Rock = 0.f, Driven = 0.f, Gain = -100.f, Closest = 1e9f, Top = float(P.Z), In = 0.f, Rise = 0.f, LastE = 1e9f;
			FString InWhat;
			FVector Was = P;
			int32 Bumps = 0, Rescues = 0;
			bool bOver = false;
			float Hung = 0.f, LongHung = 0.f;
			R.For(40.f, [&](float Dt)
			{
				Near(R, W, Obstacles, Dt);
				const FVector2D To = Way[1] - FVector2D(R.M.PosNed.X, R.M.PosNed.Y);
				const float Err = FMath::FindDeltaAngleDegrees(R.Heading(), FMath::RadiansToDegrees(FMath::Atan2(float(To.Y), float(To.X))));
				const float Miss = (Closest < 6.f ? 0.f : 4.5f) - float(R.M.VelBody.X);
				R.M.Controls.Aileron = FMath::Clamp(Err / 22.f, -1.f, 1.f);
				R.M.Controls.Throttle = FMath::Clamp(Miss * 0.25f, 0.f, 1.f);
				R.M.Controls.Brake = FMath::Clamp(-Miss * 0.3f, 0.f, 0.8f);
				Closest = FMath::Min(Closest, float(To.Size()));
				if ((R.M.ImpactCount > 0 && Bumps == 0) || (!bOver && FMath::Abs(R.Roll()) > 70.f))
				{
					// what it met first, and what lies around it when it turns over
					TArray<FOverlapResult> Over;
					W->OverlapMultiByObjectType(Over, Ue(R.M.PosNed), FQuat::Identity, FFlightObstacles::Solid(), FCollisionShape::MakeSphere(200.f), FCollisionQueryParams(NAME_None, true));
					FString Names;
					for (const FOverlapResult& O : Over)
					{
						const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(O.GetComponent());
						Names += TEXT(" ") + (C && C->GetStaticMesh() ? C->GetStaticMesh()->GetName() : GetNameSafe(O.GetActor()));
					}
					UE_LOG(LogTemp, Display, TEXT("LevelPhysics:   %s after %.1f s at %s, %.1f m/s, roll %.0f, around it:%s"), FMath::Abs(R.Roll()) > 70.f ? TEXT("turns over") : TEXT("first bump"), R.T, *R.M.PosNed.ToCompactString(), R.M.VelBody.Size(), R.Roll(), *Names);
					bOver |= FMath::Abs(R.Roll()) > 70.f;
				}
				Bumps = R.M.ImpactCount;
				// leaning on a rock with the wheels turning: it has to be put down anew
				const float UpZ = -float(R.M.Attitude.RotateVector(FVector(0, 0, -1)).Z);
				Hung = UpZ < 0.74f && R.M.VelBody.Size() < 0.4f && R.M.Controls.Throttle > 0.1f ? Hung + Dt : 0.f;
				LongHung = FMath::Max(LongHung, Hung);
				Driven += float((R.M.PosNed - Was).Size2D());
				Was = R.M.PosNed;
				Deep = FMath::Max(Deep, float(R.M.PosNed.Z) - Ground(W, R.M.PosNed, 60.f).GroundDown);
				FString What;
				const float NowIn = Inside(W, R.M.PosNed, What);
				if (NowIn > 0.1f && In <= 0.1f) UE_LOG(LogTemp, Display, TEXT("LevelPhysics:   inside %s after %.2f s at %s, %.1f m/s"), *What, R.T, *R.M.PosNed.ToCompactString(), R.M.VelBody.Size());
				if (NowIn > In) { In = NowIn; InWhat = What; }
				// all it has: motion, spin and height, J/kg; the engine adds at most 3 per frame, the springs give back some
				const float E = 0.5f * float(R.M.VelBody.SizeSquared()) + 0.5f * float(750.0 * FMath::Square(R.M.Omega.X) + 1950.0 * FMath::Square(R.M.Omega.Y) + 2150.0 * FMath::Square(R.M.Omega.Z)) / 1500.f - 9.81f * float(R.M.PosNed.Z);
				if (R.T > 0.5f && R.M.RescueCount == Rescues) Rise = FMath::Max(Rise, E - LastE);
				Rescues = R.M.RescueCount;
				LastE = E;
				Fast = FMath::Max(Fast, float(R.M.VelBody.Size()));
				// faster than its own drive and falling from the highest point so far could make it?
				Top = FMath::Min(Top, float(R.M.PosNed.Z));
				Gain = FMath::Max(Gain, float(R.M.VelBody.Size()) - FMath::Sqrt(36.f + 2.f * 9.81f * FMath::Max(0.f, float(R.M.PosNed.Z) - Top)));
				if (R.T > 1.f) G = FMath::Max(G, FMath::Abs(float(R.M.SpecificForceAvg.Z)));
				Rock = FMath::Max(Rock, FMath::Abs(R.Roll()));
			});
			UE_LOG(LogTemp, Display, TEXT("LevelPhysics: jeep%s over the lava from %.0f/%.0f at %.0f fps: %.0f m driven, %.0f m short of the end, %.0f m down, bumps %d, rescues %d, at most %.1f m/s, %.1f g, roll %.0f, %.1f m/s more than falling explains, at most %.1f J/kg gained in a frame, %.2f m below something, %.2f m inside %s, seat %.2f / %.2f"),
				Old ? TEXT(" (old)") : TEXT(""), Way[0].X, Way[0].Y, Fps, Driven, Closest, R.M.PosNed.Z - P.Z, R.M.ImpactCount, R.M.RescueCount, Fast, G, Rock, Gain, Rise, Deep, In, *InWhat, R.MaxLat, R.MaxLong);
			if (Old) continue;
			TestTrue(TEXT("jeep: never inside the rock"), In < 0.1f);
			TestTrue(FString::Printf(TEXT("jeep: put down anew when it hangs, not after %.1f s with the wheels turning"), LongHung), LongHung < 6.f);
			TestTrue(TEXT("jeep: not thrown"), Gain < 1.f && Rise < 15.f);
		}
	}

	// the Cessna: flat approach to the runway, then the same onto the lava, which breaks it but must hold it
	for (const float Fps : { 30.f, 60.f })
	{
		for (const bool bLava : { false, true })
		{
			FRun R(TEXT("cessna_lands"), Fps, ECraft::Cessna, nullptr);
			Connect(R, W, Obstacles, 3.f);
			FVector P = bLava ? FVector(953, 1108, -700) : OnRunway(-900, 0);
			const float Head = bLava ? 285.f : 30.f, Sink = bLava ? 3.f : 1.2f;
			P.Z = bLava ? Ground(W, FVector(1005, 915, -700), 300.f).GroundDown - 14.0 : -26.0;
			R.M.ResetAirborne(P, Head, 62.f * Kt);
			R.M.Controls = FFlightControls();
			R.M.Controls.Throttle = R.M.ThrottleActual = 0.2f;
			R.M.FlapsActual = R.M.Controls.Flaps = 1.f;
			float Touch = -1.f, Stop = -1.f, Deep = -100.f, G = 0.f, TouchAlong = 0.f, Side = 0.f;
			auto Track = [&](double& Along) { const FVector2D Q = FVector2D(R.M.PosNed.X, R.M.PosNed.Y) - RunwayMid; Along = Q | RunwayDir; return float(Q | FVector2D(-RunwayDir.Y, RunwayDir.X)); };
			R.For(70.f, [&](float Dt)
			{
				Near(R, W, Obstacles, Dt);
				const float Under = float(R.M.PosNed.Z) - Ground(W, R.M.PosNed, 60.f).GroundDown;
				if (Under > 0.3f && Deep <= 0.3f) UE_LOG(LogTemp, Display, TEXT("LevelPhysics: Cessna goes under at %s after %.2f s, %s m/s"), *R.M.PosNed.ToCompactString(), R.T, *R.M.VelWorld().ToCompactString());
				Deep = FMath::Max(Deep, Under);
				double Along;
				if (Touch < 0.f)
				{
					R.Hold(Dt, false, -Sink, bLava ? 0.f : FMath::Clamp(-Track(Along) * 0.5f, -5.f, 5.f));
					if (R.M.bOnGround || R.M.bCrashed) { Touch = R.T; Track(Along); TouchAlong = float(Along); }
					return;
				}
				R.M.Controls.Throttle = 0.f;
				R.M.Controls.Elevator = 0.1f;
				R.M.Controls.Aileron = FMath::Clamp(-0.05f * R.Roll(), -1.f, 1.f);
				R.M.Controls.Brake = R.T - Touch > 3.f ? 0.6f : 0.f;
				Side = FMath::Max(Side, FMath::Abs(Track(Along)));
				if (R.T - Touch < 6.f) G = FMath::Max(G, -float(R.M.SpecificForceAvg.Z));
				if (Stop < 0.f && R.M.VelBody.Size() < 1.f) Stop = R.T - Touch;
			});
			UE_LOG(LogTemp, Display, TEXT("LevelPhysics: Cessna onto the %s at %.0f fps: down after %.1f s (%.0f m along the runway), stands after %.1f s, %.1f g, %.1f m beside the line, damage %d, bumps %d, crashed %d, centre at most %.2f m under the ground"),
				bLava ? TEXT("lava") : TEXT("runway"), Fps, Touch, bLava ? 0.f : TouchAlong, Stop, G, bLava ? 0.f : Side, R.M.Damage.Changes, R.M.ImpactCount, R.M.bCrashed ? 1 : 0, Deep);
			TestTrue(TEXT("Cessna: comes down"), Touch > 0.f);
			TestTrue(TEXT("Cessna: never under the ground"), Deep < 0.3f);
			if (bLava) continue;
			TestEqual(TEXT("Cessna: damage on the runway"), R.M.Damage.Changes, 0);
			TestTrue(TEXT("Cessna: stands on the runway"), Stop > 0.f && Side < 12.f && !R.M.bCrashed);
		}
	}
	return true;
}

#endif

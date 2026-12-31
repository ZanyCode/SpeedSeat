#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortLife.generated.h"

class ACessnaPawn;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
class UProceduralMeshComponent;
enum class EFortAlert : uint8;

/** Puts AFortLife into the game as soon as the military island is there. */
UCLASS()
class SPEEDSEATFLIGHT_API UFortLifeStart : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortLifeStart, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

private:
	bool bDone = false;
};

/**
 * The life on Isla Tormenta: lorries, cars, the follow-me car, the patrol boat, the people outdoors, barriers, the harbour crane, radar
 * and rotor. Who is where is worked out by FFlTraffic, FFlCrowd and FFlGuide (FortLifeSim.h, FortLifeCrowd.h) on another thread; this
 * actor only shows it, tells it where the player is, and passes on sounds and lines. Plan: Tools/make_fort_life.py.
 *
 *   -fortlife        there even without the level (tests)
 *   -fortbake        scans the finished level: Content/Data/fort_walk.bin (where one can walk), Tools/out/fort_tags.json; then quits
 *   -fortscenes      frame strips from fixed places (FortLifeCheck.cpp)
 *   -fortvisit       plays a visit by itself and checks what the garrison does (FortLifeCheck.cpp)
 *   -fortcost        logs the time on the game thread every 5 s
 *   -fortpose=<m>:<s>  pictures: at every place of the camera the island stands still <s> seconds after the beginning of an alarm (m = 1),
 *                    after giving up (m = 2) or after everybody was called out again (m = 0)
 *   fort.LifeMood    console: 0 routine, 1 alarm, 2 given up, whatever UFortState says; -1 = as UFortState says
 */
UCLASS()
class SPEEDSEATFLIGHT_API AFortLife : public AActor
{
	GENERATED_BODY()
public:
	AFortLife();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;

	/** Content/Data/<Name> as lines of words: fort_life.txt. For the tests as well. */
	static bool ReadPlan(struct FFortLifeSim& Sim);
	/** Reads fort_walk.bin. */
	static bool ReadGround(struct FFlGround& G);

private:
	/** An instance that moves: where it was in the last picture, for the motion vectors (without them everything that walks is smeared). */
	struct FMoved { FTransform Last; uint32 At = 0; bool bStill = false; };
	struct FShownPerson { FMoved Move; int32 Figure = -1, Instance = -1, Sport = -1; FString Clip; float Speed = -1.f, Lift = 0.f, LiftTo = 0.f; bool bOut = false, bSport = false, bDrill = false, bCap = false; };
	struct FShownCar { UStaticMeshComponent* Body = nullptr; int32 Wheels = 0; bool bLorry = true, bSolid = false, bDriver = false, bWheels = false; float FrontLift = 0.f, RearLift = 0.f, Roll = 0.f, FrontTo = 0.f, RearTo = 0.f, RollTo = 0.f, Nod = 0.f, Rev = 0.f; int32 Driver = -1, Still = 0, Near = -1; FVector Felt = FVector::ZeroVector; FMoved DriverMove, WheelMove[10]; };
	struct FStill { FTransform At; float From = 0.f, To = 24.f; int32 Figure = -1, Instance = -1; bool bShown = false, bGone = false; };      // in the hut, on the forklift
	struct FWheel { FVector At; float Radius; float ScaleY; bool bSteer; };
	struct FPart { TWeakObjectPtr<AActor> Actor; FRotator Rest; float Rpm = 0.f; int32 Barrier = -1; int32 Kind = 0; float Angle = 0.f; };

	TSharedPtr<struct FFortLifeSim> Sim;
	TArray<FShownPerson> Shown;
	TArray<FStill> Stills;
	struct FRope { TArray<UStaticMeshComponent*> Parts; int32 Group = 0, Spot = 0; bool bShown = true; };
	TArray<FRope> Ropes;                      // the line somebody makes fast, there only while he holds it
	TArray<FShownCar> Cars;                   // as Sim's vehicles, then the follow-me car and the lorry it leads
	TArray<FWheel> WheelsOf[2];               // lorry, car
	TArray<FPart> Parts;
	TArray<TPair<int32, FMoved>> Crew;         // of the patrol boat
	TArray<FVector> BoatLine;
	double BoatAt = 0.0;
	float Clock = 0.f, SinceLowPass = 100.f, SinceTower = 100.f, NoticeAge = 100.f, SinceSeen = 0.f, ShownHour = -1.f;
	uint32 Frame = 0;
	bool bShown = true, bWasFlying = false, bLanded = false, bAway = true, bLeadSaid = false, bCrewThere = false;
	double CostSum = 0.0, CostMost = 0.0, CostCars = 0.0, CostPeople = 0.0, CostVisit = 0.0, CostRest = 0.0;
	int32 CostN = 0;

	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Figures;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Bodies;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Wheels[2];
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Boat;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> BoatRadar;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Ball;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Crates;      // left lying by the porters at the alarm

	// ---- alarm and giving up: UFortState::Alert as long as the player is in the air
	struct FCloth { UProceduralMeshComponent* Mesh = nullptr; FRotator Rest; float Phase = 0.f, Out = 0.f; };
	TArray<FCloth> Cloths;                    // bed sheets and long johns on the lines, there once they have given up
	int32 MoodShown = -1, MoodForced = -1;    // EFlMood; -1 = nothing yet, as UFortState says
	float MoodFor = 0.f, CalmFor = 0.f, SayIn = -1.f, CraneClock = 0.f;
	bool bVisitorDown = false;                // the player is on the island: on his feet, in a car or in an aircraft on its wheels
	uint32 FakeFire = 0;                      // for the visit: bit n = launcher n + 1 is under fire
	int32 Sirens = 0;
	FVector LastEye = FVector::ZeroVector;
	void MoodNow(ACessnaPawn* P, float Dt);
public:
	/** The mood (EFlMood) for the state of the fight; bDown: the player is on the island, on its ground. */
	static int32 MoodOf(bool bHostile, EFortAlert Alert, bool bDown);
private:
	void Pose(int32 M, float Seconds);
	void HangOut();
	void ShowCloths(float Dt, const FVector& Eye);

	UStaticMeshComponent* AddMesh(const TCHAR* Path, USceneComponent* Under = nullptr);
	void FindParts();
	void Hide(bool bHide);
	bool Put(UInstancedStaticMeshComponent* C, int32 I, const FTransform& T, FMoved& M);
	void ShowPeople(const FVector& Eye, const FVector& Look);
	void ShowCars(float Dt, const FVector& Eye, const FVector& Look);
	void ShowBoat(float Dt, const FVector& Eye);
	void ShowParts(float Dt, const FVector& Eye);
	void Visitors(ACessnaPawn* P, float Dt);
	void Hear();
	void Say(ACessnaPawn* P, const FString& Text, float Seconds);
	void Bake();
	int32 Loose() const;
	void Check(ACessnaPawn* P, float Dt);        // FortLifeCheck.cpp
	void Scenes(float Dt);
	int32 FigureOf(const FString& Name);
	double Ground(const FVector& At, double Up, double Down, double Otherwise) const;
};

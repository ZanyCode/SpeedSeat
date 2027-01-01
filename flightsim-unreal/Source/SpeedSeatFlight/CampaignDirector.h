#pragma once

#include "CampaignHunt.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "CampaignDirector.generated.h"

class ACessnaPawn;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInterface;

/**
 * What the campaign adds to the level: the flying seat with its tins, the red button in the silo and the lever at the quay. Models come
 * from /Game/Flight/Fort/Campaign (SM_CampSeat, SM_CampSpindle, SM_CampTin, SM_CampButton, SM_CampLever); one that is missing is put together from plain shapes.
 */
UCLASS(NotPlaceable, Transient)
class SPEEDSEATFLIGHT_API ACampaignProps : public AActor
{
	GENERATED_BODY()
public:
	ACampaignProps();
	void Build(const FCampMap& Map);
	void Show(const FFlyingSeat& Seat);
	/** Its lights: glowing edges, engines, a trail behind every spindle that still works, blinking lamps. Pictures of the fort's effects in one draw call, no real lights. */
	void Shine(const FFlyingSeat& Seat, const FVector& Eye);
	/** The button goes in, the lever comes over. */
	void Press(ECampPlace Which);
	void Ready();
	/** A camera that flies along with the seat, so that the picture of it stands still; -campaigntour. */
	AActor* CloseUp(const FVector& From, const FVector& To);

private:
	static constexpr int32 MostTins = 24;
	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<USceneComponent> Seat;
	UPROPERTY() TObjectPtr<USceneComponent> Button;
	UPROPERTY() TObjectPtr<USceneComponent> Lever;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> Spindles;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> Tins;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> Flames;
	UPROPERTY() TObjectPtr<UStaticMesh> Cube;
	UPROPERTY() TObjectPtr<UStaticMesh> Cylinder;
	UPROPERTY() TObjectPtr<UStaticMesh> Cone;
	UPROPERTY() TObjectPtr<UMaterialInterface> Plain;
	UPROPERTY() TObjectPtr<class UFortSprites> Lights;
	UPROPERTY() TObjectPtr<class ACameraActor> Camera;
	struct FPast { FVector At; float Time; };
	TArray<FPast> Trails[FFlyingSeat::Spindles];
	TArray<FVector> Edges, Nozzles, Lamps;      // m in the seat of 9.40 m; Edges: two for each glowing line, Lamps: red and white in turn
	bool bShone = false, bLeverMoves = false;
	FVector ButtonAt = FVector::ZeroVector;
	bool bBuilt = false;

	USceneComponent* Node(USceneComponent* Parent);
	/** Size in m, place in m from its parent. */
	UStaticMeshComponent* Shape(USceneComponent* Parent, UStaticMesh* Mesh, const FVector& At, const FVector& Size, const FLinearColor& C, const FRotator& R = FRotator::ZeroRotator);
	/** True if there is such a model. */
	bool Model(USceneComponent* Parent, const TCHAR* Name);
};

/**
 * Connects the campaign (Campaign.h) with the game: tells it what the player does, puts him where a mission starts, sets the mood of the
 * garrison, runs the last fight and keeps the progress (settings.ini [campaign]). Displays and menu page: CampaignHud.cpp.
 *
 *   -campaigntour[=<s>]       shows every step for 6 s and goes on by itself: the mission of -campaign=, or all of them; then the game ends.
 *                             One line in the log for each step: where the player stands and in what
 *   -campaign=<key or 1..8>   starts a mission at once; console: campaign.skip reaches the goal of the moment, campaign.open unlocks all
 */
UCLASS()
class SPEEDSEATFLIGHT_API UCampaignDirector : public UTickableWorldSubsystem
{
	GENERATED_BODY()
	friend class FPlayBot;
public:
	static UCampaignDirector* Get(const UObject* WorldContext);
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UCampaignDirector, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

	FCampaign Game;
	bool IsOn() const { return Game.Phase != ECampPhase::Off; }

	// ---- menu
	void Begin(int32 Mission);
	void Again();
	/** Back to the normal game; the player stays where he is. */
	void Leave();

	// ---- keys that mean something else during a mission; true = the pawn does nothing with them
	bool TakesUse(const ACessnaPawn& P) const;
	bool TakesReset(const ACessnaPawn& P);

	// ---- for the displays
	float Dark = 0.f;                        // 0..1
	float Flash = 0.f;                       // 0..1, the camera
	float Since = 0.f;                       // s in this phase
	float StepFor = 0.f;                     // s in this step
	static constexpr float FailFor = 3.6f;   // s until it goes on at the checkpoint by itself; the pawn puts a wreck back after 4
	FVector MarkerUe() const;
	/** The name of the mission stands in the middle; nothing else is to be written there. */
	bool IsTitle() const { return Game.Phase == ECampPhase::Playing && Game.StepIndex == 0 && Game.Tries == 1 && Game.Time < 5.f; }

private:
	enum class EMove : uint8 { None, Darken, Wait };
	EMove Move = EMove::None;
	FCampStart Goal;
	float MoveFor = 0.f;
	FSeatHunt Hunt;
	bool bHunt = false;
	FFlyingSeat Falling;                     // after its last spindle, until it hits the sea or the ground
	TArray<FFortSite> SitesBefore;
	int32 Hits = 0, Out = 0;
	float HourBefore = -1.f, Puff = 0.f;
	FString LastLine;
	ECampPhase LastPhase = ECampPhase::Off;
	int32 LastStep = -1;
	FString StartWith;
	float Tour = 0.f;                        // s for each step, 0 = no tour
	bool bTourAll = false;
	int32 TourPart = -1;                     // of the last fight: whole, one spindle less, two less
	UPROPERTY() TObjectPtr<ACampaignProps> Props;

	ACessnaPawn* Pawn() const;
	FCampSense Sense(const ACessnaPawn& P) const;
	void Obey(const FCampOrders& O, ACessnaPawn& P);
	bool Arrive(ACessnaPawn& P);
	void SetMood(ECampMood M);
	void RunHunt(float Dt, ACessnaPawn& P);
	void EndHunt();
	void Show(const FFlyingSeat& S);
	void Fall(float Dt);
	void TourBehind(const FFlyingSeat& S, ACessnaPawn& P) const;
	/** One of the near views of the seat, -1 = back to the jet. */
	void TourClose(int32 View);
	int32 CloseView = -1;
	/** -campaigntour: to the place of the new step, and on to the next one. True = over, the director does nothing more in this frame. */
	void TourPlace(ACessnaPawn& P);
	void TourSense(FCampSense& S) const;
	bool TourOn(float Dt, ACessnaPawn& P);
	void Load();
	void Save() const;
	void Talk();
	void Sound(const TCHAR* Name, float Gain = 1.f, float Pitch = 1.f) const;
};

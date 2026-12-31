#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortLaunchers.generated.h"

class AActor;
class UFortState;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
struct FFortSite;

/**
 * Bodies of the arcade fight for Isla Tormenta (a game, shapes and numbers are made up): the turning launchers with their rockets, what is
 * left of a disabled one, everything that flies, and the missiles under the wings of the player's jet. Shows what FortState says, decides nothing.
 * The six lorries stand in the level and carry the tag FortLauncher:<id>; turntable, arm, rockets and washing are added here.
 *   -fortlauncherpose=aim|three|wreck|fly|jet    puts everything so for pictures
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortLaunchers : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Tick(float Dt) override;
	virtual void Deinitialize() override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortLaunchers, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

	/** Nose of the rocket that leaves next, as shown at this moment. */
	bool Muzzle(int32 SiteId, FVector& Pos, FVector& Dir) const;

	/** A rocket or missile exactly as drawn: place, direction (X forward) and scale; false if none is drawn under this FFortThreat::Id.
	    Set after all subsystems and the camera of a frame: the HUD reads this frame, another subsystem's Tick the frame before. */
	bool Shown(uint32 Id, FTransform& Out) const;
	bool Shown(uint32 Id, FVector& Pos) const;

private:
	struct FRig
	{
		int32 Id = 0;
		TWeakObjectPtr<AActor> Lorry;
		FTransform Base;
		TObjectPtr<UStaticMeshComponent> Table, Arm, Wash, Wreck;
		TObjectPtr<UInstancedStaticMeshComponent> Rockets;
		float Yaw = 0.f, Pitch = 0.f;        // as shown; yaw relative to the lorry
		int32 Loaded = 4;                    // instances on the rails
		float Slide = 0.f;                   // s since the last ones came back
		bool bAlive = true, bWash = true, bMoved = false;
	};
	struct FFlown { FVector Pos = FVector::ZeroVector; FTransform Last; float Age = 0.f; bool bSeen = false; };

	TArray<FRig> Rigs;
	TMap<uint32, FFlown> Flown, Lights;
	UPROPERTY(Transient) TObjectPtr<AActor> Holder;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Kept;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> FlyRockets;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> FlyMissiles;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> FlyFlares;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> JetRails;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> JetMissiles;
	int32 JetShown = -1, JetFull = -1;
	bool bBuilt = false;

	void Build();
	UStaticMeshComponent* Add(const TCHAR* Name, USceneComponent* Under, bool bMany, float Cull);
	void ShowRig(FRig& R, const FFortSite* S, const FVector& Eye, float Dt, bool bAlarm);
	void Load(FRig& R);
	FDelegateHandle AfterTickHandle;
	void AfterTick(UWorld* World, ELevelTick Type, float Dt);      // after fort_combat wrote the new places, whatever order the subsystems have
	void ShowFlying(const UFortState& S, const FVector& Eye, float Dt);
	void ShowJet(const UFortState& S);
	void Pose(UFortState& S) const;
};

struct SPEEDSEATFLIGHT_API FFortLaunchers
{
	/** Fills State.Sites from the lorries in the level: id, name, place, parked aim. Returns how many there are; 0 before UFortLevel is ready. */
	static int32 FindSites(UFortState& State);
	/** Where the next rocket of this launcher starts: call it before Rockets is counted down. */
	static bool Muzzle(const UWorld* World, int32 SiteId, FVector& Pos, FVector& Dir);
};

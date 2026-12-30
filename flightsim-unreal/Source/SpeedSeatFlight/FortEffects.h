#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortEffects.generated.h"

/** What something hits. */
enum class EFortGround : uint8 { Earth, Concrete, Water, Metal, Air };

/** What draws a trail. */
enum class EFortTrail : uint8
{
	Rocket,       // fired at the player: thick grey-white smoke, stays 20 s
	Missile,      // fired by the player: thinner and paler
	Debris        // a burning piece of a launcher (used by the explosions themselves)
};

/**
 * Smoke, fire and light of the combat on Isla Tormenta, and through FortSound also its sound: whoever calls one of these gets both.
 * Everything is one mesh of camera facing sprites that is written each frame while something is in the air, and costs nothing otherwise.
 * Positions and speeds in cm and cm/s, world.
 *
 * **The combat needs to call nothing**: everything follows from UFortState. OnLaunch (flame, dust, bang), Threats every tick (trail and motor of
 * each Id; bBurning), OnFlares, Arms.bFiring with Muzzle / MuzzleDir (flash, tracers), OnRound (impact), OnBlast (explosion, in the air a
 * burst; the ground is looked up), OnPlayerHit, Arms.Hurt (smoke behind the jet), OnSiteDestroyed (the whole destruction of a launcher; an
 * OnBlast at the same place at the same moment is not shown twice), OnAlert to Calm (fires out). The functions below are for the
 * rest: lorries' dust, fires, tests.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortEffects : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	/** Null only outside a game world. */
	static UFortEffects* Get(const UObject* WorldContext);

	// ---- rockets and missiles
	/** Ignition at the launcher: flame, dust that runs over the pad, bang and roar. bPad = false: dropped from the jet, only a puff. */
	void Launch(const FVector& Where, const FVector& Dir, bool bPad = true);
	/** Trail, flame and the passing sound with Doppler. Call MoveTrail every tick with the nozzle; Burn 0..1 = the motor (0: only a thin wisp, no flame). */
	int32 BeginTrail(EFortTrail Kind, const FVector& Nozzle, const FVector& Vel);
	void MoveTrail(int32 Id, const FVector& Nozzle, const FVector& Vel, float Burn = 1.f);
	/** The smoke stays and thins out by itself. */
	void EndTrail(int32 Id);

	// ---- the player's jet
	/** One flare; it falls by itself, see FlareAt. */
	void Flare(const FVector& From, const FVector& Vel);
	/** Where a flare is T seconds after its release and how hot it is (1..0, 0 = burnt out): the same curve for the picture and for the seekers. */
	static FVector FlareAt(const FVector& From, const FVector& Vel, float T, float* Heat = nullptr);
	static constexpr float FlareSeconds = 4.5f;
	/** Every tick while the cannon fires, and once with bFiring = false: muzzle flash, smoke, sound. */
	void Cannon(bool bFiring, const FVector& Muzzle, const FVector& Dir, const FVector& JetVel);
	/** One visible round (every fourth or so); flies straight with a slight drop for Life seconds. */
	void Tracer(const FVector& From, const FVector& Vel, float Life);
	/** A cannon round arrives. */
	void Impact(const FVector& Where, const FVector& Normal, EFortGround Ground);
	/** Smoke behind the damaged aircraft, every tick; Amount 0..1 (above 0.7 with flames). */
	void PlayerSmoke(float Amount, const FVector& Where, const FVector& Vel);

	// ---- explosions
	/** A rocket goes off beside its target. Vel = the rocket's. */
	void Burst(const FVector& Where, const FVector& Vel);
	/** Rocket or missile into ground, sea or a building. Size 1 = one missile. */
	void Explosion(const FVector& Where, EFortGround Ground, float Size = 1.f);
	/** All stages: flash, fireball, black smoke, flying pieces, rockets cooking off for 8 s, then a fire with a smoke column. */
	void DestroyLauncher(const FVector& Where);
	/** A fire with a column of smoke for Seconds. */
	void Fire(const FVector& Where, float Size, float Seconds);

	// ---- life on the island
	/** Dust of a driving lorry, every tick while it drives on earth. Key = any number of your own per vehicle, Width = its track in cm. */
	void Dust(uint32 Key, const FVector& Rear, const FVector& Vel, float Width);

	/** Everything away at once (new start, pictures). */
	void Reset();
	/** Something is burning, smoking or flying at the moment. */
	bool IsBusy() const;

	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

private:
	TSharedPtr<struct FFortFx> Fx;
	UPROPERTY() TObjectPtr<class AActor> Holder;
	UPROPERTY() TObjectPtr<class UFortSprites> Sprites;
	UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> Pieces;
	UPROPERTY() TArray<TObjectPtr<class UPointLightComponent>> Lights;
	friend struct FFortFx;
};

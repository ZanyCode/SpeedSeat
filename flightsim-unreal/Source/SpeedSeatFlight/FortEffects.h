#pragma once

#include "CoreMinimal.h"
#include "FortSprites.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortEffects.generated.h"

/** Something on the island that smokes, steams, sparks or shines all the time. */
enum class EFortSource : uint8
{
	Chimney,       // thin grey smoke of a stove or a heating
	Kitchen,       // white steam and smoke of the mess
	Barbecue,      // flames, embers and blue smoke of a grill or a camp fire
	Steam,         // valve or pipe: white, blown out along the source's X axis, gone after a few metres
	Diesel,        // exhaust of a generator or a waiting lorry
	Weld,          // welding in a workshop: blue flicker, sparks, in bursts
	Lamp,          // a lamp: glow, light around it, pool of light on the ground below
	Flood,         // floodlight: light cone along the source's X axis, pool of light where it hits
	Red,           // obstacle light that comes and goes
	Window,        // light that falls out of lit windows onto the ground before the house; nothing to see of the source itself
	Gate,          // light that falls out of a wide open, lit hall or tunnel onto the ground before it; comes from the tags of the rooms (FortRoom:...)
	Num
};

/**
 * Smoke, dust, spray, sparks and lamps of Isla Tormenta. Everything is one mesh of sprites that is written each frame while the camera is
 * near the island (3 km for smoke, 6 km for lamps), and costs nothing otherwise. Positions and speeds in cm and cm/s, world.
 *
 * What stands still comes from the level: an (empty) actor with the tag "FortFx:<kind>" or "FortFx:<kind>:<size>", kind = chimney, kitchen,
 * barbecue, steam, diesel, weld, lamp, flood, red (size: 1 = usual). Lamps and floodlights shine only at night. What moves calls Dust,
 * Exhaust and Wake every tick; vehicles far from the camera are skipped here, the caller need not check.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortEffects : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	/** Null only outside a game world. */
	static UFortEffects* Get(const UObject* WorldContext);

	/** Dust behind a vehicle on earth. Key = a number of your own per vehicle, Rear = on the ground under its rear axle, Width = its track in cm. */
	void Dust(uint32 Key, const FVector& Rear, const FVector& Vel, float Width);
	/** Exhaust pipe of a running engine, Throttle 0..1 (pulling away: dark puffs). Ahead = X axis of the body, so that the headlights of a standing lorry point somewhere. */
	void Exhaust(uint32 Key, const FVector& Pipe, const FVector& Vel, float Throttle, const FVector& Ahead = FVector::ZeroVector);
	/** Headlights of any vehicle, every frame while they are on; shines only at night, without a real light. Lamps = middle between the two, Half = half their distance in cm. Exhaust does it for the lorries. */
	void Headlight(uint32 Key, const FVector& Lamps, const FVector& Ahead, float Half);
	/** Bow wave, spray and wake of a boat. Bow = at the waterline, Length and Beam in cm. */
	void Wake(uint32 Key, const FVector& Bow, const FVector& Vel, float Length, float Beam);

	/** Every frame while somebody welds, Hand = where: arc, sparks, light and sound at the mark "FortFx:weld" next to it. Without calls it stays dark. */
	void Weld(const FVector& Hand);
	/** How much is welded at the moment, 0..1, for the sound */
	static float WeldLevel;
	/** 1 while the camp fire burns: from 17 to half past 23, when people sit round it. By day a thread of smoke. */
	static float FireLevel;

	/** A source that is not in the level; Dir = X axis of the source (cone, steam). Returns its number. */
	int32 AddSource(EFortSource Kind, const FVector& Where, const FVector& Dir = FVector(0, 0, -1), float Size = 1.f);
	void RemoveSource(int32 Id);
	/** Everything that moves away at once (pictures); the sources stay. */
	void Clear();

	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	/** The work of Tick, after all other subsystems: flame and rocket lie on the same place of the same frame. */
	void Update(float Dt);
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

private:
	void ReadLevel();
	void Prepare();
	TSharedPtr<struct FFortFx> Fx;
	UPROPERTY() TObjectPtr<class AActor> Holder;
	UPROPERTY() TObjectPtr<UFortSprites> Sprites;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> Look;
	UPROPERTY() TObjectPtr<UFortSprites> Flames;
	UPROPERTY() TObjectPtr<class UFortWake> Wakes;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> WakeLook;
	UPROPERTY() TObjectPtr<class UFortGlow> Glows;
	UPROPERTY() TObjectPtr<class UFortGlow> LampMap;                 // the light of all fixed lamps of the base in one
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> MapLook;
	UPROPERTY() TObjectPtr<class UTexture2D> LampTexture;
	UPROPERTY() TObjectPtr<class UTexture2D> ColdTexture;
	UPROPERTY() TArray<TObjectPtr<class USpotLightComponent>> Spots;
	UPROPERTY() TArray<TObjectPtr<class UPointLightComponent>> Lights;
};

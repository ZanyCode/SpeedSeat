#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortSound.generated.h"

/** Single sounds; file names Content/Data/audio/fort_<name>_<n>.ssad (Tools/make_fort_audio.py). */
enum class EFortSfx : uint8
{
	Launch,        // a rocket leaves its launcher
	MissileAway,   // the player's own missile leaves the rail
	BoomBig,       // launcher
	Boom,          // rocket or missile
	Burst,         // in the air, sharp
	Splash,        // into the sea
	CookOff,       // rockets that go off in the fire
	Flare,
	Hit,           // cannon round arrives
	Horn, Whistle, Cheer, Door,
	Num
};

enum class EFortLoop : uint8 { RocketMotor, MissileMotor, Cannon, Fire, Siren, Generator, Workshop, Harbour, Num };

/**
 * Sound of Isla Tormenta: one stereo mixer (UFortSynth) that places every sound itself: level and dullness over the distance, side, Doppler and
 * the delay of 343 m/s. Follows UFortState by itself: siren with the alarm, warning tones in the cockpit with Warning, OnSound.
 * Uses the players' volume sliders (effects, ambience, total); a limiter at the end keeps it from clipping.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortSound : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UFortSound* Get(const UObject* WorldContext);

	/** One sound at a place (cm, world); is heard later the farther away it is. */
	void Play(EFortSfx What, const FVector& Where, float Gain = 1.f, float Pitch = 1.f);
	/** A sound that goes on; 0 = no voice free. */
	int32 StartLoop(EFortLoop What, const FVector& Where, float Gain = 1.f);
	void MoveLoop(int32 Id, const FVector& Where, const FVector& Vel, float Gain = 1.f);
	void StopLoop(int32 Id, float FadeSeconds = 0.15f);
	/** A few seconds of radio crackle in the cockpit, no word can be understood. */
	void Radio(float Seconds);
	void Reset();

	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

private:
	TSharedPtr<struct FFortMix> Mix;
	UPROPERTY() TObjectPtr<class UFortSynth> Synth;
	UPROPERTY() TObjectPtr<class AActor> Holder;
};

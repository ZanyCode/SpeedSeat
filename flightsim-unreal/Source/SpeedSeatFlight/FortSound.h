#pragma once

#include "CoreMinimal.h"
#include "Components/SynthComponent.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortSound.generated.h"

/** Single sounds, made by Tools/make_fort_audio.py (Content/Data/audio/fort_<name>_<n>.ssad). */
enum class EFortSfx : uint8 { Horn, Whistle, Cheer, Barrier, March, Kick, Clank, Mumble,
	// the arcade fight
	Launch, Bang, Boom, Splash, Pop, Flares, Missile, Hit, Seen, Aimed, Incoming, Num };

/** Sounds that go on. */
enum class EFortLoop : uint8 { Generator, Workshop, Harbour, Radio, Pen, Bunker, Lorry, Car, Boat, Weld, Fire, Siren, Rocket, Cannon, Num };

/** Plays the mixer; not spatial, the mixer places everything itself. */
UCLASS()
class SPEEDSEATFLIGHT_API UFortSynth : public USynthComponent
{
	GENERATED_BODY()
public:
	UFortSynth(const FObjectInitializer& Init);
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
	TSharedPtr<struct FFortMix> Mix;
};

/**
 * Sound of Isla Tormenta: one stereo mixer that places every sound itself (level and dullness over the distance, side, Doppler, the delay
 * of sound for single ones) and adds the echo of the bunker, the pen and the halls while the listener is in them. Uses the players' sliders
 * (ambience, total; the fight: effects, its warning tones in the cockpit: menu sounds); a limiter at the end keeps it from clipping. Silent and free when nobody is within 2.5 km.
 *
 * What stands still comes from the level: actors with the tag "FortSound:<kind>" or "FortSound:<kind>:<gain>", kind = generator, workshop,
 * harbour, radio, pen, bunker, fire. Rooms with echo: "FortRoom:<bunker|pen|hall>:<x>:<y>:<z>" = half its size in metres along the actor's axes, the
 * actor in its middle. UFortState::OnSound (horn, whistle, cheer, barrier, march) is followed by itself.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortSound : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UFortSound* Get(const UObject* WorldContext);

	/** One sound at a place (cm, world). Mumble = somebody says a line that cannot be understood. */
	void Play(EFortSfx What, const FVector& Where, float Gain = 1.f, float Pitch = 1.f);
	/** A sound of the fight on foot, fort_foot_<Name>_<n>.ssad; without a place it is in the player's ears. */
	void PlayFoot(const TCHAR* Name, const FVector* Where, float Gain = 1.f, float Pitch = 1.f);
	/** Engine of a vehicle, every tick while it runs; stops by itself when the calls stop. Key = a number of your own, Rev 0..1 = idle .. full. */
	void Engine(uint32 Key, EFortLoop What, const FVector& Where, const FVector& Vel, float Rev);
	/** A steady sound that is not in the level; returns its number. */
	int32 AddLoop(EFortLoop What, const FVector& Where, float Gain = 1.f);
	void RemoveLoop(int32 Id);

	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

private:
	void ReadLevel();
	void Hear(FName What, const FVector& Where);
	/** Siren, rockets on their way, cannon and the three warnings, from UFortState. */
	void Fight(float Dt);
	void Move(uint32 Key, EFortLoop What, const FVector& Where, const FVector& Vel, float Gain, float Pitch, bool bHead = false);
	float SirenLevel = 0.f, AlarmFor = 0.f, ToneIn = 0.f, WarnedFor = 0.f;
	bool bSirenOff = false;
	int32 LastWarning = 0;
	TSharedPtr<struct FFortMix> Mix;
	UPROPERTY() TObjectPtr<UFortSynth> Synth;
	UPROPERTY() TObjectPtr<class AActor> Holder;
};

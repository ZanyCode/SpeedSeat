#pragma once

#include "CoreMinimal.h"
#include "FlightAudio.h"
#include "EngineSound.h"
#include "JeepSound.generated.h"

/** What the jeep adds to FAircraftSoundParams (Rpm, Load, GroundSpeedMs, bRunway, bWater, touchdowns and impacts are used from there). */
struct FJeepSoundParams
{
	float Slip = 0.f;          // 0..1 sliding tyres
	bool bLoose = true;        // earth or grass, not paved
	bool bWheelsDown = true;
	bool bHorn = false;
	float Water = 0.f;         // 0..1 wheels under water
};

/** Six-cylinder engine (FEngineSound, simulated cylinder by cylinder), tyres on earth or tarmac, wind, suspension, horn. */
class FJeepSoundGen
{
public:
	explicit FJeepSoundGen(float InSampleRate = 48000.f);
	/** Interleaved stereo. */
	void Render(float* Out, int32 Frames);
	FAircraftSoundParams P;
	FJeepSoundParams J;

private:
	float Sr, Dt;
	FlightAudio::FRng R{ 0x4a454550u };
	FlightAudio::FPink PinkA, PinkB;
	float RpmS = 800.f, LoadS = 0.f, SpeedS = 0.f, SlipS = 0.f, DownS = 1.f, HornS = 0.f, WaterS = 0.f, LooseS = 1.f;
	float DopS = 1.f, DistS = 1.f, PanS = 0.f, FadeS = 0.f, CockpitS = 1.f;
	FEngineSound Engine;
	FEngineSoundParts EngineBuf[32];
	float HornA = 0.f, HornB = 0.f;
	float Brown = 0.f, Thump = 0.f, ThumpPh = 0.f, Rattle = 0.f, Pebble = 0.f, Crash = 0.f;
	FlightAudio::FBiquad BodyLp, RollLp, RollBp, StoneHp, SlideBp, SquealBp, WindBp, WaterBp, RattleBp, CrashBp, HornLp, AirLp, OutHp;
	int32 LastTouchdown = -1, LastImpact = -1, LastClick = -1;
	void UpdateBlock(float BlockDt);
};

UCLASS()
class SPEEDSEATFLIGHT_API UJeepSynth : public USynthComponent
{
	GENERATED_BODY()
public:
	UJeepSynth(const FObjectInitializer& Init);
	void SetParams(const FAircraftSoundParams& In, const FJeepSoundParams& Jeep);
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
private:
	FCriticalSection Lock;
	FAircraftSoundParams Pending;
	FJeepSoundParams PendingJeep;
	TUniquePtr<FJeepSoundGen> Gen;
};

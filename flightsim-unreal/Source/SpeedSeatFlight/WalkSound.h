#pragma once

#include "FlightAudio.h"
#include "WalkSound.generated.h"

/** What the feet are on. */
enum class EWalkGround : uint8 { Grass, Leaves, Sand, Stone, Wood, Mud, Count };

struct FWalkSoundParams
{
	int32 StepCount = 0, LandCount = 0;
	float StepSpeed = 0.f;      // m/s
	float LandSink = 0.f;       // m/s
	EWalkGround Ground = EWalkGround::Grass;
	float Water = 0.f;          // 0..1, how deep the feet are in it
	bool bSwimming = false;
	float Fade = 0.f, Volume = 1.f;
};

/** Footsteps, splashes and swimming strokes of the person on foot. Synthesised: heel and sole, each a short burst of noise. */
class FWalkSoundGen
{
public:
	explicit FWalkSoundGen(float InSampleRate = 48000.f);
	/** Interleaved stereo. */
	void Render(float* Out, int32 Frames);
	FWalkSoundParams P;

private:
	struct FBurst { float Wait = 0.f, Time = 0.f, Attack = 0.004f, Length = 0.f, Gain = 0.f, Grain = 0.f; FlightAudio::FBiquad Lo, Hi; };
	float Sr, Dt, FadeS = 0.f, GrainS = 0.f;
	FlightAudio::FRng R{ 0x7a11u };
	FBurst Bursts[8];
	int32 Next = 0, LastStep = -1, LastLand = -1;
	float Thud = 0.f, ThudPh = 0.f, ThudHz = 80.f;
	float Side = 1.f, Pan = 0.f;
	void Burst(float Wait, float Attack, float Length, float Gain, float LowHz, float HighHz, float Grain);
	void Step(float Loud);
};

UCLASS()
class UWalkSynth : public USynthComponent
{
	GENERATED_BODY()
public:
	UWalkSynth(const FObjectInitializer& ObjInit);
	void SetParams(const FWalkSoundParams& In);
protected:
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
private:
	TUniquePtr<FWalkSoundGen> Gen;
	FCriticalSection Lock;
	FWalkSoundParams Pending;
};

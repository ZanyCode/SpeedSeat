#pragma once

#include "FlightAudio.h"

/** Model plane: whirr of a small electric motor with its propeller, a little airstream, taps and thuds. Synthesised like the others. */
class FToySoundGen
{
public:
	explicit FToySoundGen(float InSampleRate = 48000.f);
	/** Interleaved stereo. */
	void Render(float* Out, int32 Frames);
	FAircraftSoundParams P;

private:
	float Sr, Dt;
	FlightAudio::FRng R{ 0x30c3u };
	FlightAudio::FPink Pink;
	float RpmS = 0.f, LoadS = 0.f, IasS = 0.f, DistS = 1.f, PanS = 0.f, FadeS = 0.f, DopS = 1.f, RollS = 0.f;
	float PropPh = 0.f, GearPh = 0.f, Knock = 0.f, KnockPh = 0.f, KnockHz = 300.f;
	FlightAudio::FBiquad PropLp, AirBp, HissBp, KnockBp, TyreLp, OutHp[2], Far[2];
	int32 LastImpact = -1, LastTouchdown = -1, LastClick = -1;
	void UpdateBlock(float BlockDt);
};

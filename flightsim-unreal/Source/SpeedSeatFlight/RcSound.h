#pragma once

#include "FlightAudio.h"

/** Radio-controlled car: whine of the brushless motor and its small gears, studded tyres, knocks of the plastic. Synthesised like the others. */
class FRcSoundGen
{
public:
	explicit FRcSoundGen(float InSampleRate = 48000.f);
	/** Interleaved stereo. */
	void Render(float* Out, int32 Frames);
	FAircraftSoundParams P;

private:
	float Sr, Dt;
	FlightAudio::FRng R{ 0x5243u };
	FlightAudio::FPink Pink;
	float RpmS = 0.f, LoadS = 0.f, SpeedS = 0.f, SlipS = 0.f, RollS = 0.f, HardS = 0.f, DistS = 1.f, PanS = 0.f, FadeS = 0.f, DopS = 1.f;
	float MotorPh = 0.f, GearPh = 0.f, TurnPh = 0.f, StudPh = 0.f, Knock = 0.f, KnockPh = 0.f, KnockHz = 300.f, Rattle = 0.f;
	FlightAudio::FBiquad MotorLp, GearBp, RollBp, SlideBp, SquealBp, KnockBp, RattleBp, OutHp[2], Far[2];
	int32 LastImpact = -1, LastTouchdown = -1;
	void UpdateBlock(float BlockDt);
};

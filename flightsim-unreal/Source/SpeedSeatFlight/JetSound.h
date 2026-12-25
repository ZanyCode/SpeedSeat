#pragma once

#include "FlightAudio.h"

/** What the jet adds to FAircraftSoundParams. */
struct FJetSoundParams
{
	float Spool = 0.f, Afterburner = 0.f, Airbrake = 0.f, Gear = 1.f;
};

/**
 * Eurofighter sound, synthesised like the Cessna's (no recordings): two EJ200 as turbulent roar whose level and
 * brightness follow the thrust, a quiet two-engine fan whine that climbs with the spool, afterburner rumble and crackle,
 * airstream, airbrake and gear roar, buffet, tyres, touchdown and crash. Cockpit / outside mix like FAircraftSoundGen.
 */
class FJetSoundGen
{
public:
	explicit FJetSoundGen(float InSampleRate = 48000.f);
	/** Interleaved stereo. */
	void Render(float* Out, int32 Frames);
	FAircraftSoundParams P;
	FJetSoundParams J;

private:
	float Sr, Dt;
	FlightAudio::FRng R{ 0x7e57a11u };
	FlightAudio::FPink PinkL, PinkR, PinkW;
	float SpoolS = 0.f, AbS = 0.f, IasS = 0.f, DopS = 1.f, DistS = 1.f, PanS = 0.f, AspS = 0.f, FadeS = 0.f, CockpitS = 1.f;
	float BrakeS = 0.f, GearS = 1.f, GearMoveS = 0.f, BuffetS = 0.f, RollS = 0.f, RunS = 1.f;
	float BrownL = 0.f, BrownR = 0.f, Flut = 0.f, FlutT = 0.f, Crackle = 0.f;
	float Ph[2][3] = {}, MotorPh = 0.f;
	FlightAudio::FBiquad RoarLp[2], RoarBody[2], RumbleLp[2], HissBp, WindBp, WindLo, DirtyBp, BufLp, TyreLp, CrackHp, CabLp[2], AirLp[2], OutHp[2], ScreechBp;
	int32 LastTouchdown = -1, LastClick = -1;
	bool bLastCrashed = false;
	float LastGear = 1.f, Thump = 0.f, ThumpPh = 0.f, Screech = 0.f, Clunk = 0.f, ClunkPh = 0.f, CrashT = 1e9f;
	void UpdateBlock(float BlockDt);
};

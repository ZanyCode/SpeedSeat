#pragma once

#include "FlightAudio.h"

/**
 * Apache sound, synthesised (no recordings): the beat of the four blades (19 a second, harder when they pull or fly fast), the buzz of the
 * tail rotor, two turbines and the gearbox, air, wheels, bumps and the crash. Uses only FAircraftSoundParams:
 * Rpm = rotor speed in %, Load = how hard it pulls (FHeliModel::Torque), StallWarning = tail rotor lost.
 * Cockpit / outside mix like FJetSoundGen.
 */
class FHeliSoundGen
{
public:
	explicit FHeliSoundGen(float InSampleRate = 48000.f);
	/** Interleaved stereo. */
	void Render(float* Out, int32 Frames);
	FAircraftSoundParams P;

private:
	float Sr, Dt;
	FlightAudio::FRng R{ 0xa9ac8e1u };
	FlightAudio::FPink PinkL, PinkR, PinkW;
	float RotS = 0.f, LoadS = 0.f, IasS = 0.f, DopS = 1.f, DistS = 1.f, PanS = 0.f, AspS = 0.f, FadeS = 0.f, CockpitS = 1.f, TailS = 1.f, RollS = 0.f, TurbS = 0.f;
	float BladePh = 0.f, TailPh = 0.f, Turb[3] = {}, GearPh[2] = {}, Blade = 1.f, Brown = 0.f, Flut = 0.f, FlutT = 0.f, AlarmPh = 0.f, AlarmT = 0.f;
	FlightAudio::FBiquad BeatLp, SlapBp, DownLp, JetBp, WindBp, WindLo, TyreLp, CabLp[2], AirLp[2], OutHp[2];
	int32 LastTouchdown = -1, LastImpact = -1;
	bool bLastCrashed = false;
	float Thump = 0.f, ThumpPh = 0.f, Bang = 0.f, CrashT = 1e9f;
	void UpdateBlock(float BlockDt);
};

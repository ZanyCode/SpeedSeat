#pragma once

#include <memory>

/**
 * Piston engines simulated cylinder by cylinder with Firing Order (ThirdParty/FiringOrder, MIT): gas exchange, combustion
 * and pressure waves in the pipes, 96000 steps a second. The game sets speed and throttle, the sound follows from them.
 * No Unreal types in here, so Tools/engine_desk builds it without the engine.
 *
 * Use (one object per vehicle, only from the audio thread after construction):
 *     FEngineSound Engine(EEngineSound::Jeep, SampleRate);
 *     every 32 samples or so:  Engine.Set(Rpm, Load, bFiring, Damage, Doppler);  Engine.Render(Parts, 32);
 * and mix the parts to taste: the exhaust is what a listener outside hears most, a cabin wall takes its highs away.
 */
enum class EEngineSound { Cessna, Jeep };

/** One sample, split by where it comes from. Each part is around 1 (rms) at full throttle, before its weight in the mix (the exhaust of the Cessna about 0.25 without its steady flow below 35 Hz). */
struct FEngineSoundParts
{
	float Exhaust = 0.f, Intake = 0.f, Mechanical = 0.f, Propeller = 0.f;
};

class FEngineSound
{
public:
	FEngineSound(EEngineSound Kind, float SampleRate);
	~FEngineSound();
	/**
	 * Load: throttle 0..1. bFiring: false = ignition off or engine dead, a turning engine then only pumps air.
	 * Damage: 0 = whole .. 1, cylinders drop out and the block knocks. Doppler: 1 = no relative movement.
	 */
	void Set(float Rpm, float Load, bool bFiring = true, float Damage = 0.f, float Doppler = 1.f);
	void Render(FEngineSoundParts* Out, int Frames);
	/** Manifold pressure in bar (desk test). */
	float Manifold() const;

private:
	struct FImpl;
	std::unique_ptr<FImpl> Impl;
};

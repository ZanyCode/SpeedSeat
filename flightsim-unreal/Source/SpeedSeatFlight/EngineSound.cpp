#include "EngineSound.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#if defined(__SSE2__) || defined(_M_X64)
#include <xmmintrin.h>
#define HAS_SSE 1
#endif

// Unreal defines PI as a macro and treats these warnings as errors.
#pragma push_macro("PI")
#undef PI
#ifdef _MSC_VER
#pragma warning(push)
#pragma warning(disable : 4100 4189 4244 4267 4305 4456 4457 4458 4459 4505 4701 4702 4996)
#endif
namespace FiringOrder
{
#include "ThirdParty/FiringOrder/FiringOrder.inl"

	/** Lycoming O-320 with a fixed two-blade propeller: 5.24 l, bore 130 mm, stroke 98 mm, one muffler and one short stack under the cowling. */
	static EngineSpec Cessna()
	{
		EngineSpec s;
		s.name = "Lycoming O-320";
		s.cyl = layout(even(4), { 0 }, { 0.95, 0.42, 0.80, 0.36 });     // fires 1-3-2-4, the front cylinders have the longer pipes
		s.litres = 5.24; s.boreStroke = 1.32; s.compression = 8.5; s.rodRatio = 1.7; s.idle = 700; s.redline = 2700; s.inertia = 1.5;
		s.breath = 0.75; s.evo = 122; s.evc = 378; s.ivo = 345; s.ivc = 590; s.burnDur = 62;
		s.burnVar = 0.16;                                               // one carburettor feeds four big cylinders
		s.headerDia = 0.045;
		s.exhaust = { { 0.45, 0.115, 4200, 0.94 }, { 0.40, 0.056, 9000, 0.98 } };
		s.steep = 1.0; s.crackle = 0.05; s.exNoise = 0.6; s.airHz = 7000; s.runnerLen = 0.42; s.plenum = 1.6; s.ductLen = 0.35;
		s.exLevel = 1; s.inLevel = 1; s.mechLevel = 1;
		s.block = { { 620, 1400, 2700 } };
		s.propeller = true; s.propGear = 1; s.propBlades = 2; s.propLevel = 5.8;
		return s;
	}

	/** Straight six of an old off-roader, 4.0 l, two cast manifold halves into one pipe and one muffler. */
	static EngineSpec Jeep()
	{
		EngineSpec s;
		s.name = "Off-road straight-six";
		s.cyl = layout(even(6), { 0 }, { 0.34, 0.46, 0.40, 0.42, 0.44, 0.36 });   // fires 1-5-3-6-2-4
		s.litres = 3.96; s.boreStroke = 1.135; s.compression = 8.8; s.idle = 750; s.redline = 5200; s.inertia = 0.25;
		s.breath = 0.85; s.evo = 126; s.evc = 372; s.ivo = 348; s.ivc = 586; s.burnDur = 58; s.burnVar = 0.09;
		s.headerDia = 0.040;
		s.exhaust = { { 1.0, 0.057, 3000, 0.80 }, { 0.40, 0.085, 1300, 0.80 }, { 1.60, 0.054, 4000, 0.85 } };
		s.steep = 0.6; s.crackle = 0.10; s.exNoise = 0.8; s.airHz = 7000; s.runnerLen = 0.30; s.plenum = 3.5; s.ductLen = 0.5;
		s.exLevel = 1; s.inLevel = 1; s.mechLevel = 1;
		s.block = { { 780, 1750, 3300 } };
		return s;
	}
}
#ifdef _MSC_VER
#pragma warning(pop)
#endif
#pragma pop_macro("PI")

namespace
{
	constexpr int Taps = 48;
	constexpr int Parts = 4;
	constexpr float SimRate = 48000.f;

	/** Low-pass for the way from 96 to 48 kHz. */
	struct FHalfBand
	{
		float H[Taps];
		FHalfBand()
		{
			double Sum = 0.0;
			for (int i = 0; i < Taps; ++i)
			{
				const double Pi = 3.14159265358979, X = i - (Taps - 1) / 2.0;
				const double W = 0.42 - 0.5 * std::cos(2 * Pi * i / (Taps - 1)) + 0.08 * std::cos(4 * Pi * i / (Taps - 1));
				const double V = std::sin(Pi * 0.44 * X) / (Pi * X) * W;
				H[i] = float(V);
				Sum += V;
			}
			for (float& V : H) V = float(V / Sum);
		}
	};
	const FHalfBand GHalfBand;

	FiringOrder::EngineSpec SpecOf(EEngineSound Kind) { return Kind == EEngineSound::Jeep ? FiringOrder::Jeep() : FiringOrder::Cessna(); }
}

struct FEngineSound::FImpl
{
	EEngineSound Kind;
	float Step;                                 // simulated samples per output sample without Doppler
	FiringOrder::Engine Engine;
	float History[Parts][Taps * 2] = {};        // written twice, so that the last Taps samples are always in one piece
	int At = 0;
	float Frames[4][Parts] = {};                // the last four at 48 kHz, for the interpolation
	float Pos = 0.f, Pitch = 1.f;
	float Rpm = 0.f, Gas = 0.f, Damage = 0.f, Wander = 0.f, WanderTo = 0.f, KnockPhase = 0.f;
	bool bFiring = true;
	int WanderLeft = 0, StoppedFor = 0;
	FiringOrder::Rng Rng;

	FImpl(EEngineSound InKind, float SampleRate) : Kind(InKind), Step(SimRate / SampleRate), Engine(SpecOf(InKind), false)
	{
		// measured by Tools/engine_desk (--levels); calibrating here would cost a tenth of a second at every start
		if (InKind == EEngineSound::Jeep) Engine.setLevels(1.0 / 550, 1.0 / 216, 1.0 / 1.05);
		else Engine.setLevels(1.0 / 4270, 1.0 / 296, 1.0 / 0.143);
		Engine.setIdleAir(0.010);
		// mixture and pulse strength of each cylinder behind one carburettor: the uneven beat between the firings
		static const double CessnaCyl[][2] = { { 1.0, 1.12 }, { 0.84, 0.66 }, { 1.10, 1.20 }, { 0.93, 0.92 } };
		static const double JeepCyl[][2] = { { 1.0, 1.0 }, { 0.93, 0.86 }, { 1.05, 1.08 }, { 0.96, 0.92 }, { 1.07, 1.12 }, { 0.90, 0.95 } };
		if (InKind == EEngineSound::Jeep) for (size_t i = 0; i < 6; ++i) Engine.setCylinder(i, JeepCyl[i][0], JeepCyl[i][1]);
		else for (size_t i = 0; i < 4; ++i) Engine.setCylinder(i, CessnaCyl[i][0], CessnaCyl[i][1]);
		Engine.setCold(0);
	}

	void Simulate(float* Out)
	{
		// stopped and faded out: nothing to compute
		if (Rpm < 5.f) { if (StoppedFor < int(SimRate) * 2) ++StoppedFor; } else StoppedFor = 0;
		if (StoppedFor >= int(SimRate) * 2) { for (int k = 0; k < Parts; ++k) Out[k] = 0.f; return; }
		if (--WanderLeft < 0) { WanderLeft = 4800 + int(Rng.uni() * 14000); WanderTo = float(Rng.bi()); }
		Wander += (WanderTo - Wander) * 0.0002f;
		const float Idle = std::clamp((1300.f - Rpm) / 600.f, 0.f, 1.f);
		Engine.uneven = 0.05 + 0.17 * Idle;
		Engine.hold(Rpm * (1.f + Wander * (0.002f + 0.012f * Idle)), Gas, false, bFiring);
		if (Damage > 0.05f && Rpm > 100.f)
		{
			// a loose bearing: one knock per turn, each a little different, far softer when no combustion hits it
			KnockPhase += Rpm / 60.f / SimRate;
			if (KnockPhase >= 1.f) { KnockPhase -= 1.f; Engine.click(Damage * (bFiring ? 0.75 : 0.30) * (6.0 + 8.0 * Rng.uni()) * (Kind == EEngineSound::Jeep ? 4.7 : 1.0)); }
		}
		for (int n = 0; n < 2; ++n)
		{
			double L, R, In, Mech;
			Engine.step(L, R, In, Mech);
			const float V[Parts] = { float((L + R) * 0.7071), float(In), float(Mech), float(Engine.prop) };
			for (int k = 0; k < Parts; ++k) History[k][At] = History[k][At + Taps] = V[k];
			At = (At + 1) % Taps;
		}
		for (int k = 0; k < Parts; ++k)
		{
			const float* H = History[k] + At;
			float Sum = 0.f;
			for (int i = 0; i < Taps; ++i) Sum += GHalfBand.H[i] * H[i];
			Out[k] = Sum;
		}
	}
};

FEngineSound::FEngineSound(EEngineSound Kind, float SampleRate) : Impl(std::make_unique<FImpl>(Kind, SampleRate)) {}
FEngineSound::~FEngineSound() = default;

float FEngineSound::Manifold() const { return float(Impl->Engine.manifold()); }

void FEngineSound::Set(float Rpm, float Load, bool bFiring, float Damage, float Doppler)
{
	FImpl& I = *Impl;
	I.Rpm = std::clamp(Rpm, 0.f, float(I.Engine.spec.redline) * 1.1f);
	I.bFiring = bFiring;
	I.Pitch = std::clamp(Doppler, 0.5f, 2.f);
	// A carburettor never cuts the fuel, so the throttle stays a crack open and the engine burbles when it coasts.
	const float Least = 0.03f;
	I.Gas = Least + (1.f - Least) * std::clamp(Load, 0.f, 1.f);
	I.Damage = std::clamp(Damage, 0.f, 1.f);
	// one cylinder goes first, then a second one, the others only stumble
	auto& M = I.Engine.misfire;
	M.fill(0.10 * I.Damage);
	M[0] = std::min(1.0, 1.8 * I.Damage);
	M[2] = std::clamp(2.0 * (I.Damage - 0.35), 0.10 * I.Damage, 0.9);
}

void FEngineSound::Render(FEngineSoundParts* Out, int Frames)
{
	FImpl& I = *Impl;
#ifdef HAS_SSE
	const unsigned int Csr = _mm_getcsr();
	FiringOrder::flushDenormals();
#endif
	for (int n = 0; n < Frames; ++n)
	{
		I.Pos += I.Step * I.Pitch;
		while (I.Pos >= 1.f)
		{
			I.Pos -= 1.f;
			std::memmove(I.Frames[0], I.Frames[1], sizeof(float) * Parts * 3);
			I.Simulate(I.Frames[3]);
		}
		float V[Parts];
		for (int k = 0; k < Parts; ++k)
		{
			const float A = I.Frames[0][k], B = I.Frames[1][k], C = I.Frames[2][k], D = I.Frames[3][k], T = I.Pos;
			V[k] = B + 0.5f * T * (C - A + T * (2.f * A - 5.f * B + 4.f * C - D + T * (3.f * (B - C) + D - A)));
		}
		Out[n] = { V[0], V[1], V[2], V[3] };
	}
#ifdef HAS_SSE
	_mm_setcsr(Csr);
#endif
}

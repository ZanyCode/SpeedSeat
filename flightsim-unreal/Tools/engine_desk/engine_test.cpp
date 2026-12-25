// Desk test of the piston engine simulation (Source/SpeedSeatFlight/EngineSound.*), see README.md.
//   engine_test --levels      rms of every part at 70 % of the redline, full throttle (for setLevels in EngineSound.cpp)
//   engine_test               speed, manifold pressure, damage and stop checks; exit code = failed checks
#include "EngineSound.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

struct FRms { double E = 0, I = 0, M = 0, P = 0; float Peak = 0, Map = 0; bool bFinite = true; };

static FRms Run(FEngineSound& S, float Rpm, float Load, float Seconds, bool bFiring = true, float Damage = 0, float Doppler = 1)
{
	FRms R; FEngineSoundParts B[32]; long n = 0; float Slow = 0; const int Blocks = int(Seconds * 1500);
	for (int b = 0; b < Blocks; ++b)
	{
		S.Set(Rpm, Load, bFiring, Damage, Doppler);
		S.Render(B, 32);
		for (FEngineSoundParts& X : B)
		{
			Slow += (X.Exhaust - Slow) * 0.0046f;      // the steady flow below 35 Hz is not heard
			X.Exhaust -= Slow;
			if (b < Blocks / 3) continue;
			R.E += X.Exhaust * X.Exhaust; R.I += X.Intake * X.Intake; R.M += X.Mechanical * X.Mechanical; R.P += X.Propeller * X.Propeller; ++n;
			R.Peak = std::fmax(R.Peak, std::fabs(X.Exhaust));
			R.bFinite = R.bFinite && std::isfinite(X.Exhaust + X.Intake + X.Mechanical + X.Propeller);
		}
	}
	for (double* V : { &R.E, &R.I, &R.M, &R.P }) *V = std::sqrt(*V / n);
	R.Map = S.Manifold();
	return R;
}

int main(int argc, char** argv)
{
	const bool bLevels = argc > 1 && !std::strcmp(argv[1], "--levels");
	int Failed = 0;
	auto Check = [&](const char* What, bool bOk) { printf("  %-52s %s\n", What, bOk ? "ok" : "FAILED"); Failed += !bOk; };
	for (EEngineSound Kind : { EEngineSound::Cessna, EEngineSound::Jeep })
	{
		const bool bCessna = Kind == EEngineSound::Cessna;
		const float Red = bCessna ? 2700.f : 5200.f, Idle = bCessna ? 700.f : 750.f;
		printf("%s\n", bCessna ? "Cessna" : "Jeep");
		FEngineSound S(Kind, 48000.f);
		if (bLevels) { const FRms R = Run(S, Red * 0.7f, 1.f, 6.f); printf("  exhaust %.6g intake %.6g mechanical %.6g propeller %.6g\n", R.E, R.I, R.M, R.P); continue; }
		for (float Rpm : { Idle, Red * 0.5f, Red * 0.7f, Red * 0.9f, Red })
			for (float Load : { 0.f, 0.3f, 0.75f, 1.f })
			{
				const FRms R = Run(S, Rpm, Load, 3.f);
				printf("  %5.0f rpm gas %.2f: manifold %.2f bar, exhaust %.3f (peak %.2f) intake %.3f mechanical %.3f propeller %.3f\n", Rpm, Load, R.Map, R.E, R.Peak, R.I, R.M, R.P);
				if (!R.bFinite) Check("finite", false);
			}
		const auto T0 = std::chrono::steady_clock::now();
		const FRms Whole = Run(S, Red * 0.9f, 0.75f, 10.f);
		const double Cpu = std::chrono::duration<double>(std::chrono::steady_clock::now() - T0).count() * 10.0;
		printf("  computing time: %.1f %% of one core\n", Cpu);
		Check("faster than a third of real time", Cpu < 33.0);
		const FRms Hurt = Run(S, Red * 0.7f, 0.75f, 6.f, true, 0.6f);
		const FRms Whole2 = Run(S, Red * 0.7f, 0.75f, 6.f);
		printf("  damage 0.6: exhaust %.3f (whole %.3f), mechanical %.3f (whole %.3f)\n", Hurt.E, Whole2.E, Hurt.M, Whole2.M);
		Check("a damaged engine knocks", Hurt.M > Whole2.M * 1.3);
		const FRms Dead = Run(S, Red * 0.4f, 0.75f, 6.f, false);
		Check("a dead engine turned by the wind only breathes", Dead.E < Whole2.E * 0.5 && Dead.E > 0);
		const FRms Off = Run(S, 0.f, 0.f, 9.f, false);
		Check("stopped is silent", Off.E == 0 && Off.I == 0 && Off.M == 0 && Off.P == 0);
		const FRms Again = Run(S, Red * 0.9f, 0.75f, 6.f);
		Check("sounds the same after a restart", std::fabs(Again.E / Whole.E - 1.0) < 0.15);
	}
	return Failed;
}

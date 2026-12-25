// Renders the jeep as the game plays it (FJeepSoundGen, cut out by ../jet_desk/make_stub.py) into WAV files.
// Usage: jeep_render <folder> [volume of the effects, 0 = engine alone]
#include "JeepSound.h"
#include "render.h"

int main(int argc, char** argv)
{
	const char* D = argc > 1 ? argv[1] : ".";
	const float Fx = argc > 2 ? float(atof(argv[2])) : 1.f;
	auto Steady = [&](const char* Name, float Rpm, float Load, float Speed, bool bInside)
	{
		FJeepSoundGen G;
		Render(G, D, Name, 9, [&](float) { G.P.Rpm = Rpm; G.P.Load = Load; G.P.GroundSpeedMs = Speed; G.P.bCockpit = bInside; G.P.DistanceM = 7; G.P.VolEffects = Fx; });
	};
	Steady("jeep_in_idle", 800, 0, 0, true);
	Steady("jeep_in_cruise", 2600, 0.4f, 12, true);
	Steady("jeep_in_full", 4300, 1, 20, true);
	Steady("jeep_in_coast", 2600, 0, 12, true);
	Steady("jeep_out_idle", 800, 0, 0, false);
	Steady("jeep_out_cruise", 2600, 0.4f, 12, false);
	Steady("jeep_out_full", 4300, 1, 20, false);
	for (bool bInside : { true, false })
	{
		// pulls away, up through the gears of JeepModel.cpp, lifts off, brakes, idles
		static const float GearTop[] = { 9, 16, 24, 33, 43 };
		FJeepSoundGen G;
		float Speed = 0, Rpm = 800, Gas = 0;
		int Gear = 0;
		Render(G, D, bInside ? "jeep_in_drive" : "jeep_out_drive", 18, [&](float T)
		{
			const float Want = T < 2 ? 0.f : T < 10 ? 1.f : T < 12 ? 0.35f : 0.f;
			Gas += (Want - Gas) * 0.08f;
			Speed = std::max(0.f, Speed + (Gas * 3.4f - (T > 13.5f ? 6.f : 0.4f)) * 0.01f);
			const float R = Speed / GearTop[Gear];
			if (Gear < 4 && R > 0.62f + 0.30f * Gas) ++Gear;
			else if (Gear > 0 && Speed / GearTop[Gear - 1] < 0.42f + 0.33f * Gas) --Gear;
			Rpm += (std::max(Speed / GearTop[Gear] * 5200.f, 800.f + Gas * (Gear ? 500.f : 1500.f)) - Rpm) * 0.07f;
			G.P.Rpm = Rpm; G.P.Load = Gas; G.P.GroundSpeedMs = Speed; G.P.bCockpit = bInside; G.P.DistanceM = 7; G.P.VolEffects = Fx;
		});
	}
}

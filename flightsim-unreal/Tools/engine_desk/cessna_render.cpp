// Renders the Cessna as the game mixes it (FAircraftSoundGen, cut out by ../jet_desk/make_stub.py) into WAV files and
// prints the levels. Usage: cessna_render <folder> [layer bits, 1 engine, 2 propeller, default all]
#include "CessnaSound.h"
#include "render.h"

template <class T> static void Render(const char* Dir, const char* Name, float Seconds, uint32 Solo, T Script)
{
	FAircraftSoundGen G;
	G.SoloMask = Solo;
	Render(G, Dir, Name, Seconds, [&](float Time) { Script(Time, G.P); });
}

static FAircraftSoundParams At(float Rpm, float Load, float Ias, bool bCockpit = true)
{
	FAircraftSoundParams P;
	P.Rpm = Rpm; P.Load = Load; P.IasMs = Ias; P.bCockpit = bCockpit; P.bOnGround = Ias < 25.f; P.DistanceM = 14.f;
	return P;
}

int main(int argc, char** argv)
{
	const char* D = argc > 1 ? argv[1] : ".";
	const uint32 L = argc > 2 ? uint32(atoi(argv[2])) : ~0u;
	using FP = FAircraftSoundParams;
	Render(D, "in_idle", 9, L, [](float, FP& P) { P = At(800, 0, 0); });
	Render(D, "in_glide", 9, L, [](float, FP& P) { P = At(1200, 0, 38); });
	Render(D, "in_cruise", 9, L, [](float, FP& P) { P = At(2400, 0.75f, 55); });
	Render(D, "in_full", 9, L, [](float, FP& P) { P = At(2600, 1, 40); });
	Render(D, "out_idle", 9, L, [](float, FP& P) { P = At(800, 0, 0, false); });
	Render(D, "out_cruise", 9, L, [](float, FP& P) { P = At(2400, 0.75f, 55, false); });
	Render(D, "out_full", 9, L, [](float, FP& P) { P = At(2600, 1, 40, false); });
	Render(D, "in_takeoff", 20, L, [](float T, FP& P) { const float U = std::clamp((T - 4) / 4, 0.f, 1.f); P = At(750 + 1600 * U + 15 * std::max(T - 8, 0.f), U, 2.2f * std::max(T - 7, 0.f)); });
	Render(D, "flyby", 12, L, [](float T, FP& P) { P = At(2400, 0.75f, 55, false); const float X = (T - 6) * 50; P.DistanceM = std::sqrt(X * X + 900); P.Doppler = 343 / (343 + 50 * X / P.DistanceM); P.Pan = std::clamp(X / 60, -1.f, 1.f); P.AspectCos = -X / P.DistanceM; });
#ifndef OLD_SOUND
	Render(D, "in_hurt", 9, L, [](float, FP& P) { P = At(1900, 0.75f, 45); P.EngineDamage = 0.5f; });
	Render(D, "in_dead", 9, L, [](float, FP& P) { P = At(500, 0.75f, 45); P.EngineDamage = 1; P.bEngineDead = true; });      // as in SpeedSeat.Audio.Render
#endif
}

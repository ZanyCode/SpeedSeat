// Flies the Apache over flat ground and writes what it sounds like, from the cockpit or from outside (README.md).
#include "PlayerModel.h"
#include "HeliSound.h"
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

int main(int argc, char** argv)
{
	const bool bOut = argc > 2 && !strcmp(argv[2], "outside");
	FPlayerModel M; M.SetCraft(ECraft::Heli);
	M.GroundQuery = [](const FVector&) { FGroundSample S; S.GroundDown = 0.f; S.bRunway = true; S.Normal = FVector(0, 0, -1); return S; };
	M.ResetOnRunway(FVector(0, 0, 0), 0.f);
	FHeliSoundGen G;
	std::vector<float> Out;
	int Bad = 0;
	const char* Names[] = { "turns up", "climbs", "hovers", "full speed", "turns", "tail rotor lost" };
	for (int s = 0; s < 6; ++s)
	{
		double Sum = 0; float Peak = 0; int Num = 0;
		for (int f = 0; f < 60 * 4; ++f)
		{
			M.Controls = FFlightControls(); M.Controls.Throttle = s == 1 ? 1.f : 0.f; M.Controls.Elevator = s == 3 || s == 4 ? -1.f : 0.f; M.Controls.Aileron = s == 4 ? 0.8f : 0.f;
			if (s == 5 && f == 30) M.HeliHit();
			M.Step(1.f / 60.f);
			FAircraftSoundParams P; P.Rpm = M.EngineRpm; P.Load = M.Torque; P.IasMs = float(M.VelBody.Size()); P.GroundSpeedMs = P.IasMs; P.bOnGround = M.bOnGround; P.bRunway = true; P.Fade = 1.f; P.StallWarning = M.bTailLost ? 1.f : 0.f; P.bCrashed = M.bCrashed;
			P.bCockpit = !bOut; P.DistanceM = bOut ? 20.f : 1.f; P.AspectCos = bOut ? -1.f : 0.f; P.TouchdownCount = M.TouchdownCount; P.ImpactCount = M.ImpactCount; P.ImpactSpeed = M.LastImpactSpeed;
			float B[1600]; G.P = P; G.Render(B, 800);
			for (float X : B) { Sum += X * X; Peak = std::max(Peak, std::abs(X)); ++Num; if (!std::isfinite(X)) { printf("not a number\n"); return 1; } Out.push_back(X); }
		}
		const double Rms = std::sqrt(Sum / Num);
		if (Rms < 0.03 || Rms > 0.45 || Peak > 0.99f) ++Bad;
		printf("%-16s %5.1f m/s torque %.2f: level %.3f peak %.2f\n", Names[s], M.VelBody.Size(), M.Torque, Rms, Peak);
	}
	if (argc > 1)
	{
		FILE* F = fopen(argv[1], "wb"); if (!F) return 1;
		const unsigned Data = unsigned(Out.size() * 2), Rate = 48000, Bytes = Rate * 4, Riff = Data + 36, Fmt = 16; const unsigned short Pcm = 1, Ch = 2, Block = 4, Bits = 16;
		fwrite("RIFF", 1, 4, F); fwrite(&Riff, 4, 1, F); fwrite("WAVEfmt ", 1, 8, F); fwrite(&Fmt, 4, 1, F); fwrite(&Pcm, 2, 1, F); fwrite(&Ch, 2, 1, F); fwrite(&Rate, 4, 1, F); fwrite(&Bytes, 4, 1, F); fwrite(&Block, 2, 1, F); fwrite(&Bits, 2, 1, F); fwrite("data", 1, 4, F); fwrite(&Data, 4, 1, F);
		for (float X : Out) { const short S = short(std::max(-1.f, std::min(1.f, X)) * 32767); fwrite(&S, 2, 1, F); }
		fclose(F);
	}
	return Bad;
}

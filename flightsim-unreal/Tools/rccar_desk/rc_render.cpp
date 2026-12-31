// Drives the radio-controlled car on a flat place and writes what it sounds like from the camera behind it (README.md).
#include "PlayerModel.h"
#include "RcSound.h"
#include "ToySound.h"
#include <cmath>
#include <cstdio>
#include <vector>

int main(int argc, char** argv)
{
	FPlayerModel M; M.SetCraft(ECraft::RcCar);
	M.GroundQuery = [](const FVector&) { FGroundSample S; S.GroundDown = 0.f; S.bRunway = true; S.Normal = FVector(0, 0, -1); return S; };
	M.ResetOnRunway(FVector(0, 0, 0), 0.f);
	FRcSoundGen Car; FToySoundGen Toy;
	std::vector<float> Out, Other;
	const char* Names[] = { "stands", "half gas", "full gas", "coasts", "handbrake", "stands" };
	for (int s = 0; s < 6; ++s)
	{
		double Sum = 0, SumT = 0; float Peak = 0; int Num = 0;
		for (int f = 0; f < 90; ++f)
		{
			M.Controls.Throttle = s == 1 ? 0.35f : s == 2 ? 1.f : 0.f; M.Controls.Aileron = s == 4 ? 1.f : 0.f; M.bHandbrake = s == 4; M.Controls.Brake = s == 5 ? 1.f : 0.f;
			M.Step(1.f / 60.f);
			FAircraftSoundParams P; P.Rpm = M.EngineRpm; P.Load = M.ThrottleActual; P.GroundSpeedMs = float(M.VelBody.Size()); P.Slip = M.SlipAmount; P.bOnGround = M.bOnGround; P.bRunway = s != 2; P.DistanceM = 1.2f; P.Fade = 1.f;
			P.TouchdownCount = M.TouchdownCount; P.ImpactCount = M.ImpactCount;
			float B[1600]; Car.P = P; Car.Render(B, 800);
			for (float X : B) { Sum += X * X; Peak = std::max(Peak, std::abs(X)); ++Num; if (!std::isfinite(X)) { printf("not a number\n"); return 1; } Out.push_back(X); }
			P.Rpm = 9000.f * P.Load; P.IasMs = 8; Toy.P = P; Toy.Render(B, 800); for (float X : B) SumT += X * X;
		}
		printf("%-10s %5.1f m/s %6.0f rpm slip %.2f: level %.4f peak %.2f (model plane with the same gas %.4f)\n", Names[s], M.VelBody.Size(), M.EngineRpm, M.SlipAmount, std::sqrt(Sum / Num), Peak, std::sqrt(SumT / Num));
	}
	if (argc > 1)
	{
		FILE* F = fopen(argv[1], "wb"); if (!F) return 1;
		const unsigned Data = unsigned(Out.size() * 2), Rate = 48000, Bytes = Rate * 4, Riff = Data + 36, Fmt = 16; const unsigned short Pcm = 1, Ch = 2, Block = 4, Bits = 16;
		fwrite("RIFF", 1, 4, F); fwrite(&Riff, 4, 1, F); fwrite("WAVEfmt ", 1, 8, F); fwrite(&Fmt, 4, 1, F); fwrite(&Pcm, 2, 1, F); fwrite(&Ch, 2, 1, F); fwrite(&Rate, 4, 1, F); fwrite(&Bytes, 4, 1, F); fwrite(&Block, 2, 1, F); fwrite(&Bits, 2, 1, F); fwrite("data", 1, 4, F); fwrite(&Data, 4, 1, F);
		for (float X : Out) { const short S = short(std::max(-1.f, std::min(1.f, X)) * 32767); fwrite(&S, 2, 1, F); }
		fclose(F);
	}
	return 0;
}

// Writes what a sound generator plays as a WAV file and prints its level and computing time.
#pragma once
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

static void Wav(const std::string& Path, const std::vector<float>& X)
{
	FILE* F = fopen(Path.c_str(), "wb");
	if (!F) { printf("cannot write %s\n", Path.c_str()); return; }
	const uint32 Bytes = uint32(X.size() * 2), H[] = { 0x46464952u, 36 + Bytes, 0x45564157u, 0x20746d66u, 16u, 0x00020001u, 48000u, 192000u, 0x00100004u, 0x61746164u, Bytes };
	fwrite(H, 4, 11, F);
	for (float V : X) { const int16_t S = int16_t(std::clamp(V, -1.f, 1.f) * 32767.f); fwrite(&S, 2, 1, F); }
	fclose(F);
}

/** Script(seconds) sets the parameters of G every 10 ms. */
template <class G_, class T> static void Render(G_& G, const char* Dir, const char* Name, float Seconds, T Script)
{
	std::vector<float> X(size_t(Seconds * 100) * 960);
	const auto T0 = std::chrono::steady_clock::now();
	for (size_t b = 0; b * 960 < X.size(); ++b) { Script(b * 0.01f); G.Render(&X[b * 960], 480); }
	const double Cpu = std::chrono::duration<double>(std::chrono::steady_clock::now() - T0).count() / Seconds * 100;
	double Sum = 0; float Peak = 0; size_t n = 0;
	for (size_t i = X.size() / 3; i < X.size(); ++i, ++n) { Sum += X[i] * X[i]; Peak = std::max(Peak, std::fabs(X[i])); }
	printf("%-16s rms %6.1f dB  peak %.2f  computing %.1f %%\n", Name, 10 * std::log10(Sum / n + 1e-12), Peak, Cpu);
	Wav(std::string(Dir) + "/" + Name + ".wav", X);
}

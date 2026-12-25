#include "JetSound.h"
#include <cstdio>
#include <vector>
#include <chrono>
int main() { const int S = 40; std::vector<float> b(48000 * 2 * S); FJetSoundGen g; auto& P = g.P; auto& J = g.J; auto lerp = [](float t, float a, float b, float x, float y) { return x + (y - x) * std::clamp((t - a) / (b - a), 0.f, 1.f); };
	auto t0 = std::chrono::steady_clock::now();
	for (int k = 0; k < S * 60; ++k) { float t = k / 60.f; // 0-5 idle, 5-9 spool, 9 AB, 12 roll, 18 gear, 22 cruise fast, 27 airbrake, 30.. fly-by outside, 38 touchdown
		J.Spool = lerp(t, 5, 9, 0, 1); J.Afterburner = t > 9 && t < 22 ? lerp(t, 9, 9.6, 0, 1) : 0; if (t > 22) J.Spool = .7f; P.IasMs = lerp(t, 9, 22, 0, 230); P.bOnGround = t < 16; P.GroundSpeedMs = P.IasMs; J.Gear = lerp(t, 18, 21, 1, 0); J.Airbrake = t > 27 && t < 30 ? 1 : 0;
		P.bCockpit = t < 30; float x = (t - 34) * 200; P.DistanceM = t < 30 ? 1 : std::sqrt(x * x + 120 * 120); P.AspectCos = -x / P.DistanceM; if (t >= 30) { J.Spool = 1; J.Afterburner = 1; P.Doppler = 343 / (343 + 200 * x / P.DistanceM); P.Pan = std::clamp(x / 300, -1.f, 1.f); } P.TouchdownCount = t > 38.5 ? 1 : 0; P.TouchdownSink = 1.5; g.Render(&b[k * 800 * 2], 800); }
	double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count(); printf("cpu %.2f %% of one core\n", ms / S / 10);
	FILE* f = fopen("jet.raw", "wb"); fwrite(b.data(), 4, b.size(), f); fclose(f); }

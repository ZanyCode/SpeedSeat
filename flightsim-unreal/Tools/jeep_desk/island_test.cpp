// Drives the jeep over the real terrain (no plants): island_test <Tools/out/island_height.r16> [slope]
// "slope": hills of one angle only. Prints how often and how steep it gets stuck.
#include "JeepModel.h"
#include <cstdio>
#include <vector>
static std::vector<uint16_t> R; static const int N = 4033;
static float H(float x, float y) {
	x = x / 2.5f + (N - 1) / 2; y = y / 2.5f + (N - 1) / 2; int i = int(floorf(x)), j = int(floorf(y)); if (i < 0 || j < 0 || i >= N - 1 || j >= N - 1) return -60;
	float a = x - i, b = y - j; auto v = [&](int p, int q) { return (R[size_t(q) * N + p] - 32768.f) / 128.f * 2.8f; };
	return a > b ? v(i, j) + a * (v(i + 1, j) - v(i, j)) + b * (v(i + 1, j + 1) - v(i + 1, j)) : v(i, j) + b * (v(i, j + 1) - v(i, j)) + a * (v(i + 1, j + 1) - v(i, j + 1)); }
static FVector Nrm(float x, float y) { const float e = .3f; return FVector(-(H(x + e, y) - H(x - e, y)) / (2 * e), -(H(x, y + e) - H(x, y - e)) / (2 * e), -1).GetSafeNormal(); }
static FGroundSample Ground(const FVector& p) { FGroundSample s; float h = H(p.X, p.Y) + .03f * (sinf(p.X * .73f) * sinf(p.Y * .91f) + .5f * sinf(p.X * 2.3f + p.Y * 1.7f)); s.GroundDown = -h; s.Normal = Nrm(p.X, p.Y); s.bWater = h < 0; return s; }
static float Slope(const FVector& p) { return acosf(-float(Nrm(p.X, p.Y).Z)) * 57.3f; }
static float Rnd() { static uint32_t s = 7; s = s * 1664525u + 1013904223u; return (s >> 8) / 16777216.f; }
int main(int c, char** v) {
	const float D = 1.f / 60;
	for (float thr : { .6f, 1.f }) for (float deg : { 25.f, 30.f, 35.f, 40.f, 45.f, 50.f }) for (float head : { 0.f, 40.f, 90.f }) {
		FJeepModel m; const float k = tanf(deg / 57.3f); m.GroundQuery = [k](const FVector& p) { FGroundSample s; s.GroundDown = -p.X * k - 500; s.Normal = FVector(-k, 0, -1).GetSafeNormal(); return s; };
		m.ResetOnRunway(FVector(0, 0, -500), head); m.Controls.Throttle = thr; float r, p, h; for (int i = 0; i < 480; ++i) m.Step(D); m.GetEulerDeg(r, p, h);
		printf("thr %.1f slope %2.0f heading %2.0f: up %6.1f m, along %6.1f, v %5.1f, rescues %d\n", thr, deg, head, m.PosNed.X, m.PosNed.Y, m.VelBody.X, m.RescueCount); }
	FILE* f = c > 1 ? fopen(v[1], "rb") : nullptr; if (!f) return 0; R.resize(size_t(N) * N); if (fread(R.data(), 2, R.size(), f) != R.size()) return 1; fclose(f);
	// the hills of JeepCheck.cpp, straight up with full throttle
	for (FVector q : { FVector(-2310, 1600, 345), FVector(-2290, 1780, 345), FVector(-190, 560, 330), FVector(-280, 650, 30) }) {
		FJeepModel m; m.GroundQuery = Ground; m.ResetOnRunway(FVector(q.X, q.Y, -H(q.X, q.Y)), q.Z); m.Controls.Throttle = 1; float steep = 0, z = H(q.X, q.Y); for (int i = 0; i < 720; ++i) { m.Step(D); steep = std::max(steep, Slope(m.PosNed)); }
		printf("hill %5.0f %5.0f: %.0f m up in 12 s, %.0f m along, steepest %.0f deg, now %.0f km/h, rescues %d\n", q.X, q.Y, -m.PosNed.Z - z, std::hypot(m.PosNed.X - q.X, m.PosNed.Y - q.Y), steep, m.SpeedKmh(), m.RescueCount); }
	for (float thr : { .6f, 1.f }) {
		int Runs = 0, Stuck = 0, Turned = 0, Wet = 0, Bins[7] = {}, All[7] = {}; double Dist = 0;
		while (Runs < 1500) {
			float x = (Rnd() - .5f) * 9000, y = (Rnd() - .5f) * 9000; if (H(x, y) < 1) continue; ++Runs;
			FJeepModel m; m.GroundQuery = Ground; m.ResetOnRunway(FVector(x, y, -H(x, y)), Rnd() * 360); m.Controls.Throttle = thr; float still = 0, steep = 0; bool wet = false;
			for (int i = 0; i < 1500; ++i) { m.Controls.Aileron = .35f * sinf(i * D * .9f); m.Controls.Throttle = m.SpeedKmh() > 45 ? 0 : thr; m.Step(D); wet |= m.WaterDepth > 1.3f && m.RescueCount == 0; steep = std::max(steep, Slope(m.PosNed)); still = fabsf(m.VelBody.X) < .7f && m.WaterDepth <= 0 ? still + D : 0; }
			Dist += (m.PosNed - FVector(x, y, m.PosNed.Z)).Size(); int b = std::min(int(steep / 10), 6); ++All[b]; if (still > 2) { ++Stuck; ++Bins[std::min(int(Slope(m.PosNed) / 10), 6)]; } Turned += m.RescueCount > 0 && !wet; Wet += m.RescueCount > 0 && wet; }
		printf("island, throttle %.1f: %d drives of 25 s, %.0f m on average, stuck %d, on the roof %d, in the sea %d\n", thr, Runs, Dist / Runs, Stuck, Turned, Wet);
		for (int b = 0; b < 7; ++b) printf("   %d0..: stuck there %d, steepest of the drive %d\n", b, Bins[b], All[b]); }
	FJeepModel m; m.GroundQuery = Ground; m.ResetOnRunway(FVector(1200, 400, -H(1200, 400)), 50); for (int i = 0; i < 1500; ++i) { m.Controls.Aileron = .35f * sinf(i * D * .9f); m.Controls.Throttle = m.SpeedKmh() > 45 ? 0 : .6f; m.Step(D); if (i % 150 == 0) printf("1200/400: %.0f %.0f up %.0f slope %.0f v %.1f\n", m.PosNed.X, m.PosNed.Y, -m.PosNed.Z, Slope(m.PosNed), m.VelBody.X); }
}

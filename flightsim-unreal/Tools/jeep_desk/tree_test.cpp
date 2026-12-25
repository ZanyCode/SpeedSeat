// The jeep against tree trunks on slopes, full throttle: how often does it end on its side or its roof? 5 % are allowed in a wood on a hill (sideways to the slope).
#include "JeepModel.h"
#include <cstdio>
#include <vector>
#include <algorithm>
static float Rnd() { static uint32_t s = 11; s = s * 1664525u + 1013904223u; return (s >> 8) / 16777216.f; }
struct FTrunk { float X, Y, R; };
static std::vector<FTrunk> Trunks;
static bool Query(const FVector& a, const FVector& b, const FVector&, float r, FObstacleHit& h) {
	// closest point of the segment to an upright cylinder
	for (size_t i = 0; i < Trunks.size(); ++i) { const FTrunk& t = Trunks[i]; const double dx = b.X - a.X, dy = b.Y - a.Y, l = dx * dx + dy * dy; double k = l > 1e-9 ? ((t.X - a.X) * dx + (t.Y - a.Y) * dy) / l : 0; k = std::min(std::max(k, 0.), 1.);
		const FVector p = a + (b - a) * k; const double ex = p.X - t.X, ey = p.Y - t.Y, d = sqrt(ex * ex + ey * ey); if (d > t.R + r || d < 1e-6) continue;
		h.Normal = FVector(ex / d, ey / d, 0); h.Point = FVector(t.X, t.Y, p.Z) + h.Normal * t.R; h.Id = i + 1; h.MaxImpulse = 1e9f; return true; }
	return false; }
int main() {
	const float D = 1.f / 60; int Fail = 0;
	for (bool wood : { false, true }) for (float deg : { 0.f, 10.f, 20.f, 30.f, 35.f, 40.f }) {
		int n = 0, over = 0, side = 0; double w = 0;
		for (int run = 0; run < 200; ++run) {
			const float k = tanf(deg / 57.3f); FJeepModel m; m.GroundQuery = [k](const FVector& p) { FGroundSample s; s.GroundDown = -p.X * k - 500 - .03f * (sinf(p.X * .73f) * sinf(p.Y * .91f) + .5f * sinf(p.X * 2.3f + p.Y * 1.7f)); s.Normal = FVector(-k, 0, -1).GetSafeNormal(); return s; };
			Trunks.clear(); if (wood) for (int i = 0; i < 40; ++i) Trunks.push_back({ 6 + Rnd() * 60, (Rnd() - .5f) * 50, .12f + Rnd() * .25f }); else Trunks.push_back({ 12 + Rnd() * 8, (Rnd() - .5f) * 2.4f, .12f + Rnd() * .25f });
			m.bObstaclesNear = true; m.ObstacleQuery = Query; m.ResetOnRunway(FVector(0, 0, -500), (Rnd() - .5f) * (wood ? 60 : 4)); m.Controls.Throttle = 1; float worst = 0, hw = 0;
			for (int i = 0; i < 720; ++i) { m.Step(D); const float up = acosf(std::clamp(-float(m.Attitude.RotateVector(FVector(0, 0, -1)).Z), -1.f, 1.f)) * 57.3f; if (up > worst) { worst = up; float r, p; m.GetEulerDeg(r, p, hw); } }
			++n; over += worst > 80; w = std::max(w, double(worst)); }
		printf("%s, slope %2.0f: %3d of %d over, worst tilt %.0f\n", wood ? "wood " : "trunk", deg, over, n, w); if (over > (wood ? 12 : 2)) ++Fail; }
	printf(Fail ? "%d FAILED\n" : "all ok\n", Fail); return Fail;
}

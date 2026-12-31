// Radio-controlled car: accelerates, steers, drifts and is caught again, jumps, climbs, bounces off, comes back by itself; never NaN, never below ground.
#include "PlayerModel.h"
#include "SeatMotion.h"
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <functional>
static int Bad = 0;
#define CHECK(c, ...) do { const bool bPass = (c); if (!bPass) ++Bad; printf("%s ", bPass ? "ok  " : "FAIL"); printf(__VA_ARGS__); printf("\n"); } while (0)
using FDown = std::function<float(double, double)>;
struct FCar
{
	FPlayerModel M; FDown Down = [](double, double) { return 0.f; }; bool bGrass = false; float Water = 1e6f, Fps = 60.f;
	double WallX = 1e9, TrunkX = 1e9, TrunkY = 0, TrunkR = 0.2;
	FCar(FDown D = nullptr, float InFps = 60.f)
	{
		if (D) Down = D; Fps = InFps;
		M.SetCraft(ECraft::RcCar); M.bObstaclesNear = true;
		M.GroundQuery = [this](const FVector& P) { FGroundSample G; G.GroundDown = Down(P.X, P.Y); const double e = 0.01; G.bRunway = !bGrass;
			G.Normal = FVector((Down(P.X + e, P.Y) - Down(P.X - e, P.Y)) / (2 * e), (Down(P.X, P.Y + e) - Down(P.X, P.Y - e)) / (2 * e), -1).GetSafeNormal() ;
			G.bWater = G.GroundDown > Water; G.WaterDown = Water; return G; };
		M.BallQuery = [this](const FVector& P, const FVector&, float R, FObstacleHit& H) {
			if (P.X + R > WallX) { H.Normal = FVector(-1, 0, 0); H.Depth = float(P.X + R - WallX); return true; }
			const FVector D(P.X - TrunkX, P.Y - TrunkY, 0); const double L = D.Size(); if (L < TrunkR + R) { H.Normal = D / L; H.Depth = float(TrunkR + R - L); return true; } return false; };
		M.ResetOnRunway(FVector(0, 0, Down(0, 0)), 0.f);
	}
	void For(float S, std::function<void()> Per = [] {}) { for (int i = 0; i < int(S * Fps + .5f); ++i) { Per(); M.Step(1.f / Fps); Check(); } }
	double Under = 0; bool bSane = true;
	void Check() { bSane &= std::isfinite(M.PosNed.Size()) && std::isfinite(M.VelBody.Size()) && std::isfinite(M.SpecificForceAvg.Size()) && M.VelBody.Size() < 40; Under = std::max(Under, M.PosNed.Z - double(Down(M.PosNed.X, M.PosNed.Y))); }
	float E(int k) const { float a[3]; M.GetEulerDeg(a[0], a[1], a[2]); return k == 2 && a[2] > 180 ? a[2] - 360 : a[k]; }
	float Beta() const { return float(std::atan2(M.VelBody.Y, M.VelBody.X) * 57.2958); }
	float Z() const { return float(Down(M.PosNed.X, M.PosNed.Y) - M.PosNed.Z); }
};
int main()
{
	for (float Fps : { 30.f, 60.f, 144.f })
	{	FCar C(nullptr, Fps); C.For(2); float t = 0; C.For(1, [&] { t = std::max(t, float(C.M.VelBody.Size())); }); CHECK(t < 1e-3f && std::abs(C.Z() - FRcCarModel::CarRest) < 0.003f, "%.0f fps: stands, trembles %.2f mm/s, height %.4f", Fps, t * 1000, C.Z());
		C.M.Controls.Throttle = 1; int n = 0; while (C.M.VelBody.X < 8 && n < 1000) { C.M.Step(1 / Fps); ++n; } const float t8 = n / Fps; C.For(6); const float v = C.M.VelBody.X;
		CHECK(t8 > 0.7f && t8 < 2 && v > 11 && v < 13.5f, "%.0f fps: 0 to 29 km/h in %.2f s, top %.1f km/h, motor %.0f rpm, straight within %.2f m", Fps, t8, v * 3.6f, C.M.EngineRpm, C.M.PosNed.Y);
		C.M.Controls.Throttle = 0; C.M.Controls.Brake = 1; const double x = C.M.PosNed.X; C.For(4); CHECK(C.M.VelBody.Size() < 0.05f && C.M.PosNed.X - x < 16, "%.0f fps: stops in %.1f m", Fps, C.M.PosNed.X - x);
		C.M.Controls.Brake = 0; C.M.bReverse = true; C.M.Controls.Throttle = 1; C.For(2); CHECK(C.M.VelBody.X < -3 && C.M.VelBody.X > -6, "%.0f fps: backwards %.1f m/s", Fps, C.M.VelBody.X); }
	for (bool bGrass : { false, true }) for (float Gas : { 0.15f, 0.4f, 1.f })
	{	FCar C; C.bGrass = bGrass; C.For(2, [&] { C.M.Controls.Throttle = Gas; }); C.M.Controls.Aileron = 1; C.For(2); float b = 0, r = 0; double y0 = 1e9, y1 = -1e9; C.For(5, [&] { b = std::max(b, std::abs(C.Beta())); r = std::max(r, std::abs(C.E(0))); y0 = std::min(y0, C.M.PosNed.Y); y1 = std::max(y1, C.M.PosNed.Y); });
		CHECK(C.bSane && b < 60 && r < 25 && C.M.Omega.Z > 0.5f, "%s full lock, gas %.2f: %.1f m/s, turn radius %.1f m, drift angle up to %.0f, lean %.0f", bGrass ? "grass" : "road ", Gas, C.M.VelBody.Size(), (y1 - y0) / 2, b, r); }
	for (bool bGrass : { false, true })
	{	// thrown into a slide with the handbrake, then the wheel is let go / turned against it
		for (int k = 0; k < 2; ++k)
		{	FCar C; C.bGrass = bGrass; C.For(2.5f, [&] { C.M.Controls.Throttle = 1; }); C.M.Controls.Aileron = 1; C.M.bHandbrake = true; C.For(0.2f); C.M.bHandbrake = false; const float b0 = C.Beta();
			float t = 0; bool in = false; C.For(3, [&] { C.M.Controls.Aileron = k ? std::max(-1.f, std::min(1.f, C.Beta() / 15.f)) : 0.f; C.M.Controls.Throttle = 0.5f; t += 1 / 60.f; if (!in && std::abs(C.Beta()) < 5 && std::abs(C.M.Omega.Z) < 0.5f) { in = true; CHECK(t < 1.6f, "%s slide of %.0f deg, %s: caught after %.2f s", bGrass ? "grass" : "road ", b0, k ? "countersteer" : "hands off   ", t); } });
			CHECK(in && std::abs(b0) > 15 && std::abs(C.E(0)) < 5, "   ... and drives straight on at %.1f m/s", C.M.VelBody.X); } }
	{	FCar C; C.For(1.2f, [&] { C.M.Controls.Throttle = 1; }); C.M.Controls.Throttle = 0; C.M.Controls.Aileron = 1; C.M.bHandbrake = true; const float h = C.E(2); float turned = 0, last = h; C.For(1.5f, [&] { float d = C.E(2) - last; while (d < -180) d += 360; while (d > 180) d -= 360; turned += d; last = C.E(2); }); CHECK(turned > 90, "handbrake turn from %.0f km/h: %.0f deg", 28.f, turned); }
	{	// ramp 30 deg, 0.6 m high
		FCar C([](double x, double) { return x > 15 && x < 16.04 ? float(-(x - 15) * 0.577) : 0.f; }); C.M.Controls.Throttle = 1; float high = 0, lean = 0, nose = 0; C.For(6, [&] { high = std::max(high, float(-C.M.PosNed.Z)); if (C.M.PosNed.X > 16.2) { lean = std::max(lean, std::abs(C.E(0))); nose = std::max(nose, std::abs(C.E(1))); } });
		CHECK(high > 0.9f && C.M.RescueCount == 0 && std::abs(C.E(0)) < 10 && C.M.VelBody.X > 5 && C.Under <= 0, "jump: %.1f m high, lean %.0f, nose %.0f, %d landings, drives on at %.1f m/s", high, lean, nose, C.M.TouchdownCount, C.M.VelBody.X); }
	for (float Deg : { 15.f, 25.f, 33.f })
	{	const float s = std::tan(Deg / 57.2958f); FCar C([=](double x, double) { return x < 4 ? 0.f : float(-(x - 4) * s); }); C.bGrass = true; C.M.Controls.Throttle = 1; C.For(8); CHECK(C.M.PosNed.X > 8 && C.Under <= 0, "climbs %.0f deg of grass: %.1f m/s", Deg, C.M.VelBody.X);
		FCar P([=](double, double y) { return float(-y * s); }); P.bGrass = true; P.For(2); const FVector a = P.M.PosNed; P.For(5); CHECK(Deg > 30 || (P.M.PosNed - a).Size() < 0.02, "parked across %.0f deg: creeps %.1f cm, lean %.0f", Deg, (P.M.PosNed - a).Size() * 100, P.E(0)); }
	for (float V : { 2.f, 6.f, 12.f })
	{	FCar C; C.WallX = 5; C.M.VelBody = FVector(V, 0, 0); C.M.PosNed.X = 4; double in = 0; C.For(3, [&] { in = std::max(in, C.M.PosNed.X - 4.8); }); CHECK(C.bSane && in < 0.05 && C.Under <= 0, "wall at %.0f m/s: into it %.3f, then %.2f m away, impacts %d", V, std::max(in, 0.0), 5 - C.M.PosNed.X, C.M.ImpactCount); }
	for (double Off : { 0.0, 0.1, 0.3 })
	{	FCar C; C.TrunkX = 12; C.TrunkY = Off; C.M.Controls.Throttle = 1; double in = -1; C.For(4, [&] { in = std::max(in, 0.2 - FVector(C.M.PosNed.X - 12, C.M.PosNed.Y - Off, 0).Size()); }); CHECK(C.bSane && in < 0 && C.Under <= 0, "trunk %.1f m aside: %d hits, rescues %d", Off, C.M.ImpactCount, C.M.RescueCount); }
	for (float Roll : { 90.f, 180.f, -120.f })
	{	FCar C; C.M.Attitude = FQuat(FVector(1, 0, 0), Roll / 57.2958f); C.M.PosNed.Z = -0.3; C.For(4); CHECK(std::abs(C.E(0)) < 5 && C.Under <= 0 && std::abs(C.Z() - FRcCarModel::CarRest) < 0.01, "dropped at %.0f deg: back on its wheels, rescues %d", Roll, C.M.RescueCount); }
	{	FCar C([](double x, double) { return x < 10 ? -0.3f : float(-0.3 + (x - 10) * 0.2); }); C.Water = 0; C.M.Controls.Throttle = 0.5f; double far = 0; bool turned = false; C.For(8, [&] { far = std::max(far, C.M.PosNed.X); if (C.M.RescueCount && !turned) { turned = true; C.M.Controls.Throttle = 0; } }); CHECK(turned && C.M.PosNed.X < 11.5 && std::abs(C.E(2)) > 90, "into the sea: up to %.1f m, back on land at %.1f m, facing %.0f", far, C.M.PosNed.X, C.E(2)); }
	{	// five wild minutes over bumpy grass with trunks
		FCar C([](double x, double y) { return float(0.25 * std::sin(x * 0.9) * std::sin(y * 0.7) + 0.06 * std::sin(x * 3.1 + y * 2.3)); }); C.bGrass = true; FRandomStream R(7); float worst = 0, still = 0, g = 0; int i = 0; C.For(300, [&] { if (i++ % 40 == 0) { C.M.Controls.Aileron = R.FRandRange(-1, 1); C.M.Controls.Throttle = R.FRandRange(0.3f, 1); C.M.Controls.Brake = R.FRand() < 0.2f ? 1.f : 0.f; C.M.bHandbrake = R.FRand() < 0.15f; } if (i % 600 == 0) { C.TrunkX = C.M.PosNed.X + 2; C.TrunkY = C.M.PosNed.Y; } still = C.M.VelBody.Size() < 0.1 ? still + 1 / 60.f : 0; worst = std::max(worst, still); g = std::max(g, float(C.M.SpecificForceAvg.Size())); });
		CHECK(C.bSane && C.Under <= 0.02 && worst < 5, "5 wild minutes: deepest below ground %.3f, longest standstill %.1f s, %d impacts, %d landings, flipped back %d times, %.1f g", C.Under, worst, C.M.ImpactCount, C.M.TouchdownCount, C.M.RescueCount, g); }
	{	// same drive at every frame rate
		double x[3]; int k = 0; for (float Fps : { 30.f, 60.f, 144.f }) { FCar C(nullptr, Fps); C.For(2, [&] { C.M.Controls.Throttle = 0.6f; }); C.For(2, [&] { C.M.Controls.Aileron = 0.3f; }); x[k++] = C.M.PosNed.Size(); } CHECK(std::abs(x[0] - x[1]) < 0.5 && std::abs(x[2] - x[1]) < 0.5, "same drive at 30/60/144 fps: %.2f %.2f %.2f m", x[0], x[1], x[2]); }
	{	// the seat: like in a car, inside its limits
		FCar C; FSeatMotion S; S.bJeep = true; float lat = 0, lon = 0, slew = 0; FVector2D Was(0, 0); int i = 0; C.For(12, [&] { ++i; C.M.Controls.Throttle = i < 200 ? 1.f : 0.5f; C.M.Controls.Aileron = i > 240 && i < 420 ? 1.f : 0.f; C.M.Controls.Brake = i > 500 ? 1.f : 0.f; S.Advance(1 / 60.f, C.M, true, FVector(C.M.PosNed.X, C.M.PosNed.Y, -C.M.PosNed.Z) * 100); const FVector2D N = S.Cues(); slew = std::max(slew, float(std::abs(N.X - Was.X)) * 60); Was = N; if (i == 380) lat = float(N.X); lon = std::max(lon, std::abs(float(N.Y))); });
		CHECK(lat < -1 && lat > -4.6f && lon > 3 && slew <= 6.1f, "seat: right-hand curve %.2f (left), along up to %.1f, changes by at most %.1f/s", lat, lon, slew); }
	printf(Bad ? "%d FAILED\n" : "all ok\n", Bad);
	return Bad != 0;
}

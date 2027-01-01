// Apache: hovers hands off, flies fast, turns, brakes, lands and starts again, climbs over hills, bounces off walls, gets down without its tail rotor.
#include "PlayerModel.h"
#include "SeatMotion.h"
#include "HeliAim.h"
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <functional>
static int Bad = 0;
#define CHECK(c, ...) do { const bool bPass = (c); if (!bPass) ++Bad; printf("%s ", bPass ? "ok  " : "FAIL"); printf(__VA_ARGS__); printf("\n"); } while (0)
using FDown = std::function<float(double, double)>;
struct FHeli
{
	FPlayerModel M; FDown Down = [](double, double) { return 0.f; }; float Fps = 60.f, Water = 1e6f; double WallX = 1e9;
	FHeli(FDown D = nullptr, float InFps = 60.f)
	{
		if (D) Down = D; Fps = InFps; M.SetCraft(ECraft::Heli);
		M.GroundQuery = [this](const FVector& P) { FGroundSample G; G.GroundDown = Down(P.X, P.Y); const double e = 0.05; G.Normal = FVector((Down(P.X + e, P.Y) - Down(P.X - e, P.Y)) / (2 * e), (Down(P.X, P.Y + e) - Down(P.X, P.Y - e)) / (2 * e), -1).GetSafeNormal(); if (G.GroundDown > Water) { G.GroundDown = Water; G.bWater = true; G.Normal = FVector(0, 0, -1); } return G; };
		M.ObstacleQuery = [this](const FVector& A, const FVector& B, const FVector&, float R, FObstacleHit& H) { const double x = std::max(A.X, B.X) + R; if (x < WallX) return false; H.Normal = FVector(-1, 0, 0); H.Point = FVector(WallX, A.Y, A.Z); H.Id = 1ull << 63; return true; };
		M.bObstaclesNear = true;
		M.ResetOnRunway(FVector(0, 0, Down(0, 0)), 0.f);
	}
	bool bSane = true; double Under = 0; float MaxBank = 0, MaxG = 0;
	void For(float S, std::function<void()> Per = [] {}) { for (int i = 0; i < int(S * Fps + .5f); ++i) { Per(); M.Step(1 / Fps); bSane &= std::isfinite(M.PosNed.Size()) && std::isfinite(M.VelBody.Size()) && std::isfinite(M.Attitude.W) && M.VelBody.Size() < 130; if (!M.bCrashed) Under = std::max(Under, M.PosNed.Z - double(Down(M.PosNed.X, M.PosNed.Y))); MaxBank = std::max(MaxBank, std::abs(E(0))); MaxG = std::max(MaxG, float(M.SpecificForceAvg.Size())); } }
	void Fly(float High, float V) { M.ResetAirborne(FVector(0, 0, Down(0, 0) - High), 0, V); M.Controls = FFlightControls(); }
	float E(int k) const { float a[3]; M.GetEulerDeg(a[0], a[1], a[2]); return k == 2 && a[2] > 180 ? a[2] - 360 : a[k]; }
	float High() const { return float(Down(M.PosNed.X, M.PosNed.Y) - M.PosNed.Z); }
	float Sp() const { const FVector V = M.VelWorld(); return float(std::hypot(V.X, V.Y)); }
};
int main()
{
	for (float Fps : { 30.f, 60.f, 144.f })
	{	FHeli C(nullptr, Fps); C.For(8); const FVector a = C.M.PosNed; C.For(5); CHECK(C.M.bHeliLanded && C.M.bOnGround && (C.M.PosNed - a).Size() < 0.01 && std::abs(C.High() - FHeliModel::HeliStand) < 0.25 && C.M.ImpactCount == 0, "%.0f fps: stands, creeps %.1f mm, height %.2f, nose %.1f deg", Fps, (C.M.PosNed - a).Size() * 1000, C.High(), C.E(1));
		C.M.Controls.Throttle = 1; C.For(3); C.M.Controls.Throttle = 0; C.For(3); const FVector b = C.M.PosNed; C.For(20); const FVector d = C.M.PosNed - b; CHECK(d.Size() < 1.0 && C.High() > 15, "%.0f fps: hovers hands off at %.0f m, in 20 s %.2f m away, %.2f m/s", Fps, C.High(), d.Size(), C.M.VelBody.Size());
		C.M.Controls.Brake = 1; C.For(15); CHECK(!C.M.bCrashed && C.M.bHeliLanded && C.M.LastTouchdownSink < 2 && C.M.TouchdownCount >= 1, "%.0f fps: full sink: lands by itself at %.2f m/s", Fps, C.M.LastTouchdownSink); C.M.Controls.Brake = 0;
		C.M.Controls.Throttle = 1; C.For(2); CHECK(!C.M.bHeliLanded && C.High() > 5, "%.0f fps: and off again", Fps); }
	double e60 = 0;
	for (float Fps : { 30.f, 60.f, 144.f })
	{	FHeli C(nullptr, Fps); C.Fly(100, 0); C.M.Controls.Elevator = -1; float t50 = 0, t = 0; C.For(25, [&] { t += 1 / Fps; if (!t50 && C.Sp() > 50) t50 = t; }); const float v = C.Sp(), nose = C.E(1); CHECK(v > 72 && v < 84 && t50 > 6 && t50 < 14 && std::abs(C.High() - 100) < 8, "%.0f fps: 180 km/h after %.1f s, top %.0f km/h, nose %.0f deg, height %.0f", Fps, t50, v * 3.6, nose, C.High());
		C.M.Controls.Elevator = 0; C.For(1); const float v0 = C.Sp(); C.For(15); CHECK(std::abs(C.Sp() - v0) < 5, "%.0f fps: hands off it keeps %.0f km/h (%.0f), nose %.0f", Fps, C.Sp() * 3.6, v0 * 3.6, C.E(1)); const double x = C.M.PosNed.X; if (Fps == 30.f) e60 = x; CHECK(std::abs(x - e60) < 10, "   same way at every frame rate: %.0f m", x);
		C.M.Controls.Elevator = 1; float s = 0; C.For(20, [&] { if (C.M.VelBody.X > 6) s += 1 / Fps; else C.M.Controls.Elevator = 0; }); CHECK(C.Sp() < 1 && s < 13, "%.0f fps: brakes to a hover in %.1f s and %.0f m, height %.0f, %.1f g", Fps, s, C.M.PosNed.X - x, C.High(), C.MaxG); }
	{	FHeli C; C.Fly(50, 0); C.M.Controls.Elevator = 1; C.For(10); CHECK(C.M.VelBody.X < -5 && C.M.VelBody.X > -14, "backwards %.0f km/h", C.M.VelBody.X * 3.6); }
	for (float V : { 0.f, 15.f, 40.f, 75.f })
	{	FHeli C; C.Fly(150, V); C.For(1); C.M.Controls.Aileron = 1; C.For(3); float last = C.E(2), turned = 0, slip = 0; C.For(4, [&] { float d = C.E(2) - last; while (d < -180) d += 360; turned += d; last = C.E(2); slip = std::max(slip, std::abs(float(C.M.VelBody.Y))); });
		CHECK(turned / 4 > 9 && std::abs(C.High() - 150) < 12 && C.M.VelBody.Y < 8 && C.MaxBank < 62, "curve at %.0f km/h: %.0f deg/s, bank %.0f, slides %.1f m/s, height %.0f, now %.0f km/h, %.1f g", V * 3.6, turned / 4, C.E(0), slip, C.High(), C.Sp() * 3.6, C.MaxG);
		C.M.Controls.Aileron = 0; C.For(3); CHECK(std::abs(C.E(0)) < 6 && std::abs(C.M.Omega.Z) < 0.1, "   and level again: %.1f deg", C.E(0)); }
	{	FHeli C; C.Fly(30, 0); C.M.Controls.Rudder = 1; C.For(5); CHECK(C.M.PosNed.Y > 25 && std::abs(C.E(2)) < 5, "slides %.0f m to the right in 5 s, heading %.1f", C.M.PosNed.Y, C.E(2)); C.M.Controls.Rudder = 0; C.For(6); CHECK(C.Sp() < 0.5, "   and stands still"); }
	{	FHeli C([](double x, double) { return float(-250 * std::exp(-std::pow((x - 1500) / 350, 2)) - 12 * std::sin(x / 45)); }); C.Fly(30, 70); float low = 1e9, top = 0; C.For(40, [&] { low = std::min(low, C.High()); top = std::max(top, float(-C.M.PosNed.Z)); }); CHECK(!C.M.bCrashed && low > 2.5 && top > 230, "hill of 250 m at 250 km/h without the throttle: %.1f m above it at the least, up to %.0f m, %.1f g, now %.0f m above ground", low, top, C.MaxG, C.High()); }
	{	FHeli C; C.Water = 0; C.Down = [](double, double) { return 20.f; }; C.Fly(30, 0); C.M.PosNed.Z = -20; C.M.Controls.Brake = 1; C.For(20); CHECK(!C.M.bCrashed && C.M.PosNed.Z < -2 && C.M.PosNed.Z > -8, "sinks over the sea: stops %.1f m above it", -C.M.PosNed.Z); }
	for (float V : { 3.f, 9.f, 30.f })
	{	FHeli C; C.Fly(20, V); C.WallX = 40; C.M.Controls.Brake = 0; C.For(25); printf("     wall at %.0f m/s: crashed %d (%s), tail lost %d, impacts %d, %.1f m away, landed %d\n", V, C.M.bCrashed, C.M.CrashReason.S.c_str(), C.M.bTailLost, C.M.ImpactCount, 40 - C.M.PosNed.X, C.M.bHeliLanded); CHECK(C.bSane && C.M.bCrashed == (V > 20) && C.M.bTailLost == (V > 5 && V < 20) && C.M.PosNed.X < 36, "   as it should"); }
	for (float Gas : { 0.f, 1.f })
	{	FHeli C; C.Fly(80, 40); C.M.HeliHit(); float yaw = 0; C.For(35, [&] { yaw = std::max(yaw, float(C.M.Omega.Z)); C.M.Controls.Throttle = C.High() < 12 ? Gas : 0; }); CHECK(!C.M.bCrashed && C.M.bHeliLanded && C.M.RotorSpeed < 0.3f && yaw > 2, "without tail rotor (throttle %.0f): turns %.0f deg/s, comes down at %.1f m/s, rotor stands", Gas, yaw * 57.3, C.M.LastTouchdownSink); if (!C.M.bHeliLanded) printf("     %.1f m, rotor %.2f %s\n", C.High(), C.M.RotorSpeed, C.M.CrashReason.S.c_str()); C.M.HeliHit(); CHECK(C.M.bCrashed || C.M.bTailLost, "   still broken"); }
	for (float Deg : { 8.f, 14.f, 18.f })
	{	const float s = std::tan(Deg / 57.3f); FHeli C([=](double, double y) { return float(-y * s); }); C.Fly(15, 0); C.M.Controls.Brake = 1; C.For(10); C.M.Controls.Brake = 0; C.For(5); const FVector a = C.M.PosNed; C.For(5); CHECK(!C.M.bCrashed && (C.M.PosNed - a).Size() < 0.6, "lands across %.0f deg: leans %.0f, creeps %.2f m, tail lost %d", Deg, C.E(0), (C.M.PosNed - a).Size(), C.M.bTailLost); C.M.Controls.Throttle = 1; C.For(3); CHECK(!C.M.bCrashed && C.High() > 8, "   and starts again"); }
	{	FHeli C; C.For(5); C.M.Controls.Elevator = -1; C.For(6); const float v = C.M.VelBody.X; C.M.Controls.Aileron = 1; C.For(3); CHECK(v > 3 && v < 8 && C.M.bHeliLanded && std::abs(C.E(2)) > 40, "rolls on the ground at %.1f m/s, turns %.0f deg", v, C.E(2)); C.M.Controls = FFlightControls(); C.For(6); CHECK(C.Sp() < 0.05, "   and stops"); }
	{	FHeli C; C.Fly(60, 82); C.M.Controls.Brake = 1; C.M.Controls.Elevator = -1; C.For(15); CHECK(!C.M.bCrashed, "full speed, full sink onto flat ground: height %.1f, %.0f km/h, %s", C.High(), C.Sp() * 3.6, C.M.CrashReason.S.c_str()); }
	{	// the gun: follows the eyes, stays level while the nose goes down, and the turret of the model points where the shots go
		FHeli C; C.Fly(100, 0); FHeliAim A; for (int i = 0; i < 120; ++i) A.Step(1 / 60.f, C.M.Attitude, 0, 0); const float Rest = A.Pitch; C.M.Controls.Elevator = -1; C.For(3); for (int i = 0; i < 120; ++i) A.Step(1 / 60.f, C.M.Attitude, 0, 0);
		CHECK(std::abs(Rest + 7) < 1 && std::abs(A.Yaw) < 0.01f && A.Pitch < Rest && A.Pitch > C.E(1) * 0.5f - 8, "gun ahead: %.0f deg in the hover, %.0f with the nose at %.0f", Rest, A.Pitch, C.E(1));
		for (int i = 0; i < 120; ++i) A.Step(1 / 60.f, C.M.Attitude, 60, -10);
		const FVector D = A.Dir(C.M.Attitude); float y, p; A.Turret(C.M.Attitude, y, p); const double cy = y / 57.29578, cp = p / 57.29578; const FVector T = C.M.Attitude.RotateVector(FVector(std::cos(cp) * std::cos(cy), std::cos(cp) * std::sin(cy), -std::sin(cp)));
		CHECK(D.Y > 0.68 && D.Z > 0 && std::abs(D.Size() - 1) < 1e-3 && (T - D).Size() < 0.02, "   eyes 60 deg right: shoots there, turret at %.0f / %.0f", y, p); }
	{	// ten wild minutes over hills, the seat inside its limits
		FHeli C([](double x, double y) { return float(-60 * std::sin(x / 240) * std::sin(y / 310) - 4 * std::sin(x / 31)); }); C.Fly(60, 0); FRandomStream R(5); FSeatMotion S; S.Jet = &C.M; float lat = 0, lon = 0, slew = 0; FVector2D Was(0, 0); int i = 0, crashes = 0; C.For(600, [&] { if (i++ % 90 == 0) { C.M.Controls.Aileron = R.FRandRange(-1, 1); C.M.Controls.Elevator = R.FRandRange(-1, 1); C.M.Controls.Rudder = R.FRand() < .3 ? R.FRandRange(-1, 1) : 0; C.M.Controls.Throttle = R.FRand() < .25 ? R.FRand() : 0; C.M.Controls.Brake = R.FRand() < .2 ? R.FRand() : 0; } if (C.M.bCrashed || C.M.bTailLost) { ++crashes; printf("     down: %s tail %d, v %.0f\n", C.M.CrashReason.S.c_str(), C.M.bTailLost, C.M.VelBody.Size()); const FFlightControls K = C.M.Controls; C.M.ResetAirborne(FVector(0, 0, -80), 0, 0); C.M.Controls = K; }
			S.Advance(1 / 60.f, C.M, true, FVector(C.M.PosNed.X, C.M.PosNed.Y, -C.M.PosNed.Z) * 100); const FVector2D N = S.Cues(); slew = std::max(slew, float(std::abs(N.X - Was.X)) * 60); Was = N; lat = std::max(lat, float(std::abs(N.X))); lon = std::max(lon, float(std::abs(N.Y))); });
		CHECK(C.bSane && C.Under <= 0 && crashes <= 2 && lat <= 4.5f && lon <= 15 && slew <= 6.1f && C.MaxBank < 75, "10 wild minutes: %d accidents, lean up to %.0f, %.1f g, seat up to %.1f sideways, %.1f along, %.1f/s", crashes, C.MaxBank, C.MaxG, lat, lon, slew); }
	printf(Bad ? "%d FAILED\n" : "all ok\n", Bad);
	return Bad != 0;
}

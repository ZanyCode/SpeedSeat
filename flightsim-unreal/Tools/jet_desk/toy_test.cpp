#include <string>
// Model plane: flies itself, turns tightly, bounces off everything and gets away again, never NaN, never below ground.
#include "PlayerModel.h"
#include "JetSeatCues.h"
#include <cstdio>
static int Bad = 0;
#define CHECK(c, ...) do { const bool bPass = (c); if (!bPass) ++Bad; printf("%s ", bPass ? "ok  " : "FAIL"); printf(__VA_ARGS__); printf("\n"); } while (0)

struct Trunk { double X, Y, R; };
struct World
{
	std::vector<Trunk> Trunks;
	std::vector<std::pair<FVector, double>> Walls;    // free side: dot(N, P) > D
	std::function<float(double, double)> Down = [](double, double) { return 0.f; };
	bool bWater = false;
	bool Ball(const FVector& P, const FVector& V, float R, FObstacleHit& H) const
	{
		double Best = 0; bool b = false;
		auto Take = [&](const FVector& N, double Depth) { if (Depth > Best) { Best = Depth; H.Normal = N; H.Depth = float(Depth); b = true; } };
		for (auto& T : Trunks) { FVector D(P.X - T.X, P.Y - T.Y, 0); Take(D.GetSafeNormal(), T.R + R - D.Size()); }
		for (auto& W : Walls) Take(W.first, R - (FVector::DotProduct(W.first, P) - W.second));
		return b;
	}
	void Attach(FPlayerModel& M)
	{
		M.SetCraft(ECraft::Toy);
		M.bObstaclesNear = true;
		M.GroundQuery = [this](const FVector& P) { FGroundSample G; G.GroundDown = Down(P.X, P.Y); double e = 0.02;
			G.Normal = FVector((Down(P.X + e, P.Y) - Down(P.X - e, P.Y)) / (2 * e), (Down(P.X, P.Y + e) - Down(P.X, P.Y - e)) / (2 * e), -1).GetSafeNormal(); G.bWater = bWater; return G; };
		M.BallQuery = [this](const FVector& P, const FVector& V, float R, FObstacleHit& H) { return Ball(P, V, R, H); };
	}
};
static bool Sane(const FPlayerModel& M) { return std::isfinite(M.PosNed.Size()) && std::isfinite(M.VelBody.Size()) && std::isfinite(M.SpecificForceAvg.Size()) && M.PosNed.Size() < 1e5; }

int main()
{
	auto Fly = [](FPlayerModel& M, float Sec) { for (int i = 0; i < int(Sec * 60); ++i) M.Step(1 / 60.f); };
	auto Energy = [](const FPlayerModel& M) { return float(-M.PosNed.Z + M.VelBody.SizeSquared() / 19.62); };
	{	World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -30), 0, 7); M.Controls.Throttle = 0.6f; Fly(M, 20);
		float r, p, h; M.GetEulerDeg(r, p, h);
		CHECK(std::abs(M.PosNed.Z + 30) < 3 && std::abs(r) < 4 && std::abs(M.PosNed.Y) < 15, "hands off 20 s, throttle 0.6: height %.1f side %.1f bank %.1f speed %.1f", -M.PosNed.Z, M.PosNed.Y, r, M.IasMs); }
	// motor off: whatever the stick does, height plus speed only ever gets less
	for (float Stick : { 0.f, 0.3f, 0.6f, 1.f, -0.3f, 9.f })
	{	World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -100), 0, 9); M.Controls.Throttle = 0; Fly(M, 1.5f); const float e0 = Energy(M), z0 = -M.PosNed.Z; float gain = 0, top = 0, last = e0; int stalls = 0; bool was = false;
		for (int i = 0; i < 600; ++i) { M.Controls.Elevator = Stick > 2 ? std::sin(i * 0.05f) : Stick; M.Step(1 / 60.f); gain = std::max(gain, Energy(M) - last); last = Energy(M); top = std::max(top, float(-M.PosNed.Z) - z0); stalls += M.bStalled && !was; was = M.bStalled; }
		CHECK(gain < 0.005f && z0 + M.PosNed.Z > 3 && top < 4, "motor off, stick %+.1f: highest +%.1f m, after 10 s %.1f m lower, %.1f m/s, %d stalls, energy never rises (%.4f)", Stick, top, z0 + M.PosNed.Z, M.IasMs, stalls, gain); }
	{	World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -100), 0, 7); M.Controls.Throttle = 0; Fly(M, 6); const FVector a = M.PosNed; Fly(M, 10); const FVector d = M.PosNed - a;
		CHECK(d.X / d.Z > 4.5 && d.X / d.Z < 9 && M.AlphaDeg < 12, "glide: 1 m down for %.1f m, %.2f m/s sink, %.1f m/s", d.X / d.Z, d.Z / 10, M.IasMs); }
	{	// stall with the stick held back, then stick forward
		World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -60), 0, 7); M.Controls.Throttle = 0.25f; M.Controls.Elevator = 1; int t = 0; while (!M.bStalled && t < 600) { M.Step(1 / 60.f); ++t; }
		const double z0 = M.PosNed.Z; const float vs = M.IasMs; float bank = 0, low = 90; for (int i = 0; i < 30; ++i) { M.Step(1 / 60.f); float r, p, h; M.GetEulerDeg(r, p, h); bank = std::max(bank, std::abs(r)); low = std::min(low, p); }
		const double lost = M.PosNed.Z - z0; const bool still = M.bStalled; M.Controls.Elevator = -0.3f; M.Controls.Throttle = 0.8f; int k = 0; while (M.bStalled && k < 600) { M.Step(1 / 60.f); ++k; }
		M.Controls.Elevator = 0; Fly(M, 3); float r, p, h; M.GetEulerDeg(r, p, h);
		CHECK(t < 400 && still && lost > 0.4 && bank > 10 && k < 90 && !M.bStalled && std::abs(r) < 10 && M.IasMs > 5, "stall after %.1f s at %.1f m/s: %.1f m lost in 0.5 s, bank %.0f, nose %.0f, stalled still %d; stick forward ends it in %.1f s, 3 s later bank %.0f speed %.1f, %.1f m lower", t / 60.f, vs, lost, bank, low, still, k / 60.f, r, M.IasMs, M.PosNed.Z - z0); }
	for (float Thr : { 0.5f, 0.7f, 1.f })
	{	World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -100), 0, 7); M.Controls.Throttle = Thr; Fly(M, 6); const float v = M.IasMs; const double z = M.PosNed.Z;
		M.Controls.Aileron = 1; float r, p, h; int t = 0; do { M.Step(1 / 60.f); M.GetEulerDeg(r, p, h); ++t; } while (r < 40 && t < 300); Fly(M, 2);
		double y0 = 1e9, y1 = -1e9; const double z1 = M.PosNed.Z; for (int i = 0; i < 600; ++i) { M.Step(1 / 60.f); y0 = std::min(y0, M.PosNed.Y); y1 = std::max(y1, M.PosNed.Y); }
		CHECK((y1 - y0) / 2 < 14 && t > 24 && t < 120, "throttle %.1f: level at %.1f m/s (height change %.1f), 40 deg bank after %.2f s, turn radius %.1f m, %.2f m/s sink in the turn", Thr, v, -100 - z, t / 60.f, (y1 - y0) / 2, (M.PosNed.Z - z1) / 10); }
	{	World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -50), 0, 9); M.Controls.Throttle = 1; M.Controls.Elevator = 0.4f; Fly(M, 3); const double z = M.PosNed.Z; Fly(M, 5); CHECK(z - M.PosNed.Z > 4 && !M.bStalled, "climb at full power: %.1f m/s up at %.1f m/s", (z - M.PosNed.Z) / 5, M.IasMs); }
	for (float Stick : { 0.f, 0.6f })
	{	World W; FPlayerModel M; W.Attach(M); M.ResetOnRunway(FVector(0, 0, 0), 0); M.Controls.Throttle = 1; M.Controls.Elevator = Stick; int n = 0;
		while (n < 1200 && M.PosNed.Z > -0.15) { M.Step(1 / 60.f); ++n; } const double x = M.PosNed.X; const float v = M.IasMs; while (n < 1200 && M.PosNed.Z > -1) { M.Step(1 / 60.f); ++n; }
		CHECK(n > 110 && n < 500, "take-off, stick %.1f: off the ground after %.1f m at %.1f m/s, 1 m high after %.1f s and %.1f m", Stick, x, v, n / 60.f, M.PosNed.X);
		M.Controls.Throttle = 0; M.Controls.Elevator = 0; Fly(M, 30);
		CHECK(M.bOnGround && M.IasMs < 0.05f, "lands without power and stands: height %.3f speed %.3f", -M.PosNed.Z, M.IasMs); }
	for (double Off : { 0.0, 0.05, 0.2, 0.3 }) for (float Thr : { 0.f, 0.6f, 1.f }) for (float Steer : { 0.f, 0.7f })
	{	World W; W.Trunks.push_back({ 10, Off, 0.25 }); FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -5), 0, 8); M.Controls.Throttle = Thr;
		bool s = true; double deep = 0; int hits = 0;
		for (int i = 0; i < 480; ++i) { if (i > 50) M.Controls.Aileron = Steer; M.Step(1 / 60.f); s &= Sane(M); double d = FVector(M.PosNed.X - 10, M.PosNed.Y - Off, 0).Size(); deep = std::max(deep, 0.37 - d); }
		double away = FVector(M.PosNed.X - 10, M.PosNed.Y - Off, 0).Size();
		bool ok = s && deep < 0.1 && (Thr == 0 || Steer != 0 || away > 5 || M.WreckTime > 2); if (!ok || (Off == 0 && Thr > 0.3f && Steer == 0)) CHECK(ok, "trunk offset %.2f throttle %.1f wheel %.1f: %d hits, deepest %.3f m, then %.1f m away, wreck lies %.1f s", Off, Thr, Steer, M.ImpactCount, deep, away, M.WreckTime); }
	{	World W; W.Walls = { { FVector(-1, 0, 0), -10 }, { FVector(0, -1, 0), -3 } }; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -5), 20, 8); M.Controls.Throttle = 0.6f;
		bool s = true; double mx = 0; for (int i = 0; i < 900; ++i) { M.Step(1 / 60.f); s &= Sane(M); mx = std::max({ mx, M.PosNed.X - 10, M.PosNed.Y - 3 }); }
		CHECK(s && mx <= 0.0 && FVector(M.PosNed.X - 10, M.PosNed.Y - 3, 0).Size() > 6 || (mx <= 0 && M.WreckTime > 2), "corner of two walls: gets out, now %.1f %.1f", M.PosNed.X, M.PosNed.Y); }
	{	World W; W.Walls = { { FVector(-1, 0, 0), -2 }, { FVector(1, 0, 0), -2 }, { FVector(0, -1, 0), -2 }, { FVector(0, 1, 0), -2 }, { FVector(0, 0, 1), -3 } }; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -1), 33, 8);
		FRandomStream R(5); bool s = true; int wrecks = 0; double mx = 0; float maxg = 0, stuck = 0, worst = 0; FVector last = M.PosNed;
		for (int i = 0; i < 60 * 300; ++i) { if (i % 40 == 0) { M.Controls.Aileron = R.FRandRange(-1, 1); M.Controls.Elevator = R.FRandRange(-1, 1); M.Controls.Throttle = R.FRandRange(0.2f, 1); M.Controls.Rudder = R.FRandRange(-1, 1); }
			if (M.WreckTime > 2.5f) { ++wrecks; M.ResetAirborne(FVector(0, 0, -1), float(i % 360), 6); }
			M.Step(i % 7 ? 1 / 60.f : 1 / 23.f); s &= Sane(M); mx = std::max({ mx, std::abs(M.PosNed.X) - 2, std::abs(M.PosNed.Y) - 2, M.PosNed.Z, -3 - M.PosNed.Z }); maxg = std::max(maxg, float(M.SpecificForceAvg.Size()));
			stuck = M.IasMs < 0.5f ? stuck + 1 / 60.f : 0; worst = std::max(worst, stuck); }
		CHECK(s && mx <= 0 && worst < 4, "5 min of wild flying in a 4 m room: outside by %.3f, longest standstill %.1f s, max %.1f g, %d hits, %d wrecks", mx, worst, maxg, M.ImpactCount, wrecks);
		CHECK(wrecks > 5 && !M.bCrashed, "it breaks and starts again"); }
	auto Lost = [](const FPlayerModel& M) { std::string t; const char* n[] = { "", "gear", "", "prop", "", "", "wingL", "wingR", "", "", "", "", "tail", "", "fin" }; for (int i = 0; i < 15; ++i) if (M.Damage.Lost[i]) t += std::string(" ") + n[i]; return t.empty() ? std::string(" nothing") : t; };
	// against a wall at different speeds: a tap is forgiven, more speed breaks more
	int lastN = -1; for (float V : { 1.5f, 2.3f, 4.f, 6.f, 7.5f, 10.f })
	{	World W; W.Walls = { { FVector(-1, 0, 0), -5 } }; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(4.86, 0, -30), 0, 7); M.VelBody = FVector(V, 0, 0); M.Controls.Throttle = 0.6f; M.Step(1 / 60.f); M.Step(1 / 60.f);
		int n = 0; for (bool b : M.Damage.Lost) n += b; const std::string l = Lost(M); Fly(M, 14); CHECK(n >= lastN && (V < 2.4f ? n == 0 : V < 6 || n > 0) && Sane(M), "wall at %.1f m/s: lost%s; 14 s later wreck %d lying %.1f s", V, l.c_str(), M.IsWreck(), M.WreckTime); lastN = n; }
	{	World W; W.Trunks.push_back({ 10, 0.30, 0.25 }); FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -20), 0, 9); M.Controls.Throttle = 1; int i = 0; while (!M.Damage.Any() && i++ < 300) M.Step(1 / 60.f); CHECK(true, "clips a trunk on the right: lost%s, right wing bent %.2f, left %.2f", Lost(M).c_str(), M.Damage.Of(EAirPart::TipRight), M.Damage.Of(EAirPart::TipLeft)); }
	// what the loss of each part does, from 40 m with the stick in the middle
	for (EAirPart Part : { EAirPart::Propeller, EAirPart::TipLeft, EAirPart::TipRight, EAirPart::StabLeft, EAirPart::Fin, EAirPart::GearLeft })
	{	World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -40), 0, 7); M.Controls.Throttle = 0.6f; Fly(M, 1); M.Damage.Lost[int(Part)] = true; M.Damage.Level[int(Part)] = 1; ++M.Damage.Changes;
		Fly(M, 1); float r, p, h; M.GetEulerDeg(r, p, h); int t = 60; float top = 0; while (!M.bOnGround && t < 3600) { M.Step(1 / 60.f); ++t; top = std::max(top, float(-M.PosNed.Z)); } const std::string l = Lost(M); const float d = float(FVector(M.PosNed.X, M.PosNed.Y, 0).Size()); Fly(M, 6);
		CHECK(Sane(M) && top < 50, "without%s: after 1 s bank %.0f nose %.0f, down after %.1f s, %.0f m away, then lost%s, lying %.1f s", l.substr(0, l.size()).c_str(), r, p, t / 60.f, d, Lost(M).c_str(), M.WreckTime); }
	{	// goes on from a place it flew through, 3 s before; the next one is older
		World W; W.Walls = { { FVector(-1, 0, 0), -60 } }; FPlayerModel M; W.Attach(M); M.ResetOnRunway(FVector(0, 0, 0), 0); FVector q; float qh; const bool none = !M.TakeLastGoodPlace(q, qh); M.ResetAirborne(FVector(0, 0, -8), 0, 7); M.Controls.Throttle = 0.65f; for (int i = 0; i < 1200 && !M.IsWreck(); ++i) M.Step(1 / 60.f); const bool wr = M.IsWreck(); Fly(M, 4);
		FVector p; float h; const bool got = M.TakeLastGoodPlace(p, h); M.ResetAirborne(p, h, 7); const bool whole = !M.Damage.Any(); Fly(M, 1); FVector p2; float h2; const bool again = M.TakeLastGoodPlace(p2, h2);
		CHECK(none && wr && M.WreckTime == 0 && got && whole && again && p.X < 50 && p.X > 15 && p2.X < p.X, "wall at 60 m: goes on from %.0f m, height %.1f; next time from %.0f m", p.X, -p.Z, p2.X); }
	for (float Slope : { 0.3f, 1.f, 3.f, 20.f })
	{	World W; W.Down = [=](double x, double) { return x < 15 ? 0.f : float(-(std::min(x, 40.0) - 15) * Slope); }; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -1), 0, 8); M.Controls.Throttle = 0.6f;
		bool s = true; double under = 0; float still = 0, worst = 0; for (int i = 0; i < 1200; ++i) { M.Controls.Aileron = still > 0.5f || (i > 0 && M.Controls.Aileron != 0 && M.IasMs < 3) ? 1.f : 0.f; M.Step(1 / 60.f); s &= Sane(M); under = std::max(under, M.PosNed.Z - W.Down(M.PosNed.X, 0)); still = M.IasMs < 0.5f ? still + 1 / 60.f : 0; worst = std::max(worst, still); }
		CHECK(s && under <= 0 && (worst < 3.f || M.IsWreck()), "slope %.1f: under ground %.3f, standstill %.1f s, now %.0f %.0f height %.0f", Slope, under, worst, M.PosNed.X, M.PosNed.Y, -M.PosNed.Z); }
	{	World W; W.bWater = true; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -1), 0, 8); M.Controls.Throttle = 0; for (int i = 0; i < 1200; ++i) M.Step(1 / 60.f);
		bool f = M.PosNed.Z < 0; M.Controls.Throttle = 1; M.Controls.Elevator = 0.6f; for (int i = 0; i < 300; ++i) M.Step(1 / 60.f);
		CHECK(f && !M.bCrashed && M.PosNed.Z < -0.5, "water: floats, then lifts off again to %.1f m", -M.PosNed.Z); }
	{	// smooth at uneven frame times
		World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -30), 0, 8); M.Controls.Throttle = 0.4f; for (int i = 0; i < 300; ++i) M.Step(1 / 60.f);
		double worst = 0; for (int i = 0; i < 200; ++i) { float d = i % 3 ? 0.0131f : 0.0217f; double x = M.PosNed.X; M.Step(d); worst = std::max(worst, std::abs((M.PosNed.X - x) / d - M.IasMs)); }
		CHECK(worst < 0.1, "frame judder %.4f m/s", worst); }
	for (double Off : { 0.0, 0.2, 0.4 })
	{	// the seat shows the attitude like in the Cessna (bank right = seat right), also while it swings away from a trunk
		World W; W.Trunks.push_back({ 30, Off, 0.25 }); FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -30), 0, 8); M.Controls.Throttle = 0.65f; float opp = 0, most = 0;
		for (int i = 0; i < 900; ++i) { if (i > 600) M.Controls.Aileron = Off > 0.1 ? 1.f : -1.f; M.Step(1 / 60.f); float r, p, h; M.GetEulerDeg(r, p, h); const float x = float(FJetSeatCues::Attitude(M, M.SpecificForceAvg, FSeatGains(), true).X);
			most = std::max(most, std::abs(x)); if (std::abs(r) > 8) opp = std::max(opp, r > 0 ? -x : x); }
		CHECK(M.ImpactCount > 0 && opp <= 0 && most > 1.3f, "seat leans with the bank after a bump at offset %.1f: against it %.2f, most %.2f", Off, opp, most); }
	{	// how far the seat leans at a steady full bank, of the full tilt of the backend's default settings (0.34)
		World W; FPlayerModel M; W.Attach(M); M.ResetAirborne(FVector(0, 0, -100), 0, 8); M.Controls.Throttle = 0.65f; M.Controls.Aileron = 1; Fly(M, 3); float r, p, h; M.GetEulerDeg(r, p, h);
		const float x = float(FJetSeatCues::Attitude(M, M.SpecificForceAvg, FSeatGains(), true).X) * 0.34f; M.Controls.Aileron = 0.5f; Fly(M, 3); float r2; M.GetEulerDeg(r2, p, h); const float y = float(FJetSeatCues::Attitude(M, M.SpecificForceAvg, FSeatGains(), true).X) * 0.34f;
		CHECK(y * FJetSeatCues::ToySide < 1 && x * FJetSeatCues::ToySide > 1, "seat: bank %.0f = %.2f of full tilt (without ToySide %.2f), bank %.0f = %.2f (%.2f)", r2, y * FJetSeatCues::ToySide, y, r, x * FJetSeatCues::ToySide, x); }
	printf("%d failed\n", Bad);
	return Bad;
}

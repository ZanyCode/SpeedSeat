#include "JetModel.h"
#include "JetSeatCues.h"
#include <cstdio>
#include <vector>
static int Fail = 0;
#define CHECK(c, ...) do { bool ok = (c); printf("%s  ", ok ? "ok  " : "FAIL"); printf(__VA_ARGS__); printf("\n"); if (!ok) ++Fail; } while (0)
static FGroundSample Flat(const FVector&) { FGroundSample s; s.bRunway = true; return s; }
static FJetModel Make() { FJetModel m; m.GroundQuery = Flat; m.WindNed = FVector(); m.GustStrength = 0; return m; }
static const float D = 1.f / 60;
struct E { float r, p, h; }; static E Eu(const FJetModel& m) { E e; m.GetEulerDeg(e.r, e.p, e.h); return e; }
// one frame of the seat: the jet as in FSpeedSeatTelemetry, the Cessna without limits
struct Seat { FVector Lp = FVector(0, 0, -1); FVector2D Out; float K = 1;
	FVector2D Step(const FFlightModel& m, bool bJet) { Lp += (m.SpecificForceAvg - Lp) * .6; auto t = FJetSeatCues::Attitude(m, Lp, FSeatGains(), bJet); t.X *= K; t.Y *= K; return Out = bJet ? FJetSeatCues::Limited(D, Out, t) : t; } };
// flies to a bank or pitch angle and returns the seat cue there
static FVector2D Hold(FFlightModel& m, bool bJet, float bank, float pitch) { Seat s; m.ResetAirborne(FVector(0, 0, -1500), 0, bJet ? 180 : 58); m.Controls.Throttle = bJet ? .4f : .7f; float r, p, h;   // about level flight power
	for (int i = 0; i < 240; ++i) { m.GetEulerDeg(r, p, h); m.Controls.Aileron = std::clamp((bank - r) * .03f, -1.f, 1.f); m.Controls.Elevator = pitch != 0 ? std::clamp((pitch - p) * .1f, -1.f, 1.f) : 0; m.Step(D); s.Step(m, bJet); } return s.Out; }
int main() {
	{ auto m = Make(); m.ResetOnRunway(FVector(), 0); for (int i = 0; i < 600; ++i) m.Step(D);
	  CHECK(!m.bCrashed && m.bOnGround && m.VelBody.Size() < 0.5, "stands: v=%.2f pitch=%.1f h=%.2f %s", m.VelBody.Size(), Eu(m).p, -m.PosNed.Z, m.CrashReason.S.c_str()); }
	for (float thr : { 1.f, 0.8f }) { auto m = Make(); m.ResetOnRunway(FVector(), 0); m.Controls.Throttle = thr; float t = 0, tl = -1, xl = 0, vl = 0, pm = 0;
	  while (t < 45 && tl < 0 && !m.bCrashed) { m.Controls.Elevator = m.IasMs > 66 ? .6f : 0; m.Step(D); t += D; pm = std::max(pm, Eu(m).p); if (!m.bOnGround) { tl = t; xl = m.PosNed.X; vl = m.IasMs; } }
	  CHECK(tl > 0 && xl < 900, "takeoff thr %.1f: %.1f s, %.0f m, %.0f kt, max pitch %.1f %s", thr, tl, xl, vl * 1.944, pm, m.CrashReason.S.c_str());
	  m.bGearDown = false; for (int i = 0; i < 180; ++i) { m.Controls.Elevator = std::clamp((5.f - (float)std::asin(-m.VelWorld().Z / m.VelWorld().Size()) * 57.3f) * .08f, 0.f, .5f); m.Step(D); } m.Controls.Elevator = 0; for (int i = 0; i < 600; ++i) m.Step(D);
	  CHECK(!m.bCrashed && -m.PosNed.Z > 100 && m.GearActual == 0, "climbs away: h=%.0f v=%.0f kt pitch %.1f %s", -m.PosNed.Z, m.IasMs * 1.944, Eu(m).p, m.CrashReason.S.c_str()); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -500), 0, 150); m.Controls.Throttle = .45f; for (int i = 0; i < 60 * 30; ++i) m.Step(D);
	  CHECK(fabs(-m.PosNed.Z - 500) < 60 && fabs(Eu(m).r) < 2, "hands off 30 s: h=%.0f v=%.0f kt roll %.2f", -m.PosNed.Z, m.IasMs * 1.944, Eu(m).r); }
	for (float thr : { .8f, 1.f }) { auto m = Make(); m.ResetAirborne(FVector(0, 0, -500), 0, 200); m.Controls.Throttle = thr; for (int i = 0; i < 60 * 90; ++i) m.Step(D);
	  CHECK(m.Mach > .85 && m.Mach < 1.35, "top speed thr %.1f: %.0f m/s Mach %.2f h=%.0f", thr, m.AirspeedMs, m.Mach, -m.PosNed.Z); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -2000), 0, 230); m.Controls.Throttle = 1; m.Controls.Elevator = 1; float g = 0, a = 0; for (int i = 0; i < 120; ++i) { m.Step(D); g = std::max(g, m.LoadFactor); a = std::max(a, m.AlphaDeg); }
	  CHECK(g > 6.5 && g < 8.8, "full pull at 230 m/s: max %.1f g, alpha %.1f", g, a); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -2000), 0, 230); m.Controls.Throttle = 1; m.Controls.Elevator = -1; float g = 9; for (int i = 0; i < 60; ++i) { m.Step(D); g = std::min(g, m.LoadFactor); }
	  CHECK(g > -3.2 && g < -1.8, "full push: %.1f g", g); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -3000), 0, 90); m.Controls.Throttle = 0; m.Controls.Elevator = 1; float a = 0, w = 0; for (int i = 0; i < 60 * 20; ++i) { m.Step(D); a = std::max(a, m.AlphaDeg); w = std::max(w, (float)m.Omega.Size()); }
	  CHECK(a < 32 && w < 2 , "slow, idle, full pull 20 s: alpha max %.1f, rate max %.1f deg/s, v=%.0f, h=%.0f", a, w * 57.3, m.AirspeedMs, -m.PosNed.Z); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -2000), 0, 200); m.Controls.Throttle = .6f; m.Controls.Aileron = 1; float p = 0, b = 0; for (int i = 0; i < 180; ++i) { m.Step(D); p = std::max(p, (float)m.Omega.X); b = std::max(b, fabsf(m.BetaDeg)); }
	  CHECK(p * 57.3 > 150 && p * 57.3 < 200 && b < 6, "roll rate %.0f deg/s, max beta %.1f, h=%.0f", p * 57.3, b, -m.PosNed.Z);
	  m.Controls.Aileron = 0; for (int i = 0; i < 60; ++i) m.Step(D); CHECK(fabs(m.Omega.X) * 57.3 < 3, "roll stops: %.1f deg/s", m.Omega.X * 57.3); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -800), 0, 170); m.Controls.Throttle = .6f; float h0 = 800, dmin = 0; for (int i = 0; i < 60 * 20; ++i) { m.Controls.Aileron = std::clamp((50.f - Eu(m).r) * .03f, -1.f, 1.f); m.Step(D); }
	  CHECK(fabs(-m.PosNed.Z - h0) < 120, "50 deg turn hands off pitch: h=%.0f, %.1f g, beta %.1f, v %.0f", -m.PosNed.Z, m.LoadFactor, m.BetaDeg, m.AirspeedMs); }
	{ // approach at 140 kt, 3 deg, flare
	  auto m = Make(); m.ResetAirborne(FVector(-2500, 0, -133), 0, 72); m.bGearDown = true; m.GearActual = 1; float t = 0, amax = 0; bool td = false; float xt = 0, vt = 0;
	  while (t < 120 && !m.bCrashed) { float h = -m.PosNed.Z - 2.2f, x = m.PosNed.X; float vs = -m.VelWorld().Z; float want = h > 12 ? -3.8f + std::clamp((float)((-x * .0524f + 1) - h) * .15f, -2.f, 2.f) : -1.2f;
	    if (!td) { m.Controls.Elevator = std::clamp((want - vs) * .05f, -.4f, .4f); m.Controls.Throttle = std::clamp(.42f + (72 - m.IasMs) * .05f, 0.f, .8f); if (h > 12) amax = std::max(amax, m.AlphaDeg); if (m.bOnGround) { td = true; xt = x; vt = m.IasMs; } }
	    else { m.Controls.Throttle = 0; m.Controls.Elevator = 0; m.Controls.Brake = 1; if (m.VelBody.X < 2) break; } m.Step(D); t += D; }
	  CHECK(td && !m.bCrashed, "landing: x=%.0f %.0f kt sink %.1f m/s, stop after %.0f m, alpha %.1f %s", xt, vt * 1.944, m.LastTouchdownSink, m.PosNed.X - xt, amax, m.CrashReason.S.c_str()); }
	{ auto m = Make(); m.WindNed = FVector(0, -4.1, 0); m.GustStrength = .7f; m.ResetOnRunway(FVector(), 0); m.Controls.Throttle = 1; float t = 0; while (m.bOnGround && t < 30) { m.Controls.Rudder = std::clamp(-Eu(m).h > -180 ? (Eu(m).h > 180 ? (360 - Eu(m).h) : -Eu(m).h) * .1f : 0.f, -1.f, 1.f); m.Controls.Elevator = m.IasMs > 66 ? .6f : 0; m.Step(D); t += D; }
	  CHECK(!m.bCrashed && fabs(m.PosNed.Y) < 10, "crosswind takeoff: y=%.1f m, heading %.1f", m.PosNed.Y, Eu(m).h); }
	{ // taxi turn
	  auto m = Make(); m.ResetOnRunway(FVector(), 0); float t = 0; while (t < 30) { m.Controls.Throttle = m.VelBody.X < 6 ? .3f : 0; m.Controls.Aileron = t > 10 ? 1 : 0; m.Step(D); t += D; } CHECK(!m.bCrashed && Eu(m).h > 30, "taxi: v=%.1f heading %.0f roll %.1f", m.VelBody.X, Eu(m).h, Eu(m).r); }
	// seat: wild flying, 4 minutes, limits must hold
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -4000), 0, 200); Seat c; c.K = 1.5f; FRandomStream r(7); FVector2D o; float ml = 0, mg = 0, rl = 0, rg = 0, tr = 0; int crashes = 0;
	  for (int i = 0; i < 60 * 240; ++i) { tr -= D; if (tr < 0) { tr = r.FRandRange(.2f, 3); m.Controls.Aileron = std::clamp(r.FRandRange(-1.5f, 1.5f), -1.f, 1.f); m.Controls.Elevator = std::clamp(r.FRandRange(-1, 1.5f), -1.f, 1.f); m.Controls.Rudder = r.FRandRange(-1, 1); m.Controls.Throttle = r.FRandRange(.3f, 1); }
	    m.Step(D); if (m.bCrashed || -m.PosNed.Z < 300) { ++crashes; m.ResetAirborne(FVector(0, 0, -4000), 0, 200); } auto q = c.Step(m, true);
	    ml = std::max(ml, (float)fabs(q.X)); mg = std::max(mg, (float)fabs(q.Y)); rl = std::max(rl, (float)fabs(q.X - o.X) / D); rg = std::max(rg, (float)fabs(q.Y - o.Y) / D); o = q;
	    if (!(std::isfinite(q.X) && std::isfinite(q.Y) && std::isfinite(m.PosNed.X))) { CHECK(false, "NaN"); break; } }
	  CHECK(ml <= 4.51f && mg <= 15.01f && rl < 6.1 && rg < 25.2, "seat limits: lat %.2f long %.2f rates %.1f / %.1f per s, resets %d", ml, mg, rl, rg, crashes); }
	// the seat follows the attitude like in the Cessna, both ways
	for (float bank : { -45.f, -20.f, 20.f, 45.f }) { auto j = Make(); FFlightModel c; c.GroundQuery = Flat; c.WindNed = FVector(); c.GustStrength = 0; auto a = Hold(j, true, bank, 0), b = Hold(c, false, bank, 0);
	  CHECK(a.X * bank > 0 && fabs(a.X - b.X) < .35, "bank %.0f: side cue jet %.2f, Cessna %.2f", bank, a.X, b.X); }
	for (float pitch : { -8.f, 8.f }) { auto j = Make(); FFlightModel c; c.GroundQuery = Flat; c.WindNed = FVector(); c.GustStrength = 0; auto a = Hold(j, true, 0, pitch), b = Hold(c, false, 0, pitch);
	  CHECK(a.Y * pitch > 0 && a.Y / b.Y > .6, "pitch %.0f: front cue jet %.2f, Cessna %.2f", pitch, a.Y, b.Y); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -3000), 0, 200); m.Controls.Throttle = .7f; m.Controls.Aileron = -1; Seat c; float first = 0, lo = 0, hi = 0; for (int i = 0; i < 480; ++i) { m.Step(D); auto q = c.Step(m, true); if (i == 20) first = q.X; lo = std::min(lo, (float)q.X); hi = std::max(hi, (float)q.X); }
	  CHECK(first < -.3 && lo < -1.5 && hi > 1.5, "full rolls to the left: after 0.35 s %.2f, then %.2f .. %.2f", first, lo, hi); }
	{ auto m = Make(); m.ResetAirborne(FVector(0, 0, -500), 0, 120); m.Controls.Throttle = 1; Seat c; float a = 0; for (int i = 0; i < 180; ++i) { m.Step(D); a = c.Step(m, true).Y; }
	  CHECK(a > 2.5, "afterburner is felt: long %.1f", a); }
	printf("%d failed\n", Fail); return Fail;
}

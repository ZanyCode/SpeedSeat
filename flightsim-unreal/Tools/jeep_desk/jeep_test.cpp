#include "JeepModel.h"
#include "JeepCourseShape.h"
#include "JetSeatCues.h"
#include <cstdio>
typedef FJeepCourseShape C;
static int Fail = 0;
#define CHECK(c, ...) do { bool ok = (c); printf("%s  ", ok ? "ok  " : "FAIL"); printf(__VA_ARGS__); printf("\n"); if (!ok) ++Fail; } while (0)
static const float D = 1.f / 60;
static FGroundSample Flat(const FVector&) { FGroundSample s; s.bRunway = true; return s; }
template <class F> static FGroundSample Surf(const FVector& p, F h) {   // z up height h(x north, y east)
	FGroundSample s; s.bRunway = s.bLoose = true; const float e = .1f; s.GroundDown = -h(p.X, p.Y);
	s.Normal = FVector(-(h(p.X + e, p.Y) - h(p.X - e, p.Y)) / (2 * e), -(h(p.X, p.Y + e) - h(p.X, p.Y - e)) / (2 * e), -1).GetSafeNormal(); return s; }
static float Course(float n, float e) { float u, v; C::FromWorld(n, e, u, v); return FMath::Max(C::At(u, v).Height, 0.f) + 25.f; }
struct E { float r, p, h; }; static E Eu(const FJeepModel& m) { E e; m.GetEulerDeg(e.r, e.p, e.h); return e; }
static FJeepModel Make() { FJeepModel m; m.GroundQuery = Flat; return m; }
// drives the loop: speed target by zone, steers at a point ahead
static void Loop(float vStraight, float vCurve, bool bVerbose) {
	FJeepModel m; m.GroundQuery = [](const FVector& p) { return Surf(p, Course); };
	float n, e; C::ToWorld(C::StartU, C::StartV, n, e); m.ResetOnRunway(FVector(n, e, -Course(n, e)), 90);
	float t = 0, travelled = 0, last = 0, air = 0, airMax = 0, maxRoll = 0, maxPitch = 0, off = 0, maxG = 0, vmax = 0, maxLat = 0, maxLong = 0, clip = 0; int landings = 0; FVector2D cue; FVector lp(0, 0, -1);
	float s, d, u, v; C::FromWorld(n, e, u, v); C::Along(u, v, last, d);
	while (t < 240 && travelled < C::Length) {
		C::FromWorld(m.PosNed.X, m.PosNed.Y, u, v); C::Along(u, v, s, d); float ds = s - last; if (ds < -C::Length / 2) ds += C::Length; if (ds > C::Length / 2) ds -= C::Length; travelled += ds; last = s;
		float speed = m.VelBody.X, tu, tv, du, dv; C::Centre(s + 7 + speed * .55f, tu, tv, du, dv); float want = std::atan2(tv - v, tu - u) * 57.3f + 90, er = std::remainder(want - Eu(m).h, 360.f);
		m.Controls.Aileron = FMath::Clamp(er / 14.f * (1 + speed * speed / 169), -1.f, 1.f); bool curve = (s > 145 && s < 160 + 157) || s > 465;
		float vt = curve ? vCurve : vStraight; m.Controls.Throttle = FMath::Clamp((vt - speed) * .4f, 0.f, 1.f); m.Controls.Brake = FMath::Clamp((speed - vt - 1) * .2f, 0.f, .8f);
		m.Step(D); t += D; air = m.bOnGround ? 0 : air + D; airMax = std::max(airMax, air); landings = m.TouchdownCount; auto a = Eu(m); maxRoll = std::max(maxRoll, fabsf(a.r)); maxPitch = std::max(maxPitch, fabsf(a.p)); off = std::max(off, fabsf(d)); vmax = std::max(vmax, speed); maxG = std::max(maxG, (float)m.SpecificForceAvg.Size());
		lp += (m.SpecificForceAvg - lp) * .5; auto q = FJetSeatCues::Car(lp, FSeatGains()); cue = FJetSeatCues::Limited(D, cue, q); maxLat = std::max(maxLat, fabsf(cue.X)); maxLong = std::max(maxLong, fabsf(cue.Y)); if (fabsf(cue.X) > 2.9 || fabsf(cue.Y) > 14.3) clip += D;
		if (bVerbose && int(t / D) % 30 == 0) printf("   t %.1f s %.0f d %.1f v %.1f roll %.0f pitch %.0f ground %d\n", t, s, d, speed, a.r, a.p, m.bOnGround);
	}
	CHECK(travelled >= C::Length && off < 9 && m.RescueCount == 0 && maxRoll < 60, "lap at %.0f / %.0f km/h: %.1f s, vmax %.0f, off centre %.1f m, longest jump %.2f s, landings %d, roll %.0f, pitch %.0f, max %.1f g, impacts %d; seat side %.1f long %.1f, %.1f s at the stop", vStraight * 3.6, vCurve * 3.6, t, vmax * 3.6, off, airMax, landings, maxRoll, maxPitch, maxG, m.ImpactCount, maxLat, maxLong, clip);
}
int main(int argc, char**) {
	{ auto m = Make(); m.ResetOnRunway(FVector(), 0); for (int i = 0; i < 300; ++i) m.Step(D); CHECK(m.VelBody.Size() < .01 && fabs(-m.PosNed.Z - .68) < .05 && fabs(Eu(m).p) < 1, "stands: h %.3f v %.4f pitch %.2f rpm %.0f", -m.PosNed.Z, m.VelBody.Size(), Eu(m).p, m.EngineRpm); }
	{ auto m = Make(); m.ResetOnRunway(FVector(), 0); m.Controls.Throttle = 1; float t = 0, t100 = 0; int g = 0; while (t < 60) { m.Step(D); t += D; if (!t100 && m.SpeedKmh() > 100) t100 = t; if (m.Gear != g) { g = m.Gear; printf("   gear %d at %.0f km/h %.1f s\n", g, m.SpeedKmh(), t); } }
	  CHECK(t100 > 5 && t100 < 14 && m.SpeedKmh() > 120 && fabs(m.PosNed.Y) < 1, "0-100 in %.1f s, top %.0f km/h, drift %.2f m", t100, m.SpeedKmh(), m.PosNed.Y); float x = m.PosNed.X; m.Controls.Throttle = 0; while (m.VelBody.X > 27.8) m.Step(D); m.Controls.Brake = 1; x = m.PosNed.X; while (m.VelBody.X > .1) m.Step(D);
	  CHECK(m.PosNed.X - x > 30 && m.PosNed.X - x < 75, "brakes from 100 in %.0f m, pitch %.1f", m.PosNed.X - x, Eu(m).p); for (int i = 0; i < 180; ++i) m.Step(D); CHECK(m.VelBody.Size() < .02, "then stands: %.4f m/s", m.VelBody.Size()); }
	{ auto m = Make(); m.ResetOnRunway(FVector(), 0); m.Controls.Aileron = 1; m.Controls.Throttle = .12f; for (int i = 0; i < 600; ++i) { m.Controls.Throttle = m.VelBody.X < 3 ? .15f : 0; m.Step(D); } float r = m.VelBody.X / m.Omega.Z; CHECK(m.Omega.Z > 0 && r > 3 && r < 6.5, "turning circle to the right: radius %.1f m", r); }
	for (float v : { 14.f, 25.f, 33.f }) for (int hb = 0; hb < 2; ++hb) { auto m = Make(); m.GroundQuery = [](const FVector&) { FGroundSample s; s.bRunway = s.bLoose = true; return s; }; m.ResetOnRunway(FVector(), 0); m.VelBody.X = v; float mr = 0, h0 = 0; for (int i = 0; i < 60 * 4; ++i) { m.Controls.Aileron = 1; m.Controls.bParkingBrake = hb && i < 50; m.Controls.Throttle = m.VelBody.X < v ? .5f : 0; m.Step(D); mr = std::max(mr, fabsf(Eu(m).r)); }
	  CHECK(mr < 25 && m.RescueCount == 0, "full lock at %.0f km/h%s: roll %.1f, heading %.0f, v %.0f km/h, slip %.2f", v * 3.6, hb ? " + handbrake" : "", mr, Eu(m).h, m.VelBody.Size() * 3.6, m.SlipAmount); }
	{ auto cue = [](float kn, float ke, float v0, float st, float gas, float br, float sec) { FJeepModel m; m.GroundQuery = [=](const FVector& p) { FGroundSample s; s.bRunway = true; s.GroundDown = -100 - (p.X * kn + p.Y * ke); s.Normal = FVector(-kn, -ke, -1).GetSafeNormal(); return s; }; m.ResetOnRunway(FVector(0, 0, -100), 0); m.VelBody.X = v0; FVector lp(0, 0, -1), sum(0, 0, 0); int n = 0; for (float t = 0; t < sec; t += D) { m.Controls.Aileron = st; m.Controls.Throttle = gas; m.Controls.Brake = br; m.Step(D); lp += (m.SpecificForceAvg - lp) * .4f; if (t > sec * .6f) { sum += lp; ++n; } } return FJetSeatCues::Car(sum / float(n), FSeatGains()); };
	  // the seat of a car shows the forces: + side = seat right, + along = seat back
	  struct { const char* n; FVector2D q; int s, l; } T[] = { { "level", cue(0, 0, 0, 0, 0, 1, 3), 0, 0 }, { "right-hand curve", cue(0, 0, 12, .5f, .3f, 0, 1.5f), -1, 2 }, { "left-hand curve", cue(0, 0, 12, -.5f, .3f, 0, 1.5f), 1, 2 }, { "gas", cue(0, 0, 3, 0, 1, 0, 1), 0, 1 }, { "brakes", cue(0, 0, 25, 0, 0, .8f, 1), 0, -1 }, { "leans left", cue(0, .3f, 0, 0, 0, 1, 3), -1, 0 }, { "leans right", cue(0, -.3f, 0, 0, 0, 1, 3), 1, 0 }, { "nose up", cue(.3f, 0, 0, 0, 0, 1, 3), 0, 1 }, { "nose down", cue(-.3f, 0, 0, 0, 0, 1, 3), 0, -1 } };
	  for (auto& t : T) CHECK((t.s ? t.q.X * t.s > .3 : fabs(t.q.X) < .25) && (t.l == 2 || (t.l ? t.q.Y * t.l > 1 : fabs(t.q.Y) < 1)), "seat, %s: side %+.2f along %+.2f", t.n, t.q.X, t.q.Y); }
	{ // the same banked right-hand curve (24 deg, radius 50 m, held by the steering) at different speeds
	  float last = 99, first = 0; bool falling = true; const float fair = std::sqrt(50 * 9.81f * std::tan(24 / 57.3f));
	  for (float v = 5; v <= 21; v += 2) { FJeepModel m; const float k = std::tan(24 / 57.3f);
		m.GroundQuery = [k](const FVector& p) { FGroundSample s; s.bRunway = true; float r = std::max(std::hypot(float(p.X), float(p.Y)), 1.f); s.GroundDown = -100 - r * k; s.Normal = FVector(-k * p.X / r, -k * p.Y / r, -1).GetSafeNormal(); return s; };
		m.ResetOnRunway(FVector(0, -50, -100 - 50 * k), 0); m.VelBody.X = v; FVector lp(0, 0, -1), sum(0, 0, 0); float roll = 0, vs = 0, rs = 0; int n = 0; FVector2D old(0, 0);
		for (float t = 0; t < 14; t += D) { float r = std::hypot(float(m.PosNed.X), float(m.PosNed.Y)), h = Eu(m).h, want = std::atan2(float(m.PosNed.X), -float(m.PosNed.Y)) * 57.3f, er = std::remainder(want + (r - 50) * 4 - h, 360.f);
			m.Controls.Aileron = FMath::Clamp((3.0f + er * .8f) / 32 * (1 + v * v / 169), -1.f, 1.f); m.Controls.Throttle = FMath::Clamp((v - float(m.VelBody.X)) * .5f + .08f, 0.f, 1.f); m.Step(D); lp += (m.SpecificForceAvg - lp) * .4f;
			if (t > 7) { sum += lp; roll += Eu(m).r; vs += m.VelBody.X; rs += r; auto o = FJetSeatCues::Attitude(m, lp, { 25, 5, 9, 3 }, true); old.X += o.X; ++n; } }
		float q = FJetSeatCues::Car(sum / float(n), FSeatGains()).X, vm = vs / n; if (v == 5) first = q; falling &= q < last; last = q;
		CHECK(fabs(rs / n - 50) < 4 && (vm < fair - 1.5f ? q > 0 : vm > fair + 1.5f ? q < 0 : fabs(q) < .5), "banked right-hand curve at %.0f km/h (level at %.0f): leans %.0f deg, radius %.0f, seat side %+.2f = %+.0f %% (before %+.2f)", vm * 3.6, fair * 3.6, roll / n, rs / n, q, q * 34, old.X / n); }
	  CHECK(falling && first > .5 && last < -.5, "from right through level to left without a jump back"); }
	for (float deg : { 20.f, 30.f, 36.f }) { FJeepModel m; float k = std::tan(deg / 57.3f); m.GroundQuery = [k](const FVector& p) { return Surf(p, [k](float x, float) { return x > 0 ? x * k : 0.f; }); }; m.ResetOnRunway(FVector(6, 0, -6 * k), 0); m.Controls.Brake = 1; for (int i = 0; i < 120; ++i) m.Step(D); float held = m.PosNed.X; m.Controls.Brake = 0; m.Controls.Throttle = 1; for (int i = 0; i < 180; ++i) m.Step(D);
	  CHECK(fabs(held - 6) < .7 && m.PosNed.X > held + 3, "slope %.0f deg: held at %.2f, climbs to %.1f, v %.1f", deg, held, m.PosNed.X, m.VelBody.X); }
	{ auto m = Make(); m.ResetOnRunway(FVector(), 0); m.PosNed.Z -= 3; float g = 0; for (int i = 0; i < 240; ++i) { m.Step(D); g = std::max(g, (float)m.SpecificForceAvg.Size()); } CHECK(m.TouchdownCount == 1 && fabs(-m.PosNed.Z - .68) < .05 && m.VelBody.Size() < .05, "drop from 3 m: %.1f g, sink %.1f, h %.2f, v %.3f", g, m.LastTouchdownSink, -m.PosNed.Z, m.VelBody.Size()); }
	{ auto m = Make(); m.ResetOnRunway(FVector(), 0); m.PosNed.Z -= 1.5; m.Omega.X = 4; m.VelBody.X = 12; float t = 0; while (t < 25 && m.RescueCount == 0) { m.Step(D); t += D; } for (int i = 0; i < 180; ++i) m.Step(D); CHECK(fabs(Eu(m).r) < 3 && m.WheelDown[0], "rolls over, back on its wheels after %.1f s (rescues %d), roll %.1f, impacts %d", t, m.RescueCount, Eu(m).r, m.ImpactCount); }
	{ auto m = Make(); m.bObstaclesNear = true; m.ObstacleQuery = [](const FVector& a, const FVector& b, const FVector& v, float r, FObstacleHit& h) { for (float k : { 0.f, .5f, 1.f }) { FVector p = a + (b - a) * k; if (p.X > 40) { h.Point = p; h.Normal = FVector(-1, 0, 0); h.Id = 5; return true; } } return false; }; m.ResetOnRunway(FVector(), 0); m.Controls.Throttle = 1; float vm = 0; for (int i = 0; i < 480; ++i) { m.Step(D); vm = std::max(vm, (float)m.VelBody.X); } CHECK(m.PosNed.X < 39 && m.PosNed.X > 34 && m.ImpactCount > 0 && fabs(Eu(m).p) < 20, "wall at %.0f km/h: x %.1f, pitch %.1f, impacts %d", vm * 3.6, m.PosNed.X, Eu(m).p, m.ImpactCount);
	  m.Controls.Throttle = .6f; m.bReverse = true; for (int i = 0; i < 180; ++i) m.Step(D); CHECK(m.PosNed.X < 30, "and backs away: x %.1f v %.1f", m.PosNed.X, m.VelBody.X); }
	{ FJeepModel m; m.GroundQuery = [](const FVector& p) { auto s = Surf(p, [](float x, float) { return 2 - x * .08f; }); s.bWater = s.GroundDown > 0; return s; }; m.ResetOnRunway(FVector(0, 0, -2), 0); m.Controls.Throttle = .5f; float dm = 0, t = 0; while (t < 60 && m.RescueCount == 0) { m.Step(D); t += D; dm = std::max(dm, m.WaterDepth); } CHECK(m.RescueCount == 1 && -m.PosNed.Z > .68, "drives into the sea: %.1f m deep, back on land after %.1f s at x %.0f", dm, t, m.PosNed.X); }
	{ // set down beside a rock of 4 m and never in it; nothing free: back to the last good place
	  for (float Rock : { 4.f, 100.f }) { auto m = Make(); m.ResetOnRunway(FVector(200, 0, 0), 45); float a = -9; m.OnSetDown = [&](const TCHAR*, const FVector&, float w) { a = w; }; m.FreeQuery = [Rock](const FVector& p, float r, bool) { return std::hypot(p.X, p.Y) > Rock + r; }; m.PosNed = FVector(1, 1, -1); m.PutUpright(); float d = std::hypot(m.PosNed.X, m.PosNed.Y);
	    CHECK(Rock < 5 ? a > 0 && d > Rock && d < 9 : a == -1 && fabs(m.PosNed.X - 200) < .1, "set down at a rock of %.0f m: looked %.1f m around, %.1f m from its middle", Rock, a, d); } }
	{ FJeepShifter s; float g, b; for (int i = 0; i < 30; ++i) s.Update(D, 10, 0, 0, false, true, false, false, g, b); CHECK(!s.bReverse && b == 1, "S brakes while rolling"); for (int i = 0; i < 30; ++i) s.Update(D, 0, 0, 0, false, true, false, false, g, b); CHECK(s.bReverse && g == 1 && b == 0, "S reverses from standstill"); s.Update(D, -4, 0, 0, true, false, false, false, g, b); CHECK(s.bReverse && b == 1 && g == 0, "W brakes first"); s.Update(D, -.1f, 0, 0, true, false, false, false, g, b); CHECK(!s.bReverse && g == 1, "then forward");
	  s.Update(D, 0, 0, 0, false, false, false, true, g, b); s.Update(D, 0, .5f, 0, false, false, false, false, g, b); CHECK(s.bReverse && g == .5f, "paddle: gas pedal drives backwards"); s.Update(D, 0, .5f, 0, false, false, true, false, g, b); CHECK(!s.bReverse, "other paddle: forward"); }
	{ float hm = 0, sm = 0; for (float u = -C::HalfU; u < C::HalfU; u += .5f) for (float v = -C::HalfV; v < C::HalfV; v += .5f) { float h = C::At(u, v).Height; hm = std::max(hm, h); if (fabsf(u) > C::HalfU - 1 || fabsf(v) > C::HalfV - 1) if (h > -.3f) sm = 1; } CHECK(sm == 0 && hm > 8, "course: highest point %.1f m, edge below the grass", hm); }
	Loop(8, 8, false); Loop(14, 12, argc > 1); Loop(20, 17, false); Loop(28, 20, false);
	{ // up the hill from the west and over it, then the crater
	  FJeepModel m; m.GroundQuery = [](const FVector& p) { return Surf(p, Course); }; float n, e; C::ToWorld(-77, 0, n, e); m.ResetOnRunway(FVector(n, e, -Course(n, e)), 90); float t = 0, top = 0, mr = 0, u = 0, v = 0; while (t < 60 && u < 90) { float w = u > 38 ? 4 : 6; m.Controls.Throttle = m.VelBody.X < w ? (u > 38 ? .45f : .8f) : 0; m.Controls.Brake = m.VelBody.X > w + 2 ? .4f : 0; m.Controls.Aileron = FMath::Clamp((90 - Eu(m).h) * .05f - 0.f, -1.f, 1.f); m.Step(D); t += D; top = std::max(top, float(-m.PosNed.Z) - 25); mr = std::max(mr, fabsf(Eu(m).p)); if (argc > 1 && int(t / D) % 15 == 0) printf("  t %.1f u %.1f v %.1f h %.1f pitch %.0f roll %.0f hd %.0f speed %.1f air %d\n", t, u, v, -m.PosNed.Z - 25, Eu(m).p, Eu(m).r, Eu(m).h, m.VelBody.X, !m.bOnGround); C::FromWorld(m.PosNed.X, m.PosNed.Y, u, v); }
	  CHECK(u >= 90 && top > 8 && m.RescueCount == 0, "across the middle: %.0f s, top %.1f m, steepest %.0f deg, v %.0f", t, top, mr, v);
	  C::ToWorld(5, 0, n, e); m.ResetOnRunway(FVector(n, e, -Course(n, e)), 270); m.Controls = FFlightControls(); m.Controls.Throttle = 1; t = 0; top = 0; while (t < 20) { m.Step(D); t += D; top = std::max(top, float(-m.PosNed.Z) - 25); } CHECK(top > 8, "steep side from the crater: top %.1f m", top); }
	printf(Fail ? "%d FAILED\n" : "all ok\n", Fail); return Fail;
}

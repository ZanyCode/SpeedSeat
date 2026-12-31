// Slides and rolling over: drift_test. A driver who reacts 0.25 s late catches the slide by steering into it.
#include "JeepModel.h"
#include <cstdio>
#include <vector>
static const float D = 1.f / 60;
static int Fail = 0;
static void Check(bool bOk, const char* What) { printf("%s  %s\n", bOk ? "ok  " : "FAIL", What); if (!bOk) ++Fail; }
enum ESurf { Paved, Loose, Grass };
static const char* SurfName[] = { "runway", "course", "grass" };
static float SlideDeg(const FJeepModel& m) { return m.VelBody.Size() > 1.5f ? std::atan2(float(m.VelBody.Y), float(m.VelBody.X)) * 57.3f : 0.f; }
static float RollDeg(const FJeepModel& m) { float r, p, h; m.GetEulerDeg(r, p, h); return r; }
static float UpZ(const FJeepModel& m) { return -float(m.Attitude.RotateVector(FVector(0, 0, -1)).Z); }
struct FSlide { float Peak, Caught, SpeedAfter, Other = 0; };   // deg, s (-1 = spins, -2 = does not slide that far), m/s, deg it swings over to the other side
// Into a slide with full lock (and the handbrake or full throttle) until it slides by Until degrees, then steers against it. bKeys: all or nothing, else with feeling.
static FSlide Slide(ESurf S, float V, float Until, bool bHandbrake, float Gas, bool bKeys, bool bPrint = false)
{
	FJeepModel m;
	m.GroundQuery = [S](const FVector&) { FGroundSample s; s.bRunway = S != Grass; s.bLoose = S == Loose; return s; };
	m.ResetOnRunway(FVector(), 0);
	m.VelBody.X = V;
	bool bCatch = false; float Peak = 0, Other = 0, Calm = 0, T = 0, Since = 0, Wheel = 0;
	std::vector<std::pair<float, float>> Seen;
	for (; T < 12; T += D)
	{
		const float B = SlideDeg(m);
		Seen.push_back({ B, float(m.Omega.Z) * 57.3f });
		const auto Old = Seen[Seen.size() > 15 ? Seen.size() - 16 : 0];
		float Want = 1.f;
		m.Controls.bParkingBrake = !bCatch && bHandbrake; m.Controls.Throttle = bCatch ? Gas : bHandbrake ? 0.f : 1.f;
		if (!bCatch && fabsf(B) > Until) bCatch = true;
		if (!bCatch && T > 4) return { Peak, -2, float(m.VelBody.X) };   // does not slide that far at all
		if (bCatch)
		{
			Since += D;
			const float Aim = Old.first - 0.12f * Old.second;
			Want = bKeys ? (fabsf(Aim) > 12 ? FMath::Sign(Aim) : 0.f) : FMath::Clamp(Aim / 25.f, -1.f, 1.f);
			Calm = fabsf(B) < 6 && fabsf(m.Omega.Z) < .35f ? Calm + D : 0;
		}
		Wheel = FMath::FInterpConstantTo(Wheel, Want, D, 4.f);
		m.Controls.Aileron = Wheel;
		m.Step(D);
		Peak = std::max(Peak, fabsf(B));
		if (bCatch) Other = std::max(Other, B);
		if (bPrint && int(T / D) % 12 == 0) printf("   t %.1f v %.0f slide %.0f yaw %.0f wheel %.2f steer %.0f roll %.0f\n", T, m.VelBody.Size() * 3.6, B, m.Omega.Z * 57.3, Wheel, m.SteerDeg, RollDeg(m));
		if (Peak > 120) return { Peak, -1, 0 };
		if (Calm > .5f) return { Peak, Since - .5f, float(m.VelBody.X), Other };
	}
	return { Peak, -1, float(m.VelBody.X), Other };
}
// Holds a drift of Goal degrees with the wheel and full throttle, reacting as late; returns the seconds of 6 in which it slides by 8 to 50 degrees.
static float Hold(ESurf S, float V, float Goal, bool bPrint = false)
{
	FJeepModel m;
	m.GroundQuery = [S](const FVector&) { FGroundSample s; s.bRunway = S != Grass; s.bLoose = S == Loose; return s; };
	m.ResetOnRunway(FVector(), 0);
	m.VelBody.X = V;
	std::vector<std::pair<float, float>> Seen;
	float Wheel = 0, Good = 0; bool bIn = false;
	for (float T = 0, From = 0; T < 14 && (!bIn || T < From + 6); T += D)
	{
		const float B = SlideDeg(m);
		Seen.push_back({ B, float(m.Omega.Z) * 57.3f });
		const auto Old = Seen[Seen.size() > 15 ? Seen.size() - 16 : 0];
		if (!bIn && -B > Goal * .8f) { bIn = true; From = T; }
		const float Want = bIn ? FMath::Clamp((Old.first + Goal) / 25.f - (Old.second - 30.f) / 90.f, -1.f, 1.f) : 1.f;
		Wheel = FMath::FInterpConstantTo(Wheel, Want, D, 4.f);
		m.Controls.Aileron = Wheel; m.Controls.Throttle = 1.f;
		m.Step(D);
		if (bPrint && int(T / D) % 12 == 0) printf("   t %.1f v %.0f slide %.0f yaw %.0f wheel %.2f steer %.0f\n", T, m.VelBody.Size() * 3.6, B, m.Omega.Z * 57.3, Wheel, m.SteerDeg);
		if (bIn && -B > 8 && -B < 50) Good += D;
	}
	return Good;
}
int main(int argc, char**)
{
	for (bool bKeys : { false, true })
	{
		int Runs = 0, Caught = 0, Power = 0; int Spun = 0; float Slow = 0, Other = 0;
		for (ESurf S : { Paved, Loose, Grass }) for (float V : { 12.f, 18.f, 25.f, 32.f }) for (float Until : { 20.f, 35.f, 50.f }) for (bool bHb : { false, true }) for (float Gas : { 0.f, .4f, 1.f })
		{
			const FSlide R = Slide(S, V, Until, bHb, Gas, bKeys);
			if (R.Caught == -2) continue;
			++Runs; Power += !bHb; Other = std::max(Other, R.Other); Caught += R.Caught >= 0; Slow = std::max(Slow, R.Caught); Spun += R.Peak > 120;
			if (argc > 1) printf("   %-6s %3.0f km/h, caught from %2.0f deg, %-9s gas %.1f: peak %3.0f, %s %.1f s, then %3.0f km/h, other side %2.0f\n", SurfName[S], V * 3.6, Until, bHb ? "handbrake" : "power", Gas, R.Peak, R.Caught < 0 ? "NOT CAUGHT" : "caught in", R.Caught, R.SpeedAfter * 3.6, R.Other);
		}
		printf("%s: %d of %d caught (%d begun with power and steering alone), longest %.1f s, swings to the other side by %.0f deg at most, %d spin round\n", bKeys ? "slides, steered with keys" : "slides, steered with feeling", Caught, Runs, Power, Slow, Other, Spun);
		if (bKeys) Check(Spun < .05f * Runs, "all or nothing on the keys weaves, but does not spin");
		else Check(Caught >= .95f * Runs, "at least 95 % of them are caught");
		Check(Power > 50, "it still slides with power and steering alone");
	}
	for (ESurf S : { Paved, Loose, Grass }) for (float V : { 15.f, 22.f }) { const float G = Hold(S, V, 30, argc > 1 && S == Grass && V < 20); char B[120]; snprintf(B, 120, "holds a drift of 30 deg on %s from %.0f km/h: %.1f of 6 s", SurfName[S], V * 3.6, G); Check(G > 4.5f, B); }
	if (argc > 1) { Slide(Grass, 25, 35, true, .4f, false, true); Slide(Grass, 25, 35, false, .4f, true, true); Slide(Loose, 18, 1000, false, 1, false, true); }
	// how easily it still starts to drift: with the handbrake
	for (ESurf S : { Paved, Loose, Grass }) { const FSlide R = Slide(S, 18, 45, true, 0, false); char B[120]; snprintf(B, 120, "handbrake turn at 65 km/h on %s gets to 45 deg", SurfName[S]); Check(R.Caught != -2, B); }

	// full lock and flicks over rough ground, on slopes, and thrown sideways onto a kerb: how often does it land on its side
	for (int Kind = 0; Kind < 4; ++Kind)
	{
		int N = 0, Over = 0; float Most = 0;
		for (float V : { 12.f, 18.f, 25.f, 32.f }) for (float Slope : { 0.f, 12.f, 22.f }) for (int K = 0; K < 12; ++K)
		{
			if (Kind == 2 && Slope > 0) continue;
			FJeepModel m; const float A = std::tan(Slope / 57.3f), Rough = Kind == 1 ? .16f : .03f, Ph = K * 1.7f; const bool bKerb = Kind == 2;
			auto H = [=](float x, float y) { return 100 + y * A + Rough * (sinf(x * .73f + Ph) * sinf(y * .91f) + .5f * sinf(x * 2.3f + y * 1.7f + Ph)) + (bKerb && x > 25 + K ? .15f : 0.f); };
			m.GroundQuery = [=](const FVector& p) { FGroundSample s; const float e = .1f, x = p.X, y = p.Y; s.GroundDown = -H(x, y); s.bRunway = s.bLoose = Kind == 3; s.Normal = bKerb ? FVector(0, 0, -1) : FVector(-(H(x + e, y) - H(x - e, y)) / (2 * e), -(H(x, y + e) - H(x, y - e)) / (2 * e), -1).GetSafeNormal(); return s; };
			m.ResetOnRunway(FVector(0, 0, -H(0, 0)), 0); m.VelBody.X = V; bool bOver = false; const float Dir = K % 2 ? 1.f : -1.f;
			for (float T = 0; T < 6 && !bOver; T += D)
			{
				m.Controls.Aileron = K % 3 == 0 ? Dir : K % 3 == 1 ? (T < 1 ? Dir : -Dir) : Dir * (sinf(T * 4) > 0 ? 1.f : -1.f);
				m.Controls.bParkingBrake = K % 4 == 3 && T < 1; m.Controls.Throttle = K % 2 ? .7f : 0.f;
				m.Step(D); bOver = UpZ(m) < .35f; if (!bOver) Most = std::max(Most, std::acos(FMath::Clamp(UpZ(m), -1.f, 1.f)) * 57.3f);
			}
			++N; Over += bOver;
		}
		const char* Name[] = { "grass", "rough ground", "kerb of 15 cm", "course" };
		printf("%s: rolls over in %d of %d hard manoeuvres, else leans up to %.0f deg\n", Name[Kind], Over, N, Most);
		Check(Over <= N * (Kind == 1 ? .15f : .01f), "that is rare enough");
	}
	return Fail;
}

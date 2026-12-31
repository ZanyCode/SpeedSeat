// A computer player plays whole rounds in a yard with crates, at three levels of skill.
#include "../FootRules.h"
#include <cstdio>
#include <random>

struct FBox { double X, Y, R, H; };
static std::vector<FBox> Boxes;
static bool Trace(const FVector& A, const FVector& B, FVector& At, FVector& N, FName& What)
{
	double Best = 2; const FVector D = B - A;
	auto Take = [&](double T, FVector M, const TCHAR* W) { if (T >= 0 && T <= 1 && T < Best) { Best = T; N = M; What = FName(W); } };
	if (D.Z < 0) Take(-A.Z / D.Z, FVector(0, 0, 1), TEXT("sand"));
	for (const FBox& C : Boxes)
	{
		double T0 = 0, T1 = 1; FVector M; bool Ok = true;
		const double Lo[3] = { C.X - C.R, C.Y - C.R, 0 }, Hi[3] = { C.X + C.R, C.Y + C.R, C.H }, P[3] = { A.X, A.Y, A.Z }, V[3] = { D.X, D.Y, D.Z };
		for (int i = 0; i < 3 && Ok; ++i)
		{
			if (std::abs(V[i]) < 1e-9) { Ok = P[i] > Lo[i] && P[i] < Hi[i]; continue; }
			double a = (Lo[i] - P[i]) / V[i], b = (Hi[i] - P[i]) / V[i]; if (a > b) std::swap(a, b);
			if (a > T0) { T0 = a; M = FVector(i == 0 ? (V[0] > 0 ? -1 : 1) : 0, i == 1 ? (V[1] > 0 ? -1 : 1) : 0, i == 2 ? 1 : 0); }
			T1 = std::min(T1, b); Ok = T0 <= T1;
		}
		if (Ok && T0 > 0) Take(T0, M, TEXT("wood"));
	}
	if (Best > 1) return false;
	At = A + D * Best; return true;
}
static bool Stand(FVector& P) { P.Z = 0; if (P.Size2D() > 9000) return false; for (const FBox& C : Boxes) if (std::abs(P.X - C.X) < C.R + 35 && std::abs(P.Y - C.Y) < C.R + 35) return false; return true; }
/** Round the crates: tries points beside the line. */
static bool Way(const FVector& A, const FVector& B, TArray<FVector>& W)
{
	auto Clear = [](const FVector& P, const FVector& Q) { const int n = 1 + int(FVector::Dist2D(P, Q) / 25); for (int i = 1; i <= n; ++i) { FVector X = P + (Q - P) * (double(i) / n); if (!Stand(X)) return false; } return true; };
	if (Clear(A, B)) { W.Add(B); return true; }
	for (int k = 1; k < 24; ++k) for (int s = -1; s <= 1; s += 2)
	{
		const FVector D = (B - A).GetSafeNormal(), M = (A + B) * 0.5 + FVector(-D.Y, D.X, 0) * (s * k * 100.0);
		if (Clear(A, M) && Clear(M, B)) { W.Add(M); W.Add(B); return true; }
	}
	return false;
}

int main()
{
	std::mt19937 G(5); auto U = [&](double a, double b) { return std::uniform_real_distribution<double>(a, b)(G); };
	for (int i = 0; i < 70; ++i) { FBox B{ U(-5000, 5000), U(-5000, 5000), U(50, 130), U(0, 1) < .7 ? U(95, 125) : 260 }; if (std::hypot(B.X, B.Y) > 300) Boxes.push_back(B); }
	struct FSkill { const char* Name; double Turn, Error, React; bool Aim, Dodge; } Skills[] = { { "beginner", 110, 3.0, 0.55, false, false }, { "middling", 200, 1.5, 0.35, true, true }, { "good", 400, 0.6, 0.2, true, true } };
	for (const FSkill& K : Skills)
	{
		double Time = 0, Shots = 0, HitsN = 0, Down = 0, Hurts = 0, Heads = 0, EnemyBalls = 0, Won = 0, Longest = 0; int MaxCombo = 0; const int Rounds = 20;
		for (int r = 0; r < Rounds; ++r)
		{
			FFootRules R; R.World.Trace = Trace; R.World.Stand = Stand; R.World.Way = Way;
			for (int d = 0; d < 6; ++d) { FVector P(4200 * std::cos(d * 1.05), 4200 * std::sin(d * 1.05), 0); if (Stand(P)) R.World.Doors.Add(P); }
			R.Start(100 + r);
			FFootInput In; double Yaw = 0, Pitch = 0, T = 0, Seen = 0, Ex = 0, Ey = 0, NextErr = 0, Quiet = 0; int Target = 0; const double Dt = 1 / 60.0;
			while (R.Phase != EFootPhase::Won && T < 1200)
			{
				T += Dt; Quiet += Dt;
				// the nearest one he can see
				const FFootEnemy* B = nullptr; double Bd = 1e9;
				for (const FFootEnemy& E : R.Enemies) if (E.IsUp()) { const double D = FVector::Dist(E.Pos, In.Feet) * (E.Id == Target ? .6 : 1); if (D < Bd && D < 6000 && R.World.IsFree(In.Eye, E.Chest)) { Bd = D; B = &E; } }
				if (!B) for (const FFootEnemy& E : R.Enemies) if (E.IsUp()) { const double D = 1e6 + FVector::Dist(E.Pos, In.Feet); if (D < Bd) { Bd = D; B = &E; } }
				In.bFire = false; In.Vel = FVector();
				if (B)
				{
					if (B->Id != Target) { Target = B->Id; Seen = 0; } Seen += Dt;
					if (T > NextErr) { NextErr = T + .3; Ex = U(-K.Error, K.Error); Ey = U(-K.Error, K.Error) * .6; }
					const FVector D = (K.Error < 1 ? B->Head : B->Chest) - In.Eye;
					const double Wy = std::atan2(D.Y, D.X) * 57.2958 + Ex, Wp = std::atan2(D.Z, D.Size2D()) * 57.2958 + Ey, Dy = FMath::FindDeltaAngleDegrees(float(Yaw), float(Wy));
					Yaw += FMath::Clamp(Dy, -K.Turn * Dt, K.Turn * Dt); Pitch += FMath::Clamp(Wp - Pitch, -K.Turn * Dt, K.Turn * Dt);
					In.bFire = Bd < 6000 && Seen > K.React && std::abs(Dy) < 2.5; In.bAim = K.Aim && Bd > 1200;
					FVector V;
					if (Bd > 1e5) V = FVector(D.X, D.Y, 0).GetSafeNormal() * 400; else if (K.Dodge) V = FVector(-D.Y, D.X, 0).GetSafeNormal() * (std::fmod(T, 3.0) < 1.5 ? 220 : -220);
					FVector P = In.Feet + V * Dt; if (Stand(P)) { In.Feet = P; In.Vel = V; } else { P = In.Feet + FVector(-V.Y, V.X, 0) * Dt; if (Stand(P)) In.Feet = P; }
				}
				const double y = Yaw / 57.2958, p = Pitch / 57.2958;
				In.Look = FVector(std::cos(y) * std::cos(p), std::sin(y) * std::cos(p), std::sin(p)); In.Eye = In.Feet + FVector(0, 0, 170);
				R.Step(float(Dt), float(Dt), In);
				for (const FFootEvent& E : R.Events)
				{
					if (E.Kind == FFootEvent::Fire) ++Shots;
					if (E.Kind == FFootEvent::Hit) { ++HitsN; Quiet = 0; Heads += E.HitInfo.Part == EFootPart::Head; MaxCombo = std::max(MaxCombo, E.HitInfo.Combo); }
					if (E.Kind == FFootEvent::Hurt) ++Hurts;
					if (E.Kind == FFootEvent::EnemyFire) ++EnemyBalls;
					if (E.Kind == FFootEvent::Wake) { ++Down; In.Feet = FVector(); }
				}
				Longest = std::max(Longest, Quiet);
			}
			Time += T; Won += R.Phase == EFootPhase::Won && R.Player.Out == FFootRules::AllWaves();
		}
		printf("%-9s won %2.0f/%d  %.0f s  shots %.0f  hits %.0f%% (heads %.0f%%)  hurt %.1f of %.0f balls  down %.2f  best combo %d  longest without a hit %.0f s\n", K.Name, Won, Rounds, Time / Rounds, Shots / Rounds, 100 * HitsN / Shots, 100 * Heads / HitsN, Hurts / Rounds, EnemyBalls / Rounds, Down / Rounds, MaxCombo, Longest);
	}
}

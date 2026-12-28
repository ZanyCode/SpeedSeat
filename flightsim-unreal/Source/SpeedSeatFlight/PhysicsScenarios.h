#pragma once

#include "PlayerModel.h"
#include "SeatMotion.h"

/**
 * How every vehicle has to move, measured at 30, 40, 60 and 144 frames per second, and what reaches the seat at every change-over.
 * Engine-free: runs as SpeedSeat.Physics.* in Unreal and in Tools/physics_desk (seconds, also writes the time series as CSV).
 * The ranges are the published numbers of the Cessna 172S and the Eurofighter as far as there are any, otherwise plausible ones.
 */
namespace PhysicsScenarios
{
	/** A measured value with the range it has to be in. */
	typedef TFunction<void(const TCHAR* What, float Fps, float Value, float Lo, float Hi)> FReport;
	/** Optional: one line per frame. */
	typedef TFunction<void(const TCHAR* Run, float Fps, float T, const FPlayerModel& M, const FVector2D& Seat)> FLog;

	constexpr float Kt = 0.5144f, Fpm = 196.85f;
	constexpr float Rates[] = { 30.f, 40.f, 60.f, 144.f };

	struct FRun
	{
		FPlayerModel M;
		FSeatMotion Seat;
		const TCHAR* Name;
		float Fps;
		const FLog* Log;
		float T = 0.f;
		float I = 0.f, Ie = 0.f;
		// what the seat was asked for: largest cue and largest change per second
		float MaxLat = 0.f, MaxLong = 0.f, SlewLat = 0.f, SlewLong = 0.f;

		FRun(const TCHAR* InName, float InFps, ECraft C, const FLog* InLog, float WindE = 0.f, float Gusts = 0.f) : Name(InName), Fps(InFps), Log(InLog)
		{
			Select(C);
			M.WindNed = FVector(0, WindE, 0);
			M.GustStrength = Gusts;
			M.GroundQuery = [](const FVector&) { FGroundSample S; S.bRunway = true; return S; };
		}
		void Select(ECraft C)
		{
			M.SetCraft(C);
			Seat.Jet = C == ECraft::Jet || C == ECraft::Toy ? &M : nullptr;
			Seat.bJeep = C == ECraft::Jeep;
			Seat.bToy = C == ECraft::Toy;
		}
		void Fly(float Height, float Speed, float Throttle)
		{
			M.ResetAirborne(FVector(0, 0, -Height), 0.f, Speed);
			M.Controls = FFlightControls();
			M.Controls.Throttle = M.ThrottleActual = Throttle;
		}
		void ClearSeat() { MaxLat = MaxLong = SlewLat = SlewLong = 0.f; }
		void Frame(float Dt)
		{
			M.Step(Dt);
			const FVector2D Was = Seat.Cues();
			Seat.Advance(Dt, M, !M.bCrashed && !M.IsWalker(), FVector(M.PosNed.X, M.PosNed.Y, -M.PosNed.Z) * 100.f);
			const FVector2D Now = Seat.Cues();
			MaxLat = FMath::Max(MaxLat, FMath::Abs(float(Now.X)));
			MaxLong = FMath::Max(MaxLong, FMath::Abs(float(Now.Y)));
			SlewLat = FMath::Max(SlewLat, FMath::Abs(float(Now.X - Was.X)) / Dt);
			SlewLong = FMath::Max(SlewLong, FMath::Abs(float(Now.Y - Was.Y)) / Dt);
			T += Dt;
			if (Log) (*Log)(Name, Fps, T, M, Now);
		}
		template <typename F> void For(float Seconds, F Per)
		{
			const int32 N = int32(Seconds * Fps + 0.5f);
			for (int32 i = 0; i < N; ++i) { Per(1.f / Fps); Frame(1.f / Fps); }
		}
		void For(float Seconds) { For(Seconds, [](float) {}); }
		float Ias() const { return M.IasMs / Kt; }
		float Vs() const { return -float(M.VelWorld().Z); }
		float Height() const { return -float(M.PosNed.Z); }
		float Roll() const { float R, P, H; M.GetEulerDeg(R, P, H); return R; }
		float Pitch() const { float R, P, H; M.GetEulerDeg(R, P, H); return P; }
		float Heading() const { float R, P, H; M.GetEulerDeg(R, P, H); return H > 180.f ? H - 360.f : H; }
		/** Cessna autopilot: holds a bank, and an airspeed (kt) with the nose or a climb rate (m/s). */
		void Hold(float Dt, bool bSpeed, float Target, float Bank = 0.f)
		{
			M.Controls.Aileron = FMath::Clamp(0.05f * (Bank - Roll()) - 0.3f * float(M.Omega.X), -1.f, 1.f);
			const float E = bSpeed ? Ias() - Target : (Target - Vs()) * 3.f;
			I = FMath::Clamp(I + E * 0.08f * Dt, -15.f, 40.f);
			const float Pe = FMath::Clamp(0.6f * E + I, -15.f, 40.f) - Pitch();
			Ie = FMath::Clamp(Ie + Pe * 0.02f * Dt, -1.f, 1.f);
			M.Controls.Elevator = FMath::Clamp(0.05f * Pe + Ie - float(M.Omega.Y), -1.f, 1.f);
		}
	};

	inline void Cessna(FReport Report, const FLog* Log = nullptr)
	{
		for (const float Fps : Rates)
		{
			{   // POH, sea level: rotates at 55 kt, ground roll 293 m, over 15 m after 497 m
				FRun R(TEXT("cessna_takeoff"), Fps, ECraft::Cessna, Log);
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.M.Controls.Throttle = 1.f;
				float Roll = 0.f, Vlo = 0.f, Over = 0.f;
				R.For(40.f, [&](float Dt)
				{
					if (R.M.bOnGround && Vlo == 0.f) R.M.Controls.Elevator = R.Ias() > 55.f ? 0.45f : 0.f;
					else
					{
						if (Vlo == 0.f) { Vlo = R.Ias(); Roll = float(R.M.PosNed.X); R.Ie = R.M.Controls.Elevator; R.I = R.Pitch(); }
						R.Hold(Dt, true, 62.f);
						if (Over == 0.f && R.Height() > 16.2f) Over = float(R.M.PosNed.X);
					}
				});
				Report(TEXT("Cessna take-off: ground roll (m)"), Fps, Roll, 230.f, 350.f);
				Report(TEXT("Cessna take-off: lift-off speed (kt)"), Fps, Vlo, 50.f, 64.f);
				Report(TEXT("Cessna take-off: over 15 m after (m)"), Fps, Over, 380.f, 620.f);
			}
			{   // 730 ft/min at 74 kt
				FRun R(TEXT("cessna_climb"), Fps, ECraft::Cessna, Log);
				R.Fly(300.f, 74.f * Kt, 1.f);
				R.For(40.f, [&](float Dt) { R.Hold(Dt, true, 74.f); });
				const float H0 = R.Height();
				R.For(30.f, [&](float Dt) { R.Hold(Dt, true, 74.f); });
				Report(TEXT("Cessna climb at 74 kt (ft/min)"), Fps, (R.Height() - H0) / 30.f * Fpm, 640.f, 850.f);
			}
			{   // 124 kt at 75 % power; full power 126 kt at sea level
				FRun R(TEXT("cessna_cruise"), Fps, ECraft::Cessna, Log);
				R.Fly(300.f, 110.f * Kt, 1.f);
				R.For(120.f, [&](float Dt) { R.Hold(Dt, false, 0.f); });
				Report(TEXT("Cessna level at full power (kt)"), Fps, R.Ias(), 118.f, 132.f);
				FRun Q(TEXT("cessna_cruise_75"), Fps, ECraft::Cessna, Log);
				Q.Fly(300.f, 100.f * Kt, 0.75f);
				Q.For(180.f, [&](float Dt) { Q.Hold(Dt, false, 0.f); });
				Report(TEXT("Cessna level at 75 % (kt)"), Fps, Q.Ias(), 120.f, 126.f);
			}
			for (const float Flaps : { 0.f, 1.f })
			{   // POH: 48 KIAS clean, 40 KIAS full flaps (calibrated 53 / 48)
				FRun R(Flaps > 0.f ? TEXT("cessna_stall_flaps") : TEXT("cessna_stall"), Fps, ECraft::Cessna, Log);
				R.Fly(1500.f, 70.f * Kt, 0.f);
				R.M.FlapsActual = R.M.Controls.Flaps = Flaps;
				float Vstall = 0.f, H0 = 0.f, MaxBank = 0.f;
				R.For(60.f, [&](float Dt)
				{
					if (Vstall > 0.f) return;
					R.Hold(Dt, false, 0.f);
					if (R.M.bStalled) { Vstall = R.Ias(); H0 = R.Height(); }
				});
				Report(Flaps > 0.f ? TEXT("Cessna stall, full flaps (kt)") : TEXT("Cessna stall, clean (kt)"), Fps, Vstall, Flaps > 0.f ? 38.f : 45.f, Flaps > 0.f ? 49.f : 54.f);
				// recovery: from the stall itself, stick forward and power
				FRun Q(Flaps > 0.f ? TEXT("cessna_recovery_flaps") : TEXT("cessna_recovery"), Fps, ECraft::Cessna, Log);
				Q.Fly(1500.f, 70.f * Kt, 0.f);
				Q.M.FlapsActual = Q.M.Controls.Flaps = Flaps;
				float Since = -1.f, Low = 1e9f, Free = -1.f;
				Q.For(60.f, [&](float Dt)
				{
					if (Since < 0.f)
					{
						Q.Hold(Dt, false, 0.f);
						if (Q.M.bStalled) { Since = 0.f; H0 = Q.Height(); }
						return;
					}
					Since += Dt;
					MaxBank = FMath::Max(MaxBank, FMath::Abs(Q.Roll()));
					Q.M.Controls.Throttle = 1.f;
					Q.M.Controls.Aileron = FMath::Clamp(-0.03f * Q.Roll(), -1.f, 1.f);
					Q.M.Controls.Elevator = Q.Ias() < 60.f ? -0.35f : FMath::Clamp(0.03f * (5.f - Q.Pitch()) - float(Q.M.Omega.Y), -0.4f, 0.4f);
					if (Free < 0.f && !Q.M.bStalled) Free = Since;
					Low = FMath::Min(Low, Q.Height());
				});
				Report(Flaps > 0.f ? TEXT("Cessna stall with flaps: height lost until it flies again (m)") : TEXT("Cessna stall: height lost until it flies again (m)"), Fps, H0 - Low, 5.f, 110.f);
				Report(TEXT("Cessna stall recovery: largest bank (deg)"), Fps, MaxBank, 0.f, 60.f);
			}
			{   // less sink close to the ground at the same speed
				float Sink[2];
				for (int32 k = 0; k < 2; ++k)
				{
					FRun R(k ? TEXT("cessna_glide_low") : TEXT("cessna_glide_high"), Fps, ECraft::Cessna, Log);
					const float Under = k ? 1.4f : 300.f;      // wheels just above the ground
					// the ground moves along below it, so that the height stays the same
					R.M.GroundQuery = [&R, Under](const FVector&) { FGroundSample S; S.GroundDown = float(R.M.PosNed.Z) + Under; return S; };
					R.Fly(600.f, 65.f * Kt, 0.f);
					R.For(40.f, [&](float Dt) { R.Hold(Dt, true, 65.f); });
					const float H0 = R.Height();
					R.For(20.f, [&](float Dt) { R.Hold(Dt, true, 65.f); });
					Sink[k] = (H0 - R.Height()) / 20.f;
				}
				Report(TEXT("Cessna glide at 65 kt: ratio"), Fps, 65.f * Kt / FMath::Max(Sink[0], 0.1f), 7.5f, 10.5f);
				Report(TEXT("Cessna just above ground: sink, % of the glide higher up"), Fps, Sink[1] / Sink[0] * 100.f, 70.f, 97.f);
			}
			{   // demonstrated crosswind 15 kt
				FRun R(TEXT("cessna_crosswind"), Fps, ECraft::Cessna, Log, 15.f * Kt);
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.M.Controls.Throttle = 1.f;
				float Off = 0.f, Bank = 0.f;
				R.For(25.f, [&](float)
				{
					if (!R.M.bOnGround) return;
					R.M.Controls.Rudder = FMath::Clamp(-0.12f * R.Heading() - 0.05f * float(R.M.PosNed.Y) - 1.5f * float(R.M.Omega.Z), -1.f, 1.f);
					R.M.Controls.Elevator = R.Ias() > 58.f ? 0.45f : 0.f;
					Off = FMath::Max(Off, FMath::Abs(float(R.M.PosNed.Y)));
					Bank = FMath::Max(Bank, FMath::Abs(R.Roll()));
				});
				Report(TEXT("Cessna take-off in 15 kt crosswind: beside the line (m)"), Fps, Off, 0.f, 6.f);
				Report(TEXT("Cessna take-off in 15 kt crosswind: bank on the ground (deg)"), Fps, Bank, 0.f, 7.f);
			}
			for (const float Sink : { 1.0f, 2.5f })
			{   // no flare: straight onto the wheels
				FRun R(Sink > 2.f ? TEXT("cessna_landing_hard") : TEXT("cessna_landing"), Fps, ECraft::Cessna, Log);
				R.Fly(12.f, 62.f * Kt, 0.2f);
				R.M.FlapsActual = R.M.Controls.Flaps = 1.f;
				float Bounce = 0.f, Gmax = 0.f, Touch = -1.f, Stop = -1.f;
				R.For(60.f, [&](float Dt)
				{
					if (Touch < 0.f)
					{
						R.Hold(Dt, false, -Sink);
						if (R.M.bOnGround) Touch = R.T;
						return;
					}
					R.M.Controls.Throttle = 0.f;
					R.M.Controls.Elevator = 0.1f;
					R.M.Controls.Aileron = FMath::Clamp(-0.05f * R.Roll(), -1.f, 1.f);
					R.M.Controls.Brake = R.T - Touch > 3.f ? 0.6f : 0.f;
					if (R.T - Touch < 6.f) { Bounce = FMath::Max(Bounce, R.Height() - 1.2f); Gmax = FMath::Max(Gmax, -float(R.M.SpecificForceAvg.Z)); }
					if (Stop < 0.f && R.M.VelBody.X < 1.f) Stop = R.T - Touch;
				});
				Report(Sink > 2.f ? TEXT("Cessna landing at 2.5 m/s: bounces (m)") : TEXT("Cessna landing at 1 m/s: bounces (m)"), Fps, Bounce, 0.f, Sink > 2.f ? 1.6f : 0.7f);
				Report(TEXT("Cessna landing: load (g)"), Fps, Gmax, 1.f, 4.f);
				Report(TEXT("Cessna landing: stands after (s)"), Fps, Stop, 6.f, 40.f);
				Report(TEXT("Cessna landing: damage (parts)"), Fps, float(R.M.Damage.Changes), 0.f, 0.f);
			}
			{   // 30 deg bank at 90 kt: 7.0 deg/s
				FRun R(TEXT("cessna_turn"), Fps, ECraft::Cessna, Log);
				R.Fly(600.f, 90.f * Kt, 0.75f);
				R.For(15.f, [&](float Dt) { R.Hold(Dt, false, 0.f, 30.f); });
				float Turned = 0.f, Was = R.Heading();
				const float H0 = R.Height(), Vm = R.M.AirspeedMs;
				R.For(20.f, [&](float Dt)
				{
					R.Hold(Dt, false, 0.f, 30.f);
					float D = R.Heading() - Was; if (D < -180.f) D += 360.f; if (D > 180.f) D -= 360.f;
					Turned += D; Was = R.Heading();
				});
				const float Theory = FMath::RadiansToDegrees(9.81f * 0.5774f / (0.5f * (Vm + R.M.AirspeedMs)));
				Report(TEXT("Cessna 30 deg bank: turn rate, % of the exact one"), Fps, Turned / 20.f / Theory * 100.f, 90.f, 110.f);
				Report(TEXT("Cessna 30 deg bank: height change in 20 s (m)"), Fps, R.Height() - H0, -15.f, 15.f);
			}
			{   // hands off after a push of the stick: the slow swing up and down dies away
				FRun R(TEXT("cessna_trim"), Fps, ECraft::Cessna, Log);
				R.Fly(900.f, 95.f * Kt, 0.7f);
				R.For(200.f);
				float Lo = 1e9f, Hi = -1e9f;
				R.For(60.f, [&](float) { Lo = FMath::Min(Lo, R.Ias()); Hi = FMath::Max(Hi, R.Ias()); });
				Report(TEXT("Cessna hands off after 200 s: speed still swings by (kt)"), Fps, Hi - Lo, 0.f, 12.f);
				Report(TEXT("Cessna hands off: bank (deg)"), Fps, FMath::Abs(R.Roll()), 0.f, 20.f);
			}
		}
	}

	inline void Jet(FReport Report, const FLog* Log = nullptr)
	{
		for (const float Fps : Rates)
		{
			{   // public: take-off run 300..700 m, brakes off to lift-off under 8 s with afterburner
				FRun R(TEXT("jet_takeoff"), Fps, ECraft::Jet, Log);
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.M.Controls.Throttle = 1.f;
				float Run = 0.f, When = 0.f;
				R.For(20.f, [&](float)
				{
					if (When == 0.f && !R.M.bOnGround) { Run = float(R.M.PosNed.X); When = R.T; }
					R.M.Controls.Elevator = R.M.IasMs > 66.f && When == 0.f ? 0.6f : 0.f;
				});
				Report(TEXT("Eurofighter take-off: run (m)"), Fps, Run, 200.f, 700.f);
				Report(TEXT("Eurofighter take-off: time (s)"), Fps, When, 5.f, 12.f);
			}
			{   // 200 kt to Mach 1 low: about 30 s
				FRun R(TEXT("jet_accelerate"), Fps, ECraft::Jet, Log);
				R.Fly(500.f, 103.f, 1.f); R.M.bGearDown = false; R.M.GearActual = 0.f;
				float When = 0.f;
				R.For(90.f, [&](float) { if (When == 0.f && R.M.Mach > 0.95f) When = R.T; });
				Report(TEXT("Eurofighter 200 kt to Mach 0.95 at 500 m (s)"), Fps, When, 12.f, 40.f);
				Report(TEXT("Eurofighter top speed low (Mach)"), Fps, R.M.Mach, 1.0f, 1.3f);
			}
			{   // sustained about 20 deg/s, instantaneous up to 30 low
				FRun R(TEXT("jet_turn"), Fps, ECraft::Jet, Log);
				R.Fly(1000.f, 200.f, 1.f); R.M.bGearDown = false; R.M.GearActual = 0.f;
				float Sum = 0.f, Best = 0.f, Gmax = 0.f; FVector Was = R.M.VelWorld();
				R.For(30.f, [&](float Dt)
				{
					// bank for a level turn at the load factor there is
					const float Want = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(1.f / FMath::Max(R.M.LoadFactor, 1.02f), 0.05f, 1.f))) + FMath::Clamp(R.Vs() * 0.5f, -15.f, 15.f);
					R.M.Controls.Aileron = FMath::Clamp((Want - R.Roll()) * 0.03f, -1.f, 1.f);
					R.M.Controls.Elevator = R.Roll() > 40.f ? 1.f : 0.3f;
					const FVector V = R.M.VelWorld();
					const float Rate = FMath::RadiansToDegrees(float(FVector::CrossProduct(V, Was).Size() / FMath::Max(V.Size() * Was.Size(), 1.0))) / Dt;
					Was = V;
					Gmax = FMath::Max(Gmax, R.M.LoadFactor);
					if (R.T > 1.5f) Best = FMath::Max(Best, Rate);
					if (R.T > 20.f) Sum += Rate * Dt;
				});
				Report(TEXT("Eurofighter sustained turn (deg/s)"), Fps, Sum / 10.f, 12.f, 26.f);
				Report(TEXT("Eurofighter best turn (deg/s)"), Fps, Best, 18.f, 34.f);
				Report(TEXT("Eurofighter most g"), Fps, Gmax, 7.8f, 9.4f);
			}
			{   // approach 130..150 kt at 12..15 deg angle of attack
				FRun R(TEXT("jet_approach"), Fps, ECraft::Jet, Log);
				R.Fly(400.f, 72.f, 0.45f); R.M.bGearDown = true; R.M.GearActual = 1.f;
				float A = 0.f; int32 N = 0;
				R.For(40.f, [&](float)
				{
					R.M.Controls.Elevator = FMath::Clamp((-3.8f - R.Vs()) * 0.05f, -0.4f, 0.4f);
					R.M.Controls.Throttle = FMath::Clamp(0.42f + (72.f - R.M.IasMs) * 0.05f, 0.f, 0.8f);
					if (R.T > 20.f) { A += R.M.AlphaDeg; ++N; }
				});
				Report(TEXT("Eurofighter approach at 140 kt: angle of attack (deg)"), Fps, A / FMath::Max(N, 1), 9.f, 16.f);
			}
			{   // into a wall of ground, a cliff 30 m wide: never through it
				FRun R(TEXT("jet_cliff"), Fps, ECraft::Jet, Log);
				R.M.GroundQuery = [](const FVector& P) { FGroundSample S; S.GroundDown = P.X > 1000.0 && P.X < 1030.0 ? -400.f : 0.f; return S; };
				R.Fly(200.f, 330.f, 1.f);
				R.For(5.f);
				Report(TEXT("Eurofighter against a cliff at Mach 1: stopped at (m)"), Fps, float(R.M.PosNed.X), 985.f, 1002.f);
			}
			{   // rolls under the eaves of a hangar: the roof above the wing is not ground
				FRun R(TEXT("jet_eaves"), Fps, ECraft::Jet, Log);
				R.M.GroundQuery = [](const FVector& P) { FGroundSample S; S.bRunway = true; if (P.X > 20.0 && P.X < 40.0 && P.Y > 3.0) { S.GroundDown = -4.f; S.bSolid = true; S.bRunway = false; } return S; };
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.For(25.f, [&](float) { R.M.Controls.Throttle = R.M.VelBody.X < 6.f ? 0.4f : 0.f; });
				Report(TEXT("Eurofighter rolls under the eaves of a hangar and on (m)"), Fps, R.M.bCrashed ? -1.f : float(R.M.PosNed.X), 60.f, 400.f);
			}
			for (const float Half : { 0.25f, 6.f })
			{   // a palm trunk or a house in the way, asked for like FFlightObstacles does
				int32 Through = 0;
				for (int32 k = 0; k < 24; ++k)
				{
					FRun R(TEXT("jet_obstacle"), Fps, ECraft::Jet, nullptr);
					const FVector Trunk(400.0 + k * 0.17, (k % 7 - 3) * 1.4, 0.0);
					R.M.bObstaclesNear = true;
					R.M.ObstacleQuery = [=](const FVector& A, const FVector& B, const FVector& V, float Radius, FObstacleHit& Hit)
					{
						// upright post: nearest point of the part to it, seen from above
						const double Dx = B.X - A.X, Dy = B.Y - A.Y;
						const double U = FMath::Clamp(float(((Trunk.X - A.X) * Dx + (Trunk.Y - A.Y) * Dy) / (Dx * Dx + Dy * Dy + 1e-9)), 0.f, 1.f);
						const double Ex = A.X + Dx * U - Trunk.X, Ey = A.Y + Dy * U - Trunk.Y;
						if (Ex * Ex + Ey * Ey > (Half + Radius) * (Half + Radius)) return false;
						Hit.Point = Trunk; Hit.Normal = FVector(-1, 0, 0); Hit.MaxImpulse = Half < 1.f ? 20600.f : 1e9f; Hit.Id = 1;
						return true;
					};
					R.Fly(200.f, 340.f, 1.f);
					R.For(3.f);
					Through += R.M.bCrashed ? 0 : 1;
				}
				Report(Half < 1.f ? TEXT("Eurofighter at 340 m/s flies through a palm trunk (of 24)") : TEXT("Eurofighter at 340 m/s flies through a house (of 24)"), Fps, float(Through), 0.f, 0.f);
			}
		}
	}

	/** Jeep, model plane and person: the same drive at every frame rate, and nothing trembles. */
	inline void Others(FReport Report, const FLog* Log = nullptr)
	{
		float First[3] = {};
		for (const float Fps : Rates)
		{
			{   // suspension: a comfortable off-roader bounces at 1.2..2.2 Hz and settles after one swing
				FRun R(TEXT("jeep_suspension"), Fps, ECraft::Jeep, Log);
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.For(3.f);
				const float Rest = R.Height();
				float Tremble = 0.f;
				R.For(3.f, [&](float) { Tremble = FMath::Max(Tremble, float(R.M.VelBody.Size())); });
				Report(TEXT("Jeep stands: trembles with (mm/s)"), Fps, Tremble * 1000.f, 0.f, 1.f);
				R.M.PosNed.Z += 0.06;             // pressed down by 6 cm and let go
				float Up = 0.f, Down = 0.f, Tup = 0.f; const float T0 = R.T;
				R.For(2.f, [&](float) { const float D = R.Height() - Rest; if (D > Up) { Up = D; Tup = R.T - T0; } if (Tup > 0.f && R.T - T0 > Tup) Down = FMath::Min(Down, D); });
				Report(TEXT("Jeep pressed down 6 cm: swings above rest by (cm)"), Fps, Up * 100.f, 0.05f, 2.5f);
				Report(TEXT("Jeep pressed down 6 cm: highest after (s)"), Fps, Tup, 0.2f, 0.7f);
			}
			{
				FRun R(TEXT("jeep_drive"), Fps, ECraft::Jeep, Log);
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.For(3.f, [&](float) { R.M.Controls.Throttle = 0.8f; });
				R.For(4.f, [&](float) { R.M.Controls.Throttle = 0.3f; R.M.Controls.Aileron = 0.25f; });
				const float D = float(FVector(R.M.PosNed.X, R.M.PosNed.Y, 0).Size());
				if (Fps == Rates[0]) First[0] = D;
				Report(TEXT("Jeep: same drive as at 30 fps, difference (m)"), Fps, FMath::Abs(D - First[0]), 0.f, 1.5f);
			}
			{   // sideways on a 25 deg slope and nose up on it: stands
				for (int32 k = 0; k < 2; ++k)
				{
					FRun R(TEXT("jeep_slope"), Fps, ECraft::Jeep, Log);
					R.M.GroundQuery = [k](const FVector& P) { FGroundSample S; const double Along = k ? P.Y : P.X; S.GroundDown = float(-Along * 0.4663); S.Normal = FVector(k ? 0 : -0.4226, k ? -0.4226 : 0, -0.9063); return S; };
					R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
					R.M.Controls.Brake = 1.f;
					R.For(2.f);
					const FVector P0 = R.M.PosNed;
					R.For(10.f);
					Report(k ? TEXT("Jeep braked sideways on 25 deg: creeps (cm)") : TEXT("Jeep braked uphill on 25 deg: creeps (cm)"), Fps, float((R.M.PosNed - P0).Size()) * 100.f, 0.f, 5.f);
				}
			}
			{
				FRun R(TEXT("toy_circle"), Fps, ECraft::Toy, Log);
				R.Fly(30.f, 7.f, 0.6f);
				R.For(6.f, [&](float) { R.M.Controls.Aileron = R.T < 1.f ? 0.5f : 0.f; });
				const float D = float(FVector(R.M.PosNed.X, R.M.PosNed.Y, 0).Size());
				if (Fps == Rates[0]) First[1] = D;
				Report(TEXT("Model plane: same flight as at 30 fps, difference (m)"), Fps, FMath::Abs(D - First[1]), 0.f, 1.5f);
			}
			{
				FRun R(TEXT("walk"), Fps, ECraft::Walker, Log);
				R.M.GroundQuery = [](const FVector& P) { FGroundSample S; S.GroundDown = float(-5.0 - P.X * 0.25); return S; };
				R.M.ResetOnRunway(FVector(0, 0, -5), 0.f);
				R.M.Walk.Forward = 1.f;
				R.For(5.f);
				const float D = float(R.M.PosNed.X);
				if (Fps == Rates[0]) First[2] = D;
				Report(TEXT("Person uphill: same way as at 30 fps, difference (m)"), Fps, FMath::Abs(D - First[2]), 0.f, 0.1f);
			}
		}
	}

	/** The picture: how evenly the vehicle moves from frame to frame when the frames are not equally long. */
	inline void Judder(FReport Report)
	{
		struct FCraft { ECraft C; const TCHAR* What; float Speed; };
		const FCraft All[] = { { ECraft::Cessna, TEXT("Cessna: speed on the screen is wrong by (%)"), 55.f }, { ECraft::Jet, TEXT("Eurofighter: speed on the screen is wrong by (%)"), 200.f },
			{ ECraft::Jeep, TEXT("Jeep: speed on the screen is wrong by (%)"), 15.f }, { ECraft::Toy, TEXT("Model plane: speed on the screen is wrong by (%)"), 8.f } };
		for (const FCraft& C : All)
		{
			for (const float Fps : Rates)
			{
				FRun R(TEXT("judder"), Fps, C.C, nullptr);
				if (C.C == ECraft::Jeep) { R.M.ResetOnRunway(FVector(0, 0, 0), 0.f); R.M.VelBody = FVector(C.Speed, 0, 0); }
				else R.Fly(500.f, C.Speed, 0.5f);
				FRandomStream Rng(5);
				float Worst = 0.f;
				for (int32 i = 0; i < int32(3.f * Fps); ++i)
				{
					const float Dt = (1.f + Rng.FRandRange(-0.1f, 0.1f)) / Fps;      // +-10 % like a real game
					const FVector P = R.M.PosNed;
					R.M.Step(Dt);
					const float Shown = float((R.M.PosNed - P).Size()) / Dt, Real = float(R.M.VelBody.Size());
					Worst = FMath::Max(Worst, FMath::Abs(Shown / FMath::Max(Real, 0.1f) - 1.f) * 100.f);
				}
				Report(C.What, Fps, Worst, 0.f, 2.f);
			}
		}
	}

	/** Every change-over a player can cause. The seat may move fast, but never jump: limits in cue units per second. */
	inline void Seat(FReport Report, const FLog* Log = nullptr)
	{
		constexpr float LatPerS = FSeatMotion::SafeRateLat * 1.01f, LongPerS = FSeatMotion::SafeRateLong * 1.01f;
		for (const float Fps : Rates)
		{
			auto Judge = [&](const TCHAR* Lat, const TCHAR* Long, const FRun& R)
			{
				Report(Lat, Fps, R.SlewLat, 0.f, LatPerS);
				Report(Long, Fps, R.SlewLong, 0.f, LongPerS);
			};
			{
				FRun R(TEXT("seat_start"), Fps, ECraft::Cessna, Log);
				R.Seat.StartFromNeutral();
				R.Fly(300.f, 55.f, 0.7f);
				R.M.Attitude = R.M.Attitude * FQuat(FVector(1, 0, 0), 0.8f);
				R.For(0.1f);
				Judge(TEXT("seat, start in a bank: side per s"), TEXT("seat, start in a bank: front per s"), R);
				R.For(2.f);
				// Esc menu and back
				R.Seat.StartFromNeutral();          // the seat went to the middle by itself meanwhile
				R.For(1.f / Fps);
				R.ClearSeat();
				R.For(1.f);
				Report(TEXT("seat, Esc pressed twice quickly: front per s"), Fps, [&] { R.ClearSeat(); R.Seat.FadeAgain(); R.For(1.f); return R.SlewLong; }(), 0.f, LongPerS);
				Report(TEXT("seat, back from the menu: front per s"), Fps, R.SlewLong, 0.f, LongPerS);
			}
			{   // reset to the start, 20 m beside where it stands: nearer than a teleport counts
				FRun R(TEXT("seat_reset_near"), Fps, ECraft::Cessna, Log);
				R.Fly(30.f, 45.f, 0.3f);
				R.For(2.f, [&](float) { R.M.Controls.Elevator = -0.5f; R.M.Controls.Aileron = 0.5f; });
				R.ClearSeat();
				R.M.ResetOnRunway(FVector(R.M.PosNed.X + 20, R.M.PosNed.Y, 0), 0.f);
				R.For(1.5f);
				Judge(TEXT("seat, reset 20 m away: side per s"), TEXT("seat, reset 20 m away: front per s"), R);
			}
			{   // the wildest manoeuvre and then the reset far away
				FRun R(TEXT("seat_reset_far"), Fps, ECraft::Cessna, Log);
				R.Fly(900.f, 60.f, 1.f);
				R.For(3.f, [&](float) { R.M.Controls.Elevator = 1.f; R.M.Controls.Aileron = 1.f; });
				R.ClearSeat();
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.For(1.5f);
				Judge(TEXT("seat, reset far away: side per s"), TEXT("seat, reset far away: front per s"), R);
			}
			for (const ECraft To : { ECraft::Jet, ECraft::Toy, ECraft::Jeep, ECraft::Walker, ECraft::Cessna })
			{
				for (const ECraft From : { ECraft::Cessna, ECraft::Jet, ECraft::Jeep, ECraft::Toy })
				{
					if (From == To) continue;
					FRun R(TEXT("seat_change"), Fps, From, Log);
					if (From == ECraft::Jeep) { R.M.ResetOnRunway(FVector(0, 0, 0), 0.f); R.M.Controls.Throttle = 1.f; R.For(2.f); }
					else { R.Fly(500.f, From == ECraft::Jet ? 200.f : From == ECraft::Toy ? 8.f : 55.f, 0.8f); R.For(2.f, [&](float) { R.M.Controls.Aileron = 0.6f; R.M.Controls.Elevator = 0.4f; }); }
					R.ClearSeat();
					R.Select(To);
					R.M.Controls = FFlightControls();
					R.M.ResetOnRunway(FVector(R.M.PosNed.X + 10, R.M.PosNed.Y, 0), 0.f);
					R.For(1.5f);
					Judge(TEXT("seat, other vehicle 10 m away: side per s"), TEXT("seat, other vehicle 10 m away: front per s"), R);
				}
			}
			for (const float Sink : { 1.5f, 3.5f, 9.f })
			{
				FRun R(Sink > 5.f ? TEXT("seat_crash") : TEXT("seat_touchdown"), Fps, ECraft::Cessna, Log);
				R.Fly(4.f, 32.f, 0.f);
				R.M.VelBody = FVector(32, 0, Sink);
				R.For(3.f);
				Judge(TEXT("seat, touchdown at 1.5 / 3.5 / 9 m/s: side per s"), TEXT("seat, touchdown at 1.5 / 3.5 / 9 m/s: front per s"), R);
			}
			{   // the jeep lands after a jump and drives into a wall
				FRun R(TEXT("seat_jeep"), Fps, ECraft::Jeep, Log);
				R.M.ResetOnRunway(FVector(0, 0, 0), 0.f);
				R.M.PosNed.Z -= 2.0; R.M.VelBody = FVector(15, 0, 0);
				R.For(2.f);
				Judge(TEXT("seat, jeep lands: side per s"), TEXT("seat, jeep lands: front per s"), R);
			}
			{   // uneven frames, among them long ones: the seat follows the same way
				FRun R(TEXT("seat_uneven"), Fps, ECraft::Cessna, Log, 4.f, 1.2f);
				R.Fly(300.f, 55.f, 0.7f);
				R.For(2.f);
				R.ClearSeat();
				FRandomStream Rng(11);
				for (int32 i = 0; i < int32(20.f * Fps); ++i)
				{
					R.M.Controls.Aileron = FMath::Sin(R.T * 1.3f) * 0.5f;
					R.M.Controls.Elevator = FMath::Sin(R.T * 0.9f) * 0.15f;
					R.Frame(i % 97 == 0 ? 0.12f : (1.f + Rng.FRandRange(-0.3f, 0.3f)) / Fps);
				}
				Judge(TEXT("seat, flight with uneven frames: side per s"), TEXT("seat, flight with uneven frames: front per s"), R);
			}
		}
	}

	inline void All(FReport Report, const FLog* Log = nullptr)
	{
		Cessna(Report, Log);
		Jet(Report, Log);
		Others(Report, Log);
		Judder(Report);
		Seat(Report, Log);
	}
}

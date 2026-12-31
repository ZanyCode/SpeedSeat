#pragma once

#include "PlayerModel.h"

/** What a person on foot must be able to do. Engine-free: runs as SpeedSeat.Walk.* and in Tools/walk_desk. */
namespace WalkScenarios
{
	typedef TFunction<float(float N, float E)> FHeight;      // m above the sea

	inline void Prepare(FPlayerModel& M, FHeight Height, float HeadingDeg = 0.f)
	{
		M.SetCraft(ECraft::Walker);
		M.GroundQuery = [Height](const FVector& P)
		{
			FGroundSample G;
			const float H = Height(float(P.X), float(P.Y));
			G.GroundDown = -H;
			G.bWater = H < 0.f;
			return G;
		};
		M.ResetOnRunway(FVector(0, 0, -Height(0.f, 0.f)), HeadingDeg);
	}

	inline float Feet(const FPlayerModel& M) { return -(float(M.PosNed.Z) + FWalkModel::BodyCentre); }
	inline float Level(const FPlayerModel& M) { const FVector V = M.VelWorld(); return FMath::Sqrt(float(V.X * V.X + V.Y * V.Y)); }

	inline void Run(FPlayerModel& M, float Seconds, float Fps = 60.f)
	{
		const int32 N = int32(Seconds * Fps + 0.5f);
		for (int32 i = 0; i < N; ++i) M.Step(1.f / Fps);
	}

	inline void All(TFunction<void(const TCHAR* What, bool bOk, float Value)> Check)
	{
		auto Flat = [](float, float) { return 5.f; };
		{
			FPlayerModel M; Prepare(M, Flat);
			Run(M, 1.f);
			Check(TEXT("stands still"), M.PosNed.X == 0.0 && FMath::Abs(Feet(M) - 5.f) < 1e-3f, Feet(M));
			M.Walk.Forward = 1.f; Run(M, 1.f);
			Check(TEXT("walks"), FMath::Abs(Level(M) - FWalkModel::WalkSpeed) < 0.02f, Level(M));
			M.Walk.bRun = true; Run(M, 1.f);
			Check(TEXT("runs"), FMath::Abs(Level(M) - FWalkModel::RunSpeed) < 0.02f, Level(M));
			M.Walk.Right = 1.f; Run(M, 1.f);
			Check(TEXT("diagonal is not faster"), Level(M) < FWalkModel::RunSpeed + 0.02f, Level(M));
			Check(TEXT("makes steps"), M.StepCount > 5, float(M.StepCount));
			M.Walk.Forward = M.Walk.Right = 0.f; Run(M, 0.5f);
			Check(TEXT("stops"), Level(M) < 0.01f, Level(M));
			Check(TEXT("the seat stays level"), (M.SpecificForceAvg - FVector(0, 0, -1)).Size() < 1e-6, 0.f);
		}
		{
			FPlayerModel M; Prepare(M, Flat, 90.f);
			M.Walk.Forward = 1.f; Run(M, 2.f);
			Check(TEXT("heading 90 goes east"), M.PosNed.Y > 3.5 && FMath::Abs(float(M.PosNed.X)) < 0.01f, float(M.PosNed.Y));
			M.Walk.Forward = 0.f; M.Walk.Right = 1.f; Run(M, 2.f);
			Check(TEXT("right of east is south"), M.PosNed.X < -2.5, float(M.PosNed.X));
		}
		for (const float Fps : { 24.f, 60.f, 144.f })
		{
			FPlayerModel M; Prepare(M, Flat);
			M.Jump();
			float High = 0.f, Air = 0.f;
			for (int32 i = 0; i < int32(Fps * 2.f); ++i) { M.Step(1.f / Fps); High = FMath::Max(High, Feet(M) - 5.f); if (!M.bOnGround) Air += 1.f / Fps; }
			Check(TEXT("jumps about 1.1 m"), High > 0.95f && High < 1.15f, High);
			Check(TEXT("lands once"), M.TouchdownCount == 1 && Air > 0.8f && Air < 1.05f && FMath::Abs(Feet(M) - 5.f) < 1e-3f, Air);
		}
		{
			FPlayerModel M; Prepare(M, [](float N, float) { return N < 3.f ? 5.f : N < 5.f ? 5.35f : 5.f; });
			M.Walk.Forward = 1.f; Run(M, 1.8f);
			Check(TEXT("climbs a step"), FMath::Abs(Feet(M) - 5.35f) < 1e-3f, Feet(M));
			Run(M, 1.5f);
			Check(TEXT("and down again"), FMath::Abs(Feet(M) - 5.f) < 1e-3f && M.PosNed.X > 5.0, Feet(M));
		}
		{
			FPlayerModel M; Prepare(M, [](float N, float) { return 5.f + FMath::Max(N - 2.f, 0.f) * 0.58f; });
			M.Walk.Forward = 1.f; Run(M, 6.f);
			Check(TEXT("walks up 30 degrees, slower"), Feet(M) > 8.f && Level(M) < 1.7f && Level(M) > 1.2f, Level(M));
			const double Before = M.PosNed.X;
			M.Walk.Forward = 0.f; Run(M, 0.5f);
			const double Rest = M.PosNed.X; Run(M, 3.f);
			Check(TEXT("stands on it"), FMath::Abs(M.PosNed.X - Rest) < 0.01 && Before > 0.0, float(M.PosNed.X - Rest));
		}
		{
			FPlayerModel M; Prepare(M, [](float N, float) { return 5.f + FMath::Max(N - 2.f, 0.f) * 1.8f; });
			M.Walk.Forward = 1.f; M.Walk.bRun = true;
			float High = 0.f;
			for (int32 i = 0; i < 600; ++i) { M.Step(1.f / 60.f); High = FMath::Max(High, Feet(M)); }
			Check(TEXT("cannot run up 60 degrees"), High < 7.5f, High);
		}
		{
			FPlayerModel M; Prepare(M, [](float N, float) { return N < 3.f ? 5.f : 5.9f; });
			M.Walk.Forward = 1.f; Run(M, 3.f);
			Check(TEXT("a high bank stops it"), Feet(M) == 5.f && M.PosNed.X < 3.01, Feet(M));
			M.Jump(); Run(M, 1.5f);
			Check(TEXT("jumps onto it"), FMath::Abs(Feet(M) - 5.9f) < 1e-3f, Feet(M));
		}
		{
			FPlayerModel M; Prepare(M, [](float N, float) { return N < 3.f ? 5.f : 0.5f; });
			M.Walk.Forward = 1.f; Run(M, 1.3f);
			Check(TEXT("does not slide off an edge by itself"), Feet(M) == 5.f, Feet(M));
			Run(M, 2.5f);
			Check(TEXT("falls down and is fine"), FMath::Abs(Feet(M) - 0.5f) < 1e-3f && M.LastTouchdownSink > 8.f && !M.bCrashed, M.LastTouchdownSink);
		}
		{
			FPlayerModel M; Prepare(M, [](float N, float) { return 0.5f - 0.1f * N; });
			M.Walk.Forward = 1.f; Run(M, 5.f);
			const float Wade = Level(M);
			Check(TEXT("wades slower"), M.WaterDepth > 0.2f && !M.bSwimming && Wade < 2.f, Wade);
			Run(M, 40.f);
			Check(TEXT("swims"), M.bSwimming && FMath::Abs(M.WaterDepth - 1.4f) < 0.05f && FMath::Abs(Level(M) - 1.5f) < 0.05f, M.WaterDepth);
			Check(TEXT("eyes above the water"), Feet(M) + FWalkModel::BodyCentre + M.EyeUp() > 0.2f, Feet(M) + FWalkModel::BodyCentre + M.EyeUp());
			M.Walk.HeadingDeg = 180.f; Run(M, 70.f);
			Check(TEXT("comes out again"), !M.bSwimming && M.WaterDepth <= 0.f && Feet(M) > 0.5f, Feet(M));
		}
		{
			// a trunk of 30 cm radius, 4 m ahead and 10 cm to the side
			FPlayerModel M; Prepare(M, Flat);
			M.bObstaclesNear = true;
			float Nearest = 9.f;
			M.BallQuery = [&Nearest](const FVector& P, const FVector&, float R, FObstacleHit& Hit)
			{
				const FVector D(P.X - 4.0, P.Y - 0.1, 0);
				const float L = float(D.Size());
				Nearest = FMath::Min(Nearest, L);
				if (L >= 0.3f + R) return false;
				Hit.Normal = D / L;
				Hit.Depth = 0.3f + R - L;
				return true;
			};
			M.Walk.Forward = 1.f; M.Walk.bRun = true; Run(M, 3.f);
			Check(TEXT("does not enter a trunk"), Nearest > 0.45f, Nearest);
			Check(TEXT("slips past it"), M.PosNed.X > 6.0, float(M.PosNed.X));
		}
		{
			// throws the model plane, twice: the second one must not remember where the first one flew
			FPlayerModel M; Prepare(M, Flat);
			for (const float North : { 0.f, 500.f })
			{
				M.ThrowToy(FVector(North, 0, -6.5), 90.f);
				float Lowest = 99.f;
				for (int32 i = 0; i < 180; ++i) { M.Step(1.f / 60.f); Lowest = FMath::Min(Lowest, -float(M.PosNed.Z) - 5.f); }
				Check(TEXT("thrown model plane stays in the air"), M.IsToy() && !M.bOnGround && Lowest > 0.8f, Lowest);
				Check(TEXT("flies where the person looks"), M.PosNed.Y > 12.0 && FMath::Abs(float(M.PosNed.X) - North) < 3.f, float(M.PosNed.Y));
				FVector Place; float Heading;
				M.ThrowToy(FVector(North + 200.f, 0, -6.5), 0.f);
				Check(TEXT("forgets the last flight"), !M.TakeLastGoodPlace(Place, Heading), 0.f);
			}
			M.SetCraft(ECraft::Walker); M.ResetOnRunway(FVector(30, 40, -5), 0.f); Run(M, 1.f);
			Check(TEXT("goes on where it landed"), FMath::Abs(Feet(M) - 5.f) < 1e-3f && M.PosNed.X == 30.0 && Level(M) < 0.01f, Feet(M));
		}
		{
			FPlayerModel M; Prepare(M, Flat);
			M.Mud = 1.f; M.Walk.Forward = 1.f; Run(M, 1.f);
			Check(TEXT("swamp is slow"), Level(M) < 1.2f && Level(M) > 1.f, Level(M));
		}
	}
}

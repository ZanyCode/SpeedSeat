#pragma once

#include "JeepCourseShape.h"

/**
 * What one sees of the jeep course, as opposed to what the wheels roll on (FJeepCourseShape, unchanged by this): lumps of a few
 * centimetres, ruts with raised edges, sides washed out by the rain, and an apron of thrown out earth that runs out on the natural
 * ground over several metres. No engine in here either:
 * Tools/make_course_textures.py builds its maps (ruts, erosion, where the earth ends) from the same functions.
 */
struct FJeepCourseLook
{
	typedef FJeepCourseShape FShape;

	/** Smooth value noise, -1 .. 1, one cell per unit. */
	static float Noise(float X, float Y, int32 K)
	{
		const float Fx = FMath::FloorToFloat(X), Fy = FMath::FloorToFloat(Y);
		const int32 I = int32(Fx), J = int32(Fy);
		const float A = X - Fx, B = Y - Fy, Sa = A * A * (3.f - 2.f * A), Sb = B * B * (3.f - 2.f * B);
		const float Lo = Dice(I, J, K) * (1.f - Sa) + Dice(I + 1, J, K) * Sa, Hi = Dice(I, J + 1, K) * (1.f - Sa) + Dice(I + 1, J + 1, K) * Sa;
		return (Lo * (1.f - Sb) + Hi * Sb) * 2.f - 1.f;
	}

	/** The ground pressed hard before the lips of the two jumps, 0 .. 1. */
	static float Lip(float Along, float D)
	{
		const float T = Along - 2.f * FShape::Straight - PI * FShape::Radius;
		const float On = FMath::Max(FMath::SmoothStep(95.5f, 98.5f, Along) * (1.f - FMath::SmoothStep(101.6f, 102.6f, Along)),
			FMath::SmoothStep(20.f, 22.5f, T) * (1.f - FMath::SmoothStep(25.2f, 26.f, T)));
		return On * (1.f - FMath::SmoothStep(4.6f, 6.2f, FMath::Abs(D) + 0.5f * Noise(Along * 1.3f, D * 0.8f, 63)));
	}

	/** What the rain has done to the sides of the jumps and banks, m: gullies down the slope, bites out of the upper edge, earth at the foot. */
	static float Broken(float Along, float D, float Heap)
	{
		const float Side = FMath::Abs(D);
		const float On = FMath::SmoothStep(6.7f, 7.6f, Side) * FMath::SmoothStep(0.10f, 0.55f, Heap);
		if (On <= 0.f) return 0.f;
		const float Bend = Along + 0.35f * Noise(Along / 1.7f, D / 1.4f, 64);
		const float G = 1.f - FMath::Min(FMath::Abs(Noise(Bend / 1.15f, D / 4.5f, 61)) * 2.6f, 1.f), Fine = 1.f - FMath::Min(FMath::Abs(Noise(Bend / 0.55f, D / 2.6f, 65)) * 2.4f, 1.f);
		const float Edge = FMath::SmoothStep(0.05f, 0.45f, Noise(Along / 1.9f, 3.5f, 62)) * (1.f - FMath::SmoothStep(7.6f, 9.0f, Side));
		return On * (0.035f - 0.12f * G * G - 0.045f * Fine - 0.09f * Edge);
	}

	/** Loose earth the wheels have thrown to the outside of the banked curves, m: a torn ridge beyond the last rut, heaps of it on the crest. */
	static float Thrown(float Along, float D)
	{
		if (D < 5.0f || D > 9.5f) return 0.f;
		const float C = PI * FShape::Radius, S = Along - 2.f * FShape::Straight, T = S < C ? S : S - 2.f * FShape::Straight - C;
		const float On = FMath::SmoothStep(8.f, 26.f, T) * (1.f - FMath::SmoothStep(C - 26.f, C - 8.f, T));
		if (On <= 0.f) return 0.f;
		const float Line = 6.7f + 0.55f * Noise(Along / 6.3f, 1.f, 66), Heaps = 0.5f + 0.5f * Noise(Along / 2.3f, 2.f, 67);
		const float Clods = 0.65f + 0.6f * Noise(Along / 0.55f, D / 0.45f, 68);
		const float Crest = FMath::Exp(-FMath::Square((D - 8.2f) / 0.7f)) * (0.22f * FMath::Max(Noise(Along / 3.1f, 4.f, 69), 0.f) - 0.20f * FMath::SmoothStep(0.1f, 0.6f, Noise(Along / 1.6f, 6.f, 70)));
		return On * (FMath::Exp(-FMath::Square((D - Line) / 0.5f)) * (0.05f + 0.17f * Heaps) * Clods + Crest);
	}

	/** The banked curves are earth, not a wall: slabs that have slipped, steps the wheels have cut, m; small where one drives. */
	static float Slumps(float Along, float D)
	{
		if (D < -3.f || D > 11.f) return 0.f;
		const float C = PI * FShape::Radius, S = Along - 2.f * FShape::Straight, T = S < C ? S : S - 2.f * FShape::Straight - C;
		const float On = FMath::SmoothStep(4.f, 24.f, T) * (1.f - FMath::SmoothStep(C - 24.f, C - 4.f, T)) * FMath::SmoothStep(-3.f, 1.f, D);
		if (On <= 0.f) return 0.f;
		const float Bow = D + 0.8f * Noise(Along / 5.f, 3.f, 92), Slab = Noise(Along / 2.6f, Bow / 0.9f, 93), Step = Noise(Along / 7.f, Bow / 0.55f, 94), Rill = 1.f - FMath::Min(FMath::Abs(Noise(Along / 0.8f, D / 3.5f, 95)) * 2.5f, 1.f);
		return On * (0.012f + 0.050f * FMath::SmoothStep(4.8f, 6.6f, D)) * (0.9f * Slab + 0.6f * Step - 0.8f * Rill);
	}

	/** 0 .. 1 in the banked curves, fading out at both ends. */
	static float Curve(float Along, float Fade = 24.f)
	{
		const float C = PI * FShape::Radius, S = Along - 2.f * FShape::Straight, T = S < C ? S : S - 2.f * FShape::Straight - C;
		return FMath::SmoothStep(2.f, Fade, T) * (1.f - FMath::SmoothStep(C - Fade, C - 2.f, T));
	}

	/** Channels the rain has washed down the banks, 0 .. 1: from the crest to the inside, winding, a few metres apart. */
	static float Gully(float Along, float D)
	{
		const float On = D > 0.4f && D < 10.f ? Curve(Along) : 0.f;
		if (On <= 0.f) return 0.f;
		const float Bend = Along + 0.9f * Noise(Along / 4.f, D / 1.9f, 101) + 0.25f * Noise(Along / 0.9f, D / 0.6f, 102);
		const float Main = 1.f - FMath::Min(FMath::Abs(Noise(Bend / 2.4f, D / 13.f, 103)) * (6.5f - 0.35f * D), 1.f);
		const float Side = 1.f - FMath::Min(FMath::Abs(Noise(Bend / 1.5f + 0.35f * D, D / 5.f, 104)) * 7.f, 1.f);
		const float There = FMath::SmoothStep(-0.7f, 0.0f, Noise(Along / 9.f, D / 14.f, 105));
		return On * There * FMath::SmoothStep(0.4f, 3.f, D) * FMath::Max(Main, 0.6f * Side * FMath::SmoothStep(3.f, 5.5f, D));
	}

	/** Loose earth swept together between the lines through the banked curves, m: two torn ridges. */
	static float Windrow(float Along, float D)
	{
		const float On = D > 1.2f && D < 6.6f ? Curve(Along) : 0.f;
		if (On <= 0.f) return 0.f;
		float H = 0.f;
		for (int32 K = 0; K < 2; ++K)
		{
			const float Line = (K ? 4.7f : 2.7f) + 0.55f * Noise(Along / 8.f, K * 5.f, 106), Q = (D - Line) / (0.24f + 0.08f * Noise(Along / 2.f, K * 3.f, 107));
			H += FMath::Exp(-Q * Q) * FMath::Max(0.45f + 0.9f * Noise(Along / 2.7f, K * 7.f, 108), 0.f) * (0.75f + 0.55f * Noise(Along / 0.45f, D / 0.35f, 109));
		}
		return 0.085f * On * H;
	}

	/** Lumps on top of the shape, m (-0.2 .. +0.09); next to nothing where the wheels run. */
	static float Relief(float U, float V, const FShape::FSample& S)
	{
		float Along, D;
		FShape::Along(U, V, Along, D);
		const float Side = FMath::Abs(D);
		const float Off = FMath::SmoothStep(3.5f, FShape::HalfWidth + 0.5f, Side);
		const float Mound = FMath::Clamp(S.Heap / 0.3f, 0.f, 1.f) * Off;
		const float Verge = Off * (1.f - FMath::SmoothStep(FShape::HalfWidth + 2.5f, FShape::HalfWidth + 5.f, Side));
		const float Big = Noise(U / 4.3f, V / 4.3f, 11), Mid = Noise(U / 1.7f + 5.f, V / 1.7f, 12), Small = Noise(U / 0.8f, V / 0.8f + 9.f, 13);
		return FMath::Max(Mound * 0.9f, Verge * 0.6f) * (0.036f * Big + 0.032f * Mid + 0.022f * Small) - 0.004f * Off + 0.006f * (1.f - Off) * Mid + Broken(Along, D, S.Heap) + Thrown(Along, D) + Slumps(Along, D)
			- 0.10f * Gully(Along, D) * FMath::SmoothStep(5.4f, 6.5f, D) - Washed(U, V, S)      // (inside of that the gullies are in FRuts)
			- 0.5f * S.Bump;      // the stone on it makes up for that (AJeepCourse::Dress)
	}

	/** Channels down the sides of the big hill, m; none where the trail goes up. */
	static float Washed(float U, float V, const FShape::FSample& S)
	{
		if (S.Heap < 0.1f || U > -4.f || U < -80.f || FMath::Abs(V) > 40.f) return 0.f;
		const float X = U + 38.f, R = FMath::Sqrt(X * X + V * V), A = FMath::Atan2(V, X);
		const float Bend = A * 15.f + 0.55f * Noise(R / 3.2f, A * 2.f, 111) + 0.2f * Noise(R / 1.1f, A * 5.f, 112);
		const float Main = 1.f - FMath::Min(FMath::Abs(Noise(Bend / 2.1f, R / 26.f, 113)) * 4.2f, 1.f);
		return 0.17f * Main * FMath::SmoothStep(6.f, 13.f, R) * FMath::SmoothStep(0.1f, 0.8f, S.Heap) * FMath::SmoothStep(1.4f, 2.6f, FMath::Abs(Trail(U, V)));
	}

	/** Where the apron still lies on the natural ground, 1 .. 0. It ends in a ragged line; the material has faded out before. */
	static float Apron(float U, float V, const FShape::FSample& S)
	{
		float Along, D;
		FShape::Along(U, V, Along, D);
		const float Ragged = 1.1f * Noise(U / 5.f, V / 5.f, 21) + 0.5f * Noise(U / 1.9f, V / 1.9f, 22);
		const float Beside = 1.f - FMath::SmoothStep(FShape::HalfWidth + 5.5f, FShape::HalfWidth + 8.f, FMath::Abs(D) + Ragged);
		const float Way = 1.f - FMath::SmoothStep(1.7f, 2.5f, FMath::Abs(Trail(U, V)) + 0.4f * Ragged);
		return FMath::Max(FMath::Max(FMath::Max(Beside, Way), FMath::SmoothStep(0.f, 0.12f, S.Heap)), FMath::SmoothStep(0.f, 0.3f, S.Rock));
	}

	/** Where old grass has come back on the heaps, 0 .. 1: up from the foot in tongues and islands (the maps and the tufts agree on it). */
	static float Grass(float U, float V, const FShape::FSample& S)
	{
		float Along, D;
		FShape::Along(U, V, Along, D);
		const float Side = FMath::Abs(D), Patch = Noise(U / 5.5f, V / 5.5f, 31) * 1.1f + 0.6f * Noise(U / 2.1f, V / 2.1f, 32);
		const float Low = 1.9f * (1.f - FMath::SmoothStep(0.3f, 3.0f, S.Heap)) - 0.7f * FMath::SmoothStep(2.f, 6.f, S.Heap) - 0.8f;
		return FMath::SmoothStep(0.f, 0.8f, Patch + Low) * FMath::SmoothStep(FShape::HalfWidth + 0.8f, FShape::HalfWidth + 2.8f, Side) * FMath::SmoothStep(0.02f, 0.15f, S.Heap);
	}

	/** Height of the visible surface: over the ground the shape stands on (Base) and the landscape as it is drawn (Land), m. */
	static float Surface(float U, float V, float Base, float Land)
	{
		const FShape::FSample S = FShape::At(U, V);
		const float A = Apron(U, V, S);
		const float Shape = Base + S.Height + Relief(U, V, S);
		// 3 cm of loose earth on the landscape, diving below it where the apron ends
		const float Loose = Land + 0.03f * A - 0.30f * (1.f - A) + 0.012f * A * Noise(U / 1.3f, V / 1.3f, 23);
		// a soft maximum: no crease where the two meet
		const float K = 0.06f, H = FMath::Clamp(0.5f + 0.5f * (Shape - Loose) / K, 0.f, 1.f);
		return Loose * (1.f - H) + Shape * H + K * H * (1.f - H);
	}

	/**
	 * The ruts of the last days, in metres above the ground the wheels roll on: beds pressed in up to 6 cm, the earth pushed up beside
	 * them. Two passes in the usual line are the deepest. The wheels do not feel them.
	 */
	struct FRuts
	{
		static constexpr int32 Passes = 12, Stations = 1268;       // every half metre
		float Middle[Passes][Stations], Deep[Passes][Stations];

		FRuts()
		{
			const float Curve = PI * FShape::Radius;
			for (int32 K = 0; K < Passes; ++K)
			{
				const float Late = float(K) / (Passes - 1);
				const bool bMain = K >= Passes - 3;
				const float Stray = bMain ? (K - (Passes - 2)) * 0.62f - 0.25f : (Dice(K, 1, 71) * 2.f - 1.f) * 3.6f;
				const float Follow = bMain ? 1.f : 0.6f + 0.6f * Dice(K, 2, 71), Press = bMain ? 1.f : 0.35f + 0.45f * Late;
				for (int32 I = 0; I < Stations; ++I)
				{
					const float S = I * FShape::Length / Stations;
					// wide into the curves, over the bank and down to the inside
					float Line = 0.f;
					for (int32 C = 0; C < 2; ++C)
					{
						const float T = (S - (C ? 4.f * FShape::Straight + Curve : 2.f * FShape::Straight)) / Curve;
						auto Hill = [T](float At, float Wide) { return FMath::Exp(-FMath::Square((T - At) / Wide)); };
						Line += 1.3f * Hill(0.02f, 0.13f) - 1.5f * Hill(0.5f, 0.22f) + 1.4f * Hill(1.02f, 0.15f);
					}
					float Way = 0.f, There = 0.f;
					for (int32 W = 0; W < 6; ++W)
					{
						const float Ph = S / FShape::Length * 2.f * PI, A = 6.283f * Dice(K, W, 72);
						Way += (0.16f + 0.24f * Dice(K, W, 74)) * FMath::Sin(Ph * (2 + int32(14 * Dice(K, W, 73))) + A) + 0.05f * FMath::Sin(Ph * (16 + int32(40 * Dice(K, W, 75))) + 2.f * A);
						There += 0.42f * FMath::Sin(Ph * (3 + int32(22 * Dice(K, W, 76))) + 3.f * A);
					}
					Middle[K][I] = FMath::Clamp(Line * Follow + Stray + Way * (bMain ? 0.7f : 1.f), -4.7f, 4.7f);
					// nobody drives the whole lap in one line: a pass comes and goes
					Deep[K][I] = Press * (bMain ? 0.45f + 0.55f * FMath::SmoothStep(-0.9f, 0.2f, There) : FMath::SmoothStep(-0.4f, 0.4f, There));
				}
			}
		}

		/** Height, m; Packed = 0 .. 1 where tyres have pressed the earth. */
		float At(float Along, float D, float& Packed) const
		{
			Packed = 0.f;
			const float Side = FMath::Abs(D);
			if (Side > 6.6f) return 0.f;
			const float X = Along / FShape::Length * Stations, F = X - FMath::FloorToFloat(X);
			const int32 I = ((int32(FMath::FloorToFloat(X)) % Stations) + Stations) % Stations, J = (I + 1) % Stations;
			float H = 0.f;
			for (int32 K = 0; K < Passes; ++K)
			{
				const float P = Deep[K][I] * (1.f - F) + Deep[K][J] * F;
				if (P < 0.02f) continue;
				const float M = Middle[K][I] * (1.f - F) + Middle[K][J] * F;
				for (int32 W = 0; W < 2; ++W)
				{
					const float Q = FMath::Abs(D - M - (W ? 0.78f : -0.78f)) / 0.135f;
					if (Q > 3.2f) continue;
					const float Q2 = Q * Q, Bed = FMath::Exp(-Q2 * Q2 * Q2) * P;      // flat with steep sides
					// crumbs: the edge is torn, higher here and gone there
					const float Torn = 0.50f + 0.85f * Noise(Along / 0.9f + K * 7.f, D / 0.5f, 81) + 0.60f * Noise(Along / 0.33f, D / 0.16f + K * 3.f, 82);
					const float Lip = FMath::Exp(-FMath::Square((Q - 1.50f) / 0.36f)) * P * FMath::Max(Torn, 0.04f);
					H = H * (1.f - 0.62f * Bed) - 0.046f * Bed + 0.050f * Lip;
					Packed = FMath::Max(Packed * (1.f - 0.12f * Lip), Bed);
				}
			}
			const float Hard = Lip(Along, D);
			Packed = FMath::Max(Packed, 0.85f * Hard);
			const float Wash = Gully(Along, D), Swept = Windrow(Along, D);
			H = H * (1.f - 0.7f * Wash) + Swept * (1.f - 0.8f * Packed) - 0.075f * Wash;
			Packed *= 1.f - 0.8f * Wash;
			H *= (1.f - 0.65f * Hard) * (1.f - FMath::SmoothStep(5.4f, 6.5f, Side));
			// the middle third of a ridge may stand up, a sharp crest may not reach the car's floor
			return H > 0.05f ? 0.05f + 0.35f * (H - 0.05f) : H;
		}
	private:
		static float Lip(float Along, float D) { return FJeepCourseLook::Lip(Along, D); }
	};
	/** The ways across the infield, from the track over the hill and the crater to the boulders and back: metres to the middle, + = right. */
	struct FTrail
	{
		static constexpr int32 Nu = 420, Nv = 240;
		static constexpr float Cell = 0.5f, U0 = -105.f, V0 = -60.f, Far = 6.f;
		TArray<float> D;

		FTrail()
		{
			D.Init(Far, Nu * Nv);
			static const float A[][2] = { {-86, -52}, {-84, -45}, {-79, -35}, {-73, -21}, {-64, -8}, {-52, -1}, {-38, 0}, {-27, 1}, {-15, 3}, {-4, 2}, {5, 0}, {14, 0}, {23, 0}, {32, 2}, {44, 4}, {52, 5} };
			static const float B[][2] = { {82, -5}, {89, -12}, {95, -23}, {101, -36}, {107, -45} };
			static const float C[][2] = { {-66, 53}, {-67, 45}, {-66, 34}, {-61, 22}, {-53, 11}, {-44, 4}, {-38, 1} };
			Lay(A, UE_ARRAY_COUNT(A));
			Lay(B, UE_ARRAY_COUNT(B));
			Lay(C, UE_ARRAY_COUNT(C));
		}
		void Lay(const float (*P)[2], int32 N)
		{
			for (int32 K = 0; K + 1 < N; ++K)
			{
				const float* A = P[K > 0 ? K - 1 : 0]; const float* B = P[K]; const float* C = P[K + 1]; const float* E = P[K + 2 < N ? K + 2 : N - 1];
				for (int32 I = 0; I < 60; ++I)
				{
					const float T = I / 60.f, T2 = T * T, T3 = T2 * T;
					auto Spline = [&](int32 X) { return 0.5f * (2.f * B[X] + (C[X] - A[X]) * T + (2.f * A[X] - 5.f * B[X] + 4.f * C[X] - E[X]) * T2 + (3.f * B[X] - A[X] - 3.f * C[X] + E[X]) * T3); };
					auto Slope = [&](int32 X) { return 0.5f * ((C[X] - A[X]) + 2.f * (2.f * A[X] - 5.f * B[X] + 4.f * C[X] - E[X]) * T + 3.f * (3.f * B[X] - A[X] - 3.f * C[X] + E[X]) * T2); };
					const float U = Spline(0), V = Spline(1), Du = Slope(0), Dv = Slope(1);
					const int32 Cu = int32((U - U0) / Cell), Cv = int32((V - V0) / Cell), W = int32(Far / Cell) + 1;
					for (int32 J = FMath::Max(Cv - W, 0); J <= FMath::Min(Cv + W, Nv - 1); ++J) for (int32 H = FMath::Max(Cu - W, 0); H <= FMath::Min(Cu + W, Nu - 1); ++H)
					{
						const float X = U0 + H * Cell - U, Y = V0 + J * Cell - V, Q = FMath::Sqrt(X * X + Y * Y);
						float& At = D[J * Nu + H];
						if (Q < FMath::Abs(At)) At = Du * Y - Dv * X < 0.f ? -Q : Q;
					}
				}
			}
		}
		float At(float U, float V) const
		{
			const float X = (U - U0) / Cell, Y = (V - V0) / Cell;
			if (X < 0.f || Y < 0.f || X >= Nu - 1.f || Y >= Nv - 1.f) return Far;
			const int32 I = int32(X), J = int32(Y);
			const float Fx = X - I, Fy = Y - J, P = D[J * Nu + I], Q = D[J * Nu + I + 1], R = D[(J + 1) * Nu + I], S = D[(J + 1) * Nu + I + 1];
			// where left turns into right far from any trail there is no middle in between
			if (FMath::Min(FMath::Min(P, Q), FMath::Min(R, S)) < -1.5f && FMath::Max(FMath::Max(P, Q), FMath::Max(R, S)) > 1.5f) return P;
			return (P * (1.f - Fx) + Q * Fx) * (1.f - Fy) + (R * (1.f - Fx) + S * Fx) * Fy;
		}
	};
	static float Trail(float U, float V) { static const FTrail T; return T.At(U, V); }

	static const FRuts& Ruts() { static const FRuts R; return R; }

private:
	static float Dice(int32 A, int32 B, int32 K)
	{
		uint32 H = uint32(A) * 374761393u + uint32(B) * 668265263u + uint32(K) * 2246822519u;
		H = (H ^ (H >> 13)) * 1274126177u;
		return float((H ^ (H >> 16)) & 0xffffu) / 65535.f;
	}
};

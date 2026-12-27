#pragma once

#include "CoreMinimal.h"

/**
 * The jeep's playground as a height function, without the engine so that the driving model can be tested on it.
 * Course frame in metres: U = east (the way the jeep faces at the start), V = to the right of that (south), centre (0, 0).
 * A loop driven clockwise: gate, washboard, table jump, banked curve, kicker with landing hump, side-to-side humps, crest,
 * banked curve. Inside the loop: a steep hill, a crater and a field of boulders to climb over.
 */
struct FJeepCourseShape
{
	static constexpr float North = 600.f, East = -1640.f;      // centre in the world, m
	static constexpr float HalfU = 156.f, HalfV = 90.f;        // size of the mesh
	static constexpr float Straight = 80.f;                    // half length of the straights
	static constexpr float Radius = 50.f;                      // of the curves
	static constexpr float HalfWidth = 6.f;                    // of the track
	static constexpr float StartU = -72.f, StartV = -50.f;
	static constexpr float GateU = -60.f;
	static constexpr float Length = 4.f * Straight + 2.f * PI * Radius;

	struct FSample
	{
		float Height = 0.f;    // above the natural ground; below 0 the course is hidden under it
		float Track = 0.f;     // 0..1 packed earth of the track
		float Rock = 0.f;      // 0..1 boulders
		float Soil = 0.f;      // 0..1 heaped earth
		float Heap = 0.f;      // m of heaped earth
		float Cover = 0.f;     // 0..1 how much of the natural ground the earth hides; 0 before the mesh dives below it
	};

	/** Along the track (0 at the west end of the northern straight, clockwise) and across (+ = outside). */
	static void Along(float U, float V, float& S, float& D)
	{
		if (U > Straight)
		{
			const float A = FMath::Atan2(U - Straight, -V);              // 0 = north .. pi = south
			S = 2.f * Straight + A * Radius;
			D = FMath::Sqrt((U - Straight) * (U - Straight) + V * V) - Radius;
		}
		else if (U < -Straight)
		{
			const float A = FMath::Atan2(-Straight - U, V);
			S = 4.f * Straight + PI * Radius + A * Radius;
			D = FMath::Sqrt((U + Straight) * (U + Straight) + V * V) - Radius;
		}
		else if (V < 0.f) { S = U + Straight; D = -V - Radius; }
		else { S = 3.f * Straight - U + PI * Radius; D = V - Radius; }
	}

	/** Point of the centre line, and its direction. */
	static void Centre(float S, float& U, float& V, float& DirU, float& DirV)
	{
		S = FMath::Fmod(FMath::Fmod(S, Length) + Length, Length);
		const float Curve = PI * Radius;
		if (S < 2.f * Straight) { U = S - Straight; V = -Radius; DirU = 1.f; DirV = 0.f; return; }
		S -= 2.f * Straight;
		if (S < Curve) { const float A = S / Radius; U = Straight + Radius * FMath::Sin(A); V = -Radius * FMath::Cos(A); DirU = FMath::Cos(A); DirV = FMath::Sin(A); return; }
		S -= Curve;
		if (S < 2.f * Straight) { U = Straight - S; V = Radius; DirU = -1.f; DirV = 0.f; return; }
		const float A = (S - 2.f * Straight) / Radius;
		U = -Straight - Radius * FMath::Sin(A); V = Radius * FMath::Cos(A); DirU = -FMath::Cos(A); DirV = -FMath::Sin(A);
	}

	static FSample At(float U, float V)
	{
		float S, D;
		Along(U, V, S, D);
		const float Curve = PI * Radius, Side = FMath::Abs(D);
		const float Edge = 1.f - Ramp(Side, HalfWidth, HalfWidth + 5.f);     // the shapes run out beside the track
		float H = 0.f, Mound = 0.f;
		if (S < 2.f * Straight)
		{
			if (S > 34.f && S < 76.f) H = 0.17f * (1.f - FMath::Cos((S - 34.f) / 7.f * 2.f * PI));          // washboard: six waves
			// table jump: the take-off gets steeper towards its lip, long landing slope
			else if (S > 92.f && S < 101.f) H = 1.9f * FMath::Pow((S - 92.f) / 9.f, 1.6f);
			else if (S >= 101.f && S < 110.f) H = 1.9f;
			else if (S >= 110.f && S < 126.f) H = 1.9f * (1.f - Ramp(S, 110.f, 126.f));
			H *= Edge;
		}
		else if (S < 2.f * Straight + Curve) H = Bank(D, 4.8f) * Ends(S - 2.f * Straight, Curve);
		else if (S < 4.f * Straight + Curve)
		{
			const float T = S - 2.f * Straight - Curve;
			if (T > 18.f && T < 25.f) H = 1.2f * FMath::Pow((T - 18.f) / 7.f, 1.5f);                          // kicker ...
			else if (T >= 25.f && T < 29.f) H = 1.2f * (1.f - Ramp(T, 25.f, 29.f));
			else if (T > 35.f && T < 40.f) H = 0.9f * Ramp(T, 35.f, 40.f);                                    // ... and landing hump
			else if (T >= 40.f && T < 52.f) H = 0.9f * (1.f - Ramp(T, 40.f, 52.f));
			else if (T > 60.f && T < 116.f)
			{
				// humps left and right in turn: the jeep rocks from side to side
				for (int32 I = 0; I < 8; ++I)
				{
					const float X = (T - (65.f + 6.f * I)) / 1.9f, Y = (D - (I % 2 ? 2.2f : -2.2f)) / 1.7f;
					H += 0.42f * FMath::Exp(-X * X - Y * Y);
				}
			}
			else if (T > 122.f && T < 154.f) H = 1.1f * (1.f - FMath::Cos((T - 122.f) / 32.f * 2.f * PI));     // crest
			H *= Edge;
		}
		else H = Bank(D, 4.f) * Ends(S - 4.f * Straight - Curve, Curve);

		float Rock = 0.f;
		if (D < -HalfWidth - 3.f)
		{
			// hill: gentle from the west, steep towards the east, flat top
			{
				const float X = U + 38.f, R = FMath::Sqrt(X * X + V * V);
				const float Foot = 27.f - (R > 0.1f ? X / R : 0.f) * 7.5f;
				Mound = FMath::Max(Mound, 8.5f * (1.f - Ramp(R, 3.f, 3.f + Foot)));
			}
			// crater
			{
				const float X = U - 14.f, R = FMath::Sqrt(X * X + V * V);
				Mound = FMath::Max(Mound, 2.4f * FMath::Exp(-FMath::Square((R - 13.f) / 4.2f)) - 0.05f);
			}
			// boulders, worn round
			if (U > 42.f && U < 84.f && FMath::Abs(V) < 27.f)
			{
				const int32 Cu = int32(FMath::FloorToFloat(U / 5.f)), Cv = int32(FMath::FloorToFloat(V / 5.f));
				for (int32 A = Cu - 1; A <= Cu + 1; ++A)
				{
					for (int32 B = Cv - 1; B <= Cv + 1; ++B)
					{
						const float Pu = (A + 0.2f + 0.6f * Dice(A, B, 1)) * 5.f, Pv = (B + 0.2f + 0.6f * Dice(A, B, 2)) * 5.f;
						if (Pu < 46.f || Pu > 80.f || FMath::Abs(Pv) > 23.f) continue;
						const float Size = 1.8f + 0.9f * Dice(A, B, 3), Tall = 0.22f + 0.36f * Dice(A, B, 4);
						const float Q = (FMath::Square(U - Pu) + FMath::Square(V - Pv)) / (Size * Size);
						if (Q < 1.f) Rock = FMath::Max(Rock, Tall * (1.f - Q) * FMath::Sqrt(1.f - Q));
					}
				}
			}
			const float Fade = Ramp(-D, HalfWidth + 3.f, HalfWidth + 6.f);
			Mound *= Fade;
			Rock *= Fade;
		}

		const float Heap = FMath::Max(H, Mound);
		// a low, uneven lip of thrown up earth along both sides of the track
		const float Wave = 0.5f + 0.5f * FMath::Sin(S * 0.83f + (D > 0.f ? 0.f : 2.1f)) * FMath::Sin(S * 0.29f + 1.f);
		const float Lip = 0.11f * (0.35f + 0.65f * Wave) * FMath::Exp(-FMath::Square((Side - HalfWidth - 1.f) / 0.65f));

		FSample R;
		R.Track = 1.f - Ramp(Side, HalfWidth - 0.9f, HalfWidth + 1.f);
		R.Rock = FMath::Clamp(Rock / 0.12f, 0.f, 1.f);
		R.Soil = FMath::Clamp(Heap / 0.4f, 0.f, 1.f);
		R.Heap = Heap;
		// where nothing is built the mesh dives below the grass, so one can drive on and off everywhere
		const float Shown = FMath::Max(FMath::Max(1.f - Ramp(Side, HalfWidth + 2.8f, HalfWidth + 5.f), Ramp(Heap, 0.f, 0.5f)), R.Rock);
		// (a heap comes up through it at a height of 0.2 m; earlier one would look below its edge)
		// ... and has faded out in patches before that: the border is drawn by the material on the ground, never by the cut of two meshes
		const float Ragged = 0.55f * FMath::Sin(S * 0.61f + D * 0.2f) + 0.35f * FMath::Sin(S * 1.73f + 0.7f);
		R.Cover = FMath::Max(FMath::Max(1.f - Ramp(Side + Ragged, HalfWidth - 0.6f, HalfWidth + 2.4f), Ramp(Heap + 0.04f * Ragged, 0.17f, 0.27f)), Ramp(R.Rock, 0.83f, 1.f));
		R.Height = H + FMath::Max(Mound, 0.f) + Rock + Lip + FMath::Lerp(-0.35f, 0.07f, Shown);
		return R;
	}

	/** Inside the outer edge of the course (m of margin to it, > 0 = inside). */
	static float Inside(float U, float V)
	{
		float S, D;
		Along(U, V, S, D);
		return HalfWidth + 12.f - D;
	}

	static void ToWorld(float U, float V, float& N, float& E) { N = North - V; E = East + U; }
	static void FromWorld(float N, float E, float& U, float& V) { U = E - East; V = North - N; }

private:
	static float Ramp(float X, float A, float B) { return FMath::SmoothStep(A, B, X); }
	/** The curves fade in and out over their first and last 28 m. */
	static float Ends(float S, float Curve) { return Ramp(S, 0.f, 28.f) * (1.f - Ramp(S, Curve - 28.f, Curve)); }
	static float Bank(float D, float Tall)
	{
		if (D < -HalfWidth) return 0.f;
		if (D < HalfWidth) return Tall * FMath::Pow((D + HalfWidth) / (2.f * HalfWidth), 1.5f);
		return Tall * (1.f - Ramp(D, HalfWidth + 1.5f, HalfWidth + 13.f));
	}
	static float Dice(int32 A, int32 B, int32 K)
	{
		uint32 H = uint32(A) * 374761393u + uint32(B) * 668265263u + uint32(K) * 2246822519u;
		H = (H ^ (H >> 13)) * 1274126177u;
		return float((H ^ (H >> 16)) & 0xffffu) / 65535.f;
	}
};

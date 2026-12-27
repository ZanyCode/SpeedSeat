#pragma once

#include "JeepCourseShape.h"

/**
 * What one sees of the jeep course, as opposed to what the wheels roll on (FJeepCourseShape, unchanged by this): lumps of a few
 * centimetres, and an apron of thrown out earth that runs out on the natural ground over several metres. No engine in here either:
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

	/** Lumps on top of the shape, m (-0.06 .. +0.05); next to nothing where the wheels run. */
	static float Relief(float U, float V, const FShape::FSample& S)
	{
		float Along, D;
		FShape::Along(U, V, Along, D);
		const float Side = FMath::Abs(D);
		const float Off = FMath::SmoothStep(3.5f, FShape::HalfWidth + 0.5f, Side);
		const float Mound = FMath::Clamp(S.Heap / 0.3f, 0.f, 1.f) * Off;
		const float Verge = Off * (1.f - FMath::SmoothStep(FShape::HalfWidth + 2.5f, FShape::HalfWidth + 5.f, Side));
		const float Big = Noise(U / 4.3f, V / 4.3f, 11), Mid = Noise(U / 1.7f + 5.f, V / 1.7f, 12), Small = Noise(U / 0.8f, V / 0.8f + 9.f, 13);
		return FMath::Max(Mound * 0.9f, Verge * 0.6f) * (0.028f * Big + 0.022f * Mid + 0.012f * Small) - 0.004f * Off + 0.006f * (1.f - Off) * Mid;
	}

	/** Where the apron still lies on the natural ground, 1 .. 0. It ends in a ragged line; the material has faded out before. */
	static float Apron(float U, float V, const FShape::FSample& S)
	{
		float Along, D;
		FShape::Along(U, V, Along, D);
		const float Ragged = 1.1f * Noise(U / 5.f, V / 5.f, 21) + 0.5f * Noise(U / 1.9f, V / 1.9f, 22);
		const float Beside = 1.f - FMath::SmoothStep(FShape::HalfWidth + 5.5f, FShape::HalfWidth + 8.f, FMath::Abs(D) + Ragged);
		return FMath::Max(FMath::Max(Beside, FMath::SmoothStep(0.f, 0.12f, S.Heap)), FMath::SmoothStep(0.f, 0.3f, S.Rock));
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

private:
	static float Dice(int32 A, int32 B, int32 K)
	{
		uint32 H = uint32(A) * 374761393u + uint32(B) * 668265263u + uint32(K) * 2246822519u;
		H = (H ^ (H >> 13)) * 1274126177u;
		return float((H ^ (H >> 16)) & 0xffffu) / 65535.f;
	}
};

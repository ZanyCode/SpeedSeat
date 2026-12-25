#pragma once

#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"

/**
 * Collects lines and filled shapes and draws them as one triangle list. Single thick canvas lines cost the render thread
 * 5-8 ms per cockpit display (measured on an RTX 3050).
 * The canvas has no anti-aliasing, so every slanted or round edge ends in a one pixel wide fade to transparent. That needs
 * a blend mode with alpha (the default of Flush). All sizes in pixels.
 */
struct FCanvasPen
{
	TArray<FCanvasUVTri> Tris;

	static FLinearColor Clear(FLinearColor C) { C.A = 0.f; return C; }

	void Tri3(const FVector2D& A, const FLinearColor& Ca, const FVector2D& B, const FLinearColor& Cb, const FVector2D& C, const FLinearColor& Cc)
	{
		FCanvasUVTri T;
		T.V0_Pos = A; T.V1_Pos = B; T.V2_Pos = C;
		T.V0_UV = T.V1_UV = T.V2_UV = FVector2D(0.5, 0.5);
		T.V0_Color = Ca; T.V1_Color = Cb; T.V2_Color = Cc;
		Tris.Add(T);
	}
	void Tri(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FLinearColor& Col) { Tri3(A, Col, B, Col, C, Col); }
	/** A-B is one long side, D-C the other. */
	void Quad(const FVector2D& A, const FLinearColor& Ca, const FVector2D& B, const FLinearColor& Cb, const FVector2D& C, const FLinearColor& Cc, const FVector2D& D, const FLinearColor& Cd)
	{
		Tri3(A, Ca, B, Cb, C, Cc);
		Tri3(A, Ca, C, Cc, D, Cd);
	}

	void Line(const FVector2D& A, const FVector2D& B, const FLinearColor& Col, float W)
	{
		const FVector2D D = (B - A).GetSafeNormal(), N(-D.Y, D.X);
		FLinearColor Core = Col;
		if (W < 1.f) Core.A *= FMath::Max(W, 0.f);                 // thinner than a pixel: fainter instead
		const FLinearColor Edge = Clear(Col);
		const FVector2D In = N * FMath::Max(0.5 * W - 0.5, 0.0), Out = N * (FMath::Max(W, 1.f) * 0.5 + 0.5);
		if (W > 1.f) Quad(A - In, Core, B - In, Core, B + In, Core, A + In, Core);
		Quad(A + In, Core, B + In, Core, B + Out, Edge, A + Out, Edge);
		Quad(A - In, Core, B - In, Core, B - Out, Edge, A - Out, Edge);
	}
	/** Upright box with hard edges. */
	void Box(float X, float Y, float W, float H, const FLinearColor& Col)
	{
		const FVector2D A(X, Y), B(X + W, Y), C(X + W, Y + H), D(X, Y + H);
		Quad(A, Col, B, Col, C, Col, D, Col);
	}
	/** Any convex shape, points in order around it. */
	void Convex(const TArray<FVector2D>& P, const FLinearColor& Col)
	{
		const int32 Num = P.Num();
		if (Num < 3) return;
		FVector2D Mid(0, 0);
		for (const FVector2D& Q : P) Mid += Q / Num;
		TArray<FVector2D> N;
		for (int32 i = 0; i < Num; ++i)
		{
			auto EdgeOut = [&](int32 K)
			{
				const FVector2D& A = P[(K + Num) % Num];
				const FVector2D D = (P[(K + 1 + Num) % Num] - A).GetSafeNormal();
				const FVector2D O(-D.Y, D.X);
				return FVector2D::DotProduct(O, A - Mid) < 0.0 ? FVector2D(-O.X, -O.Y) : O;
			};
			const FVector2D A = EdgeOut(i - 1), Sum = A + EdgeOut(i);
			const FVector2D Dir = Sum.GetSafeNormal();
			N.Add(Dir / FMath::Max(FVector2D::DotProduct(Dir, A), 0.4));
		}
		Contour(P, N, [&Col](const FVector2D&) { return Col; });
	}
	void Disk(const FVector2D& O, float R, const FLinearColor& Col)
	{
		TArray<FVector2D> P, N;
		const int32 Num = FMath::Clamp(FMath::CeilToInt(R * 1.6f), 12, 72);
		for (int32 i = 0; i < Num; ++i)
		{
			const double A = 2.0 * PI * i / Num;
			N.Add(FVector2D(FMath::Cos(A), FMath::Sin(A)));
			P.Add(O + N.Last() * R);
		}
		Contour(P, N, [&Col](const FVector2D&) { return Col; });
	}
	/** Box with round corners, colour running from the top to the bottom. */
	void RoundBox(float X, float Y, float W, float H, float R, const FLinearColor& Top, const FLinearColor& Bottom)
	{
		TArray<FVector2D> P, N;
		RoundPath(X, Y, W, H, R, P, N);
		Contour(P, N, [&](const FVector2D& Q) { return FMath::Lerp(Top, Bottom, FMath::Clamp(float((Q.Y - Y) / FMath::Max(H, 1.f)), 0.f, 1.f)); });
	}
	void RoundBox(float X, float Y, float W, float H, float R, const FLinearColor& Col) { RoundBox(X, Y, W, H, R, Col, Col); }
	/** Only the border, T thick, inside the box. */
	void RoundFrame(float X, float Y, float W, float H, float R, float T, const FLinearColor& Top, const FLinearColor& Bottom)
	{
		TArray<FVector2D> P, N;
		RoundPath(X, Y, W, H, R, P, N);
		const double Off[4] = { 0.5, -0.5, -FMath::Max(T, 1.f) + 0.5, -FMath::Max(T, 1.f) - 0.5 };
		for (int32 i = 0; i < P.Num(); ++i)
		{
			const int32 j = (i + 1) % P.Num();
			const FLinearColor Ci = FMath::Lerp(Top, Bottom, FMath::Clamp(float((P[i].Y - Y) / FMath::Max(H, 1.f)), 0.f, 1.f));
			const FLinearColor Cj = FMath::Lerp(Top, Bottom, FMath::Clamp(float((P[j].Y - Y) / FMath::Max(H, 1.f)), 0.f, 1.f));
			for (int32 k = 0; k < 3; ++k)
				Quad(P[i] + N[i] * Off[k], k == 0 ? Clear(Ci) : Ci, P[j] + N[j] * Off[k], k == 0 ? Clear(Cj) : Cj,
					P[j] + N[j] * Off[k + 1], k == 2 ? Clear(Cj) : Cj, P[i] + N[i] * Off[k + 1], k == 2 ? Clear(Ci) : Ci);
		}
	}
	/** Ring segment; angles in degrees, 0 = up, clockwise. */
	void Arc(const FVector2D& O, float R, float W, float A0, float A1, const FLinearColor& C0, const FLinearColor& C1)
	{
		const int32 Num = FMath::Max(1, FMath::CeilToInt(FMath::Abs(A1 - A0) / 4.f));
		const double Rad[4] = { R + 0.5 * W + 0.5, R + 0.5 * W - 0.5, R - 0.5 * W + 0.5, R - 0.5 * W - 0.5 };
		auto Dir = [](float Deg) { const double A = FMath::DegreesToRadians(double(Deg)); return FVector2D(FMath::Sin(A), -FMath::Cos(A)); };
		for (int32 i = 0; i < Num; ++i)
		{
			const float T0 = float(i) / Num, T1 = float(i + 1) / Num;
			const FVector2D D0 = Dir(FMath::Lerp(A0, A1, T0)), D1 = Dir(FMath::Lerp(A0, A1, T1));
			const FLinearColor Ca = FMath::Lerp(C0, C1, T0), Cb = FMath::Lerp(C0, C1, T1);
			for (int32 k = 0; k < 3; ++k)
				Quad(O + D0 * Rad[k], k == 0 ? Clear(Ca) : Ca, O + D1 * Rad[k], k == 0 ? Clear(Cb) : Cb,
					O + D1 * Rad[k + 1], k == 2 ? Clear(Cb) : Cb, O + D0 * Rad[k + 1], k == 2 ? Clear(Ca) : Ca);
		}
	}

	void Flush(UCanvas* Canvas, ESimpleElementBlendMode Blend = SE_BLEND_Translucent)
	{
		if (Tris.Num() == 0) return;
		FCanvasTriangleItem Item(Tris, GWhiteTexture);
		Item.BlendMode = Blend;
		Canvas->DrawItem(Item);
		Tris.Reset();
	}

private:
	static void RoundPath(float X, float Y, float W, float H, float R, TArray<FVector2D>& P, TArray<FVector2D>& N)
	{
		R = FMath::Clamp(R, 0.5f, 0.5f * FMath::Min(W, H));
		const int32 Steps = FMath::Clamp(FMath::CeilToInt(R * 0.6f), 3, 14);
		const FVector2D C[4] = { FVector2D(X + W - R, Y + R), FVector2D(X + W - R, Y + H - R), FVector2D(X + R, Y + H - R), FVector2D(X + R, Y + R) };
		for (int32 k = 0; k < 4; ++k)
			for (int32 i = 0; i <= Steps; ++i)
			{
				const double A = FMath::DegreesToRadians(90.0 * (k + double(i) / Steps));
				N.Add(FVector2D(FMath::Sin(A), -FMath::Cos(A)));
				P.Add(C[k] + N.Last() * R);
			}
	}
	template <typename FColorAt> void Contour(const TArray<FVector2D>& P, const TArray<FVector2D>& N, FColorAt ColorAt)
	{
		const int32 Num = P.Num();
		FVector2D Mid(0, 0);
		for (const FVector2D& Q : P) Mid += Q / Num;
		const FLinearColor Cm = ColorAt(Mid);
		for (int32 i = 0; i < Num; ++i)
		{
			const int32 j = (i + 1) % Num;
			const FLinearColor Ci = ColorAt(P[i]), Cj = ColorAt(P[j]);
			const FVector2D Ii = P[i] - N[i] * 0.5, Ij = P[j] - N[j] * 0.5;
			Tri3(Mid, Cm, Ii, Ci, Ij, Cj);
			Quad(Ii, Ci, Ij, Cj, P[j] + N[j] * 0.5, Clear(Cj), P[i] + N[i] * 0.5, Clear(Ci));
		}
	}
};

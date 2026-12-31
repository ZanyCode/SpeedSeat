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
	/** Corners are shared by the triangles around them: writing them is what a shape costs on the game thread. */
	struct FCorner { FVector4f P; FLinearColor C; };
	TArray<FCorner> Corners;
	TArray<int32> Index;      // three for each triangle
	using FPath = TArray<FVector2D, TInlineAllocator<72>>;

	int32 Add(const FVector2D& P, const FLinearColor& C) { return Corners.Emplace(FCorner{ FVector4f(float(P.X), float(P.Y), 0.f, 1.f), C }); }
	void Face(int32 A, int32 B, int32 C) { Index.Add(A); Index.Add(B); Index.Add(C); }
	static FLinearColor Clear(FLinearColor C) { C.A = 0.f; return C; }

	void Tri3(const FVector2D& A, const FLinearColor& Ca, const FVector2D& B, const FLinearColor& Cb, const FVector2D& C, const FLinearColor& Cc)
	{
		const int32 I = Add(A, Ca);
		Add(B, Cb);
		Add(C, Cc);
		Face(I, I + 1, I + 2);
	}
	void Tri(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FLinearColor& Col) { Tri3(A, Col, B, Col, C, Col); }
	/** A-B is one long side, D-C the other. */
	void Quad(const FVector2D& A, const FLinearColor& Ca, const FVector2D& B, const FLinearColor& Cb, const FVector2D& C, const FLinearColor& Cc, const FVector2D& D, const FLinearColor& Cd)
	{
		const int32 I = Add(A, Ca);
		Add(B, Cb);
		Add(C, Cc);
		Add(D, Cd);
		Face(I, I + 1, I + 2);
		Face(I, I + 2, I + 3);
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
		FPath N;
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
		FPath P, N;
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
		FPath P, N;
		RoundPath(X, Y, W, H, R, P, N);
		Contour(P, N, [&](const FVector2D& Q) { return FMath::Lerp(Top, Bottom, FMath::Clamp(float((Q.Y - Y) / FMath::Max(H, 1.f)), 0.f, 1.f)); });
	}
	void RoundBox(float X, float Y, float W, float H, float R, const FLinearColor& Col) { RoundBox(X, Y, W, H, R, Col, Col); }
	/** Only the border, T thick, inside the box. */
	void RoundFrame(float X, float Y, float W, float H, float R, float T, const FLinearColor& Top, const FLinearColor& Bottom)
	{
		FPath P, N;
		RoundPath(X, Y, W, H, R, P, N);
		// a hair line is an edge that fades to both sides, without a core between them
		const bool bThin = T <= 1.f;
		const int32 Row = bThin ? 3 : 4;
		const double Off[4] = { 0.5, -0.5, -FMath::Max(T, 1.f) + 0.5, -FMath::Max(T, 1.f) - 0.5 };
		const int32 First = Corners.Num(), Num = P.Num();
		for (int32 i = 0; i < Num; ++i)
		{
			const FLinearColor Ci = FMath::Lerp(Top, Bottom, FMath::Clamp(float((P[i].Y - Y) / FMath::Max(H, 1.f)), 0.f, 1.f));
			for (int32 k = 0; k < Row; ++k) Add(P[i] + N[i] * Off[bThin && k == 2 ? 3 : k], k == 0 || k == Row - 1 ? Clear(Ci) : Ci);
		}
		Rows(First, Num, true, Row);
	}
	/** Ring segment; angles in degrees, 0 = up, clockwise. */
	void Arc(const FVector2D& O, float R, float W, float A0, float A1, const FLinearColor& C0, const FLinearColor& C1)
	{
		// as many corners as the eye needs: a small ring with 90 of them costs as much as a whole panel
		const float Step = FMath::Clamp(2.f * FMath::RadiansToDegrees(FMath::Acos(1.f - 0.12f / FMath::Max(R + 0.5f * W, 1.f))), 4.f, 20.f);
		const int32 Num = FMath::Max(1, FMath::CeilToInt(FMath::Abs(A1 - A0) / Step));
		const double Rad[4] = { R + 0.5 * W + 0.5, R + 0.5 * W - 0.5, R - 0.5 * W + 0.5, R - 0.5 * W - 0.5 };
		const int32 First = Corners.Num();
		for (int32 i = 0; i <= Num; ++i)
		{
			const float T = float(i) / Num;
			const double A = FMath::DegreesToRadians(double(FMath::Lerp(A0, A1, T)));
			const FVector2D D(FMath::Sin(A), -FMath::Cos(A));
			const FLinearColor C = FMath::Lerp(C0, C1, T);
			for (int32 k = 0; k < 4; ++k) Add(O + D * Rad[k], k == 0 || k == 3 ? Clear(C) : C);
		}
		Rows(First, Num + 1, false);
	}

	void Flush(UCanvas* Canvas, ESimpleElementBlendMode Blend = SE_BLEND_Translucent)
	{
		if (Index.Num() > 0 && Canvas && Canvas->Canvas)
		{
			FCanvas* To = Canvas->Canvas;
			FBatchedElements* Batch = To->GetBatchedElements(FCanvas::ET_Triangle, nullptr, GWhiteTexture, Blend);
			const FHitProxyId Hit = To->GetHitProxyId();
			int32 First = 0;
			for (int32 i = 0; i < Corners.Num(); ++i)
			{
				const int32 V = Batch->AddVertexf(Corners[i].P, FVector2f(0.5f, 0.5f), Corners[i].C, Hit);
				if (i == 0) First = V;
			}
			for (int32 i = 0; i < Index.Num(); i += 3) Batch->AddTriangle(First + Index[i], First + Index[i + 1], First + Index[i + 2], GWhiteTexture, Blend);
		}
		Corners.Reset();
		Index.Reset();
	}

private:
	/** Joins rows of corners (edge, core, core, edge) to a band. */
	void Rows(int32 First, int32 Num, bool bClosed, int32 Row = 4)
	{
		for (int32 i = 0; i < (bClosed ? Num : Num - 1); ++i)
		{
			const int32 A = First + i * Row, B = First + (i + 1) % Num * Row;
			for (int32 k = 0; k < Row - 1; ++k) { Face(A + k, B + k, B + k + 1); Face(A + k, B + k + 1, A + k + 1); }
		}
	}
	static void RoundPath(float X, float Y, float W, float H, float R, FPath& P, FPath& N)
	{
		R = FMath::Clamp(R, 0.5f, 0.5f * FMath::Min(W, H));
		const int32 Steps = FMath::Clamp(FMath::CeilToInt(FMath::Min(R * 0.6f, FMath::Sqrt(R) * 1.75f)), 2, 14);      // off by a tenth of a pixel at most
		const FVector2D C[4] = { FVector2D(X + W - R, Y + R), FVector2D(X + W - R, Y + H - R), FVector2D(X + R, Y + H - R), FVector2D(X + R, Y + R) };
		for (int32 k = 0; k < 4; ++k)
			for (int32 i = 0; i <= Steps; ++i)
			{
				if (k == 0) { const double A = 0.5 * PI * i / Steps; N.Add(FVector2D(FMath::Sin(A), -FMath::Cos(A))); }
				else { const FVector2D Q = N[(k - 1) * (Steps + 1) + i]; N.Add(FVector2D(-Q.Y, Q.X)); }      // a quarter further
				P.Add(C[k] + N.Last() * R);
			}
	}
	template <typename FPoints, typename FColorAt> void Contour(const FPoints& P, const FPath& N, FColorAt ColorAt)
	{
		const int32 Num = P.Num();
		FVector2D Mid(0, 0);
		for (const FVector2D& Q : P) Mid += Q / Num;
		const int32 M = Add(Mid, ColorAt(Mid));
		for (int32 i = 0; i < Num; ++i)
		{
			const FLinearColor C = ColorAt(P[i]);
			Add(P[i] - N[i] * 0.5, C);
			Add(P[i] + N[i] * 0.5, Clear(C));
		}
		for (int32 i = 0; i < Num; ++i)
		{
			const int32 A = M + 1 + i * 2, B = M + 1 + (i + 1) % Num * 2;
			Face(M, A, B);
			Face(A, B, B + 1);
			Face(A, B + 1, A + 1);
		}
	}
};

#pragma once

#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"

/**
 * Collects lines and filled shapes and draws them as one triangle list. Single thick canvas lines cost the render thread
 * 5-8 ms per cockpit display (measured on an RTX 3050).
 */
struct FCanvasPen
{
	TArray<FCanvasUVTri> Tris;

	void Tri(const FVector2D& A, const FVector2D& B, const FVector2D& C, const FLinearColor& Col)
	{
		FCanvasUVTri T;
		T.V0_Pos = A; T.V1_Pos = B; T.V2_Pos = C;
		T.V0_UV = T.V1_UV = T.V2_UV = FVector2D(0.5, 0.5);
		T.V0_Color = T.V1_Color = T.V2_Color = Col;
		Tris.Add(T);
	}
	void Line(const FVector2D& A, const FVector2D& B, const FLinearColor& Col, float W)
	{
		const FVector2D D = (B - A).GetSafeNormal() * (0.5 * W), N(-D.Y, D.X);
		Tri(A - N, A + N, B + N, Col);
		Tri(A - N, B + N, B - N, Col);
	}
	void Box(float X, float Y, float W, float H, const FLinearColor& Col)
	{
		const FVector2D A(X, Y), B(X + W, Y), C(X + W, Y + H), D(X, Y + H);
		Tri(A, B, C, Col);
		Tri(A, C, D, Col);
	}
	void Flush(UCanvas* Canvas, ESimpleElementBlendMode Blend = SE_BLEND_Opaque)
	{
		if (Tris.Num() == 0) return;
		FCanvasTriangleItem Item(Tris, GWhiteTexture);
		Item.BlendMode = Blend;
		Canvas->DrawItem(Item);
		Tris.Reset();
	}
};

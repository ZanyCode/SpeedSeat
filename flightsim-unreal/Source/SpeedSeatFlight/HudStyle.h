#pragma once

#include "CoreMinimal.h"

/**
 * Colours of the menu and the instruments. Solid orange is only for the one most important thing of a page (fly on, the
 * question for a new key); besides that a thin orange line marks the page and the vehicle or level that is chosen. Switches,
 * sliders and bars are blue, a choice between several values is a lighter button with a frame. What the mouse, the keys or the
 * wheel point at gets a white frame, warnings are red.
 */
namespace HudStyle
{
	inline const FLinearColor Accent(1.f, 0.40f, 0.03f);
	inline const FLinearColor White(1.f, 1.f, 1.f);
	inline const FLinearColor Dim(0.50f, 0.60f, 0.73f);           // second line, units
	inline const FLinearColor Head(0.27f, 0.45f, 0.72f);          // headings of a section
	inline const FLinearColor Warn(1.f, 0.09f, 0.06f);
	inline const FLinearColor Good(0.14f, 0.90f, 0.36f);
	inline const FLinearColor Soft(0.70f, 0.79f, 0.90f);          // names and units on the instruments: brighter, they lie on a moving picture
	inline const FLinearColor Blue(0.10f, 0.62f, 1.f);            // bars of the instruments
	inline const FLinearColor On(0.035f, 0.30f, 0.72f);           // switches and sliders of the menu
	inline const FLinearColor GlassTop(0.0070f, 0.0160f, 0.0360f), GlassBottom(0.0025f, 0.0060f, 0.0150f);   // panels
	inline const FLinearColor KeyTop(0.024f, 0.046f, 0.088f), KeyBottom(0.015f, 0.030f, 0.060f);             // buttons
	inline const FLinearColor Edge(0.45f, 0.62f, 0.85f);          // thin lines, always with little alpha
	inline const FLinearColor Ink(0.012f, 0.010f, 0.008f);        // text on the accent colour

	inline FLinearColor Fade(FLinearColor C, float A) { C.A *= A; return C; }
	/** FString::ToUpper leaves the umlauts as they are. */
	inline FString Capitals(const FString& S)
	{
		return S.ToUpper().Replace(TEXT("ä"), TEXT("Ä"), ESearchCase::CaseSensitive).Replace(TEXT("ö"), TEXT("Ö"), ESearchCase::CaseSensitive).Replace(TEXT("ü"), TEXT("Ü"), ESearchCase::CaseSensitive);
	}
	inline FString Whole(float V) { return FString::FromInt(FMath::RoundToInt(V)); }
}

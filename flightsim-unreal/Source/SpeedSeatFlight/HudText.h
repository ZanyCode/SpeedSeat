#pragma once

#include "CoreMinimal.h"

class UCanvas;

/**
 * All text of the game: menu, instruments and the Eurofighter's displays. The glyphs are made in exactly the size they are
 * shown in. (The engine's own canvas fonts have one size of 10 pt that is stretched afterwards, which looks pixelated.)
 * Font: Saira Semi Condensed, Content/Data/fonts.
 */
namespace HudText
{
	enum class EWeight : uint8 { Medium, SemiBold, Bold };

	/** Width in pixels. Px = size of the font in pixels; capitals are 0.69 of it. Rounded to whole pixels. */
	float Width(const FString& S, float Px, EWeight W = EWeight::Medium, float Spacing = 0.f);
	/**
	 * Yc is the middle of the capitals and digits. Align: 0 = X is the left end, 0.5 the middle, 1 the right end.
	 * Shadow: strength of a soft dark edge, for text without a panel behind it.
	 */
	void Draw(UCanvas* Canvas, const FString& S, float X, float Yc, float Px, const FLinearColor& Col, EWeight W = EWeight::Medium, float Align = 0.f, float Shadow = 0.f, float Spacing = 0.f);
	/** The same with digits of equal width: a running number does not wobble. */
	float NumberWidth(const FString& S, float Px, EWeight W = EWeight::SemiBold);
	void DrawNumber(UCanvas* Canvas, const FString& S, float X, float Yc, float Px, const FLinearColor& Col, EWeight W = EWeight::SemiBold, float Align = 0.f, float Shadow = 0.f);
}

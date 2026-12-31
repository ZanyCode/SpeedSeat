#include "HudText.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Fonts/CompositeFont.h"
#include "Fonts/FontMeasure.h"
#include "Fonts/SlateFontInfo.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"

namespace HudText
{
	namespace
	{
		constexpr float CapHeight = 0.688f;      // of the font size, from the font file

		TSharedPtr<const FCompositeFont> Family()
		{
			static TSharedPtr<const FCompositeFont> Font = []() -> TSharedPtr<const FCompositeFont>
			{
				const FString Dir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data/fonts/SairaSemiCondensed-")));
				TSharedRef<FStandaloneCompositeFont> F = MakeShared<FStandaloneCompositeFont>();
				for (const TCHAR* Name : { TEXT("Medium"), TEXT("SemiBold"), TEXT("Bold") })
				{
					const FString File = Dir + Name + TEXT(".ttf");
					if (!IFileManager::Get().FileExists(*File))
					{
						UE_LOG(LogTemp, Warning, TEXT("HudText: %s is missing, using the engine font"), *File);
						return FCoreStyle::GetDefaultFont();
					}
					F->DefaultTypeface.AppendFont(FName(Name), File, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
				}
				return F;
			}();
			return Font;
		}

		/** A canvas text without a UFont draws nothing. Only its type matters here, the glyphs come from Info(). */
		const UFont* Carrier()
		{
			static const UFont* Font = []()
			{
				UFont* F = NewObject<UFont>(GetTransientPackage(), NAME_None, RF_Transient);
				F->FontCacheType = EFontCacheType::Runtime;
				F->RuntimeFontSource = ERuntimeFontSource::CoreStyleDefault;
				F->AddToRoot();
				return F;
			}();
			return Font;
		}

		const FSlateFontInfo& Info(float Px, EWeight W)
		{
			// Slate sizes are points at 96 dpi. Whole pixels, so shrinking text does not fill the glyph atlas with sizes.
			static TOptional<FSlateFontInfo> Known[3][201];
			const int32 Size = FMath::Clamp(FMath::RoundToInt32(Px), 6, 200);
			TOptional<FSlateFontInfo>& F = Known[int32(W)][Size];
			if (!F) F.Emplace(Family(), Size * 0.75f, W == EWeight::Bold ? FName("Bold") : W == EWeight::SemiBold ? FName("SemiBold") : FName("Medium"));
			return *F;
		}

		TSharedPtr<FSlateFontMeasure> Measure()
		{
			if (!FSlateApplication::IsInitialized() || !FSlateApplication::Get().GetRenderer()) return nullptr;
			return FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
		}

		void Put(UCanvas* Canvas, FSlateFontMeasure& M, const FSlateFontInfo& F, const FString& S, float X, float Yc, float Px, const FLinearColor& Col, float Shadow, float Spacing)
		{
			const float Base = Yc + 0.5f * CapHeight * FMath::RoundToFloat(Px);
			const float Top = Base - (M.GetMaxCharacterHeight(F) + M.GetBaseline(F));      // the base line is given from the bottom, negative
			auto Item = [&](float Dx, float Dy, const FLinearColor& C)
			{
				FCanvasTextStringViewItem T(FVector2D(FMath::RoundToFloat(X) + Dx, FMath::RoundToFloat(Top) + Dy), S, F, C);
				T.Font = Carrier();
				T.HorizSpacingAdjust = Spacing;
				Canvas->DrawItem(T);
			};
			if (Shadow > 0.f)
			{
				const float D = FMath::Max(1.f, FMath::RoundToFloat(Px * 0.05f));
				const FLinearColor Dark(0.f, 0.f, 0.f, Shadow * Col.A * 0.5f);
				Item(D, D, Dark);
				Item(0.f, D, Dark);
				Item(-D, D, Dark);
				Item(0.f, -D, Dark);
			}
			Item(0.f, 0.f, Col);
		}
	}

	float Width(const FString& S, float Px, EWeight W, float Spacing)
	{
		const TSharedPtr<FSlateFontMeasure> M = Measure();
		return M ? float(M->Measure(S, Info(Px, W)).X) + Spacing * S.Len() : 0.f;
	}

	void Draw(UCanvas* Canvas, const FString& S, float X, float Yc, float Px, const FLinearColor& Col, EWeight W, float Align, float Shadow, float Spacing)
	{
		const TSharedPtr<FSlateFontMeasure> M = Measure();
		if (!M || !Canvas || S.IsEmpty() || Col.A <= 0.f) return;
		if (Align > 0.f) X -= Width(S, Px, W, Spacing) * Align;
		Put(Canvas, *M, Info(Px, W), S, X, Yc, Px, Col, Shadow, Spacing);
	}

	float NumberWidth(const FString& S, float Px, EWeight W)
	{
		const TSharedPtr<FSlateFontMeasure> M = Measure();
		if (!M) return 0.f;
		const FSlateFontInfo& F = Info(Px, W);
		const float Cell = float(M->Measure(TEXT("0"), F).X);
		float Sum = 0.f;
		for (const TCHAR C : S) Sum += FChar::IsDigit(C) ? Cell : float(M->Measure(FString::Chr(C), F).X);
		return Sum;
	}

	void DrawNumber(UCanvas* Canvas, const FString& S, float X, float Yc, float Px, const FLinearColor& Col, EWeight W, float Align, float Shadow)
	{
		const TSharedPtr<FSlateFontMeasure> M = Measure();
		if (!M || !Canvas || S.IsEmpty() || Col.A <= 0.f) return;
		const FSlateFontInfo& F = Info(Px, W);
		const float Cell = float(M->Measure(TEXT("0"), F).X);
		if (Align > 0.f) X -= NumberWidth(S, Px, W) * Align;
		for (const TCHAR C : S)
		{
			const FString One = FString::Chr(C);
			const float Cw = float(M->Measure(One, F).X), Step = FChar::IsDigit(C) ? Cell : Cw;
			if (C != TEXT(' ')) Put(Canvas, *M, F, One, X + 0.5f * (Step - Cw), Yc, Px, Col, Shadow, 0.f);
			X += Step;
		}
	}
}

// The loading screen: a picture, the name and a moving bar, from the moment the window opens until the island is loaded.
// Its own module, because it has to be there (LoadingPhase PreLoadingScreen) long before the game's module is. The first
// frames of the game are covered with the same picture by AFlightHUD::DrawCurtain; before the window Windows shows
// Content/Splash/Splash.bmp.

#include "Brushes/SlateDynamicImageBrush.h"
#include "Fonts/CompositeFont.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformTime.h"
#include "IImageWrapperModule.h"
#include "ImageCore.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "MoviePlayer.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"

namespace
{
	/** Drawn by the loading thread: nothing in here may touch an object of the game. */
	class SLoadingScreen : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SLoadingScreen) {}
		SLATE_END_ARGS()

		void Construct(const FArguments&)
		{
			SetCanTick(false);
			ForceVolatile(true);
			Start = FPlatformTime::Seconds();

			TArray64<uint8> Data;
			FImage Image;
			if (FFileHelper::LoadFileToArray(Data, *FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data/menu/loading.jpg")), FILEREAD_Silent)
				&& FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper")).DecompressImage(Data.GetData(), Data.Num(), Image))
			{
				Image.ChangeFormat(ERawImageFormat::BGRA8, EGammaSpace::sRGB);
				Size = FVector2D(Image.SizeX, Image.SizeY);
				Picture = FSlateDynamicImageBrush::CreateWithImageData(TEXT("SpeedSeatFlightLoading"), Size, TArray<uint8>(Image.RawData.GetData(), int32(Image.RawData.Num())));
			}
			const FString File = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data/fonts/SairaSemiCondensed-SemiBold.ttf")));
			if (IFileManager::Get().FileExists(*File))
			{
				TSharedRef<FStandaloneCompositeFont> F = MakeShared<FStandaloneCompositeFont>();
				F->DefaultTypeface.AppendFont(TEXT("SemiBold"), File, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
				Font = F;
			}
			else Font = FCoreStyle::GetDefaultFont();
		}

		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }

		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
		{
			const FVector2D Full = G.GetLocalSize();
			const float S = float(Full.Y) / 1080.f;      // all positions in 1080ths of the height, as in the menu
			auto Box = [&](float X, float Y, float W, float H) { return G.ToPaintGeometry(FVector2f(W * S, H * S), FSlateLayoutTransform(FVector2f(X * S, Y * S))); };
			const float W = float(Full.X) / S;
			const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
			FSlateDrawElement::MakeBox(Out, Layer, Box(0, 0, W, 1080), White, ESlateDrawEffect::None, FLinearColor(0.0025f, 0.006f, 0.015f));
			if (Picture)
			{
				// fills the screen, cut at the sides or at the top and bottom
				const float K = FMath::Max(W / float(Size.X), 1080.f / float(Size.Y)), Pw = float(Size.X) * K, Ph = float(Size.Y) * K;
				FSlateDrawElement::MakeBox(Out, Layer + 1, Box((W - Pw) * 0.5f, (1080 - Ph) * 0.5f, Pw, Ph), Picture.Get());
			}
			const FLinearColor Dark(0.002f, 0.005f, 0.012f, 0.85f);
			FSlateDrawElement::MakeGradient(Out, Layer + 2, Box(0, 700, W, 380), { FSlateGradientStop(FVector2D::ZeroVector, Dark.CopyWithNewOpacity(0.f)), FSlateGradientStop(FVector2D(0, 380 * S), Dark) }, Orient_Horizontal);

			const double Time = FPlatformTime::Seconds() - Start;
			auto Text = [&](const FString& T, float X, float Y, float Px, const FLinearColor& C, int32 Spacing = 0)
			{
				FSlateFontInfo F(Font, FMath::RoundToFloat(Px * S) * 0.75f, TEXT("SemiBold"));
				F.LetterSpacing = Spacing;
				FSlateDrawElement::MakeText(Out, Layer + 3, Box(X, Y, W, Px * 1.6f), T, F, ESlateDrawEffect::None, C);
			};
			// the two words are placed by hand: measuring text is not allowed on this thread
			Text(TEXT("SPEEDSEAT"), 88, 877, 60, FLinearColor::White, 65);
			Text(TEXT("FLIGHT"), 88 + NameW, 877, 60, FLinearColor(1.f, 0.40f, 0.03f), 65);
			static const TCHAR* Tips[] = { TEXT("Die Insel wird geladen …"), TEXT("Esc öffnet jederzeit das Menü"), TEXT("F1 zeigt im Spiel alle Tasten"), TEXT("C wechselt die Kamera") };
			Text(Tips[int32(Time / 4.0) % UE_ARRAY_COUNT(Tips)], 88, 965, 24, FLinearColor::White);

			const float BarW = W - 176.f, Part = 0.22f, At = float(FMath::Fmod(Time * 0.45, 1.0 + Part)) - Part;
			const float X0 = FMath::Max(At, 0.f), X1 = FMath::Min(At + Part, 1.f);
			FSlateDrawElement::MakeBox(Out, Layer + 3, Box(88, 1024, BarW, 4), White, ESlateDrawEffect::None, FLinearColor(0.45f, 0.62f, 0.85f, 0.25f));
			if (X1 > X0) FSlateDrawElement::MakeBox(Out, Layer + 4, Box(88 + BarW * X0, 1024, BarW * (X1 - X0), 4), White, ESlateDrawEffect::None, FLinearColor(1.f, 0.40f, 0.03f));
			return Layer + 4;
		}

	private:
		static constexpr float NameW = 312.f;
		double Start = 0.0;
		FVector2D Size = FVector2D(1920, 1080);
		TSharedPtr<FSlateDynamicImageBrush> Picture;
		TSharedPtr<const FCompositeFont> Font;
	};

	class FSpeedSeatFlightLoadingModule : public IModuleInterface
	{
		virtual void StartupModule() override
		{
			if (GIsEditor || IsRunningCommandlet() || IsRunningDedicatedServer() || !IsMoviePlayerEnabled()) return;
			FLoadingScreenAttributes A;
			A.WidgetLoadingScreen = SNew(SLoadingScreen);
			A.bAutoCompleteWhenLoadingCompletes = true;
			A.bMoviesAreSkippable = false;
			GetMoviePlayer()->SetupLoadingScreen(A);
		}
		virtual bool IsGameModule() const override { return true; }
	};
}

IMPLEMENT_GAME_MODULE(FSpeedSeatFlightLoadingModule, SpeedSeatFlightLoading);

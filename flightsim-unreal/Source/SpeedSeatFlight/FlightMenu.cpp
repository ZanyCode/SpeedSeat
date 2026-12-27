// The menu: one panel of fixed size on the left with the same grid on every page, on the right the player's own vehicle in
// the running (paused) game, seen by ACessnaPawn::MenuCamera. Looking at another vehicle on the choice shows its picture.

#include "FlightHUD.h"
#include "CanvasPen.h"
#include "CessnaPawn.h"
#include "ControlRows.h"
#include "FlightAudio.h"
#include "FlightDayNight.h"
#include "FlightEggs.h"
#include "FlightGameMode.h"
#include "HudStyle.h"
#include "HudText.h"
#include "Async/Async.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "IImageWrapperModule.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "TextureResource.h"

using HudText::EWeight;
using namespace HudStyle;
using namespace ControlTable;

namespace
{
	// the grid
	constexpr float PanelX = 56.f, PanelY = 40.f, PanelW = 700.f, PanelH = 1000.f;
	constexpr float Cx = PanelX + 32.f, Cw = PanelW - 64.f, Gap = 12.f, HalfW = (Cw - Gap) * 0.5f;
	constexpr float Top = 262.f, FootY = 972.f;

	FName Id(const TCHAR* Prefix, int32 I) { return FName(*FString::Printf(TEXT("%s%d"), Prefix, I)); }
	FName CraftId(const FCraftInfo& C) { return FName(*FString::Printf(TEXT("craft_%s"), C.Key)); }
	const TCHAR* OnOff(bool b) { return b ? TEXT("an") : TEXT("aus"); }

	const TCHAR* CameraText(EFlightCamera C)
	{
		return C == EFlightCamera::Cockpit ? TEXT("Cockpit") : C == EFlightCamera::Chase ? TEXT("dahinter") : C == EFlightCamera::Orbit ? TEXT("Umlauf mit der Maus") : TEXT("vom Tower");
	}
}

// ------------------------------------------------------------------ pictures ---

UTexture2D* AFlightHUD::Picture(const FString& Name, bool bNow)
{
	if (const TObjectPtr<UTexture2D>* Found = Pictures.Find(Name)) return *Found;
	if (PicturesAsked.Contains(Name) && !bNow) return nullptr;
	PicturesAsked.Add(Name);
	const FString File = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data/menu"), Name + TEXT(".jpg"));
	auto Make = [this, Name](const FImage& Image)
	{
		if (Image.SizeX <= 0 || Pictures.Contains(Name)) return;
		if (UTexture2D* T = FImageUtils::CreateTexture2DFromImage(Image)) Pictures.Add(Name, T);
	};
	if (bNow)
	{
		FImage Image;
		if (FPaths::FileExists(File) && FImageUtils::LoadImage(*File, Image)) Make(Image);
		return Pictures.FindRef(Name);
	}
	FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));      // only the main thread may load it
	Async(EAsyncExecution::ThreadPool, [File, Make, Weak = TWeakObjectPtr<AFlightHUD>(this)]()
	{
		TSharedRef<FImage> Image = MakeShared<FImage>();
		if (!FPaths::FileExists(File) || !FImageUtils::LoadImage(*File, *Image)) return;
		AsyncTask(ENamedThreads::GameThread, [Image, Make, Weak]() { if (Weak.IsValid()) Make(*Image); });
	});
	return nullptr;
}

void AFlightHUD::DrawPicture(UTexture2D* T, float X, float Y, float W, float H, float Alpha, float FocusX)
{
	if (!T || !T->GetResource() || Alpha <= 0.f) return;
	const float Want = W / H, Has = float(T->GetSizeX()) / FMath::Max(T->GetSizeY(), 1);
	FVector2D Uv0(0, 0), Uv1(1, 1);
	if (Has > Want) { const float Part = Want / Has; Uv0.X = (1.f - Part) * FocusX; Uv1.X = Uv0.X + Part; }
	else { const float Part = Has / Want; Uv0.Y = (1.f - Part) * 0.5f; Uv1.Y = Uv0.Y + Part; }
	FCanvasTileItem Item(FVector2D(X * Scale, Y * Scale), T->GetResource(), FVector2D(W * Scale, H * Scale), Uv0, Uv1, FLinearColor(1, 1, 1, Alpha));
	Item.BlendMode = Alpha < 1.f ? SE_BLEND_Translucent : SE_BLEND_Opaque;
	Canvas->DrawItem(Item);
}

void AFlightHUD::ShowCurtain()
{
	bCurtain = true;
	CurtainCalm = 0;
	CurtainTime = 0.f;
	CurtainFade = 1.f;
}

void AFlightHUD::DrawCurtain()
{
	if (!bCurtain) return;
	// the first frames after loading are slow and still sharpen: textures, grass, shadows
	const float Dt = FApp::GetDeltaTime();
	CurtainTime += Dt;
	CurtainCalm = Dt < 0.08f ? CurtainCalm + 1 : 0;
	if ((CurtainTime > 1.f && CurtainCalm > 20) || CurtainTime > 6.f) CurtainFade -= FMath::Min(Dt, 0.05f) / 0.7f;
	if (CurtainFade <= 0.f)
	{
		bCurtain = false;
		Pictures.Remove(TEXT("loading"));
		return;
	}
	// looks like the loading screen of SpeedSeatFlightLoading, so nobody sees where one ends and the other begins
	if (UTexture2D* T = Picture(TEXT("loading"), true)) DrawPicture(T, 0, 0, FullW, FullH, CurtainFade);
	else DrawRect(Fade(GlassBottom, CurtainFade), 0, 0, Canvas->ClipX, Canvas->ClipY);
	FCanvasPen Pen;
	const FLinearColor Dark = Fade(FLinearColor(0.002f, 0.005f, 0.012f), 0.85f * CurtainFade);
	Pen.Quad(FVector2D(0, 700) * Scale, FCanvasPen::Clear(Dark), FVector2D(FullW, 700) * Scale, FCanvasPen::Clear(Dark), FVector2D(FullW, FullH) * Scale, Dark, FVector2D(0, FullH) * Scale, Dark);
	Pen.Flush(Canvas);
	const float T = Label(TEXT("SPEEDSEAT"), 88, 924, 60, Fade(White, CurtainFade), true, 0.f, 0.f, 4.f);
	Label(TEXT("FLIGHT"), 88 + T + 14, 924, 60, Fade(Accent, CurtainFade), true, 0.f, 0.f, 4.f);
	Label(TEXT("Gleich geht es los …"), 88, 984, 24, Fade(White, CurtainFade));
}

void AFlightHUD::MenuClosed()
{
	Page = Home = EPage::Main;
	Pictures.Empty();             // 8 MB each on the graphics card
	PicturesAsked.Empty();
	bCurtain = false;
}

// ------------------------------------------------------------------ parts ---

void AFlightHUD::Hit(FName Box, float X, float Y, float W, float H, bool bMouseOnly)
{
	AddHitBox(FVector2D(X * Scale, Y * Scale), FVector2D(W * Scale, H * Scale), Box, true, bMouseOnly ? 1 : 0);
	if (!bMouseOnly) Items.Add({ Box, FVector2D(X, Y), FVector2D(W, H) });
}

void AFlightHUD::Button(const FString& Text, FName Box, float X, float Y, float W, float H, bool bActive)
{
	const bool bHover = Hovered(X, Y, W, H);
	FCanvasPen Pen;
	const float R = 8.f * Scale, K = bHover ? 1.9f : 1.f;
	if (bActive) Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, R, bHover ? FLinearColor(1.f, 0.52f, 0.10f) : Accent, bHover ? Accent : FLinearColor(0.92f, 0.28f, 0.015f));
	else
	{
		Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, R, KeyTop * K, KeyBottom * K);
		Pen.RoundFrame(X * Scale, Y * Scale, W * Scale, H * Scale, R, FMath::Max(1.f, Scale), Fade(Edge, bHover ? 0.6f : 0.28f), Fade(Edge, bHover ? 0.4f : 0.10f));
	}
	Pen.Flush(Canvas);
	Fit(Text, X + W * 0.5f, Y + H * 0.5f, W - 20.f, 20.f, bActive ? Ink : White, true, 0.5f);
	if (!Box.IsNone()) Hit(Box, X, Y, W, H);
}

void AFlightHUD::BigButton(const FString& Text, const FString& Sub, FName Box, float Y, float H)
{
	const float K = Hovered(Cx, Y, Cw, H) ? 1.9f : 1.f;
	FCanvasPen Pen;
	Pen.RoundBox(Cx * Scale, Y * Scale, Cw * Scale, H * Scale, 8.f * Scale, KeyTop * K, KeyBottom * K);
	Pen.RoundFrame(Cx * Scale, Y * Scale, Cw * Scale, H * Scale, 8.f * Scale, FMath::Max(1.f, Scale), Fade(Edge, 0.28f * K), Fade(Edge, 0.12f * K));
	const float Ax = Cx + Cw - 30.f, Ay = Y + H * 0.5f;
	Pen.Line(FVector2D(Ax - 5, Ay - 9) * Scale, FVector2D(Ax + 4, Ay) * Scale, Dim, 2.4f * Scale);
	Pen.Line(FVector2D(Ax + 4, Ay) * Scale, FVector2D(Ax - 5, Ay + 9) * Scale, Dim, 2.4f * Scale);
	Pen.Flush(Canvas);
	Fit(Text, Cx + 22.f, Y + H * 0.5f - (Sub.IsEmpty() ? 0.f : 12.f), Cw - 80.f, 25.f, White, true);
	if (!Sub.IsEmpty()) Fit(Sub, Cx + 22.f, Y + H * 0.5f + 16.f, Cw - 80.f, 18.f, Dim);
	Hit(Box, Cx, Y, Cw, H);
}

void AFlightHUD::SignButton(bool bPlus, FName Box, float X, float Y, float Size)
{
	Button(FString(), Box, X, Y, Size, Size);
	FCanvasPen Pen;
	const float L = 18.f, T = 3.f, Mx = X + Size * 0.5f, My = Y + Size * 0.5f;
	Pen.Box((Mx - L * 0.5f) * Scale, (My - T * 0.5f) * Scale, L * Scale, T * Scale, White);
	if (bPlus) Pen.Box((Mx - T * 0.5f) * Scale, (My - L * 0.5f) * Scale, T * Scale, L * Scale, White);
	Pen.Flush(Canvas);
}

void AFlightHUD::Title(const FString& S, const FString& Sub)
{
	Fit(S, Cx, 200.f, Cw, 34.f, White, true);
	Fit(Sub, Cx, 234.f, Cw, 19.f, Dim);
}

float AFlightHUD::Section(const TCHAR* S, float Y)
{
	const float W = Label(Capitals(S), Cx, Y + 11.f, 16.f, Dim, true, 0.f, 0.f, 1.2f);
	FCanvasPen Pen;
	Pen.Line(FVector2D(Cx + W + 14.f, Y + 11.f) * Scale, FVector2D(Cx + Cw, Y + 11.f) * Scale, Fade(Edge, 0.20f), FMath::Max(1.f, Scale));
	Pen.Flush(Canvas);
	return Y + 30.f;
}

float AFlightHUD::RowName(const FString& Name, const FString& Sub, float Y, float H, float W)
{
	const bool bHover = Hovered(Cx, Y, Cw, H - 4.f);
	FCanvasPen Pen;
	Pen.RoundBox(Cx * Scale, Y * Scale, Cw * Scale, (H - 4.f) * Scale, 8.f * Scale, Fade(KeyTop, bHover ? 1.f : 0.5f));
	Pen.Flush(Canvas);
	const float Mid = Y + (H - 4.f) * 0.5f;
	Fit(Name, Cx + 16.f, Mid - (Sub.IsEmpty() ? 0.f : 10.f), W, 20.f, White);
	if (!Sub.IsEmpty()) Fit(Sub, Cx + 16.f, Mid + 13.f, W, 17.f, Dim);
	return Y + H;
}

float AFlightHUD::Toggle(const FString& Name, const FString& Sub, FName Box, bool bOn, float Y)
{
	const float H = Sub.IsEmpty() ? 52.f : 62.f, Mid = Y + (H - 4.f) * 0.5f, Sw = 58.f, Sh = 30.f, X = Cx + Cw - 16.f - Sw;
	RowName(Name, Sub, Y, H, 470.f);
	FCanvasPen Pen;
	Pen.RoundBox(X * Scale, (Mid - Sh * 0.5f) * Scale, Sw * Scale, Sh * Scale, Sh * 0.5f * Scale, bOn ? Accent : KeyTop * 2.2f);
	Pen.Disk(FVector2D(bOn ? X + Sw - Sh * 0.5f : X + Sh * 0.5f, Mid) * Scale, 11.f * Scale, White);
	Pen.Flush(Canvas);
	Label(OnOff(bOn), X - 14.f, Mid, 19.f, bOn ? White : Dim, true, 1.f);
	Hit(Box, Cx, Y, Cw, H - 4.f);
	return Y + H;
}

float AFlightHUD::Stepper(const FString& Name, const FString& Sub, FName Down, FName Up, const FString& Value, float Part, float Y, const TCHAR* ClickId)
{
	const float H = Sub.IsEmpty() ? 52.f : 62.f, Mid = Y + (H - 4.f) * 0.5f, B = 40.f, Bx = Cx + Cw - 10.f - B;
	RowName(Name, Sub, Y, H);
	const float BarW = 112.f, BarX = Bx - 8.f - B - 76.f - BarW - 4.f;
	Part = FMath::Clamp(Part, 0.f, 1.f);
	FCanvasPen Pen;
	Pen.RoundBox(BarX * Scale, (Mid - 4.f) * Scale, BarW * Scale, 8.f * Scale, 4.f * Scale, KeyTop * 2.4f);
	if (Part > 0.f) Pen.RoundBox(BarX * Scale, (Mid - 4.f) * Scale, FMath::Max(8.f, BarW * Part) * Scale, 8.f * Scale, 4.f * Scale, Accent);
	Pen.Disk(FVector2D(BarX + BarW * Part, Mid) * Scale, 9.f * Scale, White);
	Pen.Flush(Canvas);
	HudText::DrawNumber(Canvas, Value, (Bx - 8.f - B - 12.f) * Scale, Mid * Scale, 19.f * Scale, White, EWeight::SemiBold, 1.f);
	SignButton(false, Down, Bx - 8.f - B, Mid - B * 0.5f, B);
	SignButton(true, Up, Bx, Mid - B * 0.5f, B);
	if (ClickId) for (int32 i = 0; i <= 10; ++i) Hit(Id(ClickId, i), BarX + BarW * (i - 0.5f) / 10.f, Y + 6.f, BarW / 10.f, H - 16.f, true);
	return Y + H;
}

float AFlightHUD::Segments(const TArray<FString>& Names, const TCHAR* IdPrefix, int32 Chosen, float X, float Y, float W, float H)
{
	const float Each = (W - 6.f * (Names.Num() - 1)) / Names.Num();
	for (int32 i = 0; i < Names.Num(); ++i) Button(Names[i], Id(IdPrefix, i), X + i * (Each + 6.f), Y, Each, H, i == Chosen);
	return Y + H;
}

// ------------------------------------------------------------------ frame ---

ECraft AFlightHUD::LookedAt(ACessnaPawn* P) const
{
	if (Page == EPage::Choose) for (const FCraftInfo& C : CraftList()) if (CraftId(C) == Focus) return C.Craft;
	return P->Craft();
}

void AFlightHUD::DrawBackdrop(ACessnaPawn* P)
{
	const ECraft Craft = LookedAt(P);
	const FCraftInfo& Info = CraftInfo(Craft);
	if (Craft != P->Craft())
	{
		// another vehicle than the player's own: its picture, taken with the same camera (Tools/menu_pictures.py)
		if (UTexture2D* T = Picture(FString::Printf(TEXT("vehicle_%s"), Info.Key))) DrawPicture(T, 0, 0, FullW, FullH, 1.f, 1.f);
	}
	const FLinearColor Dark(0.002f, 0.006f, 0.016f, 0.72f), None = FCanvasPen::Clear(Dark);
	FCanvasPen Pen;
	const float Right = FMath::Min(PanelX + PanelW + 260.f, FullW);
	Pen.Quad(FVector2D(0, 0) * Scale, Dark, FVector2D(Right, 0) * Scale, None, FVector2D(Right, FullH) * Scale, None, FVector2D(0, FullH) * Scale, Dark);
	Pen.Quad(FVector2D(0, 760) * Scale, None, FVector2D(FullW, 760) * Scale, None, FVector2D(FullW, FullH) * Scale, Dark, FVector2D(0, FullH) * Scale, Dark);
	Pen.Flush(Canvas);

	// which vehicle this is, bottom right, and how to move through the menu
	const float Rx = FullW - PanelX, Room = Rx - PanelX - PanelW - 40.f;
	if (Page == EPage::Start || Page == EPage::Main || Page == EPage::Choose)
	{
		Fit(Info.Name, Rx, 898.f, Room, 60.f, White, true, 1.f);
		Fit(Info.About, Rx, 950.f, Room, 23.f, FLinearColor(0.80f, 0.86f, 0.94f), false, 1.f);
	}
	const bool bWheel = P->Input.WheelNames().Num() > 0;
	struct FHint { const TCHAR* Key; const TCHAR* What; };
	TArray<FHint> Hints;
	if (Page != EPage::Controls)
	{
		Hints = { { TEXT("Pfeiltasten"), TEXT("wählen") }, { TEXT("Enter"), TEXT("bestätigen") } };
		if (Page == EPage::Choose) Hints.Add({ TEXT("1–5"), TEXT("direkt") });
		if (bWheel) Hints = { { TEXT("Lenkrad drehen"), TEXT("wählen") }, { TEXT("Knopf"), TEXT("bestätigen") } };
	}
	Hints.Add({ TEXT("Esc"), Page != Home ? TEXT("zurück") : Home == EPage::Main ? TEXT("weiterspielen") : TEXT("Menü schließen") });
	float X = Rx;
	for (int32 i = Hints.Num() - 1; i >= 0; --i)
	{
		const float Tw = TextWidth(Hints[i].What, 18.f), Kw = FMath::Max(TextWidth(Hints[i].Key, 16.f, true) + 16.f, 26.f);
		if (X - Tw - Kw - 8.f < PanelX + PanelW + 20.f) break;
		Label(Hints[i].What, X, 1012.f, 18.f, White, false, 1.f, 0.5f);
		X -= Tw + 8.f + Kw;
		KeyCap(Hints[i].Key, X, 1012.f, 16.f);
		X -= 24.f;
	}
}

void AFlightHUD::DrawMenu(ACessnaPawn* P)
{
	const bool bPreview = Page == EPage::Sound;
	if (P->bSoundPreview != bPreview) { P->bSoundPreview = bPreview; P->RefreshSound(); }
	DrawBackdrop(P);
	Panel(PanelX, PanelY, PanelW, PanelH, 0.90f);

	const float T = Label(TEXT("SPEEDSEAT"), Cx, 82.f, 32.f, White, true, 0.f, 0.f, 2.5f);
	Label(TEXT("FLIGHT"), Cx + T + 8.f, 82.f, 32.f, Accent, true, 0.f, 0.f, 2.5f);

	// this row only changes the page; what does something (fly on, quit) stands on the pages
	struct FTab { const TCHAR* Name; const TCHAR* Id; EPage Page; };
	const FTab Tabs[] = { { Home == EPage::Start ? TEXT("Start") : TEXT("Spiel"), TEXT("page_home"), Home }, { TEXT("Fahrzeuge"), TEXT("page_choose"), EPage::Choose },
		{ TEXT("Grafik"), TEXT("page_graphics"), EPage::Graphics }, { TEXT("Steuerung"), TEXT("page_controls"), EPage::Controls }, { TEXT("Ton"), TEXT("page_sound"), EPage::Sound },
		{ TEXT("Erweitert"), TEXT("page_advanced"), EPage::Advanced } };
	FCanvasPen Pen;
	const float TabY = 114.f, TabH = 44.f, TabW = Cw / UE_ARRAY_COUNT(Tabs);
	Pen.Box(Cx * Scale, (TabY + TabH) * Scale, Cw * Scale, FMath::Max(1.f, Scale), Fade(Edge, 0.25f));
	Pen.Box(Cx * Scale, 938.f * Scale, Cw * Scale, FMath::Max(1.f, Scale), Fade(Edge, 0.25f));
	Pen.Flush(Canvas);
	for (int32 i = 0; i < UE_ARRAY_COUNT(Tabs); ++i)
	{
		const float X = Cx + i * TabW;
		const bool bOn = Tabs[i].Page == Page || (i == 0 && Page == EPage::Main), bHover = Hovered(X, TabY, TabW, TabH);
		if (bHover) Pen.RoundBox((X + 2.f) * Scale, TabY * Scale, (TabW - 4.f) * Scale, (TabH - 4.f) * Scale, 8.f * Scale, KeyTop * 1.6f);
		if (bOn) Pen.RoundBox((X + 10.f) * Scale, (TabY + TabH - 3.f) * Scale, (TabW - 20.f) * Scale, 4.f * Scale, 2.f * Scale, Accent);
		Pen.Flush(Canvas);
		Label(Tabs[i].Name, X + TabW * 0.5f, TabY + 21.f, 20.f, bOn || bHover ? White : Dim, true, 0.5f);
		Hit(Tabs[i].Id, X, TabY, TabW, TabH);
	}

	switch (Page)
	{
	case EPage::Start: DrawStartPage(P); break;
	case EPage::Choose: DrawChoosePage(P); break;
	case EPage::Graphics: DrawGraphicsPage(P); break;
	case EPage::Controls: DrawControlsPage(P); break;
	case EPage::Sound: DrawSoundPage(P); break;
	case EPage::Advanced: DrawAdvancedPage(P); break;
	default: DrawMainPage(P);
	}
	if (Page != Home) Button(TEXT("Zurück  (Esc)"), "back", Cx, FootY - 22.f, 180.f, 48.f);
	if (Page == EPage::Start || Page == EPage::Main) Button(TEXT("Spiel beenden"), "quit", Cx + Cw - 180.f, FootY - 22.f, 180.f, 48.f);
}

// ------------------------------------------------------------------ pages ---

void AFlightHUD::DrawStartPage(ACessnaPawn* P)
{
	const FCraftInfo& Craft = CraftInfo(P->Craft());
	const bool bFlies = !P->IsJeep() && !P->IsWalker();
	Title(bFlies ? TEXT("Bereit zum Abheben") : P->IsJeep() ? TEXT("Bereit zum Losfahren") : TEXT("Bereit zum Loslaufen"),
		P->IsWalker() ? TEXT("Zu Fuß bleibt der SpeedSeat ruhig.") : TEXT("Der SpeedSeat bewegt sich mit."));
	float Y = Section(P->IsJeep() ? TEXT("Fahren") : P->IsWalker() ? TEXT("Laufen") : TEXT("Fliegen"), Top);
	const TCHAR* About = P->IsJeep() ? TEXT("Rampen und Steilkurven, danach die ganze Insel") : P->IsWalker() ? TEXT("Das Dorf und die Insel zu Fuß erkunden") : P->IsToy() ? TEXT("Vom Boden aus zwischen die Bäume")
		: TEXT("Gas geben und von der Startbahn abheben");
	BigButton(Craft.StartHere, About, "start_runway", Y, 74.f); Y += 82.f;
	if (Craft.StartAir) { BigButton(Craft.StartAir, TEXT("Sofort fliegen, ohne Start"), "start_air", Y, 74.f); Y += 82.f; }
	if (bFlies) { BigButton(TEXT("Rundflug über die Insel"), TEXT("Der Autopilot fliegt zu den schönsten Stellen"), "start_tour", Y, 74.f); Y += 82.f; }
	Y = Section(TEXT("Vorher"), Y + 14.f);
	Button(TEXT("Anderes Fahrzeug wählen"), "page_choose", Cx, Y, HalfW, 54.f);
	Button(TEXT("Einstellungen"), "start_settings", Cx + HalfW + Gap, Y, HalfW, 54.f);
	Y = Section(TEXT("Wichtige Tasten"), Y + 78.f);
	const FFlightControlsInput& In = P->Input;
	const TPair<FString, const TCHAR*> Keys[] = { { TEXT("Esc"), TEXT("Menü") }, { In.KeyText("toggle_legend"), TEXT("alle Tasten anzeigen") }, { In.KeyText("camera_next"), TEXT("Kamera wechseln") },
		{ In.KeyText("toggle_hud"), TEXT("Instrumente an / aus") }, { In.KeyText("reset"), TEXT("Neustart") }, { In.KeyText("wheel_reset"), TEXT("Pedale neu einlernen") } };
	int32 N = 0;
	for (const TPair<FString, const TCHAR*>& K : Keys)
	{
		if (K.Key.IsEmpty()) continue;
		const float X = Cx + (N % 2) * (HalfW + Gap), Ky = Y + 14.f + (N / 2) * 38.f;
		const float Kw = KeyCap(FirstOf(K.Key), X, Ky, 17.f);
		Fit(K.Value, X + FMath::Max(Kw, 44.f) + 12.f, Ky, HalfW - FMath::Max(Kw, 44.f) - 12.f, 19.f, White);
		++N;
	}
}

void AFlightHUD::DrawMainPage(ACessnaPawn* P)
{
	const FCraftInfo& Craft = CraftInfo(P->Craft());
	const bool bFlies = !P->IsJeep() && !P->IsWalker();
	Title(Home == EPage::Start ? TEXT("Einstellungen") : TEXT("Pause"), FString::Printf(TEXT("Unterwegs: %s"), Craft.Name));
	float Y = Top - 4.f;
	const FString Go = Home == EPage::Start ? (P->IsWalker() ? TEXT("Loslaufen") : P->IsJeep() ? TEXT("Losfahren") : TEXT("Losfliegen")) : (P->IsWalker() ? TEXT("Weiterlaufen") : P->IsJeep() ? TEXT("Weiterfahren") : TEXT("Weiterfliegen"));
	BigButton(Go, FString(), "resume", Y, 60.f); Y += 74.f;
	Y = Section(TEXT("Spiel"), Y);
	int32 N = 0;
	auto Cell = [&](const FString& S, FName Box, bool bOn = false) { Button(S, Box, Cx + (N % 2) * (HalfW + Gap), Y + (N / 2) * 54.f, HalfW, 46.f, bOn); ++N; };
	Cell(Craft.ResetLabel, "reset_runway");
	if (Craft.StartAir) Cell(Craft.StartAir, "reset_air");
	if (!P->IsWalker()) Cell(FString::Printf(TEXT("Kamera: %s"), CameraText(P->CameraMode)), "camera");
	if (bFlies) Cell(FString::Printf(TEXT("Autopilot: %s"), OnOff(P->bAutopilot)), "autopilot", P->bAutopilot);
	Cell(TEXT("Anderes Fahrzeug wählen"), "page_choose");
	Y += (N + 1) / 2 * 54.f + 10.f;

	const int32 Minutes = FMath::FloorToInt32(AFlightDayNight::Hour * 60.f) % 1440;
	Y = Section(*FString::Printf(TEXT("Tageszeit  %02d:%02d Uhr"), Minutes / 60, Minutes % 60), Y);
	static const float Hours[5] = { 7.2f, 12.f, 16.f, 17.9f, 22.f }, Speeds[4] = { 0.f, 1.f, 30.f, 120.f };
	int32 Time = -1, Speed = -1;
	for (int32 i = 0; i < 5; ++i) if (FMath::Abs(AFlightDayNight::Hour - Hours[i]) < 0.1f) Time = i;
	for (int32 i = 0; i < 4; ++i) if (FMath::IsNearlyEqual(AFlightDayNight::Speed, Speeds[i])) Speed = i;
	Y = Segments({ TEXT("Morgen"), TEXT("Mittag"), TEXT("Nachmittag"), TEXT("Abendrot"), TEXT("Nacht") }, TEXT("tod_"), Time, Cx, Y, Cw) + 8.f;
	Label(TEXT("Die Zeit"), Cx + 4.f, Y + 22.f, 20.f, White);
	Y = Segments({ TEXT("steht"), TEXT("läuft echt"), TEXT("30 × schneller"), TEXT("120 × schneller") }, TEXT("tspd_"), Speed, Cx + 96.f, Y, Cw - 96.f) + 18.f;

	if (P->Telemetry)
	{
		const FSpeedSeatTelemetry& T = *P->Telemetry;
		Y = Section(TEXT("SpeedSeat"), Y);
		Y = Toggle(TEXT("Sitz bewegt sich mit"), FString(), "seat_toggle", T.bEnabled, Y);
		Y = Stepper(TEXT("Stärke der Bewegung"), FString(), "seat_down", "seat_up", Whole(T.Strength * 100.f) + TEXT(" %"), T.Strength / 1.5f, Y) + 8.f;
	}
	if (const AFlightEggs* Eg = AFlightEggs::Get(GetWorld()))
		Fit(FString::Printf(TEXT("%d von %d Überraschungen auf der Insel gefunden – tief fliegen lohnt sich"), Eg->Found.Num(), Eg->Eggs.Num()), Cx + 4.f, Y + 12.f, Cw - 8.f, 18.f, Dim);
}

void AFlightHUD::DrawChoosePage(ACessnaPawn* P)
{
	Title(TEXT("Womit willst du los?"), TEXT("Nach der Wahl geht es sofort los. Wechseln geht jederzeit hier im Menü."));
	float Y = Top;
	int32 Number = 1;
	const float H = 124.f;
	for (const FCraftInfo& C : CraftList())
	{
		const bool bNow = C.Craft == P->Craft(), bHover = Hovered(Cx, Y, Cw, H);
		const float K = bHover || CraftId(C) == Focus ? 1.8f : 0.8f;
		FCanvasPen Pen;
		Pen.RoundBox(Cx * Scale, Y * Scale, Cw * Scale, H * Scale, 8.f * Scale, KeyTop * K, KeyBottom * K);
		Pen.Flush(Canvas);
		const float Pw = 200.f, Ph = H - 12.f, Tx = Cx + Pw + 28.f;
		if (UTexture2D* T = Picture(FString::Printf(TEXT("vehicle_%s_s"), C.Key))) DrawPicture(T, Cx + 6.f, Y + 6.f, Pw, Ph);
		else DrawCraftIcon(C.Craft, Cx + 6.f + Pw * 0.5f, Y + H * 0.5f, 38.f, Dim);
		if (bNow)
		{
			Pen.RoundFrame(Cx * Scale, Y * Scale, Cw * Scale, H * Scale, 8.f * Scale, 2.5f * Scale, Accent, Accent);
			Pen.Flush(Canvas);
		}
		const float Nw = Label(C.Name, Tx, Y + 32.f, 27.f, White, true);
		if (bNow) Label(TEXT("deine Wahl"), Tx + Nw + 14.f, Y + 33.f, 18.f, Accent, true);
		Wrap(C.About, Tx, Y + 66.f, Cw - Pw - 90.f, 19.f, FLinearColor(0.70f, 0.78f, 0.88f), 25.f);
		KeyCap(FString::FromInt(Number++), Cx + Cw - 42.f, Y + 32.f, 18.f);
		Hit(CraftId(C), Cx, Y, Cw, H);
		Y += H + 10.f;
	}
}

void AFlightHUD::DrawGraphicsPage(ACessnaPawn* P)
{
	Title(TEXT("Grafik"), TEXT("Welche Stufe passt zu deinem PC? Die Änderung siehst du sofort rechts."));
	struct FStep { const TCHAR* For; const TCHAR* What; };
	static const FStep Steps[5] = {
		{ TEXT("Für ältere Laptops, zum Beispiel mit GTX 965M"), TEXT("Läuft am flüssigsten, mit einfachem Licht") },
		{ TEXT("Für normale Gaming-Laptops, zum Beispiel mit RTX 3050"), TEXT("Schönes Licht und Wolken, weniger Pflanzen") },
		{ TEXT("Für schnelle Gaming-PCs, zum Beispiel mit RTX 4060"), TEXT("Mehr Pflanzen, feinere Schatten und Spiegelungen") },
		{ TEXT("Für sehr schnelle Gaming-PCs, zum Beispiel mit RTX 4070 Ti"), TEXT("Dichter Wald und Details bis weit in die Ferne") },
		{ TEXT("Für Fotos und Videos"), TEXT("Alles auf Maximum, auch auf teuren PCs oft nicht flüssig") } };
	const int32 Cur = FFlightGraphics::CurrentPreset();
	float Y = Top;
	const float H = 70.f;
	for (int32 i = 0; i < 5; ++i)
	{
		const bool bOn = i == Cur;
		const float K = Hovered(Cx, Y, Cw, H) ? 1.9f : 1.f;
		FCanvasPen Pen;
		Pen.RoundBox(Cx * Scale, Y * Scale, Cw * Scale, H * Scale, 8.f * Scale, KeyTop * K, KeyBottom * K);
		if (bOn) Pen.RoundFrame(Cx * Scale, Y * Scale, Cw * Scale, H * Scale, 8.f * Scale, 2.5f * Scale, Accent, Accent);
		Pen.RoundFrame((Cx + 18.f) * Scale, (Y + H * 0.5f - 11.f) * Scale, 22.f * Scale, 22.f * Scale, 11.f * Scale, 2.f * Scale, bOn ? Accent : Dim, bOn ? Accent : Dim);
		if (bOn) Pen.Disk(FVector2D(Cx + 29.f, Y + H * 0.5f) * Scale, 6.f * Scale, Accent);
		Pen.Flush(Canvas);
		Label(FFlightGraphics::PresetNames()[i].ToString(), Cx + 58.f, Y + H * 0.5f, 23.f, White, true);
		Fit(Steps[i].For, Cx + 156.f, Y + 24.f, Cw - 172.f, 19.f, White);
		Fit(Steps[i].What, Cx + 156.f, Y + 48.f, Cw - 172.f, 17.f, Dim);
		Hit(Id(TEXT("gfx_"), i), Cx, Y, Cw, H);
		Y += H + 6.f;
	}
	Y += 4.f;
	Button(TEXT("Passende Stufe automatisch finden"), "gfx_auto", Cx, Y, Cw, 46.f);
	Y = Section(TEXT("Feineinstellung"), Y + 60.f);
	const float Res = FFlightGraphics::GetResolutionScale();
	Y = Stepper(TEXT("Bildschärfe"), TEXT("Weniger = flüssiger, aber weicher"), "res_down", "res_up", Whole(Res) + TEXT(" %"), Res / 100.f, Y);
	Y = Toggle(TEXT("Ruhiges Bild (VSync)"), TEXT("Verhindert waagrechte Risse, kann etwas langsamer sein"), "vsync", FFlightGraphics::GetVSync(), Y);
	const bool bLowest = FFlightGraphics::CurrentPreset() == 0;
	const TCHAR* Verdict = FpsSmoothed >= 50.f ? TEXT("läuft flüssig")
		: FpsSmoothed >= 33.f ? (bLowest ? TEXT("geht gut") : TEXT("geht gut, eine Stufe niedriger ist flüssiger"))
		: bLowest ? TEXT("ruckelt, weniger Bildschärfe hilft") : TEXT("ruckelt, nimm eine Stufe niedriger");
	Fit(FString::Printf(TEXT("Gerade %.0f Bilder pro Sekunde – %s"), FpsSmoothed, Verdict), Cx + 4.f, Y + 12.f, Cw - 8.f, 18.f, FpsSmoothed < 33.f ? Warn : Dim);
}

void AFlightHUD::DrawSoundPage(ACessnaPawn* P)
{
	Title(TEXT("Ton"), TEXT("Auf dieser Seite läuft der Ton weiter, damit du die Regler hörst."));
	const FlightAudio::FVolumes& V = FlightAudio::FVolumes::Get();
	struct FRow { const TCHAR* Name; const TCHAR* Sub; float Val; const TCHAR* Key; };
	const FRow Rows[] = { { TEXT("Gesamt"), TEXT("Alles zusammen"), V.Master, TEXT("master") }, { TEXT("Motor und Propeller"), TEXT("Motor, Turbine, Propeller"), V.Engine, TEXT("engine") },
		{ TEXT("Effekte"), TEXT("Wind, Reifen, Klappen, Warnton"), V.Effects, TEXT("effects") }, { TEXT("Umgebung"), TEXT("Brandung, Tiere, Dorf"), V.Ambience, TEXT("ambience") },
		{ TEXT("Klicks"), TEXT("Schalter und Hebel"), V.Ui, TEXT("ui") } };
	float Y = Section(TEXT("Lautstärke"), Top);
	for (const FRow& R : Rows)
	{
		const FString Set = FString::Printf(TEXT("vol_to_%s_"), R.Key);
		Y = Stepper(R.Name, R.Sub, FName(*FString::Printf(TEXT("vol_dn_%s"), R.Key)), FName(*FString::Printf(TEXT("vol_up_%s"), R.Key)), Whole(R.Val * 100.f) + TEXT(" %"), R.Val, Y, *Set) + 4.f;
	}
}

void AFlightHUD::DrawAdvancedPage(ACessnaPawn* P)
{
	Title(TEXT("Erweitert"), TEXT("Für Neugierige und zur Fehlersuche."));
	float Y = Section(TEXT("Instrumente im Spiel"), Top);
	Y = Segments({ TEXT("Kompakt"), TEXT("Ausführlich") }, TEXT("hudall_"), bAllInstruments ? 1 : 0, Cx, Y, Cw, 46.f) + 14.f;
	Fit(TEXT("Ausführlich zeigt auch Lage, Trimmung, Bildrate und die Werte für den Sitz."), Cx + 4.f, Y, Cw - 8.f, 18.f, Dim);
	auto Fact = [&](const TCHAR* Name, const FString& Value)
	{
		Label(Name, Cx + 4.f, Y + 12.f, 19.f, Dim);
		Fit(Value, Cx + 210.f, Y + 12.f, Cw - 214.f, 19.f, White);
		Y += 34.f;
	};
	if (P->Telemetry)
	{
		Y = Section(TEXT("Verbindung zum SpeedSeat"), Y + 36.f);
		Fact(TEXT("Adresse"), FString::Printf(TEXT("UDP %s, Port %d"), *P->Telemetry->Host, P->Telemetry->Port));
		Fact(TEXT("Format"), TEXT("Bewegungsdaten wie F1 25"));
		Fact(TEXT("Zustand"), !P->Telemetry->bEnabled ? TEXT("ausgeschaltet") : P->Telemetry->bLastSendOk ? TEXT("sendet") : TEXT("kann nicht senden"));
		Fact(TEXT("Stärke je Achse"), TEXT("Datei Saved/settings.ini, Abschnitt [telemetry]"));
	}
	Y = Section(TEXT("Grafik"), Y + 20.f);
	static const TCHAR* Tech[5] = { TEXT("ohne Lumen und Wolken, FXAA"), TEXT("Lumen, Wolken, TAA"), TEXT("Lumen, Nanite, virtuelle Schatten, TSR"), TEXT("wie Hoch, volle Vegetation und Sichtweite"), TEXT("wie Episch, Lumen mit Raytracing (RTX)") };
	Fact(TEXT("Grafikkarte"), FFlightGraphics::RhiDescription());
	Fact(TEXT("Stufe"), FString::Printf(TEXT("%s: %s"), *FFlightGraphics::PresetNames()[FFlightGraphics::CurrentPreset()].ToString(), Tech[FFlightGraphics::CurrentPreset()]));
	Fact(TEXT("Auflösung"), FString::Printf(TEXT("%.0f × %.0f, 3D-Bild mit %.0f %%"), Canvas->ClipX, Canvas->ClipY, FFlightGraphics::GetResolutionScale()));
	Fact(TEXT("Bildrate"), FString::Printf(TEXT("%.0f Bilder pro Sekunde"), FpsSmoothed));
	Y = Section(TEXT("Wenn das Spiel nicht startet"), Y + 20.f);
	Wrap(TEXT("Start-FlightSim.bat compat startet mit DirectX 11 statt 12. Das hilft bei älteren Grafikkarten."), Cx + 4.f, Y + 12.f, Cw - 8.f, 19.f, White, 28.f);
}

void AFlightHUD::BindingCell(const FString& Text, FName Box, float X, float Y, float W, float H, bool bListening, bool bUsed, bool bDouble)
{
	const bool bHover = Hovered(X, Y, W, H);
	const FLinearColor Line = bListening ? Accent : bUsed ? Good : bHover ? White : bDouble ? Warn : Fade(Edge, 0.28f);
	const FLinearColor Fill = bListening ? Accent : bUsed ? FLinearColor(0.02f, 0.22f, 0.07f) : bDouble ? FLinearColor(0.30f, 0.015f, 0.015f) : bHover ? KeyTop * 2.2f : KeyTop * 1.3f;
	FCanvasPen Pen;
	Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, 6 * Scale, Fill);
	Pen.RoundFrame(X * Scale, Y * Scale, W * Scale, H * Scale, 6 * Scale, FMath::Max(1.f, 1.4f * Scale), Line, Line);
	Pen.Flush(Canvas);
	if (bListening) Fit(TEXT("wartet …"), X + W * 0.5f, Y + H * 0.5f, W - 12.f, 18.f, Ink, true, 0.5f);
	else if (Text.IsEmpty()) Fit(TEXT("+ zuweisen"), X + W * 0.5f, Y + H * 0.5f, W - 12.f, 17.f, Fade(Dim, 0.75f), false, 0.5f);
	else Fit(Text, X + W * 0.5f, Y + H * 0.5f, W - 12.f, 18.f, White, false, 0.5f);
	AddHitBox(FVector2D(X * Scale, Y * Scale), FVector2D(W * Scale, H * Scale), Box, true);
}

void AFlightHUD::DrawControlsPage(ACessnaPawn* P)
{
	using ECapture = FFlightControlsInput::ECapture;
	FFlightControlsInput& In = P->Input;
	APlayerController* Pc = GetOwningPlayerController();
	const TArray<FString> Wheels = In.WheelNames();
	if (ControlsDevice < 0) ControlsDevice = Wheels.Num() ? 1 : 0;
	const bool bWheel = ControlsDevice == 1;
	Title(TEXT("Steuerung"), bWheel ? (Wheels.Num() ? FString::Join(Wheels, TEXT(", ")) : FString(TEXT("Gerade ist kein Lenkrad oder Joystick angeschlossen."))) : FString(TEXT("Was du gerade drückst, leuchtet grün.")));

	const TArray<FFlightControlsInput::FDouble> Doubles = In.DoubleBindings();
	auto IsDouble = [&](ECapture Kind, FName A) { return Doubles.ContainsByPredicate([&](const FFlightControlsInput::FDouble& D) { return D.Kind == Kind && D.Actions.Contains(A); }); };

	// what to do, or what just happened: always two lines high, so the rows below never move
	float Y = Top - 6.f;
	FString Say;
	FLinearColor Fill = Fade(KeyTop, 0.5f), Ink2 = White;
	if (In.IsCapturing())
	{
		const FName T = In.CaptureTarget();
		const FString What = FFlightControlsInput::ActionLabel(T);
		if (In.CaptureWhat() == ECapture::Key) Say = FString::Printf(TEXT("Drücke jetzt die neue Taste für „%s“."), *What);
		else if (In.CaptureWhat() == ECapture::Button) Say = FString::Printf(TEXT("Drücke jetzt am Lenkrad oder Joystick den Knopf für „%s“."), *What);
		else if (T == FName("roll")) Say = TEXT("Drehe das Lenkrad (oder den Joystick) jetzt nach RECHTS.");
		else if (T == FName("pitch")) Say = TEXT("Ziehe den Joystick jetzt zu dir (Nase hoch).");
		else if (T == FName("yaw")) Say = TEXT("Bewege das Seitenruder jetzt nach RECHTS.");
		else Say = FString::Printf(TEXT("Tritt jetzt das Pedal für „%s“ ganz durch."), *What);
		Say += FString::Printf(TEXT(" Noch %.0f s, Esc bricht ab."), In.CaptureSecondsLeft());
		Fill = Accent;
		Ink2 = Ink;
	}
	else if (!In.LastCaptureText.IsEmpty()) { Say = In.LastCaptureText; Ink2 = In.bLastCaptureOk ? Good : White; }
	else if (Doubles.Num())
	{
		for (const FFlightControlsInput::FDouble& D : Doubles)
		{
			TArray<FString> Names;
			for (const FName& A : D.Actions) Names.Add(FString::Printf(TEXT("„%s“"), *FFlightControlsInput::ActionLabel(A)));
			Say += FString::Printf(TEXT("%s%s = %s"), Say.IsEmpty() ? TEXT("") : TEXT("; "), *D.Name, *FString::Join(Names, TEXT(" und ")));
		}
		Say = TEXT("Doppelt belegt: ") + Say + TEXT(". Zum Ändern auf ein rotes Feld klicken.");
		Fill = FLinearColor(0.30f, 0.015f, 0.015f);
	}
	else Say = TEXT("Zum Ändern auf ein Feld klicken und dann die neue Taste drücken.");
	FCanvasPen Pen;
	Pen.RoundBox(Cx * Scale, Y * Scale, Cw * Scale, 58.f * Scale, 8.f * Scale, Fill);
	Pen.Flush(Canvas);
	const float Sw = TextWidth(Say, 19.f);
	if (Sw <= Cw - 32.f) Label(Say, Cx + 16.f, Y + 29.f, 19.f, Ink2);
	else
	{
		// two lines; very long lists of doubles get smaller
		const float Px = FMath::Clamp(19.f * 1.85f * (Cw - 32.f) / Sw, 11.f, 18.f);
		Wrap(Say, Cx + 16.f, Y + 17.f, Cw - 32.f, Px, Ink2, 24.f);
	}
	Y += 70.f;

	Y = Segments({ TEXT("Tastatur"), TEXT("Lenkrad / Joystick") }, TEXT("ctldev_"), ControlsDevice, Cx, Y, Cw, 44.f) + 8.f;
	// a red dot where a double binding hides on the other half
	for (int32 i = 0; i < 2; ++i)
		if (Doubles.ContainsByPredicate([&](const FFlightControlsInput::FDouble& D) { return (D.Kind != ECapture::Key) == (i == 1); }))
		{
			Pen.Disk(FVector2D(Cx + (i + 1) * (Cw + 6.f) * 0.5f - 24.f, Y - 30.f) * Scale, 6.f * Scale, Warn);
			Pen.Flush(Canvas);
		}

	// only the groups that have a row for this vehicle
	TArray<TArray<const FControlRow*>> Groups;
	for (const FControlRow& R : ControlRows())
	{
		if (R.Group) Groups.AddDefaulted();
		if (RowLabel(R, P->Craft(), In.IsLatchThrottle())) Groups.Last().Add(&R);
	}
	const FString GroupNames[] = { P->IsJeep() ? TEXT("Fahren") : P->IsWalker() ? TEXT("Laufen") : TEXT("Fliegen"), P->IsJeep() || P->IsToy() ? TEXT("Gas und Bremse") : P->IsJet() ? TEXT("Gas, Bremse, Fahrwerk") : TEXT("Gas, Bremse, Klappen"), TEXT("Ansicht und Spiel") };
	int32 Used = 0;
	for (const TArray<const FControlRow*>& G : Groups) Used += G.Num() > 0;
	if (!Groups.IsValidIndex(ControlsGroup) || Groups[ControlsGroup].Num() == 0) ControlsGroup = 0;
	const float Gw = (Cw - 6.f * (Used - 1)) / FMath::Max(Used, 1);
	float Gx = Cx;
	for (int32 i = 0; i < Groups.Num(); ++i)
	{
		if (!Groups[i].Num()) continue;
		Button(GroupNames[FMath::Min(i, 2)], Id(TEXT("ctlgrp_"), i), Gx, Y, Gw, 44.f, i == ControlsGroup);
		Gx += Gw + 6.f;
	}
	Y += 54.f;

	const float RowH = 45.f, CellH = 35.f, CellX = Cx + 262.f, CellsW = Cw - 262.f - 8.f, CellGap = 6.f;
	const float CellW = bWheel ? (CellsW - 2.f * CellGap) / 3.f : (CellsW - CellGap) / 2.f;
	int32 N = 0;
	for (const FControlRow* Row : Groups[ControlsGroup])
	{
		const FControlRow& R = *Row;
		Pen.RoundBox(Cx * Scale, Y * Scale, Cw * Scale, (RowH - 2.f) * Scale, 6.f * Scale, Fade(KeyTop, Hovered(Cx, Y, Cw, RowH - 2.f) ? 1.1f : N % 2 ? 0.25f : 0.6f));
		Pen.Flush(Canvas);
		++N;
		const float Cy = Y + (RowH - 2.f - CellH) * 0.5f;
		Fit(RowLabel(R, P->Craft(), In.IsLatchThrottle()), Cx + 14.f, Y + RowH * 0.5f - 1.f, 240.f, 19.f, White);
		float X = CellX;
		if (!bWheel && R.A == FName("pause")) { Fit(TEXT("Esc (immer)"), X + CellW * 0.5f, Cy + CellH * 0.5f, CellW - 12.f, 18.f, Dim, false, 0.5f); X += CellW + CellGap; }
		if (bWheel && !R.Axis.IsNone())
		{
			float V = 0.f;
			BindingCell(In.AxisText(R.Axis), FName(*(TEXT("bindaxis_") + R.Axis.ToString())), X, Cy, CellW, CellH, In.IsCapturing(R.Axis, ECapture::Axis), false, IsDouble(ECapture::Axis, R.Axis));
			if (In.AxisPosition(R.Axis, V))
			{
				// where the wheel / pedal is right now
				Pen.RoundBox((X + 6.f + (FMath::Clamp(V, -1.f, 1.f) + 1.f) * 0.5f * (CellW - 26.f)) * Scale, (Cy + CellH - 7.f) * Scale, 14.f * Scale, 4.f * Scale, 2.f * Scale, Good);
				Pen.Flush(Canvas);
			}
			X += CellW + CellGap;
		}
		for (const FName& A : { R.A, R.B })
		{
			if (A.IsNone()) continue;
			if (!bWheel)
			{
				if (A == FName("pause") && In.KeyText(A).IsEmpty()) continue;
				bool bDown = false;
				for (const FKey& K : In.KeysOf(A)) bDown |= Pc && Pc->IsInputKeyDown(K);
				BindingCell(In.KeyText(A), FName(*(TEXT("bindkey_") + A.ToString())), X, Cy, CellW, CellH, In.IsCapturing(A, ECapture::Key), bDown, IsDouble(ECapture::Key, A));
				X += CellW + CellGap;
			}
			else if (const FString Btn = In.ButtonText(A); R.bButtons || !Btn.IsEmpty())
			{
				BindingCell(Btn, FName(*(TEXT("bindbtn_") + A.ToString())), X, Cy, CellW, CellH, In.IsCapturing(A, ECapture::Button), In.IsButtonHeld(A), IsDouble(ECapture::Button, A));
				X += CellW + CellGap;
			}
		}
		// the same as the key, for everyone who does not know the key
		if (R.A == FName("wheel_reset"))
			Button(In.CalibrationTime > 0.f ? TEXT("Füße weg von den Pedalen …") : bWheel ? TEXT("Jetzt einlernen (Füße weg von den Pedalen)") : TEXT("Jetzt einlernen"), "wheel_reset", X, Cy, CellX + CellsW - X, CellH);
		Y += RowH;
	}

	Y = 834.f;
	auto Switch = [&](const TCHAR* Name, FName Box, bool bOn, float X)
	{
		Button(FString::Printf(TEXT("%s: %s"), Name, OnOff(bOn)), Box, X, Y, HalfW, 42.f, bOn);
	};
	Switch(TEXT("Lenkrad lenkt am Boden"), "opt_wheel_ground", In.bWheelSteersGround, Cx);
	Switch(TEXT("Lenkrad steuert Seitenruder"), "opt_wheel_air", In.bWheelRudderAir, Cx + HalfW + Gap);
	const bool bSure = FPlatformTime::Seconds() - ResetAskedAt < 5.0;
	Button(bSure ? TEXT("Wirklich alles? Nochmal klicken") : TEXT("Alles auf Standard zurücksetzen"), "controls_reset", Cx + Cw - HalfW, FootY - 22.f, HalfW, 48.f, bSure);
	Fit(TEXT("Steuert das Lenkrad das Seitenruder, dann auch in der Luft."), Cx + 4.f, Y + 64.f, Cw - 8.f, 18.f, Dim);
	if (In.IsCapturing() && Pc && Pc->WasInputKeyJustPressed(EKeys::Escape)) In.CancelCapture();
}

// ------------------------------------------------------------------ keys, wheel, clicks ---

void AFlightHUD::NavigateMenu(ACessnaPawn* P)
{
	const APlayerController* Pc = GetOwningPlayerController();
	// the controls page listens to keys, wheel and buttons itself
	if (!Pc || Page == EPage::Controls || P->Input.IsCapturing()) { bNavReady = false; return; }
	if (FocusPage != Page || !bNavReady)
	{
		FocusPage = Page;
		Focus = Page == EPage::Choose ? CraftId(CraftInfo(P->Craft())) : Page == EPage::Start ? FName("start_runway") : Page == EPage::Main ? FName("resume")
			: Page == EPage::Graphics ? Id(TEXT("gfx_"), FFlightGraphics::CurrentPreset()) : Page == EPage::Sound ? FName("vol_dn_master") : Id(TEXT("hudall_"), bAllInstruments ? 1 : 0);
	}
	// the mouse takes the focus along when it moves, so only one thing is ever marked
	FVector2D Mouse(-1, -1);
	if (Pc->GetMousePosition(Mouse.X, Mouse.Y) && !Mouse.Equals(MouseLast, 1.0))
	{
		if (MouseLast.X >= 0) for (const FMenuItem& I : Items) if (Hovered(I.Pos.X, I.Pos.Y, I.Size.X, I.Size.Y)) Focus = I.Id;
		MouseLast = Mouse;
	}

	TSet<FName> Now;
	if (Pc->IsInputKeyDown(EKeys::Down)) Now.Add("down");
	if (Pc->IsInputKeyDown(EKeys::Up)) Now.Add("up");
	if (Pc->IsInputKeyDown(EKeys::Right)) Now.Add("next");
	if (Pc->IsInputKeyDown(EKeys::Left)) Now.Add("prev");
	if (Pc->IsInputKeyDown(EKeys::Enter) || Pc->IsInputKeyDown(EKeys::SpaceBar)) Now.Add("go");
	static const FKey Digits[] = { EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
	static const FKey Pads[] = { EKeys::NumPadOne, EKeys::NumPadTwo, EKeys::NumPadThree, EKeys::NumPadFour, EKeys::NumPadFive, EKeys::NumPadSix, EKeys::NumPadSeven, EKeys::NumPadEight, EKeys::NumPadNine };
	if (Page == EPage::Choose)
	{
		for (int32 i = 0; i < FMath::Min(CraftList().Num(), 9); ++i)
			if (Pc->IsInputKeyDown(Digits[i]) || Pc->IsInputKeyDown(Pads[i])) Now.Add(CraftId(CraftList()[i]));
	}
	const TArray<FString> Wheels = P->Input.WheelNames();
	for (const FJoyDeviceState& D : P->Input.GetDevices())
	{
		if (!Wheels.Contains(D.Name) || D.LiveTime < 0.5f) continue;
		if (D.Pov >= 0) Now.Add(D.Pov > 45 && D.Pov < 225 ? "next" : "prev");      // right and down, left and up
		for (const bool b : D.Buttons) if (b) { Now.Add("go"); break; }
	}
	float Turned = 0.f;
	if (Wheels.Num() > 0 && P->Input.AxisPosition("roll", Turned) && FMath::Abs(Turned) > 0.12f) Now.Add(Turned > 0.f ? "next" : "prev");

	// what was already held when the menu came up (the button that opened it, a turned wheel) waits for its release
	if (!bNavReady) { bNavReady = true; NavHeld = Now; NavRepeat = 1.0e9f; }
	auto Fresh = [&](FName A) { return Now.Contains(A) && !NavHeld.Contains(A); };
	FName Move = NAME_None, Held = NAME_None;
	for (const FName A : { FName("next"), FName("prev"), FName("down"), FName("up") })
	{
		if (Move.IsNone() && Fresh(A)) Move = A;
		if (Held.IsNone() && Now.Contains(A) && NavHeld.Contains(A)) Held = A;
	}
	if (!Move.IsNone()) NavRepeat = 0.55f;
	else if (!Held.IsNone() && (NavRepeat -= FApp::GetDeltaTime()) <= 0.f) { Move = Held; NavRepeat = 0.22f; }
	FName Go = NAME_None;
	for (const FName& A : Now) if (A.ToString().StartsWith(TEXT("craft_")) && !NavHeld.Contains(A)) Go = A;
	if (Fresh("go") && !P->Input.WasPressed("pause")) Go = Focus;
	NavHeld = Now;

	if (!Move.IsNone() && Items.Num() > 0)
	{
		const bool bChoice = Page == EPage::Choose, bRows = !bChoice && (Move == FName("down") || Move == FName("up"));
		const int32 At = Items.IndexOfByPredicate([this](const FMenuItem& I) { return I.Id == Focus; });
		const int32 Step = Move == FName("next") || Move == FName("down") ? 1 : -1;
		if (bRows && At != INDEX_NONE)
		{
			// to the next line, as straight as possible; from the last line to the first and back
			auto Mid = [this](int32 I) { return Items[I].Pos + Items[I].Size * 0.5; };
			const FVector2D From = Mid(At);
			int32 Best = INDEX_NONE, Far = At;
			double BestCost = 1.0e9;
			for (int32 i = 0; i < Items.Num(); ++i)
			{
				const FVector2D D = Mid(i) - From;
				if (D.Y * Step < (Mid(Far).Y - From.Y) * Step - 8.0) Far = i;
				if (D.Y * Step < 14.0) continue;
				// inside a wide button nothing is beside it
				const double Aside = FMath::Max(0.0, FMath::Abs(D.X) - 0.5 * FMath::Max(Items[i].Size.X, Items[At].Size.X));
				const double Cost = FMath::Abs(D.Y) + 0.4 * Aside + 0.01 * FMath::Abs(D.X);
				if (Cost < BestCost) { BestCost = Cost; Best = i; }
			}
			Focus = Items[Best != INDEX_NONE ? Best : Far].Id;
		}
		else
		{
			// on the choice only the choices themselves; the row of tabs is reached from the other pages
			for (int32 k = 1; k <= Items.Num(); ++k)
			{
				const int32 I = ((At == INDEX_NONE ? (Step > 0 ? -1 : 0) : At) + Step * k + 2 * Items.Num()) % Items.Num();
				if (bChoice && !Items[I].Id.ToString().StartsWith(TEXT("craft_"))) continue;
				Focus = Items[I].Id;
				break;
			}
		}
	}
	if (const FMenuItem* I = Items.FindByPredicate([this](const FMenuItem& It) { return It.Id == Focus; }))
	{
		FCanvasPen Pen;
		const float Pulse = 0.80f + 0.20f * FMath::Sin(float(FMath::Fmod(FPlatformTime::Seconds(), 100.0)) * 4.f);
		Pen.RoundFrame((I->Pos.X - 4) * Scale, (I->Pos.Y - 4) * Scale, (I->Size.X + 8) * Scale, (I->Size.Y + 8) * Scale, 11.f * Scale, 2.5f * Scale, Fade(White, Pulse), Fade(White, Pulse));
		Pen.Flush(Canvas);
	}
	if (!Go.IsNone()) NotifyHitBoxClick(Go);
}

bool AFlightHUD::MenuBack()
{
	if (Page == Home) return false;
	NotifyHitBoxClick("back");
	return true;
}

void AFlightHUD::NotifyHitBoxClick(FName Box)
{
	ACessnaPawn* P = Plane();
	if (!P) return;
	const FString S = Box.ToString();
	if (!S.StartsWith(TEXT("bind"))) P->Input.CancelCapture();
	if (S != TEXT("controls_reset")) ResetAskedAt = -100.0;
	if (S.StartsWith(TEXT("page_")) || S == TEXT("back")) P->Input.LastCaptureText.Reset();
	if (S == TEXT("page_choose")) Page = EPage::Choose;
	else if (S == TEXT("back") || S == TEXT("page_home")) Page = Home;
	else if (S == TEXT("resume")) P->SetMenuOpen(false);
	else if (S == TEXT("page_graphics")) Page = EPage::Graphics;
	else if (S == TEXT("page_controls")) Page = EPage::Controls;
	else if (S == TEXT("page_sound")) Page = EPage::Sound;
	else if (S == TEXT("page_advanced")) Page = EPage::Advanced;
	else if (S.StartsWith(TEXT("ctldev_"))) ControlsDevice = FCString::Atoi(*S.RightChop(7));
	else if (S.StartsWith(TEXT("ctlgrp_"))) ControlsGroup = FCString::Atoi(*S.RightChop(7));
	else if (S.StartsWith(TEXT("hudall_")))
	{
		bAllInstruments = S == TEXT("hudall_1");
		const FString Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini"));
		FConfigFile Cfg;
		Cfg.Read(Path);
		Cfg.SetBool(TEXT("hud"), TEXT("all"), bAllInstruments);
		Cfg.Dirty = true;
		Cfg.Write(Path);
	}
	else if (S.StartsWith(TEXT("tod_"))) { static const float H[5] = { 7.2f, 12.f, 16.f, 17.9f, 22.f }; AFlightDayNight::SetHour(H[FCString::Atoi(*S.RightChop(4))]); AFlightDayNight::Save(); }
	else if (S.StartsWith(TEXT("tspd_"))) { static const float Sp[4] = { 0.f, 1.f, 30.f, 120.f }; AFlightDayNight::SetSpeed(Sp[FCString::Atoi(*S.RightChop(5))]); AFlightDayNight::Save(); }
	else if (S.StartsWith(TEXT("vol_")))
	{
		FlightAudio::FVolumes& V = FlightAudio::FVolumes::Get();
		FString Key = S.RightChop(7);      // vol_up_engine, vol_dn_engine, vol_to_engine_7
		int32 To = -1;
		if (S.StartsWith(TEXT("vol_to_"))) { FString Name, Part; Key.Split(TEXT("_"), &Name, &Part); Key = Name; To = FCString::Atoi(*Part); }
		float* Val = Key == TEXT("master") ? &V.Master : Key == TEXT("engine") ? &V.Engine : Key == TEXT("effects") ? &V.Effects : Key == TEXT("ambience") ? &V.Ambience : &V.Ui;
		const float Want = To >= 0 ? To * 0.1f : *Val + (S.StartsWith(TEXT("vol_up_")) ? 0.1f : -0.1f);
		*Val = FMath::Clamp(FMath::RoundToFloat(Want * 10.f) / 10.f, 0.f, 1.f);
		V.Save();
	}
	else if ((S == TEXT("seat_up") || S == TEXT("seat_down")) && P->Telemetry)
	{
		FSpeedSeatTelemetry& T = *P->Telemetry;
		T.Strength = FMath::Clamp(FMath::RoundToFloat((T.Strength + (S == TEXT("seat_up") ? 0.1f : -0.1f)) * 10.f) / 10.f, 0.f, 1.5f);   // the backend caps above
		T.SaveMenuSettings();
	}
	else if (S == TEXT("seat_toggle") && P->Telemetry) { P->Telemetry->bEnabled = !P->Telemetry->bEnabled; P->Telemetry->SaveMenuSettings(); }
	else if (S == TEXT("quit")) UKismetSystemLibrary::QuitGame(this, GetOwningPlayerController(), EQuitPreference::Quit, false);
	else if (S == TEXT("camera")) P->NextCamera();
	else if (S == TEXT("start_runway")) { Page = EPage::Main; P->bAutopilot = false; P->ResetToRunway(); P->SetMenuOpen(false); }
	else if (S == TEXT("start_air")) { Page = EPage::Main; P->bAutopilot = false; P->ResetAirborne(); P->SetMenuOpen(false); }
	else if (S == TEXT("start_tour"))
	{
		Page = EPage::Main;
		P->StartTour();                // until the player takes over (menu: Demo-Autopilot aus) or quits
		P->SetMenuOpen(false);
	}
	else if (S.StartsWith(TEXT("craft_")))
	{
		if (const FCraftInfo* C = FindCraft(S.RightChop(6)))
		{
			// off it goes, always from its normal start
			Page = EPage::Main;
			P->StopTour();
			P->SetCraft(C->Craft, true);
			P->ResetToRunway();
			P->SetMenuOpen(false);
		}
	}
	else if (S == TEXT("start_settings")) Page = EPage::Main;
	else if (S == TEXT("reset_runway")) { P->bAutopilot = false; P->ResetToRunway(); P->SetMenuOpen(false); }
	else if (S == TEXT("reset_air")) { P->ResetAirborne(); P->SetMenuOpen(false); }
	else if (S == TEXT("autopilot")) { if (P->bAutopilot) P->StopTour(); else P->bAutopilot = true; }
	else if (S.StartsWith(TEXT("gfx_")))
	{
		if (S == TEXT("gfx_auto")) FFlightGraphics::AutoDetect();
		else FFlightGraphics::ApplyPreset(FCString::Atoi(*S.RightChop(4)));
	}
	else if (S == TEXT("res_down")) FFlightGraphics::SetResolutionScale(FFlightGraphics::GetResolutionScale() - 5.f);
	else if (S == TEXT("res_up")) FFlightGraphics::SetResolutionScale(FFlightGraphics::GetResolutionScale() + 5.f);
	else if (S == TEXT("vsync")) FFlightGraphics::SetVSync(!FFlightGraphics::GetVSync());
	else if (S.StartsWith(TEXT("bindkey_"))) P->Input.BeginCapture(FName(*S.RightChop(8)), FFlightControlsInput::ECapture::Key);
	else if (S.StartsWith(TEXT("bindaxis_")) || S.StartsWith(TEXT("bindbtn_")))
	{
		if (P->Input.WheelNames().Num() == 0)
		{
			P->Input.CancelCapture();
			P->Input.LastCaptureText = TEXT("Dafür muss das Lenkrad oder der Joystick angeschlossen sein. Tasten der Tastatur gehen auch ohne.");
			P->Input.bLastCaptureOk = false;
		}
		else if (S.StartsWith(TEXT("bindaxis_"))) P->Input.BeginCapture(FName(*S.RightChop(9)), FFlightControlsInput::ECapture::Axis);
		else P->Input.BeginCapture(FName(*S.RightChop(8)), FFlightControlsInput::ECapture::Button);
	}
	else if (S == TEXT("legend")) bLegendPinned = true;
	else if (S == TEXT("wheel_reset")) P->Input.RecalibrateWheel();
	else if (S == TEXT("controls_reset"))
	{
		// a single click must not throw away the player's own bindings
		if (FPlatformTime::Seconds() - ResetAskedAt < 5.0)
		{
			ResetAskedAt = -100.0;
			P->Input.ResetToDefaults();
			P->Input.LastCaptureText = TEXT("Alle Belegungen sind wieder auf Standard.");
			P->Input.bLastCaptureOk = true;
		}
		else ResetAskedAt = FPlatformTime::Seconds();
	}
	else if (S == TEXT("opt_wheel_ground")) P->Input.SetGeneralOption(TEXT("wheel_steers_ground"), P->Input.bWheelSteersGround ? TEXT("false") : TEXT("true"));
	else if (S == TEXT("opt_wheel_air")) P->Input.SetGeneralOption(TEXT("wheel_rudder_air"), P->Input.bWheelRudderAir ? TEXT("false") : TEXT("true"));
}

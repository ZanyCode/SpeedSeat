#include "FlightHUD.h"
#include "CanvasPen.h"
#include "CessnaPawn.h"
#include "ControlRows.h"
#include "FlightEggs.h"
#include "FlightGameMode.h"
#include "HudStyle.h"
#include "HudText.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"

using HudText::EWeight;
using namespace HudStyle;
using namespace ControlTable;

namespace
{
	const TCHAR* CameraName(EFlightCamera C)
	{
		switch (C)
		{
		case EFlightCamera::Cockpit: return TEXT("Cockpit");
		case EFlightCamera::Chase: return TEXT("Verfolger");
		case EFlightCamera::Orbit: return TEXT("Umlauf");
		default: return TEXT("Tower");
		}
	}
}

AFlightHUD::AFlightHUD()
{
	bShowHUD = true;
}

void AFlightHUD::BeginPlay()
{
	Super::BeginPlay();
	FConfigFile Cfg;
	Cfg.Read(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")));
	Cfg.GetBool(TEXT("hud"), TEXT("all"), bAllInstruments);
}

ACessnaPawn* AFlightHUD::Plane() const
{
	return Cast<ACessnaPawn>(GetOwningPawn());
}

float AFlightHUD::TextWidth(const FString& S, float Px, bool bBold) const
{
	return HudText::Width(S, Px * Scale, bBold ? EWeight::SemiBold : EWeight::Medium) / Scale;
}

float AFlightHUD::Label(const FString& S, float X, float Yc, float Px, const FLinearColor& C, bool bBold, float Align, float Shadow, float Spacing)
{
	const EWeight W = bBold ? EWeight::SemiBold : EWeight::Medium;
	HudText::Draw(Canvas, S, X * Scale, Yc * Scale, Px * Scale, C, W, Align, Shadow, Spacing * Scale);
	return HudText::Width(S, Px * Scale, W, Spacing * Scale) / Scale;
}

void AFlightHUD::Fit(const FString& S, float X, float Yc, float W, float Px, const FLinearColor& C, bool bBold, float Align)
{
	const float Tw = TextWidth(S, Px, bBold);
	float Real = Px * Scale;
	if (Tw > W) Real = FMath::FloorToFloat(Real * W / Tw);
	HudText::Draw(Canvas, S, X * Scale, Yc * Scale, Real, C, bBold ? EWeight::SemiBold : EWeight::Medium, Align);
}

float AFlightHUD::Wrap(const FString& S, float X, float Yc, float W, float Px, const FLinearColor& C, float LineH)
{
	TArray<FString> Words;
	S.ParseIntoArray(Words, TEXT(" "));
	FString Line;
	for (const FString& Word : Words)
	{
		const FString Longer = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word;
		if (!Line.IsEmpty() && TextWidth(Longer, Px) > W)
		{
			Label(Line, X, Yc, Px, C);
			Yc += LineH;
			Line = Word;
		}
		else Line = Longer;
	}
	Label(Line, X, Yc, Px, C);
	return Yc + LineH;
}

void AFlightHUD::Panel(float X, float Y, float W, float H, float Alpha)
{
	FCanvasPen Pen;
	const float R = FMath::Min(12.f, H * 0.5f) * Scale;
	Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, R, Fade(GlassTop, Alpha), Fade(GlassBottom, Alpha));
	Pen.RoundFrame(X * Scale, Y * Scale, W * Scale, H * Scale, R, FMath::Max(1.f, Scale), Fade(Edge, 0.24f * Alpha), Fade(Edge, 0.06f * Alpha));
	Pen.Flush(Canvas);
}

bool AFlightHUD::Hovered(float X, float Y, float W, float H) const
{
	float Mx = -1.f, My = -1.f;
	const APlayerController* Pc = GetOwningPlayerController();
	return Pc && Pc->bShowMouseCursor && Pc->GetMousePosition(Mx, My) && Mx >= X * Scale && Mx <= (X + W) * Scale && My >= Y * Scale && My <= (Y + H) * Scale;
}

float AFlightHUD::KeyCap(const FString& S, float X, float Yc, float Px, float Alpha)
{
	const float W = FMath::Max(TextWidth(S, Px, true) + Px, Px * 1.6f), H = Px * 1.55f;
	FCanvasPen Pen;
	Pen.RoundBox(X * Scale, (Yc - H * 0.5f) * Scale, W * Scale, H * Scale, 5 * Scale, Fade(KeyTop * 1.9f, Alpha), Fade(KeyBottom * 1.9f, Alpha));
	Pen.RoundFrame(X * Scale, (Yc - H * 0.5f) * Scale, W * Scale, H * Scale, 5 * Scale, FMath::Max(1.f, Scale), Fade(Edge, 0.45f * Alpha), Fade(Edge, 0.2f * Alpha));
	Pen.Flush(Canvas);
	Label(S, X + W * 0.5f, Yc, Px, Fade(White, Alpha), true, 0.5f);
	return W;
}

void AFlightHUD::Toast(const FString& S, const FLinearColor& C, float Alpha)
{
	const float Px = 21.f, Tw = TextWidth(S, Px, true);
	Panel(FullW * 0.5f - Tw * 0.5f - 28.f, ToastY, Tw + 56.f, 42.f, 0.82f * Alpha);
	FCanvasPen Pen;
	Pen.RoundBox((FullW * 0.5f - Tw * 0.5f - 15.f) * Scale, (ToastY + 12.f) * Scale, 4.f * Scale, 18.f * Scale, 2.f * Scale, Fade(C, Alpha));
	Pen.Flush(Canvas);
	Label(S, FullW * 0.5f + 4.f, ToastY + 21.f, Px, Fade(White, Alpha), true, 0.5f);
	ToastY += 50.f;
}

void AFlightHUD::DrawHUD()
{
	Super::DrawHUD();
	ACessnaPawn* P = Plane();
	if (!P || !Canvas || bNothing) return;
	const float Dt = GetWorld()->GetDeltaSeconds();
	if (Dt > 0.f) FpsSmoothed = FMath::Lerp(FpsSmoothed, 1.f / Dt, 0.05f);

	const bool bMenu = P->IsMenuOpen();
	// the instruments a little larger on small screens, otherwise their text has 10 pixels at 1366 x 768
	Scale = Canvas->ClipY / 1080.f * (bMenu ? 1.f : FMath::GetMappedRangeValueClamped(FVector2f(720.f, 1080.f), FVector2f(1.2f, 1.f), float(Canvas->ClipY)));
	FullW = Canvas->ClipX / Scale;
	FullH = Canvas->ClipY / Scale;
	if (bMenu)
	{
		ToastY = 16.f;
		Items.Reset();
		DrawMenu(P);
		DrawCalibrationNote(P);
		DrawNetNote(P);
		NavigateMenu(P);      // last: it may close the menu
		DrawCurtain();
		return;
	}
	bNavReady = false;
	ToastY = 66.f;
	if (P->Bench)      // -bench: the instruments cost what they cost in the game, and the progress
	{
		if (P->bHudVisible) DrawInstruments(P);
		HudText::Draw(Canvas, P->Bench->Progress(), Canvas->ClipX * 0.5f, 34.f * Scale, 26.f * Scale, FLinearColor::White, HudText::EWeight::SemiBold, 0.5f, 1.f);
		return;
	}
	if (P->IsJet() && P->InCockpitView()) DrawJetHud(P);
	if (P->Input.WasPressed("toggle_legend")) ToggleLegend();
	if (P->bHudVisible) { DrawPlayers(P); DrawInstruments(P); }
	else if (bLegendPinned) DrawLegend(P, 1.f, true);
	DrawDamageNote(P);
	DrawCalibrationNote(P);
	DrawNetNote(P);
	DrawCurtain();
}

void AFlightHUD::DrawNetNote(ACessnaPawn* P)
{
	if (!P->Net) return;
	const float Left = 5.f - float(FPlatformTime::Seconds() - P->Net->MessageTime);
	if (Left > 0.f) Toast(P->Net->Message, P->Net->bMessageGood ? Good : Accent, FMath::Min(Left, 1.f));
}

void AFlightHUD::DrawPlayers(ACessnaPawn* P)
{
	const APlayerCameraManager* Cam = GetOwningPlayerController() ? GetOwningPlayerController()->PlayerCameraManager : nullptr;
	if (!P->Net || !Cam) return;
	const float W = FullW, H = FullH;
	const TArray<FFlightNet::FPeer>& Peers = P->Net->GetPeers();
	for (const FFlightNet::FPeer& Peer : Peers)
	{
		const ACessnaPawn* O = Peer.Pawn.Get();
		if (!O) continue;
		const float Size = O->IsToy() ? 0.3f : O->IsWalker() ? 1.f : O->IsJeep() ? 2.f : 5.f;      // m
		const FVector Top = O->GetActorLocation() + FVector(0, 0, Size * 100.f);
		const float Dist = float(FVector::Dist(O->GetActorLocation(), P->GetActorLocation())) * 0.01f;
		const float Alpha = FMath::Clamp(Dist / (Size * 4.f) - 1.f, 0.f, 0.9f);      // side by side no sign is needed
		if (Alpha <= 0.f) continue;
		const FVector V = Cam->GetCameraRotation().UnrotateVector(Top - Cam->GetCameraLocation());
		float X = 0.f, Y = 0.f;
		bool bInside = false;
		if (V.X > 1.0)
		{
			const FVector S = Canvas->Project(Top, false);
			X = float(S.X) / Scale;
			Y = float(S.Y) / Scale;
			bInside = X > 90.f && X < W - 90.f && Y > 130.f && Y < H - 60.f;
		}
		const FString Name = (Peers.Num() > 1 ? FString::Printf(TEXT("Mitspieler %d"), Peer.Number) : FString(TEXT("Mitspieler")))
			+ (Dist < 1000.f ? FString::Printf(TEXT("  %.0f m"), Dist) : FString::Printf(TEXT("  %.1f km"), Dist * 0.001f));
		FCanvasPen Pen;
		if (bInside)
		{
			const FVector2D Tip(X, Y - 6.f);
			Pen.Tri(Tip * Scale, (Tip + FVector2D(-8, -11)) * Scale, (Tip + FVector2D(8, -11)) * Scale, Fade(Good, Alpha));
			Pen.Flush(Canvas);
			Label(Name, X, Y - 30.f, 18, Fade(White, Alpha), true, 0.5f, 1.f);
			continue;
		}
		// out of sight: an arrow on an ellipse shows where to turn
		FVector2D D(V.Y, -V.Z);
		if (D.IsNearlyZero()) D = FVector2D(1, 0);
		D.Normalize();
		const FVector2D At(W * 0.5f + D.X * W * 0.36f, H * 0.47f + D.Y * H * 0.27f), Side(-D.Y, D.X);
		Pen.Tri((At + D * 16.f) * Scale, (At + Side * 10.f) * Scale, (At - Side * 10.f) * Scale, Fade(Good, Alpha));
		Pen.Flush(Canvas);
		Label(Name, float(At.X - D.X * 80.f), float(At.Y - D.Y * 26.f), 19, Fade(White, Alpha), true, 0.5f, 1.f);
	}
}

void AFlightHUD::DrawDamageNote(ACessnaPawn* P)
{
	// The flight goes on whatever is broken; this only names the key, also with the instruments switched off.
	const bool bToy = P->IsToy();
	if (bToy ? !P->Model.IsWreck() : P->Craft() != ECraft::Cessna || !P->Model.Damage.Any()) return;
	FString Key = P->Input.KeyText("reset");
	const FString Button = P->Input.ButtonText("reset");
	if (Key.IsEmpty()) Key = Button;
	else if (!Button.IsEmpty()) Key += TEXT(" / ") + Button;
	const FString S = bToy ? FString(TEXT("Kaputt – am Boden geht es gleich mit einem heilen weiter")) : Key.IsEmpty() ? FString(TEXT("Beschädigt – Esc: Menü, dann neu starten")) : Key + TEXT(": Abbrechen und neu starten");
	Toast(S, Warn);
}

void AFlightHUD::DrawCalibrationNote(ACessnaPawn* P)
{
	const FFlightControlsInput& In = P->Input;
	if (In.CalibrationTime <= -3.f) return;
	const bool bWheel = In.GetDevices().Num() > 0;
	Toast(!bWheel ? TEXT("Kein Lenkrad gefunden") : In.CalibrationTime > 0.f ? TEXT("Pedale loslassen …") : TEXT("Pedale sind neu eingelernt"),
		!bWheel || In.CalibrationTime > 0.f ? Accent : Good);
}

void AFlightHUD::DrawCraftIcon(ECraft Craft, float Cx, float Cy, float Size, const FLinearColor& C)
{
	// seen from above, the jeep and the walker from the side; unit square -1..1
	FCanvasPen Pen;
	auto At = [&](float X, float Y) { return FVector2D(Cx + X * Size, Cy + Y * Size) * Scale; };
	auto Shape = [&](std::initializer_list<FVector2f> Pts, bool bMirror)
	{
		TArray<FVector2D> P, Q;
		for (const FVector2f& V : Pts) { P.Add(At(V.X, V.Y)); Q.Add(At(-V.X, V.Y)); }
		Pen.Convex(P, C);
		if (bMirror) Pen.Convex(Q, C);
	};
	const float Lw = Size * Scale;
	switch (Craft)
	{
	case ECraft::Jet:
		Shape({ { 0, -1.f }, { 0.11f, -0.62f }, { 0.15f, 0.85f }, { -0.15f, 0.85f }, { -0.11f, -0.62f } }, false);
		Shape({ { 0.13f, -0.25f }, { 0.82f, 0.62f }, { 0.82f, 0.74f }, { 0.13f, 0.74f } }, true);
		Shape({ { 0.10f, -0.62f }, { 0.36f, -0.42f }, { 0.36f, -0.34f }, { 0.10f, -0.42f } }, true);
		break;
	case ECraft::Jeep:
		Shape({ { -0.95f, 0.f }, { 0.95f, 0.f }, { 0.95f, 0.38f }, { -0.95f, 0.38f } }, false);
		Pen.Line(At(-0.80f, 0.f), At(-0.72f, -0.52f), C, 0.09f * Lw);
		Pen.Line(At(-0.76f, -0.52f), At(0.18f, -0.52f), C, 0.11f * Lw);
		Pen.Line(At(0.14f, -0.52f), At(0.34f, 0.f), C, 0.09f * Lw);
		Pen.Disk(At(-0.55f, 0.42f), 0.27f * Lw, C);
		Pen.Disk(At(0.55f, 0.42f), 0.27f * Lw, C);
		break;
	case ECraft::Walker:
		Pen.Disk(At(0.05f, -0.76f), 0.19f * Lw, C);
		Pen.Line(At(0.f, -0.48f), At(-0.04f, 0.12f), C, 0.26f * Lw);
		Pen.Line(At(-0.02f, 0.08f), At(0.30f, 0.50f), C, 0.16f * Lw);
		Pen.Line(At(0.30f, 0.46f), At(0.28f, 0.95f), C, 0.15f * Lw);
		Pen.Line(At(-0.04f, 0.08f), At(-0.20f, 0.52f), C, 0.16f * Lw);
		Pen.Line(At(-0.18f, 0.50f), At(-0.50f, 0.88f), C, 0.15f * Lw);
		Pen.Line(At(0.f, -0.44f), At(0.36f, -0.10f), C, 0.12f * Lw);
		Pen.Line(At(0.f, -0.44f), At(-0.36f, -0.06f), C, 0.12f * Lw);
		break;
	default:
	{
		// Cessna; the model plane smaller, with its propeller turning circle
		const float K = Craft == ECraft::Toy ? 0.78f : 1.f;
		Shape({ { 0.f, -0.82f * K }, { 0.13f * K, -0.70f * K }, { 0.13f * K, 0.05f * K }, { 0.05f * K, 0.80f * K }, { -0.05f * K, 0.80f * K }, { -0.13f * K, 0.05f * K }, { -0.13f * K, -0.70f * K } }, false);
		Shape({ { -1.f * K, -0.38f * K }, { 1.f * K, -0.38f * K }, { 0.94f * K, -0.10f * K }, { -0.94f * K, -0.10f * K } }, false);
		Shape({ { -0.36f * K, 0.60f * K }, { 0.36f * K, 0.60f * K }, { 0.32f * K, 0.78f * K }, { -0.32f * K, 0.78f * K } }, false);
		Pen.Line(At(-0.34f * K, -0.84f * K), At(0.34f * K, -0.84f * K), C, 0.07f * Lw);
		if (Craft == ECraft::Toy) Pen.Arc(At(0.f, 0.f), 0.98f * Lw, 0.05f * Lw, 0.f, 360.f, Fade(C, 0.5f), Fade(C, 0.5f));
	}
	}
	Pen.Flush(Canvas);
}

// ------------------------------------------------------------------ instruments ---

namespace
{
	constexpr float PanelW = 366.f, PanelH = 116.f, Margin = 24.f;
	FString Signed(float V, int32 Digits = 0)
	{
		// no "-0"; a real minus sign
		const float Unit = Digits ? 10.f : 1.f, R = FMath::RoundToFloat(V * Unit) / Unit;
		if (R == 0.f) return Digits ? TEXT("0,0") : TEXT("0");
		FString S = Digits ? FString::Printf(TEXT("%.1f"), FMath::Abs(R)) : FString::Printf(TEXT("%.0f"), FMath::Abs(R));
		S.ReplaceInline(TEXT("."), TEXT(","));
		return (R > 0.f ? TEXT("+") : TEXT("\u2212")) + S;
	}
	FString Decimal(float V, int32 Digits) { return FString::Printf(TEXT("%.*f"), Digits, V).Replace(TEXT("."), TEXT(",")); }
}

void AFlightHUD::Cluster(bool bRight, const FString& Number, const TCHAR* Unit, float Part, float RedFrom, bool bHot, const TArray<FReading>& Lines)
{
	const float X = bRight ? FullW - Margin - PanelW : Margin, Y = FullH - Margin - PanelH;
	const float Cx = bRight ? X + PanelW - 80.f : X + 80.f, Lx = bRight ? X + 20.f : X + 166.f, Lw = 180.f;      // room for -12000 ft/min
	Panel(X, Y, PanelW, PanelH, 0.70f);
	const bool bRed = bHot || Part >= RedFrom;
	HudText::DrawNumber(Canvas, Number, Cx * Scale, (Y + 40.f) * Scale, 50.f * Scale, White, EWeight::SemiBold, 0.5f);
	Label(Unit, Cx, Y + 75.f, 16.f, Dim, false, 0.5f);
	FCanvasPen Pen;
	const float Bw = 112.f, Bx = Cx - Bw * 0.5f, By = Y + 94.f;
	Pen.RoundBox(Bx * Scale, By * Scale, Bw * Scale, 5.f * Scale, 2.5f * Scale, Fade(Edge, 0.22f));
	if (RedFrom < 1.f) Pen.RoundBox((Bx + Bw * RedFrom) * Scale, By * Scale, Bw * (1.f - RedFrom) * Scale, 5.f * Scale, 2.5f * Scale, Fade(Warn, 0.55f));
	Part = FMath::Clamp(Part, 0.f, 1.f);
	if (Part > 0.01f) Pen.RoundBox(Bx * Scale, By * Scale, FMath::Max(5.f, Bw * Part) * Scale, 5.f * Scale, 2.5f * Scale, bRed ? Warn : Blue);
	Pen.Line(FVector2D(bRight ? X + PanelW - 154.f : X + 150.f, Y + 18.f) * Scale, FVector2D(bRight ? X + PanelW - 154.f : X + 150.f, Y + PanelH - 18.f) * Scale, Fade(Edge, 0.18f), FMath::Max(1.f, Scale));
	Pen.Flush(Canvas);
	const float Step = 31.f;
	float Ly = Y + PanelH * 0.5f - Step * 0.5f * (Lines.Num() - 1);
	for (const FReading& R : Lines)
	{
		constexpr float Uw = 44.f;      // also without a unit: all values end at the same line
		Label(R.Name, Lx, Ly, 16.f, Dim);
		if (R.Unit) Label(R.Unit, Lx + Lw - Uw + 6.f, Ly, 15.f, Dim);
		HudText::DrawNumber(Canvas, R.Value, (Lx + Lw - Uw) * Scale, Ly * Scale, 22.f * Scale, R.Color, EWeight::SemiBold, 1.f);
		Ly += Step;
	}
}

void AFlightHUD::MoreReadings(bool bRight, const TArray<FReading>& Lines, const FString& Foot)
{
	const int32 Rows = (Lines.Num() + 1) / 2;
	const float H = Rows * 28.f + (Foot.IsEmpty() ? 0.f : 26.f) + 18.f;
	const float X = bRight ? FullW - Margin - PanelW : Margin, Y = FullH - Margin - PanelH - 8.f - H;
	Panel(X, Y, PanelW, H, 0.70f);
	for (int32 i = 0; i < Lines.Num(); ++i)
	{
		const float Lx = X + 20.f + (i % 2) * 172.f, Ly = Y + 23.f + (i / 2) * 28.f;
		Label(Lines[i].Name, Lx, Ly, 16.f, Dim);
		const FString V = Lines[i].Unit ? Lines[i].Value + TEXT(" ") + Lines[i].Unit : Lines[i].Value;
		HudText::DrawNumber(Canvas, V, (Lx + 154.f) * Scale, Ly * Scale, 18.f * Scale, Lines[i].Color, EWeight::SemiBold, 1.f);
	}
	if (!Foot.IsEmpty()) Fit(Foot, X + 20.f, Y + H - 21.f, PanelW - 40.f, 15.f, Dim);
}

float AFlightHUD::Chip(const FString& S, float Right, float Yc, const FLinearColor& C)
{
	const float Px = 16.f, W = HudText::Width(S, Px * Scale, EWeight::SemiBold) / Scale + 24.f;
	FCanvasPen Pen;
	Pen.RoundBox((Right - W) * Scale, (Yc - 14.f) * Scale, W * Scale, 28.f * Scale, 14.f * Scale, C);
	Pen.Flush(Canvas);
	Label(S, Right - W * 0.5f, Yc, Px, C.R > 0.9f && C.G < 0.2f ? White : Ink, true, 0.5f);
	return Right - W - 8.f;
}

void AFlightHUD::DrawCompass(float Heading)
{
	const float Cx = FullW * 0.5f, Y = 16.f, Half = 160.f, PerDeg = 3.2f;
	Panel(Cx - Half - 10.f, Y, 2.f * Half + 20.f, 38.f, 0.62f);
	FCanvasPen Pen;
	auto EdgeFade = [&](float Dx) { return FMath::Clamp((Half - FMath::Abs(Dx)) / 40.f, 0.f, 1.f) * FMath::Clamp((FMath::Abs(Dx) - 26.f) / 12.f, 0.f, 1.f); };
	for (int32 k = FMath::CeilToInt((Heading - Half / PerDeg) / 5.f); k * 5 <= Heading + Half / PerDeg; ++k)
	{
		const float Dx = (k * 5 - Heading) * PerDeg, A = EdgeFade(Dx);
		const int32 Deg = ((k * 5) % 360 + 360) % 360;
		if (Deg % 15 == 0) Pen.Line(FVector2D(Cx + Dx, Y + 37.f) * Scale, FVector2D(Cx + Dx, Y + 32.f) * Scale, Fade(White, A * 0.6f), 1.5f * Scale);
		if (Deg % 30 == 0)
		{
			const bool bMain = Deg % 90 == 0;
			static const TCHAR* Names[4] = { TEXT("N"), TEXT("O"), TEXT("S"), TEXT("W") };
			Label(bMain ? FString(Names[Deg / 90]) : FString::FromInt(Deg), Cx + Dx, Y + 17.f, bMain ? 19.f : 16.f, Fade(bMain ? White : Dim, A), bMain, 0.5f);
		}
	}
	Pen.Convex({ FVector2D(Cx, Y + 32.f) * Scale, FVector2D(Cx + 5.f, Y + 38.f) * Scale, FVector2D(Cx - 5.f, Y + 38.f) * Scale }, White);
	Pen.Flush(Canvas);
	HudText::DrawNumber(Canvas, FString::Printf(TEXT("%03d"), (FMath::RoundToInt(Heading) % 360 + 360) % 360), Cx * Scale, (Y + 17.f) * Scale, 23.f * Scale, White, EWeight::SemiBold, 0.5f);
}

void AFlightHUD::DrawInstruments(ACessnaPawn* P)
{
	const FFlightModel& M = P->Model;
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	if (P->IsWalker()) Heading = FRotator::ClampAxis(static_cast<const FWalkModel&>(P->Model).Walk.HeadingDeg);

	// Key legend, top left: the most important keys by themselves for the first 15 s, all of them with F1.
	HintTimer += GetWorld()->GetDeltaSeconds();
	const float LegendAlpha = bLegendPinned ? 1.f : FMath::Clamp(15.f - HintTimer, 0.f, 1.f);
	if (LegendAlpha > 0.f) DrawLegend(P, LegendAlpha, bLegendPinned);
	// the jet's own head-up display has a heading scale
	if (!(P->IsJet() && P->InCockpitView())) DrawCompass(Heading);

	const float Gas = M.Controls.Throttle * 100.f, High = -M.PosNed.Z, Above = FMath::Max(P->AltitudeAglM, 0.f);
	TArray<FReading> More, MoreRight;
	bool bRightPanel = true;
	const TCHAR* Brake = M.Controls.bParkingBrake ? TEXT("Parkbremse") : M.Controls.Brake > 0.05f ? TEXT("Bremse") : nullptr;
	float ChipX = FullW - Margin;
	const float ChipY = FullH - Margin - PanelH - 24.f - (bAllInstruments ? (P->IsWalker() || P->IsToy() || P->IsJeep() ? 52.f : 80.f) : 0.f);
	if (P->IsWalker())
	{
		const FWalkModel& Wm = P->Model;
		const float Kmh = Wm.VelBody.Size() * 3.6f;
		TArray<FReading> L = { { TEXT("Höhe"), Whole(FMath::Max(-(Wm.PosNed.Z + FWalkModel::BodyCentre), 0.0)), TEXT("m"), White } };
		if (const TCHAR* Ground = Wm.bSwimming ? TEXT("schwimmt") : Wm.WaterDepth > 0.1f ? TEXT("watet") : Wm.Mud > 0.4f ? TEXT("Sumpf") : nullptr) L.Add({ TEXT("Boden"), Ground, nullptr, White });
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 30.f, 2.f, false, L);
		if (P->CanGetIn()) Toast(P->Input.KeyText("use") + TEXT(": Einsteigen"), Good);
		bRightPanel = false;
	}
	else if (P->IsJeep())
	{
		const FJeepModel& J = P->Model;
		const float Kmh = FMath::Abs(J.SpeedKmh());
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 160.f, 2.f, false, { { TEXT("Höhe"), Whole(High), TEXT("m"), White },
			{ TEXT("Steigung"), Signed(Pitch), TEXT("°"), White }, { TEXT("Schräglage"), Signed(Roll), TEXT("°"), White } });
		Cluster(true, Whole(J.EngineRpm), TEXT("U/min"), J.EngineRpm / 6000.f, 5000.f / 6000.f, false, { { TEXT("Gang"), J.Gear < 0 ? FString(TEXT("R")) : FString::FromInt(J.Gear), nullptr, White },
			{ TEXT("Gas"), Whole(Gas), TEXT("%"), White } });
		if (M.Controls.bParkingBrake) Brake = TEXT("Handbremse");
		if (J.Tipped > 0.5f) Toast(P->Input.KeyText("flaps_up") + TEXT(": Jeep aufrichten (geht gleich von selbst)"), Accent);
	}
	else if (P->IsToy())
	{
		const float Kmh = M.IasMs * 3.6f;
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 60.f, 2.f, false, { { TEXT("Boden"), Decimal(Above, 1), TEXT("m"), White }, { TEXT("Höhe"), Whole(High), TEXT("m"), White } });
		Cluster(true, Whole(Gas), TEXT("% Gas"), Gas / 100.f, 2.f, false, { { TEXT("Steigen"), Signed(P->VerticalSpeedMs, 1), TEXT("m/s"), White } });
	}
	else
	{
		const float Kt = M.IasMs * 1.9438f;
		Cluster(false, Whole(Kt), TEXT("Knoten"), Kt / (P->IsJet() ? 800.f : 180.f), P->IsJet() ? 2.f : 158.f / 180.f, false, { { TEXT("Höhe"), Whole(High * 3.2808f), TEXT("ft"), White },
			{ TEXT("Boden"), Whole(Above * 3.2808f), TEXT("ft"), White }, { TEXT("Steigen"), Signed(FMath::RoundToFloat(P->VerticalSpeedMs * 19.685f) * 10.f), TEXT("ft/min"), White } });
		More = { { TEXT("Nase"), Signed(Pitch), TEXT("°"), White }, { TEXT("Neigung"), Signed(Roll), TEXT("°"), White }, { TEXT("Anstellw."), Signed(M.AlphaDeg, 1), TEXT("°"), White } };
		if (const FJetModel* J = P->Model.Jet())
		{
			const bool bBurner = J->Afterburner > 0.05f, bMoves = J->GearActual > 0.01f && J->GearActual < 0.99f;
			Cluster(true, Whole(M.EngineRpm), TEXT("% Drehzahl"), M.EngineRpm / 110.f, 2.f, bBurner, { { TEXT("Gas"), Whole(Gas), TEXT("%"), White },
				{ TEXT("Fahrwerk"), bMoves ? TEXT("fährt") : J->GearActual > 0.5f ? TEXT("aus") : TEXT("ein"), nullptr, White }, { TEXT("Last"), Decimal(J->LoadFactor, 1), TEXT("g"), J->LoadFactor > 7.5f ? Warn : White } });
			MoreRight = { { TEXT("Mach"), Decimal(J->Mach, 2), nullptr, White } };
			if (bBurner) ChipX = Chip(TEXT("Nachbrenner"), ChipX, ChipY, Accent);
			if (Brake && !M.Controls.bParkingBrake && !M.bOnGround) Brake = TEXT("Luftbremse");
		}
		else
		{
			Cluster(true, Whole(M.EngineRpm), TEXT("U/min"), M.EngineRpm / 3000.f, 0.9f, false, { { TEXT("Gas"), Whole(Gas), TEXT("%"), White }, { TEXT("Klappen"), Whole(M.FlapsActual * 30.f), TEXT("°"), White } });
			MoreRight = { { TEXT("Höhenr."), Signed(M.Controls.Elevator * 100.f), TEXT("%"), White }, { TEXT("Trimmung"), Signed(M.Controls.Trim * 100.f), TEXT("%"), White } };
			// elevator and trim as bars (the paddles hold their position: you must see where it is)
			const float Bw = 92.f, Bx = FullW - Margin - PanelW - 8.f - Bw, By = FullH - Margin - PanelH, Cy = By + 46.f, Half = 30.f;
			Panel(Bx, By, Bw, PanelH, 0.70f);
			FCanvasPen Pen;
			auto Bar = [&](float V, float X, const TCHAR* Name)
			{
				const float Len = FMath::Clamp(V, -1.f, 1.f) * Half;
				Pen.RoundBox((X - 3) * Scale, (Cy - Half - 3) * Scale, 6 * Scale, (2 * Half + 6) * Scale, 3 * Scale, Fade(Edge, 0.22f));
				if (FMath::Abs(Len) > 0.5f) Pen.Box((X - 3) * Scale, (Cy - FMath::Max(Len, 0.f)) * Scale, 6 * Scale, FMath::Abs(Len) * Scale, Blue);
				Pen.RoundBox((X - 10) * Scale, (Cy - Len - 2.5f) * Scale, 20 * Scale, 5 * Scale, 2.5f * Scale, White);
				Label(Name, X, By + 98.f, 14.f, Dim, false, 0.5f);
			};
			Bar(M.Controls.Elevator, Bx + 26.f, TEXT("Ruder"));
			Bar(M.Controls.Trim, Bx + 67.f, TEXT("Trim"));
			Pen.Flush(Canvas);
		}
	}

	const bool bSeat = P->Telemetry && P->Telemetry->bEnabled && P->Telemetry->bLastSendOk;
	if (bAllInstruments)
	{
		if (More.Num()) MoreReadings(false, More, FString());
		FString Foot = FString::Printf(TEXT("%s  ·  %.0f Bilder/s  ·  %s"), P->IsWalker() ? TEXT("Zu Fuß") : CameraName(P->CameraMode), FpsSmoothed, *FFlightGraphics::PresetNames()[FFlightGraphics::CurrentPreset()].ToString());
		if (bSeat) Foot += FString::Printf(TEXT("  ·  Sitz %s  %s"), *Signed(P->Telemetry->LastLateral, 1), *Signed(P->Telemetry->LastLongitudinal, 1));
		if (bRightPanel) MoreReadings(true, MoreRight, Foot);
		else Label(Foot, FullW - Margin, FullH - Margin - 10.f, 16.f, White, false, 1.f, 1.f);
	}
	if (Brake) ChipX = Chip(Brake, ChipX, ChipY, M.Controls.bParkingBrake ? Warn : Accent);
	if (P->Input.bAutoRudder && P->Craft() == ECraft::Cessna) ChipX = Chip(TEXT("Auto-Seitenruder"), ChipX, ChipY, Dim);
	if (P->bAutopilot) ChipX = Chip(TEXT("Autopilot"), ChipX, ChipY, Accent);
	if (P->Telemetry && !bSeat && !P->IsWalker()) ChipX = Chip(TEXT("Sitz aus"), ChipX, ChipY, Dim);

	if (const AFlightEggs* Eg = AFlightEggs::Get(GetWorld()))
	{
		if (!Eg->Message.IsEmpty() && EggMsgShown != Eg->Message) { EggMsgShown = Eg->Message; EggMsgTimer = 6.f; }
		if (EggMsgTimer > 0.f)
		{
			EggMsgTimer -= GetWorld()->GetDeltaSeconds();
			Toast(EggMsgShown, Good, FMath::Clamp(EggMsgTimer, 0.f, 1.f));
		}
	}

	if (M.StallWarning > 0.5f && !M.bOnGround)
	{
		const FString S = P->IsJet() ? TEXT("ANSTELLWINKEL") : TEXT("STRÖMUNGSABRISS");
		const float Pulse = 0.78f + 0.22f * FMath::Sin(GetWorld()->GetTimeSeconds() * 14.f), Tw = HudText::Width(S, 30.f * Scale, EWeight::SemiBold, 2.f * Scale) / Scale + 52.f, Y = FullH * 0.27f;
		FCanvasPen Pen;
		Pen.RoundBox((FullW - Tw) * 0.5f * Scale, (Y - 25) * Scale, Tw * Scale, 50 * Scale, 12 * Scale, Fade(Warn, 0.9f * Pulse), Fade(FLinearColor(0.6f, 0.02f, 0.02f), 0.9f * Pulse));
		Pen.Flush(Canvas);
		Label(S, FullW * 0.5f, Y, 30, White, true, 0.5f, 0.f, 2.f);
	}
	if (M.bCrashed)
	{
		Panel(FullW * 0.5f - 260, FullH * 0.42f, 520, 112, 0.88f);
		Fit(M.CrashReason, FullW * 0.5f, FullH * 0.42f + 38, 480, 32, Warn, true, 0.5f);
		Label(TEXT("Neustart gleich, oder ") + P->Input.KeyText("reset"), FullW * 0.5f, FullH * 0.42f + 80, 19, White, false, 0.5f);
	}
}

void AFlightHUD::ToggleLegend()
{
	bLegendPinned = !bLegendPinned;
	HintTimer = 15.f;
}

void AFlightHUD::DrawLegend(ACessnaPawn* P, float Alpha, bool bAll)
{
	const FFlightControlsInput& In = P->Input;
	const bool bWheel = In.WheelNames().Num() > 0;
	struct FLine { FString Label, Keys, Wheel; bool bGroup; };
	TArray<FLine> Lines;
	static const TSet<FName> Short = { "roll_left", "pitch_down", "yaw_left", "throttle_down", "throttle_up", "brake", "jump", "flaps_up", "camera_next", "use", "reset", "pause" };
	auto Join = [](const FString& A, const FString& B) { return A.IsEmpty() ? B : B.IsEmpty() ? A : A + TEXT("  /  ") + B; };
	const TCHAR* Group = nullptr;
	for (const FControlRow& R : ControlRows())
	{
		if (R.Group) Group = GroupLabel(R, P->Craft());
		const TCHAR* Text = RowLabel(R, P->Craft(), In.IsLatchThrottle());
		if (!Text || (!bAll && !Short.Contains(R.A))) continue;
		FString Keys = R.A == FName("pause") ? FString(TEXT("Esc")) : FirstOf(In.KeyText(R.A));
		if (!R.B.IsNone()) Keys = Join(Keys, FirstOf(In.KeyText(R.B)));
		FString Wheel;
		if (bWheel)
		{
			Wheel = FirstOf(In.ButtonText(R.A));
			if (!R.B.IsNone()) Wheel = Join(Wheel, FirstOf(In.ButtonText(R.B)));
			if (!R.Axis.IsNone()) Wheel = Join(In.AxisText(R.Axis), Wheel);
		}
		if (Keys.IsEmpty() && Wheel.IsEmpty()) continue;
		if (Group && bAll) { Lines.Add({ Group, TEXT(""), TEXT(""), true }); Group = nullptr; }
		Lines.Add({ Text, Keys, Wheel, false });
	}
	const FString Toggle = In.KeyText("toggle_legend");
	const float RowH = bAll ? 27.f : 29.f, NameW = 246.f, KeysW = 176.f, WheelW = 236.f;
	const float X = Margin, Y0 = 16.f, W = 18.f + NameW + KeysW + (bWheel ? WheelW : 0.f) + 10.f;
	Panel(X, Y0, W, Lines.Num() * RowH + 52.f, 0.72f * Alpha);
	float Y = Y0 + 10.f + RowH * 0.5f;
	auto Caps = [&](const FString& All, float Cx, float Room)
	{
		TArray<FString> Parts;
		All.ParseIntoArray(Parts, TEXT("  /  "));
		float Px = 15.f, Total = 0.f;
		auto Measure = [&]() { Total = 0.f; for (const FString& S : Parts) Total += FMath::Max(TextWidth(S, Px, true) + Px, Px * 1.6f) + 5.f; };
		for (Measure(); Total > Room && Px > 10.f; Measure()) Px -= 1.f;
		for (const FString& S : Parts) Cx += KeyCap(S, Cx, Y, Px, Alpha) + 5.f;
	};
	for (const FLine& L : Lines)
	{
		if (L.bGroup) Label(Capitals(L.Label), X + 18.f, Y + 2.f, 14, Fade(Dim, Alpha), true, 0.f, 0.f, 1.f);
		else
		{
			Fit(L.Label, X + 18.f, Y, NameW - 12.f, 17.f, Fade(White, Alpha));
			Caps(L.Keys, X + 18.f + NameW, KeysW);
			if (bWheel) Caps(L.Wheel, X + 18.f + NameW + KeysW, WheelW);
		}
		Y += RowH;
	}
	const FString Foot = bAll ? (Toggle.IsEmpty() ? FString() : Toggle + TEXT(": ausblenden   ")) + TEXT("Ändern: Esc, dann Steuerung") : Toggle.IsEmpty() ? FString(TEXT("Alle Tasten: Esc, dann Steuerung")) : Toggle + TEXT(": alle Tasten");
	Fit(Foot, X + 18.f, Y + 4.f, W - 36.f, 16.f, Fade(Dim, Alpha));
}

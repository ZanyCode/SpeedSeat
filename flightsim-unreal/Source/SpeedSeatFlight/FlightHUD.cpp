#include "FlightHUD.h"
#include "CampaignDirector.h"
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
#include "Misc/App.h"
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
	LoadMapOptions();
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
	return !bModal && Pc && Pc->bShowMouseCursor && Pc->GetMousePosition(Mx, My) && Mx >= X * Scale && Mx <= (X + W) * Scale && My >= Y * Scale && My <= (Y + H) * Scale;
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
	if (ToastCount >= 2) return;      // more is not read while flying
	++ToastCount;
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
	const float Dt = FApp::GetDeltaTime();
	if (Dt > 0.f) FpsSmoothed = FMath::Lerp(FpsSmoothed, 1.f / Dt, 0.05f);

	const bool bMenu = P->IsMenuOpen();
	ToastCount = 0;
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
		if (P->bHudVisible) { DrawMiniMap(P); DrawInstruments(P); }
		HudText::Draw(Canvas, P->Bench->Progress(), Canvas->ClipX * 0.5f, 34.f * Scale, 26.f * Scale, FLinearColor::White, HudText::EWeight::SemiBold, 0.5f, 1.f);
		return;
	}
	UpdateFight(P);
	if (P->IsJet() && P->InCockpitView()) DrawJetHud(P);
	if (P->Input.WasPressed("toggle_legend")) { OpenKeysPage(P, true); return; }
	if (P->Input.WasPressed("map_toggle")) { OpenMapPage(P, true); return; }
	if (P->IsWalker() && DrawFoot(P)) { if (P->bHudVisible) DrawMiniMap(P); DrawCampaign(P); DrawCurtain(); return; }
	DrawFightWarning(P);      // first: it keeps its place, all other messages move down
	DrawDamageNote(P);
	DrawCalibrationNote(P);
	if (P->bHudVisible) { DrawPlayers(P); DrawMiniMap(P); DrawInstruments(P); }
	DrawNetNote(P);
	if (P->NoticeLeft > 0.f) Toast(P->Notice, Accent, FMath::Min(P->NoticeLeft, 1.f));
	if (P->bHudVisible) DrawFortHint(P);
	DrawCampaign(P);
	DrawFightMarks(P);        // last: its signs go out of the way of all others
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
		const float Size = O->IsModel() ? 0.3f : O->IsWalker() ? 1.f : O->IsJeep() ? 2.f : 5.f;      // m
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
			const float Nw = Label(Name, X, Y - 30.f, 18, Fade(White, Alpha), true, 0.5f, 1.f);
			Take(X - Nw * 0.5f - 6.f, Y - 44.f, Nw + 12.f, 44.f);
			continue;
		}
		// out of sight: an arrow on an ellipse shows where to turn
		FVector2D D(V.Y, -V.Z);
		if (D.IsNearlyZero()) D = FVector2D(1, 0);
		D.Normalize();
		const FVector2D At(W * 0.5f + D.X * W * 0.36f, H * 0.47f + D.Y * H * 0.27f), Side(-D.Y, D.X);
		Pen.Tri((At + D * 16.f) * Scale, (At + Side * 10.f) * Scale, (At - Side * 10.f) * Scale, Fade(Good, Alpha));
		Pen.Flush(Canvas);
		const float Nw = Label(Name, float(At.X - D.X * 80.f), float(At.Y - D.Y * 26.f), 19, Fade(White, Alpha), true, 0.5f, 1.f);
		Take(float(At.X - D.X * 80.f) - Nw * 0.5f - 6.f, float(At.Y - D.Y * 26.f) - 14.f, Nw + 12.f, 28.f);
	}
}

void AFlightHUD::DrawDamageNote(ACessnaPawn* P)
{
	// The flight goes on whatever is broken; this only names the key, also with the instruments switched off.
	const bool bToy = P->IsToy();
	if (Fight.Hits > 0 && !P->Model.bCrashed) return;      // a hit of the garrison mends itself, nothing to start anew
	if (bToy ? !P->Model.IsWreck() : P->Craft() != ECraft::Cessna || !P->Model.Damage.Any()) return;
	FString Key = P->Input.KeyText("reset");
	const FString Button = P->Input.ButtonText("reset");
	if (Key.IsEmpty()) Key = Button;
	else if (!Button.IsEmpty()) Key += TEXT(" / ") + Button;
	const FString S = bToy ? FString(TEXT("Kaputt – am Boden geht es gleich mit einem heilen weiter")) + (P->CanGetOut() ? TEXT(", ") + P->Input.KeyText("use") + TEXT(": zu Fuß weiter") : FString()) : Key.IsEmpty() ? FString(TEXT("Beschädigt – Esc: Menü, dann neu starten")) : Key + TEXT(": Abbrechen und neu starten");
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
	case ECraft::Heli:
		// slim body, tail boom, stub wings and the crossed blades
		Shape({ { 0.f, -0.66f }, { 0.13f, -0.50f }, { 0.14f, 0.12f }, { 0.05f, 0.34f }, { 0.04f, 0.94f }, { -0.04f, 0.94f }, { -0.05f, 0.34f }, { -0.14f, 0.12f }, { -0.13f, -0.50f } }, false);
		Shape({ { -0.44f, -0.16f }, { 0.44f, -0.16f }, { 0.44f, 0.02f }, { -0.44f, 0.02f } }, false);
		Shape({ { -0.24f, 0.80f }, { 0.24f, 0.80f }, { 0.24f, 0.92f }, { -0.24f, 0.92f } }, false);
		Pen.Line(At(-0.72f, -0.80f), At(0.72f, 0.64f), C, 0.075f * Lw);
		Pen.Line(At(0.72f, -0.80f), At(-0.72f, 0.64f), C, 0.075f * Lw);
		break;
	case ECraft::Jeep:
		Shape({ { -0.95f, 0.f }, { 0.95f, 0.f }, { 0.95f, 0.38f }, { -0.95f, 0.38f } }, false);
		Pen.Line(At(-0.80f, 0.f), At(-0.72f, -0.52f), C, 0.09f * Lw);
		Pen.Line(At(-0.76f, -0.52f), At(0.18f, -0.52f), C, 0.11f * Lw);
		Pen.Line(At(0.14f, -0.52f), At(0.34f, 0.f), C, 0.09f * Lw);
		Pen.Disk(At(-0.55f, 0.42f), 0.27f * Lw, C);
		Pen.Disk(At(0.55f, 0.42f), 0.27f * Lw, C);
		break;
	case ECraft::RcCar:
		// low buggy with a wing and its antenna
		Shape({ { -0.70f, 0.02f }, { -0.30f, -0.22f }, { 0.16f, -0.22f }, { 0.88f, 0.16f }, { 0.88f, 0.28f }, { -0.70f, 0.28f } }, false);
		Pen.Line(At(-0.92f, -0.30f), At(-0.46f, -0.24f), C, 0.10f * Lw);
		Pen.Line(At(-0.70f, -0.24f), At(-0.62f, 0.06f), C, 0.07f * Lw);
		Pen.Line(At(-0.12f, -0.20f), At(-0.28f, -0.92f), C, 0.05f * Lw);
		Pen.Disk(At(-0.56f, 0.32f), 0.31f * Lw, C);
		Pen.Disk(At(0.58f, 0.32f), 0.31f * Lw, C);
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
	constexpr float PanelW = 404.f, PanelH = 126.f, Margin = 24.f;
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

void AFlightHUD::Cluster(bool bRight, const FString& Number, const TCHAR* Unit, float Part, float RedTo, float RedFrom, const TArray<FReading>& Lines)
{
	constexpr float Big = 156.f, Lw = 212.f, Uw = 52.f;      // the half with the large number; a line beside it: room for -12000 ft/min
	const float X = bRight ? FullW - Margin - PanelW : Margin, Y = FullH - Margin - PanelH;
	const float Cx = bRight ? X + PanelW - Big * 0.5f - 4.f : X + Big * 0.5f + 4.f, Lx = bRight ? X + 20.f : X + Big + 20.f;
	const bool bRed = Part >= RedFrom || Part < RedTo;
	Panel(X, Y, PanelW, PanelH, 0.70f);
	HudText::DrawNumber(Canvas, Number, Cx * Scale, (Y + 40.f) * Scale, 52.f * Scale, bRed ? FLinearColor(1.f, 0.30f, 0.24f) : White, EWeight::SemiBold, 0.5f);
	Label(Unit, Cx, Y + 77.f, 18.f, Soft, true, 0.5f);
	FCanvasPen Pen;
	// the bar: dark groove, red zones in it that are always visible, the value over it and a white end
	const float Bw = 126.f, Bh = 10.f, Bx = Cx - Bw * 0.5f, By = Y + 97.f;
	Part = FMath::Clamp(Part, 0.f, 1.f);
	Pen.RoundBox((Bx - 2.f) * Scale, (By - 2.f) * Scale, (Bw + 4.f) * Scale, (Bh + 4.f) * Scale, 4.f * Scale, FLinearColor(0.f, 0.f, 0.f, 0.55f));
	Pen.Box(Bx * Scale, By * Scale, Bw * Scale, Bh * Scale, Fade(Edge, 0.20f));
	const float Begin = bRed ? 0.f : RedTo;
	Pen.Box((Bx + Bw * Begin) * Scale, By * Scale, Bw * FMath::Max(Part - Begin, 0.f) * Scale, Bh * Scale, bRed ? Warn : Blue);
	auto Zone = [&](float A, float B)
	{
		Pen.Box((Bx + Bw * A) * Scale, By * Scale, Bw * (B - A) * Scale, Bh * Scale, Fade(Warn, bRed ? 1.f : 0.62f));
	};
	if (RedTo > 0.f) { Zone(0.f, RedTo); if (Part > RedTo) Pen.Box((Bx + Bw * RedTo) * Scale, By * Scale, 2.f * Scale, Bh * Scale, White); }
	if (RedFrom < 1.f) { Zone(RedFrom, 1.f); Pen.Box((Bx + Bw * RedFrom - 2.f) * Scale, By * Scale, 2.f * Scale, Bh * Scale, White); }
	Pen.RoundBox((Bx + Bw * Part - 2.5f) * Scale, (By - 4.f) * Scale, 5.f * Scale, (Bh + 8.f) * Scale, 2.f * Scale, White);
	const float Dx = bRight ? X + PanelW - Big - 6.f : X + Big + 6.f;
	Pen.Line(FVector2D(Dx, Y + 18.f) * Scale, FVector2D(Dx, Y + PanelH - 18.f) * Scale, Fade(Edge, 0.22f), FMath::Max(1.f, Scale));
	Pen.Flush(Canvas);
	const float Step = 33.f;
	float Ly = Y + PanelH * 0.5f - Step * 0.5f * (Lines.Num() - 1);
	for (const FReading& R : Lines)
	{
		// also without a unit: all values end at the same line
		Label(R.Name, Lx, Ly, 18.f, Soft, true);
		if (R.Unit) Label(R.Unit, Lx + Lw - Uw + 6.f, Ly, 17.f, Soft);
		HudText::DrawNumber(Canvas, R.Value, (Lx + Lw - Uw) * Scale, Ly * Scale, 24.f * Scale, R.Color, EWeight::SemiBold, 1.f);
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
		const float Lx = X + 20.f + (i % 2) * 191.f, Ly = Y + 23.f + (i / 2) * 28.f;
		Label(Lines[i].Name, Lx, Ly, 17.f, Soft);
		const FString V = Lines[i].Unit ? Lines[i].Value + TEXT(" ") + Lines[i].Unit : Lines[i].Value;
		HudText::DrawNumber(Canvas, V, (Lx + 173.f) * Scale, Ly * Scale, 19.f * Scale, Lines[i].Color, EWeight::SemiBold, 1.f);
	}
	if (!Foot.IsEmpty()) Fit(Foot, X + 20.f, Y + H - 21.f, PanelW - 40.f, 16.f, Soft);
}

float AFlightHUD::Chip(const FString& S, float Right, float Yc, const FLinearColor& C)
{
	const bool bWarning = C.R > 0.9f && C.G < 0.2f;
	const float Px = 17.f, H = 32.f, Lamp = bWarning ? 0.f : 18.f, W = HudText::Width(S, Px * Scale, EWeight::SemiBold) / Scale + 28.f + Lamp;
	FCanvasPen Pen;
	if (bWarning) Pen.RoundBox((Right - W) * Scale, (Yc - H * 0.5f) * Scale, W * Scale, H * Scale, H * 0.5f * Scale, FLinearColor(0.75f, 0.03f, 0.02f, 0.92f));
	else
	{
		Pen.RoundBox((Right - W) * Scale, (Yc - H * 0.5f) * Scale, W * Scale, H * Scale, H * 0.5f * Scale, Fade(GlassTop, 0.72f), Fade(GlassBottom, 0.72f));
		Pen.Disk(FVector2D(Right - W + 19.f, Yc) * Scale, 5.f * Scale, C);
	}
	Pen.Flush(Canvas);
	Label(S, Right - 14.f, Yc, Px, White, true, 1.f);
	return Right - W - 8.f;
}

void AFlightHUD::DrawCompass(float Heading)
{
	const float Cx = FullW * 0.5f, Y = 16.f, Half = 160.f, PerDeg = 3.2f;
	Panel(Cx - Half - 10.f, Y, 2.f * Half + 20.f, 38.f, 0.62f);
	FCanvasPen Pen;
	auto EdgeFade = [&](float Dx) { return FMath::Clamp((Half - FMath::Abs(Dx)) / 40.f, 0.f, 1.f) * FMath::Clamp((FMath::Abs(Dx) - 42.f) / 14.f, 0.f, 1.f); };      // nothing touches the number in the middle
	for (int32 k = FMath::CeilToInt((Heading - Half / PerDeg) / 5.f); k * 5 <= Heading + Half / PerDeg; ++k)
	{
		const float Dx = (k * 5 - Heading) * PerDeg, A = EdgeFade(Dx);
		const int32 Deg = ((k * 5) % 360 + 360) % 360;
		if (Deg % 15 == 0) Pen.Line(FVector2D(Cx + Dx, Y + 37.f) * Scale, FVector2D(Cx + Dx, Y + 32.f) * Scale, Fade(White, A * 0.6f), 1.5f * Scale);
		if (Deg % 30 == 0)
		{
			const bool bMain = Deg % 90 == 0;
			static const TCHAR* Names[4] = { TEXT("N"), TEXT("O"), TEXT("S"), TEXT("W") };
			Label(bMain ? FString(Names[Deg / 90]) : FString::FromInt(Deg), Cx + Dx, Y + 17.f, bMain ? 20.f : 17.f, Fade(bMain ? White : Soft, A), bMain, 0.5f);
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

	// the most important keys in one line for the first seconds, all of them on their own page with F1
	HintTimer += GetWorld()->GetDeltaSeconds();
	if (HintTimer < HintTime) DrawHints(P, FMath::Min(HintTime - HintTimer, 1.f));
	// the jet's own head-up display has a heading scale
	if (!(P->IsJet() && P->InCockpitView())) DrawCompass(Heading);

	const float Gas = M.Controls.Throttle * 100.f, High = -M.PosNed.Z, Above = FMath::Max(P->AltitudeAglM, 0.f);
	TArray<FReading> More, MoreRight;
	bool bRightPanel = true;
	const TCHAR* Brake = P->IsWalker() ? nullptr : M.Controls.bParkingBrake ? TEXT("Parkbremse") : M.Controls.Brake > 0.05f ? TEXT("Bremse") : nullptr;
	float ChipX = FullW - Margin;
	const float ChipY = FullH - Margin - PanelH - 26.f - (bAllInstruments ? (P->IsWalker() || P->IsModel() || P->IsJeep() ? 52.f : 80.f) : 0.f);
	// who has come somewhere and stands may not know that one can get out
	if (P->Model.VelBody.Size() > 8.0) bCameHere = true;
	const bool bStands = !P->IsWalker() && !P->IsModel() && !M.bCrashed && P->CanGetOut();
	StoodFor = bStands ? StoodFor + GetWorld()->GetDeltaSeconds() : 0.f;
	if (bStands && bCameHere && StoodFor > 1.f)
	{
		if (StoodFor < 13.f) Toast(P->Input.KeyText("use") + TEXT(": Aussteigen und zu Fuß erkunden"), Good, FMath::Min(13.f - StoodFor, 1.f));
		else bCameHere = false;
	}
	if (P->IsWalker()) bCameHere = false;
	if (P->IsWalker())
	{
		const FWalkModel& Wm = P->Model;
		const float Kmh = Wm.VelBody.Size() * 3.6f;
		TArray<FReading> L = { { TEXT("über Meer"), Whole(FMath::Max(-(Wm.PosNed.Z + FWalkModel::BodyCentre), 0.0)), TEXT("m"), White } };
		if (const FPlayerModel* V = P->ParkedVehicle())
		{
			// the way back: far away in kilometres, like on the map
			const float Way = float(FVector::Dist2D(V->PosNed, Wm.PosNed));
			L.Add({ V->IsJeep() ? TEXT("zum Jeep") : V->IsHeli() ? TEXT("zum Apache") : TEXT("zum Flugzeug"), Way < 950.f ? Whole(Way) : Decimal(Way * 0.001f, 1), Way < 950.f ? TEXT("m") : TEXT("km"), White });
		}
		if (const TCHAR* Ground = Wm.bSwimming ? TEXT("schwimmt") : Wm.WaterDepth > 0.1f ? TEXT("watet") : Wm.Mud > 0.4f ? TEXT("Sumpf") : nullptr) L.Add({ TEXT("Boden"), Ground, nullptr, White });
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 30.f, 0.f, 2.f, L);
		if (P->CanGetIn()) Toast(P->Input.KeyText("use") + TEXT(": Einsteigen"), Good);
		bRightPanel = false;
	}
	else if (P->IsJeep())
	{
		const FJeepModel& J = P->Model;
		const float Kmh = FMath::Abs(J.SpeedKmh());
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 160.f, 0.f, 2.f, { { TEXT("über Meer"), Whole(High), TEXT("m"), White },
			{ TEXT("Steigung"), Signed(Pitch), TEXT("°"), White }, { TEXT("Schräglage"), Signed(Roll), TEXT("°"), White } });
		Cluster(true, Whole(J.EngineRpm), TEXT("U/min"), J.EngineRpm / 6000.f, 0.f, 5000.f / 6000.f, { { TEXT("Gang"), J.Gear < 0 ? FString(TEXT("R")) : FString::FromInt(J.Gear), nullptr, White },
			{ TEXT("Gas"), Whole(Gas), TEXT("%"), White } });
		if (M.Controls.bParkingBrake) Brake = TEXT("Handbremse");
		if (J.Tipped > 0.5f || J.Hanging > 1.5f) Toast(P->Input.KeyText("flaps_up") + TEXT(": Jeep aufrichten (geht gleich von selbst)"), Accent);
	}
	else if (P->IsRcCar())
	{
		const FJeepModel& J = P->Model;
		const float Kmh = FMath::Abs(J.SpeedKmh());
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 50.f, 0.f, 2.f, { { TEXT("über Meer"), Whole(High), TEXT("m"), White }, { TEXT("über Boden"), Decimal(Above, 1), TEXT("m"), White } });
		Cluster(true, Whole(Gas), TEXT("% Gas"), Gas / 100.f, 0.f, 2.f, { { TEXT("Richtung"), J.bReverse ? TEXT("rückwärts") : TEXT("vorwärts"), nullptr, White } });
		if (P->Model.bHandbrake) Brake = TEXT("Handbremse");
		if (P->ToyFromFoot() && P->CanGetOut()) Toast(P->Input.KeyText("use") + TEXT(": Zu Fuß weiter"), Good);
	}
	else if (P->IsToy())
	{
		const float Kmh = M.IasMs * 3.6f;
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 60.f, 0.f, 2.f, { { TEXT("über Boden"), Decimal(Above, 1), TEXT("m"), White }, { TEXT("über Meer"), Whole(High), TEXT("m"), White } });
		Cluster(true, Whole(Gas), TEXT("% Gas"), Gas / 100.f, 0.f, 2.f, { { TEXT("Steigen"), Signed(P->VerticalSpeedMs, 1), TEXT("m/s"), White } });
		if (P->ToyFromFoot() && P->CanGetOut() && !P->Model.IsWreck()) Toast(P->Input.KeyText("use") + TEXT(": Zu Fuß weiter"), Good);
	}
	else if (P->IsHeli())
	{
		const FHeliModel& H = P->Model;
		const float Kmh = float(H.VelWorld().Size2D()) * 3.6f;
		Cluster(false, Whole(Kmh), TEXT("km/h"), Kmh / 320.f, 0.f, 2.f, { { TEXT("über Boden"), Whole(Above), TEXT("m"), White }, { TEXT("über Meer"), Whole(High), TEXT("m"), White }, { TEXT("Steigen"), Signed(P->VerticalSpeedMs, 1), TEXT("m/s"), White } });
		Cluster(true, Whole(H.Torque * 100.f), TEXT("% Last"), H.Torque, 0.f, 0.95f, { { TEXT("Rotor"), Whole(H.RotorSpeed * 100.f), TEXT("%"), H.RotorSpeed < 0.8f && !H.bHeliLanded ? Warn : White },
			{ TEXT("Zustand"), H.bHeliLanded ? TEXT("gelandet") : Kmh < 12.f ? TEXT("schwebt") : TEXT("fliegt"), nullptr, White } });
		More = { { TEXT("Nase"), Signed(Pitch), TEXT("°"), White }, { TEXT("Neigung"), Signed(Roll), TEXT("°"), White } };
		if (Brake && !M.Controls.bParkingBrake) Brake = nullptr;      // it only means that it sinks
		if (H.bTerrainHelp) ChipX = Chip(TEXT("Geländehilfe"), ChipX, ChipY, Accent);
	}
	else
	{
		const float Kt = M.IasMs * 1.9438f;
		// red: too slow to fly (Cessna without flaps 48 knots, not on the ground), faster than allowed
		const bool bCessnaFlies = !P->IsJet() && !M.bOnGround;
		Cluster(false, Whole(Kt), TEXT("Knoten"), Kt / (P->IsJet() ? 800.f : 180.f), bCessnaFlies ? 48.f / 180.f : 0.f, P->IsJet() ? 2.f : 158.f / 180.f, { { TEXT("über Meer"), Whole(High * 3.2808f), TEXT("ft"), White },
			{ TEXT("über Boden"), Whole(Above * 3.2808f), TEXT("ft"), White }, { TEXT("Steigen"), Signed(FMath::RoundToFloat(P->VerticalSpeedMs * 19.685f) * 10.f), TEXT("ft/min"), White } });
		More = { { TEXT("Nase"), Signed(Pitch), TEXT("°"), White }, { TEXT("Neigung"), Signed(Roll), TEXT("°"), White }, { TEXT("Anstellw."), Signed(M.AlphaDeg, 1), TEXT("°"), White } };
		if (const FJetModel* J = P->Model.Jet())
		{
			const bool bBurner = J->Afterburner > 0.05f, bMoves = J->GearActual > 0.01f && J->GearActual < 0.99f;
			Cluster(true, Whole(M.EngineRpm), TEXT("% Drehzahl"), M.EngineRpm / 110.f, 0.f, 100.f / 110.f, { { TEXT("Gas"), Whole(Gas), TEXT("%"), White },
				{ TEXT("Fahrwerk"), bMoves ? TEXT("fährt") : J->GearActual > 0.5f ? TEXT("aus") : TEXT("ein"), nullptr, White }, { TEXT("Last"), Decimal(J->LoadFactor, 1), TEXT("g"), J->LoadFactor > FJetModel::MaxG - 0.5f ? Warn : White } });
			MoreRight = { { TEXT("Mach"), Decimal(J->Mach, 2), nullptr, White } };
			if (bBurner) ChipX = Chip(TEXT("Nachbrenner"), ChipX, ChipY, Accent);
			if (Brake && !M.Controls.bParkingBrake && !M.bOnGround) Brake = TEXT("Luftbremse");
		}
		else
		{
			Cluster(true, Whole(M.EngineRpm), TEXT("U/min"), M.EngineRpm / 3000.f, 0.f, 0.9f, { { TEXT("Gas"), Whole(Gas), TEXT("%"), White }, { TEXT("Klappen"), Whole(M.FlapsActual * 30.f), TEXT("°"), White } });
			MoreRight = { { TEXT("Höhenr."), Signed(M.Controls.Elevator * 100.f), TEXT("%"), White }, { TEXT("Trimmung"), Signed(M.Controls.Trim * 100.f), TEXT("%"), White } };
			// elevator and trim as bars (the paddles hold their position: you must see where it is)
			const float Bw = 108.f, Bx = FullW - Margin - PanelW - 8.f - Bw, By = FullH - Margin - PanelH, Cy = By + 50.f, Half = 32.f;
			Panel(Bx, By, Bw, PanelH, 0.70f);
			FCanvasPen Pen;
			auto Bar = [&](float V, float X, const TCHAR* Name)
			{
				const float Len = FMath::Clamp(V, -1.f, 1.f) * Half;
				Pen.RoundBox((X - 5) * Scale, (Cy - Half - 3) * Scale, 10 * Scale, (2 * Half + 6) * Scale, 3 * Scale, FLinearColor(0.f, 0.f, 0.f, 0.55f));
				Pen.Box((X - 9) * Scale, (Cy - 1) * Scale, 18 * Scale, 2 * Scale, Fade(Soft, 0.6f));
				if (FMath::Abs(Len) > 0.5f) Pen.Box((X - 4) * Scale, (Cy - FMath::Max(Len, 0.f)) * Scale, 8 * Scale, FMath::Abs(Len) * Scale, Blue);
				Pen.RoundBox((X - 10) * Scale, (Cy - Len - 2.5f) * Scale, 20 * Scale, 5 * Scale, 2.5f * Scale, White);
				Label(Name, X, By + 106.f, 17.f, Soft, true, 0.5f);
			};
			Bar(M.Controls.Elevator, Bx + 30.f, TEXT("Höhe"));
			Bar(M.Controls.Trim, Bx + 78.f, TEXT("Trim"));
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

	const bool bTail = P->IsHeli() && P->Model.bTailLost;
	if ((M.StallWarning > 0.5f || bTail) && !M.bOnGround && !M.bCrashed)
	{
		const FString S = bTail ? TEXT("HECKROTOR WEG: LANDEN!") : P->IsJet() ? TEXT("ANSTELLWINKEL") : TEXT("STRÖMUNGSABRISS");
		const float Pulse = 0.78f + 0.22f * FMath::Sin(GetWorld()->GetTimeSeconds() * 14.f), Tw = HudText::Width(S, 30.f * Scale, EWeight::SemiBold, 2.f * Scale) / Scale + 52.f, Y = FullH * 0.27f;
		FCanvasPen Pen;
		Pen.RoundBox((FullW - Tw) * 0.5f * Scale, (Y - 25) * Scale, Tw * Scale, 50 * Scale, 12 * Scale, Fade(Warn, 0.9f * Pulse), Fade(FLinearColor(0.6f, 0.02f, 0.02f), 0.9f * Pulse));
		Pen.Flush(Canvas);
		Label(S, FullW * 0.5f, Y, 30, White, true, 0.5f, 0.f, 2.f);
	}
	const UCampaignDirector* Camp = UCampaignDirector::Get(this);
	if (M.bCrashed && !(Camp && Camp->IsOn()))      // a mission says it itself
	{
		Panel(FullW * 0.5f - 260, FullH * 0.42f, 520, 112, 0.88f);
		Fit(M.CrashReason, FullW * 0.5f, FullH * 0.42f + 38, 480, 32, Warn, true, 0.5f);
		Label(TEXT("Neustart gleich, oder ") + P->Input.KeyText("reset"), FullW * 0.5f, FullH * 0.42f + 80, 19, White, false, 0.5f);
	}
}

void AFlightHUD::DrawHints(ACessnaPawn* P, float Alpha)
{
	const FFlightControlsInput& In = P->Input;
	const bool bWheel = In.WheelNames().Num() > 0;
	struct FHint { TArray<FString> Keys; const TCHAR* What; float W; };
	TArray<FHint> Hints;
	auto Add = [&](std::initializer_list<const TCHAR*> Actions, const TCHAR* What)
	{
		FHint H = { {}, What, TextWidth(What, 18.f) + 8.f };
		for (const TCHAR* A : Actions)
		{
			FString Key = ShortKey(In.KeyText(A));
			if (bWheel) if (const FString B = FirstOf(In.ButtonText(A)); !B.IsEmpty()) Key = B;
			if (Key.IsEmpty()) continue;
			H.W += FMath::Max(TextWidth(Key, 16.f, true) + 16.f, 25.6f) + 4.f;
			H.Keys.Add(Key);
		}
		if (H.Keys.Num()) Hints.Add(H);
	};
	// who has a wheel sees how to steer
	if (P->IsWalker())
	{
		Add({ TEXT("pitch_down"), TEXT("roll_left"), TEXT("pitch_up"), TEXT("roll_right") }, TEXT("laufen"));
		Add({ TEXT("throttle_up") }, TEXT("rennen"));
		Add({ TEXT("jump") }, TEXT("springen"));
		Add({ TEXT("use") }, P->CanGetIn() ? TEXT("einsteigen") : TEXT("Modellflugzeug"));
		Add({ TEXT("use_car") }, TEXT("RC-Auto"));
	}
	else
	{
		if (!bWheel)
		{
			if (P->IsDriven())
			{
				Add({ TEXT("roll_left"), TEXT("roll_right") }, TEXT("lenken"));
				Add({ TEXT("pitch_down"), TEXT("pitch_up") }, TEXT("Gas, Bremse"));
			}
			else
			{
				Add({ TEXT("pitch_down"), TEXT("roll_left"), TEXT("pitch_up"), TEXT("roll_right") }, TEXT("steuern"));
				Add({ TEXT("throttle_up"), TEXT("throttle_down") }, P->IsHeli() ? TEXT("steigen, sinken") : TEXT("Gas"));
			}
		}
		if (P->Craft() == ECraft::Cessna) Add({ TEXT("flaps_up"), TEXT("flaps_down") }, TEXT("Klappen"));
		if (P->IsRcCar()) Add({ TEXT("jump") }, TEXT("Handbremse"));
		if (!P->IsModel() && P->CanGetOut()) Add({ TEXT("use") }, TEXT("aussteigen"));
		if (P->IsHeli()) { Add({ TEXT("fire_cannon") }, TEXT("Kanone")); Add({ TEXT("fire_missile") }, TEXT("Raketen")); }
		if (P->IsJet()) Add({ TEXT("flaps_up"), TEXT("flaps_down") }, TEXT("Fahrwerk"));
		Add({ TEXT("camera_next") }, TEXT("Kamera"));
	}
	Add({ TEXT("map_toggle") }, TEXT("Karte"));
	Add({ TEXT("toggle_legend") }, TEXT("alle Tasten"));
	constexpr float Between = 18.f;
	auto Total = [&]() { float W = -Between; for (const FHint& H : Hints) W += H.W + Between; return W; };
	// between the instruments; on narrow screens the first ones, which everybody finds out alone, are left out
	const float Room = FullW - 2.f * (Margin + PanelW + 128.f);
	while (Hints.Num() > 2 && Total() > Room) Hints.RemoveAt(0);
	const float W = Total(), Y = FullH - Margin - 22.f;
	float X = FullW * 0.5f - W * 0.5f;
	Panel(X - 20.f, Y - 22.f, W + 40.f, 44.f, 0.62f * Alpha);
	for (const FHint& H : Hints)
	{
		float At = X;
		for (const FString& K : H.Keys) At += KeyCap(K, At, Y, 16.f, Alpha) + 4.f;
		Label(H.What, At + 4.f, Y, 18.f, Fade(White, Alpha));
		X += H.W + Between;
	}
}

#include "FlightHUD.h"
#include "FlightAudio.h"
#include "FlightDayNight.h"
#include "FlightEggs.h"
#include "CessnaPawn.h"
#include "CanvasPen.h"
#include "HudText.h"
#include "EurofighterRig.h"
#include "FlightGameMode.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/App.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Kismet/KismetSystemLibrary.h"

namespace
{
	using HudText::EWeight;
	const FLinearColor Accent(1.f, 0.40f, 0.03f);
	const FLinearColor AccentDeep(1.f, 0.30f, 0.02f);
	const FLinearColor White(1.f, 1.f, 1.f);
	const FLinearColor Dim(0.50f, 0.58f, 0.68f);
	const FLinearColor Warn(1.f, 0.09f, 0.06f);
	const FLinearColor Good(0.14f, 0.90f, 0.36f);
	const FLinearColor GlassTop(0.0070f, 0.0120f, 0.0210f), GlassBottom(0.0020f, 0.0035f, 0.0070f);   // panels
	const FLinearColor KeyTop(0.026f, 0.042f, 0.070f), KeyBottom(0.014f, 0.024f, 0.042f);       // buttons
	const FLinearColor Ink(0.012f, 0.010f, 0.008f);                                             // text on the accent colour

	FLinearColor Fade(FLinearColor C, float A) { C.A *= A; return C; }

	FString CameraName(EFlightCamera C)
	{
		switch (C)
		{
		case EFlightCamera::Cockpit: return TEXT("Cockpit");
		case EFlightCamera::Chase: return TEXT("Verfolger");
		case EFlightCamera::Orbit: return TEXT("Orbit (Maus)");
		default: return TEXT("Tower");
		}
	}

	/** One line of the controls page and of the key legend. Two actions = two directions, in the order of the label. */
	struct FControlRow
	{
		const TCHAR* Group;          // set on the first row of a group
		const TCHAR* Label;
		const TCHAR* JetLabel;       // nullptr = same, "" = not in the Eurofighter
		FName A, B;                  // actions (keys and buttons)
		FName Axis;
		bool bButtons;               // offer the buttons even if none is bound
	};

	const TArray<FControlRow>& ControlRows()
	{
		static const TArray<FControlRow> R = {
			{ TEXT("Fliegen"), TEXT("Neigen: links / rechts"), nullptr, "roll_left", "roll_right", "roll", false },
			{ nullptr, TEXT("Nase: runter / hoch"), nullptr, "pitch_down", "pitch_up", "pitch", false },
			{ nullptr, TEXT("Nase runter / hoch, bleibt stehen"), TEXT("Nase runter / hoch, federt zurück"), "elevator_down", "elevator_up", NAME_None, true },
			{ nullptr, TEXT("Höhenruder zur Mitte"), TEXT(""), "elevator_centre", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Seitenruder: links / rechts"), nullptr, "yaw_left", "yaw_right", "yaw", true },
			{ nullptr, TEXT("Rennen"), TEXT(""), "throttle_up", NAME_None, NAME_None, false },      // these two: on foot
			{ nullptr, TEXT("Springen"), TEXT(""), "jump", NAME_None, NAME_None, false },
			{ nullptr, TEXT("Trimmung: runter / hoch"), TEXT(""), "trim_down", "trim_up", NAME_None, true },
			{ TEXT("Gas, Bremsen, Klappen"), TEXT("Gas: weniger / mehr"), nullptr, "throttle_down", "throttle_up", "throttle", false },
			{ nullptr, TEXT("Gas folgt wieder dem Pedal"), nullptr, "throttle_reset", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Bremse"), TEXT("Radbremse, in der Luft Luftbremse"), "brake", NAME_None, "brake", false },
			{ nullptr, TEXT("Radbremse einzeln: links / rechts"), nullptr, "brake_left", "brake_right", NAME_None, false },
			{ nullptr, TEXT("Parkbremse an / aus"), nullptr, "parking_brake", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Klappen: einfahren / ausfahren"), TEXT("Fahrwerk: einfahren / ausfahren"), "flaps_up", "flaps_down", NAME_None, true },
			{ TEXT("Ansicht und Spiel"), TEXT("Kamera wechseln"), nullptr, "camera_next", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Aussteigen (im Stand)"), nullptr, "use", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Sitzhöhe: runter / hoch"), nullptr, "view_down", "view_up", NAME_None, true },
			{ nullptr, TEXT("Instrumente an / aus"), nullptr, "toggle_hud", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Tastenlegende an / aus"), nullptr, "toggle_legend", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Neustart auf der Piste"), nullptr, "reset", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Menü"), nullptr, "pause", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Lenkrad und Pedale neu einlernen"), nullptr, "wheel_reset", NAME_None, NAME_None, false } };
		return R;
	}

	/** Label of a row in the jeep, nullptr = the row does nothing here. */
	const TCHAR* JeepLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Other = {
			{ "roll_left", TEXT("Lenken: links / rechts") }, { "pitch_down", TEXT("Gas / Bremse, im Stand rückwärts") },
			{ "elevator_down", TEXT("Gang: vorwärts / rückwärts") }, { "elevator_centre", nullptr }, { "yaw_left", nullptr }, { "trim_down", nullptr },
			{ "throttle_down", TEXT("Gas") }, { "throttle_reset", nullptr }, { "brake_left", nullptr }, { "parking_brake", TEXT("Handbremse an / aus") },
			{ "flaps_up", TEXT("Jeep aufrichten / Hupe") } };
		const TCHAR* const* L = Other.Find(R.A);
		return L ? *L : R.Label;
	}

	/** The same on foot. */
	const TCHAR* WalkLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Only = {
			{ "roll_left", TEXT("Seitwärts: links / rechts") }, { "pitch_down", TEXT("Vorwärts / rückwärts") }, { "yaw_left", TEXT("Umdrehen (oder Maus): links / rechts") },
			{ "throttle_up", TEXT("Rennen") }, { "jump", TEXT("Springen") }, { "use", TEXT("Einsteigen (am Fahrzeug)") },
			{ "toggle_hud", TEXT("Instrumente an / aus") }, { "toggle_legend", TEXT("Tastenlegende an / aus") }, { "pause", TEXT("Menü") } };
		const TCHAR* const* L = Only.Find(R.A);
		return L ? *L : nullptr;
	}

	/** Label of a row for this aircraft, nullptr = the row does nothing here. */
	const TCHAR* RowLabel(const FControlRow& R, ECraft Craft, bool bLatch)
	{
		const bool bJet = Craft == ECraft::Jet;
		if (R.A == FName("reset")) return CraftInfo(Craft).ResetLabel;
		if (Craft == ECraft::Walker) return WalkLabel(R);
		if (R.A == FName("throttle_up") || R.A == FName("jump")) return nullptr;
		if (Craft == ECraft::Jeep) return JeepLabel(R);
		if (Craft == ECraft::Toy)
		{
			// flies itself straight and level: no trim, flaps, wheel brakes or seat height
			for (const TCHAR* Off : { TEXT("trim_down"), TEXT("elevator_centre"), TEXT("brake_left"), TEXT("parking_brake"), TEXT("flaps_up"), TEXT("view_down"), TEXT("use") })
				if (R.A == FName(Off)) return nullptr;
			if (R.A == FName("elevator_down")) return R.JetLabel;
			if (R.A == FName("brake")) return TEXT("Bremse, in der Luft langsamer");
		}
		if (R.A == FName("throttle_reset") && !bLatch) return nullptr;
		if (!bJet || !R.JetLabel) return R.Label;
		return *R.JetLabel ? R.JetLabel : nullptr;
	}

	const TCHAR* GroupLabel(const FControlRow& R, ECraft Craft)
	{
		if (Craft == ECraft::Walker && R.Group) return R.A == FName("roll_left") ? TEXT("Laufen, umsehen mit der Maus") : R.A == FName("throttle_down") ? nullptr : R.Group;
		if (Craft != ECraft::Jeep || !R.Group) return R.Group;
		return R.A == FName("roll_left") ? TEXT("Fahren") : R.A == FName("throttle_down") ? TEXT("Gas und Bremsen") : R.Group;
	}

	/** Only the first of several keys, for the legend. */
	FString FirstOf(const FString& S)
	{
		FString L, Rest;
		return S.Split(TEXT(" / "), &L, &Rest) ? L : S;
	}
}

AFlightHUD::AFlightHUD()
{
	bShowHUD = true;
}

ACessnaPawn* AFlightHUD::Plane() const
{
	return Cast<ACessnaPawn>(GetOwningPawn());
}

void AFlightHUD::Text(const FString& S, float X, float Y, const FLinearColor& C, float Size, bool bShadow)
{
	HudText::Draw(Canvas, S, X * Scale, (Y + 11.f * Size) * Scale, 18.f * Size * Scale, C, EWeight::Medium, 0.f, bShadow ? 0.6f : 0.f);
}

float AFlightHUD::Label(const FString& S, float X, float Yc, float Px, const FLinearColor& C, bool bBold, float Align, float Shadow, float Spacing)
{
	const EWeight W = bBold ? EWeight::Bold : EWeight::Medium;
	HudText::Draw(Canvas, S, X * Scale, Yc * Scale, Px * Scale, C, W, Align, Shadow, Spacing * Scale);
	return HudText::Width(S, Px * Scale, W, Spacing * Scale) / Scale;
}

void AFlightHUD::Panel(float X, float Y, float W, float H, float Alpha)
{
	FCanvasPen Pen;
	const float R = FMath::Min(14.f, H * 0.5f) * Scale;
	Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, R, Fade(GlassTop, Alpha), Fade(GlassBottom, Alpha));
	Pen.RoundFrame(X * Scale, Y * Scale, W * Scale, H * Scale, R, FMath::Max(1.f, Scale), FLinearColor(0.45f, 0.62f, 0.85f, 0.30f * Alpha), FLinearColor(0.45f, 0.62f, 0.85f, 0.06f * Alpha));
	Pen.Flush(Canvas);
}

bool AFlightHUD::Hovered(float X, float Y, float W, float H) const
{
	float Mx = -1.f, My = -1.f;
	const APlayerController* Pc = GetOwningPlayerController();
	return Pc && Pc->bShowMouseCursor && Pc->GetMousePosition(Mx, My) && Mx >= X * Scale && Mx <= (X + W) * Scale && My >= Y * Scale && My <= (Y + H) * Scale;
}

void AFlightHUD::Button(const FString& Label, FName Id, float X, float Y, float W, float H, bool bActive)
{
	const bool bHover = Hovered(X, Y, W, H);
	FCanvasPen Pen;
	const float R = FMath::Min(9.f, H * 0.5f) * Scale, Px = X * Scale, Py = Y * Scale, Pw = W * Scale, Ph = H * Scale;
	if (bActive) Pen.RoundBox(Px, Py, Pw, Ph, R, bHover ? FLinearColor(1.f, 0.52f, 0.10f) : Accent, bHover ? Accent : FLinearColor(0.92f, 0.26f, 0.012f));
	else
	{
		Pen.RoundBox(Px, Py, Pw, Ph, R, bHover ? KeyTop * 2.2f : KeyTop, bHover ? KeyBottom * 2.2f : KeyBottom);
		Pen.RoundFrame(Px, Py, Pw, Ph, R, FMath::Max(1.f, Scale), bHover ? Fade(Accent, 0.9f) : FLinearColor(0.45f, 0.62f, 0.85f, 0.28f), bHover ? Fade(Accent, 0.6f) : FLinearColor(0.45f, 0.62f, 0.85f, 0.10f));
	}
	Pen.Flush(Canvas);
	if (!Label.IsEmpty())
	{
		// short buttons (tabs, + and -) centred, long ones left like a list
		const float Size = H > 40.f ? 23.f : 18.f, Tw = HudText::Width(Label, Size * Scale, EWeight::SemiBold) / Scale;
		const float Fit = FMath::Min(1.f, (W - 16.f) / FMath::Max(Tw, 1.f));
		const bool bCentre = W < 200.f;
		HudText::Draw(Canvas, Label, (bCentre ? X + W * 0.5f : X + (H > 40.f ? 22.f : 14.f)) * Scale, (Y + H * 0.5f) * Scale, Size * Fit * Scale, bActive ? Ink : White, EWeight::SemiBold, bCentre ? 0.5f : 0.f);
	}
	if (!Id.IsNone())
	{
		AddHitBox(FVector2D(X * Scale, Y * Scale), FVector2D(W * Scale, H * Scale), Id, true);
		Items.Add({ Id, FVector2D(X, Y), FVector2D(W, H) });
	}
}

void AFlightHUD::Toast(const FString& S, const FLinearColor& C, float Alpha)
{
	const float W = Canvas->ClipX / Scale, Px = 23.f, Tw = HudText::Width(S, Px * Scale, EWeight::SemiBold) / Scale;
	Panel(W * 0.5f - Tw * 0.5f - 30.f, ToastY, Tw + 60.f, 48.f, 0.86f * Alpha);
	FCanvasPen Pen;
	Pen.RoundBox((W * 0.5f - Tw * 0.5f - 16.f) * Scale, (ToastY + 14.f) * Scale, 4.f * Scale, 20.f * Scale, 2.f * Scale, Fade(C, Alpha));
	Pen.Flush(Canvas);
	HudText::Draw(Canvas, S, (W * 0.5f + 4.f) * Scale, (ToastY + 24.f) * Scale, Px * Scale, Fade(White, Alpha), EWeight::SemiBold, 0.5f);
	ToastY += 58.f;
}

float AFlightHUD::Chip(const FString& S, float Right, float Yc, const FLinearColor& C)
{
	const float Px = 17.f, W = HudText::Width(S, Px * Scale, EWeight::Bold, Scale) / Scale + 26.f;
	FCanvasPen Pen;
	Pen.RoundBox((Right - W) * Scale, (Yc - 15.f) * Scale, W * Scale, 30.f * Scale, 15.f * Scale, C);
	Pen.Flush(Canvas);
	HudText::Draw(Canvas, S, (Right - W * 0.5f) * Scale, Yc * Scale, Px * Scale, C.R > 0.9f && C.G < 0.2f ? White : Ink, EWeight::Bold, 0.5f, 0.f, Scale);
	return Right - W - 8.f;
}

void AFlightHUD::Stat(const TCHAR* Name, const FString& Value, float X, float Y, const FLinearColor& C, const TCHAR* Unit)
{
	HudText::Draw(Canvas, Name, X * Scale, Y * Scale, 14.f * Scale, Dim, EWeight::SemiBold, 0.f, 0.f, 0.8f * Scale);
	HudText::DrawNumber(Canvas, Value, X * Scale, (Y + 25.f) * Scale, 26.f * Scale, C);
	if (Unit) HudText::Draw(Canvas, Unit, (X + 5.f) * Scale + HudText::NumberWidth(Value, 26.f * Scale), (Y + 28.f) * Scale, 15.f * Scale, Dim, EWeight::Medium);
}

void AFlightHUD::Gauge(float Cx, float Cy, float Value, float Max, const FString& Number, const TCHAR* Unit, float RedFrom, bool bHot)
{
	const FVector2D O(Cx * Scale, Cy * Scale);
	const float R = 74.f * Scale, W = 11.f * Scale, From = -130.f, Span = 260.f;
	const float T = FMath::Clamp(Value / FMath::Max(Max, 0.001f), 0.f, 1.f);
	FCanvasPen Pen;
	Pen.Arc(O, R, W, From, From + Span, FLinearColor(0.35f, 0.5f, 0.7f, 0.16f), FLinearColor(0.35f, 0.5f, 0.7f, 0.16f));
	if (RedFrom < Max) Pen.Arc(O, R + 10.f * Scale, 3.f * Scale, From + Span * RedFrom / Max, From + Span, Warn, Warn);
	const bool bRed = Value >= RedFrom || bHot;
	if (T > 0.004f)
	{
		const FLinearColor C0 = bRed ? AccentDeep : FLinearColor(0.02f, 0.30f, 0.85f), C1 = bRed ? Warn : FLinearColor(0.10f, 0.85f, 1.f);
		const float End = From + Span * T;
		Pen.Arc(O, R, W, From, End, C0, C1);
		auto Dir = [](float Deg) { const double A = FMath::DegreesToRadians(double(Deg)); return FVector2D(FMath::Sin(A), -FMath::Cos(A)); };
		Pen.Disk(O + Dir(From) * R, W * 0.5f, C0);
		Pen.Disk(O + Dir(End) * R, W * 0.5f, C1);
		Pen.Disk(O + Dir(End) * R, W * 0.24f, White);
	}
	for (int32 i = 0; i <= 10; ++i)
	{
		const double A = FMath::DegreesToRadians(double(From + Span * i / 10.f));
		const FVector2D D(FMath::Sin(A), -FMath::Cos(A));
		Pen.Line(O + D * (R - 12.f * Scale), O + D * (R - (i % 5 ? 16.f : 20.f) * Scale), Fade(White, i % 5 ? 0.30f : 0.65f), 1.6f * Scale);
	}
	Pen.Flush(Canvas);
	const float Px = Number.Len() > 3 ? 38.f : 48.f;
	HudText::DrawNumber(Canvas, Number, Cx * Scale, (Cy - 2.f) * Scale, Px * Scale, White, EWeight::Bold, 0.5f);
	HudText::Draw(Canvas, Unit, Cx * Scale, (Cy + 33.f) * Scale, 16.f * Scale, Dim, EWeight::SemiBold, 0.5f);
}

void AFlightHUD::DrawCompass(float Heading)
{
	const float Cx = Canvas->ClipX / Scale * 0.5f, Y = 20.f, Half = 210.f, PerDeg = 4.2f;
	Panel(Cx - Half - 14.f, Y, 2.f * Half + 28.f, 48.f, 0.62f);
	FCanvasPen Pen;
	auto EdgeFade = [&](float Dx) { return FMath::Clamp((Half - FMath::Abs(Dx)) / 60.f, 0.f, 1.f) * FMath::Clamp((FMath::Abs(Dx) - 30.f) / 14.f, 0.f, 1.f); };
	for (int32 k = FMath::CeilToInt((Heading - Half / PerDeg) / 5.f); k * 5 <= Heading + Half / PerDeg; ++k)
	{
		const float Dx = (k * 5 - Heading) * PerDeg, A = EdgeFade(Dx);
		const int32 Deg = ((k * 5) % 360 + 360) % 360;
		Pen.Line(FVector2D(Cx + Dx, Y + 47.f) * Scale, FVector2D(Cx + Dx, Y + (Deg % 15 ? 41.f : 37.f)) * Scale, Fade(White, A * (Deg % 15 ? 0.35f : 0.75f)), 1.5f * Scale);
		if (Deg % 30 == 0)
		{
			const bool bMain = Deg % 90 == 0;
			static const TCHAR* Names[4] = { TEXT("N"), TEXT("O"), TEXT("S"), TEXT("W") };
			HudText::Draw(Canvas, bMain ? FString(Names[Deg / 90]) : FString::FromInt(Deg), (Cx + Dx) * Scale, (Y + 20.f) * Scale, (bMain ? 21.f : 16.f) * Scale, Fade(bMain ? Accent : White, A), bMain ? EWeight::Bold : EWeight::Medium, 0.5f);
		}
	}
	Pen.Convex({ FVector2D(Cx, Y + 40.f) * Scale, FVector2D(Cx + 6.f, Y + 48.f) * Scale, FVector2D(Cx - 6.f, Y + 48.f) * Scale }, Accent);
	Pen.Flush(Canvas);
	HudText::DrawNumber(Canvas, FString::Printf(TEXT("%03d"), (FMath::RoundToInt(Heading) % 360 + 360) % 360), Cx * Scale, (Y + 21.f) * Scale, 26.f * Scale, White, EWeight::Bold, 0.5f);
}

void AFlightHUD::DrawHUD()
{
	Super::DrawHUD();
	ACessnaPawn* P = Plane();
	if (!P || !Canvas) return;
	Scale = Canvas->ClipY / 1080.f;
	const float Dt = GetWorld()->GetDeltaSeconds();
	if (Dt > 0.f) FpsSmoothed = FMath::Lerp(FpsSmoothed, 1.f / Dt, 0.05f);

	if (P->IsMenuOpen())
	{
		ToastY = 16.f;
		Items.Reset();
		DrawMenu(P);
		DrawCalibrationNote(P);
		DrawNetNote(P);
		NavigateMenu(P);      // last: it may close the menu
		return;
	}
	bNavReady = false;
	ToastY = 84.f;
	if (P->IsJet() && P->InCockpitView()) DrawJetHud(P);
	if (P->Input.WasPressed("toggle_legend")) ToggleLegend();
	if (P->bHudVisible) { DrawPlayers(P); DrawInstruments(P); }
	else if (bLegendPinned) DrawLegend(P, 1.f);
	DrawDamageNote(P);
	DrawCalibrationNote(P);
	DrawNetNote(P);
	if (P->NoticeLeft > 0.f) Toast(P->Notice, Accent, FMath::Min(P->NoticeLeft, 1.f));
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
	const float W = Canvas->ClipX / Scale, H = 1080.f;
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
			Label(Name, X, Y - 32.f, 19, Fade(White, Alpha), true, 0.5f, 1.f);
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
	const FString S = bToy ? FString(TEXT("Kaputt     Am Boden geht es gleich mit einem heilen weiter")) : Key.IsEmpty() ? FString(TEXT("Beschädigt     Esc: Menü, dann neu starten")) : Key + TEXT(": Abbrechen und neu starten");
	Toast(S, Warn);
}

void AFlightHUD::DrawCalibrationNote(ACessnaPawn* P)
{
	const FFlightControlsInput& In = P->Input;
	if (In.CalibrationTime <= -3.f) return;
	const bool bWheel = In.GetDevices().Num() > 0;
	Toast(!bWheel ? TEXT("Kein Lenkrad gefunden") : In.CalibrationTime > 0.f ? TEXT("Pedale loslassen ...") : TEXT("Pedale sind neu eingelernt"),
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

void AFlightHUD::AircraftButtons(ACessnaPawn* P, float X, float Y)
{
	DrawCraftIcon(P->Craft(), X + 20, Y + 17, 19, Accent);
	Label(CraftInfo(P->Craft()).Name, X + 52, Y + 17, 26, White, true);
	Button(TEXT("Anderes Flugzeug oder Fahrzeug"), "page_choose", X + 260, Y, 330, 34);
}

void AFlightHUD::DrawChoosePage(ACessnaPawn* P, float X, float Y)
{
	Label(TEXT("Womit willst du los?"), X, Y + 18, 36, White, true); Y += 56;
	int32 Number = 1;
	for (const FCraftInfo& C : CraftList())
	{
		const bool bNow = C.Craft == P->Craft();
		Button(TEXT(""), FName(*FString::Printf(TEXT("craft_%s"), C.Key)), X, Y, 840, 86, bNow);
		DrawCraftIcon(C.Craft, X + 56, Y + 43, 31, bNow ? Ink : Accent);
		Label(C.Name, X + 112, Y + 30, 28, bNow ? Ink : White, true);
		Label(C.About, X + 112, Y + 61, 18, bNow ? Ink : Dim);
		Label(FString::FromInt(Number++), X + 812, Y + 43, 34, bNow ? Fade(Ink, 0.6f) : Fade(Dim, 0.6f), true, 1.f);
		Y += 98;
	}
	Y += 4;
	Text(TEXT("Maus: anklicken     Tastatur: Pfeiltasten und Enter, oder die Zahl"), X, Y, Dim, 0.95f, false); Y += 28;
	if (P->Input.WheelNames().Num() > 0) { Text(TEXT("Lenkrad: drehen oder Steuerkreuz, dann ein Knopf"), X, Y, Dim, 0.95f, false); Y += 28; }
	Text(TEXT("Wechseln geht jederzeit: Esc, dann \"Anderes Flugzeug oder Fahrzeug\""), X, Y, Dim, 0.95f, false);
}

void AFlightHUD::NavigateMenu(ACessnaPawn* P)
{
	const APlayerController* Pc = GetOwningPlayerController();
	// the controls page listens to keys, wheel and buttons itself
	if (!Pc || Page == EPage::Controls || P->Input.IsCapturing()) { bNavReady = false; return; }
	if (FocusPage != Page || !bNavReady)
	{
		FocusPage = Page;
		Focus = Page == EPage::Choose ? FName(*FString::Printf(TEXT("craft_%s"), CraftInfo(P->Craft()).Key)) : Page == EPage::Start ? FName("start_runway") : Page == EPage::Main ? FName("resume") : NAME_None;
	}

	TSet<FName> Now;
	if (Pc->IsInputKeyDown(EKeys::Down) || Pc->IsInputKeyDown(EKeys::Right)) Now.Add("next");
	if (Pc->IsInputKeyDown(EKeys::Up) || Pc->IsInputKeyDown(EKeys::Left)) Now.Add("prev");
	if (Pc->IsInputKeyDown(EKeys::Enter) || Pc->IsInputKeyDown(EKeys::SpaceBar)) Now.Add("go");
	static const FKey Digits[] = { EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
	static const FKey Pads[] = { EKeys::NumPadOne, EKeys::NumPadTwo, EKeys::NumPadThree, EKeys::NumPadFour, EKeys::NumPadFive, EKeys::NumPadSix, EKeys::NumPadSeven, EKeys::NumPadEight, EKeys::NumPadNine };
	if (Page == EPage::Choose)
	{
		for (int32 i = 0; i < FMath::Min(CraftList().Num(), 9); ++i)
			if (Pc->IsInputKeyDown(Digits[i]) || Pc->IsInputKeyDown(Pads[i])) Now.Add(FName(*FString::Printf(TEXT("craft_%s"), CraftList()[i].Key)));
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
	auto Hit = [&](FName A) { return Now.Contains(A) && !NavHeld.Contains(A); };
	const bool bSame = Now.Contains("next") ? NavHeld.Contains("next") : Now.Contains("prev") && NavHeld.Contains("prev");
	int32 Step = Hit("next") ? 1 : Hit("prev") ? -1 : 0;
	if (Step) NavRepeat = 0.55f;
	else if (bSame && (NavRepeat -= FApp::GetDeltaTime()) <= 0.f) { Step = Now.Contains("next") ? 1 : -1; NavRepeat = 0.3f; }
	FName Go = NAME_None;
	for (const FName& A : Now) if (A.ToString().StartsWith(TEXT("craft_")) && !NavHeld.Contains(A)) Go = A;
	if (Hit("go") && !P->Input.WasPressed("pause")) Go = Focus;
	NavHeld = Now;

	if (Step && Items.Num() > 0)
	{
		const int32 At = Items.IndexOfByPredicate([this](const FMenuItem& I) { return I.Id == Focus; });
		// on the choice only the choices themselves; the row of tabs is reached from the other pages
		for (int32 k = 1; k <= Items.Num(); ++k)
		{
			const int32 I = ((At == INDEX_NONE ? (Step > 0 ? -1 : 0) : At) + Step * k + 2 * Items.Num()) % Items.Num();
			if (Page == EPage::Choose && !Items[I].Id.ToString().StartsWith(TEXT("craft_"))) continue;
			Focus = Items[I].Id;
			break;
		}
	}
	if (const FMenuItem* I = Items.FindByPredicate([this](const FMenuItem& It) { return It.Id == Focus; }))
	{
		FCanvasPen Pen;
		const float Pulse = 0.75f + 0.25f * FMath::Sin(float(FMath::Fmod(FPlatformTime::Seconds(), 100.0)) * 5.f);
		Pen.RoundFrame((I->Pos.X - 5) * Scale, (I->Pos.Y - 5) * Scale, (I->Size.X + 10) * Scale, (I->Size.Y + 10) * Scale, 13.f * Scale, 3.f * Scale, Fade(White, Pulse), Fade(White, Pulse));
		Pen.Flush(Canvas);
	}
	if (!Go.IsNone()) NotifyHitBoxClick(Go);
}

void AFlightHUD::DrawJetHud(ACessnaPawn* P)
{
	const FJetModel& M = P->Model;
	// everything is computed on the glass in cm (x right, y up): where the ray from the eye to a point far away crosses it
	const FVector Eye = P->PilotEye(), Centre = UEurofighterRig::HudCentre, UpAxis = UEurofighterRig::HudUp;
	const FVector Normal = FVector::CrossProduct(FVector(0, 1, 0), UpAxis);
	const float Hw = UEurofighterRig::HudHalfW - 0.8f, Hh = UEurofighterRig::HudHalfH - 0.6f;
	const FTransform T = P->GetActorTransform();
	const FLinearColor Col(0.08f, 1.f, 0.2f, 1.f);
	auto Glass = [&](const FVector& Dir, FVector2D& Out)      // Dir: aircraft axes
	{
		const double Dn = FVector::DotProduct(Dir, Normal);
		const double K = FVector::DotProduct(Centre - Eye, Normal) / (FMath::Abs(Dn) < 1e-4 ? 1e-4 : Dn);
		if (K <= 0.0) return false;
		const FVector Q = Eye + Dir * K - Centre;
		Out = FVector2D(Q.Y, FVector::DotProduct(Q, UpAxis));
		return true;
	};
	FCanvasPen Pen;
	bool bBehind = false;
	auto Screen = [&](const FVector2D& G)
	{
		const FVector S = Canvas->Project(T.TransformPosition(Centre + FVector(0, G.X, 0) + UpAxis * G.Y));
		if (S.Z <= 0.f) bBehind = true;
		return FVector2D(S.X, S.Y);
	};
	Screen(FVector2D(0, 0));
	if (bBehind) return;                                          // looking backwards
	const float PxCm = FVector2D::Distance(Screen(FVector2D(-5, 0)), Screen(FVector2D(5, 0))) * 0.1f;
	const float Wd = FMath::Max(1.2f, PxCm * 0.09f);
	auto Seg = [&](FVector2D A, FVector2D B)
	{
		// clip to the glass
		double T0 = 0.0, T1 = 1.0;
		const FVector2D D = B - A;
		const double Pv[4] = { -D.X, D.X, -D.Y, D.Y }, Qv[4] = { A.X + Hw, Hw - A.X, A.Y + Hh, Hh - A.Y };
		for (int32 i = 0; i < 4; ++i)
		{
			if (FMath::Abs(Pv[i]) < 1e-9) { if (Qv[i] < 0.0) return; continue; }
			const double R = Qv[i] / Pv[i];
			if (Pv[i] < 0.0) T0 = FMath::Max(T0, R); else T1 = FMath::Min(T1, R);
		}
		if (T0 >= T1) return;
		const FVector2D S0 = Screen(A + D * T0), S1 = Screen(A + D * T1);
		Pen.Line(S0, S1, Col, Wd);
	};
	auto Label = [&](const FString& S, FVector2D G, float HeightCm, float Align)   // Align 0 left, 0.5 middle, 1 right
	{
		if (FMath::Abs(G.X) > Hw || FMath::Abs(G.Y) > Hh) return;
		const FVector2D Q = Screen(G);
		HudText::Draw(Canvas, S, Q.X, Q.Y, HeightCm * PxCm * 0.95f, Col, EWeight::SemiBold, Align, 0.7f);   // dark edge: readable over bright grass
	};

	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	// pitch ladder: a point at climb angle D, Side degrees beside the heading
	const FQuat Q = T.GetRotation();
	auto World = [&](float D, float Side, FVector2D& G)
	{
		return Glass(Q.UnrotateVector(FRotator(D, Q.Rotator().Yaw, 0.f).RotateVector(FVector(FMath::Cos(FMath::DegreesToRadians(Side)), FMath::Sin(FMath::DegreesToRadians(Side)), 0.f))), G);
	};
	const int32 Mid = FMath::RoundToInt(Pitch / 5.f) * 5;
	for (int32 D = Mid - 15; D <= Mid + 15; D += 5)
	{
		if (FMath::Abs(D) > 85) continue;
		const float In = 2.2f, Outer = D == 0 ? 11.f : 5.f;
		for (float S : { -1.f, 1.f })
		{
			FVector2D A, B, E;
			if (!World(D, S * In, A) || !World(D, S * Outer, B)) continue;
			if (D < 0)                                             // below the horizon: dashed
			{
				for (int32 k = 0; k < 3; ++k) Seg(FMath::Lerp(A, B, k / 3.0), FMath::Lerp(A, B, (k + 0.6) / 3.0));
			}
			else Seg(A, B);
			if (D != 0 && World(D + (D > 0 ? -0.7f : 0.7f), S * Outer, E)) Seg(B, E);
			if (D != 0 && World(D, S * (Outer + 1.0f), E)) Label(FString::FromInt(FMath::Abs(D)), E, 0.95f, 0.5f);
		}
	}
	// flight path marker
	FVector2D V;
	const FVector Vb = M.VelBody;
	if (Vb.Size() > 15.0 && Glass(FVector(Vb.X, Vb.Y, -Vb.Z).GetSafeNormal(), V))
	{
		V.X = FMath::Clamp(V.X, -Hw + 1.6, Hw - 1.6);
		V.Y = FMath::Clamp(V.Y, -Hh + 1.6, Hh - 1.6);
		for (int32 k = 0; k < 12; ++k)
		{
			const double A0 = k * PI / 6.0, A1 = (k + 1) * PI / 6.0;
			Seg(V + FVector2D(FMath::Cos(A0), FMath::Sin(A0)) * 0.5, V + FVector2D(FMath::Cos(A1), FMath::Sin(A1)) * 0.5);
		}
		Seg(V + FVector2D(0.5, 0), V + FVector2D(1.3, 0));
		Seg(V - FVector2D(0.5, 0), V - FVector2D(1.3, 0));
		Seg(V + FVector2D(0, 0.5), V + FVector2D(0, 1.0));
	}
	// boresight cross: where the nose points
	FVector2D N0;
	if (Glass(FVector(1, 0, 0), N0)) { Seg(N0 - FVector2D(0.5, 0), N0 + FVector2D(0.5, 0)); Seg(N0 - FVector2D(0, 0.5), N0 + FVector2D(0, 0.5)); }

	// fixed read-outs
	const double Tx = 10.4, Y = 1.0;                              // inside the two struts of the glass
	Label(FString::Printf(TEXT("%.0f"), M.IasMs * 1.9438f), FVector2D(-Tx, Y), 1.5f, 0.f);
	Label(FString::Printf(TEXT("%.0f"), -M.PosNed.Z * 3.2808f), FVector2D(Tx, Y), 1.5f, 1.f);
	Label(FString::Printf(TEXT("M %.2f"), M.Mach), FVector2D(-Tx, Y - 5.4), 1.05f, 0.f);
	Label(FString::Printf(TEXT("G %.1f"), M.LoadFactor), FVector2D(-Tx, Y - 6.7), 1.05f, 0.f);
	Label(FString::Printf(TEXT("A %.0f"), M.AlphaDeg), FVector2D(-Tx, Y - 8.0), 1.05f, 0.f);
	Label(FString::Printf(TEXT("R %.0f"), FMath::Max(P->AltitudeAglM, 0.f) * 3.2808f), FVector2D(Tx, Y - 5.4), 1.05f, 1.f);
	if (M.Afterburner > 0.05f) Label(TEXT("NB"), FVector2D(Tx, Y - 6.7), 1.05f, 1.f);
	if (M.GearActual > 0.01f) Label(M.GearActual > 0.99f ? TEXT("FAHRWERK") : TEXT("FW LÄUFT"), FVector2D(Tx, Y - 8.0), 1.05f, 1.f);
	if (M.AirbrakeActual > 0.05f) Label(TEXT("BREMSE"), FVector2D(Tx, Y - 9.2), 1.05f, 1.f);
	// heading scale along the top
	const double Ht = Hh - 2.2;
	Label(FString::Printf(TEXT("%03d"), FMath::RoundToInt(Heading + 360.f) % 360), FVector2D(0, Hh - 0.8), 1.2f, 0.5f);
	Seg(FVector2D(0, Ht), FVector2D(-0.3, Ht + 0.5));
	Seg(FVector2D(0, Ht), FVector2D(0.3, Ht + 0.5));
	for (int32 k = FMath::CeilToInt((Heading - 12.f) / 5.f); k * 5 <= Heading + 12.f; ++k)
	{
		const double Hx = (k * 5 - Heading) * 0.45;
		Seg(FVector2D(Hx, Ht - 0.1), FVector2D(Hx, Ht - (k % 2 ? 0.4 : 0.7)));
	}
	if (M.StallWarning > 0.5f && !M.bOnGround) Label(TEXT("ANSTELLWINKEL"), FVector2D(0, -4.0), 1.0f, 0.5f);
	Pen.Flush(Canvas);
}

namespace
{
	constexpr float ClusterW = 470.f, ClusterH = 196.f, ClusterY = 1080.f - 24.f - ClusterH;
	FString Signed(float V, int32 Digits = 0)
	{
		// no "-0"
		const float Unit = Digits ? 10.f : 1.f, R = FMath::RoundToFloat(V * Unit) / Unit;
		return R == 0.f ? FString(Digits ? TEXT("0.0") : TEXT("0")) : Digits ? FString::Printf(TEXT("%+.1f"), R) : FString::Printf(TEXT("%+.0f"), R);
	}
	FString Whole(float V) { return FString::FromInt(FMath::RoundToInt(V)); }
}

void AFlightHUD::DrawJeepPanels(ACessnaPawn* P)
{
	const FJeepModel& M = P->Model;
	const float X1 = Canvas->ClipX / Scale - 24.f - ClusterW;
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	Panel(24, ClusterY, ClusterW, ClusterH, 0.72f);
	const float Kmh = FMath::Abs(M.SpeedKmh());
	Gauge(24 + 104, ClusterY + 104, Kmh, 160.f, Whole(Kmh), TEXT("km/h"), 1.0e6f);
	const float C1 = 24 + 216, C2 = 24 + 344;
	Stat(TEXT("STEIGUNG"), Signed(Pitch), C1, ClusterY + 42, White, TEXT("Grad"));
	Stat(TEXT("SCHRÄGLAGE"), Signed(Roll), C2, ClusterY + 42, White, TEXT("Grad"));
	Stat(TEXT("HÖHE"), Whole(-M.PosNed.Z), C1, ClusterY + 118, White, TEXT("m"));
	Panel(X1, ClusterY, ClusterW, ClusterH, 0.72f);
	Gauge(X1 + ClusterW - 104, ClusterY + 104, M.EngineRpm, 6000.f, Whole(M.EngineRpm), TEXT("U/min"), 5000.f);
	Stat(TEXT("GANG"), M.Gear < 0 ? FString(TEXT("R")) : FString::FromInt(M.Gear), X1 + 24, ClusterY + 42, M.Gear < 0 ? Accent : White);
	Stat(TEXT("GAS"), Whole(M.Controls.Throttle * 100.f), X1 + 146, ClusterY + 42, White, TEXT("%"));
	if (M.Controls.bParkingBrake) ChipX = Chip(TEXT("HANDBREMSE"), ChipX, ClusterY - 24, Warn);
	else if (M.Controls.Brake > 0.05f) ChipX = Chip(TEXT("BREMSE"), ChipX, ClusterY - 24, Accent);
	if (M.Tipped > 0.5f) Toast(P->Input.KeyText("flaps_up") + TEXT(": Jeep aufrichten (geht gleich von selbst)"), Accent);
}

void AFlightHUD::DrawWalkPanel(ACessnaPawn* P)
{
	const FWalkModel& M = P->Model;
	Panel(24, ClusterY, ClusterW - 60, ClusterH, 0.72f);
	const float Kmh = M.VelBody.Size() * 3.6f;
	Gauge(24 + 104, ClusterY + 104, Kmh, 30.f, Whole(Kmh), TEXT("km/h"), 1.0e6f);
	Stat(TEXT("HÖHE"), Whole(FMath::Max(-(M.PosNed.Z + FWalkModel::BodyCentre), 0.0)), 24 + 216, ClusterY + 42, White, TEXT("m"));
	if (const TCHAR* Ground = M.bSwimming ? TEXT("schwimmt") : M.WaterDepth > 0.1f ? TEXT("watet") : M.Mud > 0.4f ? TEXT("Sumpf") : nullptr) Stat(TEXT("UNTERGRUND"), Ground, 24 + 216, ClusterY + 118, Accent);
	if (P->CanGetIn()) Toast(P->Input.KeyText("use") + TEXT(": Einsteigen"), Accent);
}

void AFlightHUD::DrawInstruments(ACessnaPawn* P)
{
	const FFlightModel& M = P->Model;
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	if (P->IsWalker()) Heading = FRotator::ClampAxis(static_cast<const FWalkModel&>(P->Model).Walk.HeadingDeg);
	const float W = Canvas->ClipX / Scale;
	const float H = 1080.f;

	// Key legend, top left: by itself for the first 15 s, then with F1.
	HintTimer += GetWorld()->GetDeltaSeconds();
	const float LegendAlpha = bLegendPinned ? 1.f : FMath::Clamp(15.f - HintTimer, 0.f, 1.f);
	if (LegendAlpha > 0.f) DrawLegend(P, LegendAlpha);
	// The heading along the top; the jet's own head-up display has one, and the wide legend needs the room.
	const bool bWideLegend = LegendAlpha > 0.f && P->Input.WheelNames().Num() > 0;
	if (!bWideLegend && !(P->IsJet() && P->InCockpitView())) DrawCompass(Heading);

	const float Y0 = ClusterY, X1 = W - 24.f - ClusterW;
	ChipX = W - 24.f;
	if (P->IsWalker()) DrawWalkPanel(P);
	else if (P->IsJeep()) DrawJeepPanels(P);
	else
	{
		// Primary flight data, bottom left: speed dial and the numbers beside it.
		const float C1 = 24 + 216, C2 = 24 + 344, R1 = Y0 + 32, R2 = Y0 + 86, R3 = Y0 + 140;
		Panel(24, Y0, ClusterW, ClusterH, 0.72f);
		if (P->IsToy())
		{
			const float Kmh = M.IasMs * 3.6f;
			Gauge(24 + 104, Y0 + 104, Kmh, 60.f, Whole(Kmh), TEXT("km/h"), 1.0e6f);
			Stat(TEXT("ÜBER DEM BODEN"), FString::Printf(TEXT("%.1f"), FMath::Max(P->AltitudeAglM, 0.f)), C1, Y0 + 42, White, TEXT("m"));
			Stat(TEXT("MEERESHÖHE"), Whole(-M.PosNed.Z), C1, Y0 + 118, White, TEXT("m"));
		}
		else
		{
			const float Kt = M.IasMs * 1.9438f;
			Gauge(24 + 104, Y0 + 104, Kt, P->IsJet() ? 800.f : 180.f, Whole(Kt), TEXT("Knoten"), P->IsJet() ? 1.0e6f : 158.f);
			Stat(TEXT("HÖHE"), Whole(-M.PosNed.Z * 3.2808f), C1, R1, White, TEXT("ft"));
			Stat(TEXT("STEIGEN"), Signed(FMath::RoundToFloat(P->VerticalSpeedMs * 19.685f) * 10.f), C2, R1, White, TEXT("ft/min"));
			Stat(TEXT("ÜBER GRUND"), Whole(FMath::Max(P->AltitudeAglM, 0.f) * 3.2808f), C1, R2, White, TEXT("ft"));
			Stat(TEXT("ANSTELLW."), Signed(M.AlphaDeg, 1), C2, R2);
			Stat(TEXT("NASE"), Signed(Pitch), C1, R3, White, TEXT("Grad"));
			Stat(TEXT("NEIGUNG"), Signed(Roll), C2, R3, White, TEXT("Grad"));
		}

		// Engine / config, bottom right, mirrored.
		const float D1 = X1 + 24, D2 = X1 + 146, Gx = X1 + ClusterW - 104;
		Panel(X1, Y0, ClusterW, ClusterH, 0.72f);
		const float Gas = M.Controls.Throttle * 100.f;
		if (const FJetModel* J = P->Model.Jet())
		{
			const bool bBurner = J->Afterburner > 0.05f;
			Gauge(Gx, Y0 + 104, M.EngineRpm, 110.f, Whole(M.EngineRpm), TEXT("% N"), 1.0e6f, bBurner);
			Stat(TEXT("GAS"), Whole(Gas), D1, R1, White, TEXT("%"));
			const bool bMoves = J->GearActual > 0.01f && J->GearActual < 0.99f;
			Stat(TEXT("FAHRWERK"), bMoves ? TEXT("fährt") : J->GearActual > 0.5f ? TEXT("aus") : TEXT("ein"), D2, R1, bMoves ? Accent : White);
			Stat(TEXT("MACH"), FString::Printf(TEXT("%.2f"), J->Mach), D1, R2);
			Stat(TEXT("LAST"), FString::Printf(TEXT("%.1f"), J->LoadFactor), D2, R2, J->LoadFactor > 7.5f ? Warn : White, TEXT("g"));
			if (bBurner) ChipX = Chip(TEXT("NACHBRENNER"), ChipX, Y0 - 24, Accent);
		}
		else if (P->IsToy()) Gauge(Gx, Y0 + 104, Gas, 100.f, Whole(Gas), TEXT("% Gas"), 1.0e6f);
		else
		{
			Gauge(Gx, Y0 + 104, M.EngineRpm, 3000.f, Whole(M.EngineRpm), TEXT("U/min"), 2700.f);
			Stat(TEXT("GAS"), Whole(Gas), D1, R1, White, TEXT("%"));
			Stat(TEXT("KLAPPEN"), Whole(M.FlapsActual * 30.f), D2, R1, M.FlapsActual > 0.02f ? Accent : White, TEXT("Grad"));
			Stat(TEXT("HÖHENRUDER"), Signed(M.Controls.Elevator * 100.f), D1, R2, White, TEXT("%"));
			Stat(TEXT("TRIMMUNG"), Signed(M.Controls.Trim * 100.f), D2, R2, White, TEXT("%"));
		}
		if (M.Controls.bParkingBrake) ChipX = Chip(TEXT("PARKBREMSE"), ChipX, Y0 - 24, Warn);
		else if (M.Controls.Brake > 0.05f) ChipX = Chip(P->IsJet() && !M.bOnGround ? TEXT("LUFTBREMSE") : TEXT("BREMSE"), ChipX, Y0 - 24, Accent);
	}

	// Seat, camera and frame rate: two small lines at the bottom of the right panel.
	if (P->IsWalker()) Panel(X1 + 200, Y0 + 124, ClusterW - 200, ClusterH - 124, 0.72f);
	const float Sx = X1 + (P->IsWalker() ? 224.f : 24.f);
	if (P->Telemetry)
	{
		const FSpeedSeatTelemetry& T = *P->Telemetry;
		const bool bOk = T.bEnabled && T.bLastSendOk;
		FCanvasPen Pen;
		if (bOk) Pen.Disk(FVector2D(Sx + 5, Y0 + 148) * Scale, 9.f * Scale, Fade(Good, 0.25f));
		Pen.Disk(FVector2D(Sx + 5, Y0 + 148) * Scale, 5.f * Scale, bOk ? Good : Dim);
		Pen.Flush(Canvas);
		const float Tw = Label(bOk ? TEXT("Sitz") : TEXT("Sitz aus"), Sx + 20, Y0 + 148, 16, bOk ? White : Dim);
		if (bOk) HudText::DrawNumber(Canvas, FString::Printf(TEXT("%+.1f   %+.1f"), T.LastLateral, T.LastLongitudinal), (Sx + 34 + Tw) * Scale, (Y0 + 148) * Scale, 16.f * Scale, Dim, EWeight::Medium);
	}
	Label(FString::Printf(TEXT("%s  ·  %.0f fps  ·  %s"), P->IsWalker() ? TEXT("Zu Fuß") : *CameraName(P->CameraMode), FpsSmoothed,
		*FFlightGraphics::PresetNames()[FFlightGraphics::CurrentPreset()].ToString()), Sx, Y0 + 173, 15, Dim);
	if (P->Input.bAutoRudder && P->Craft() == ECraft::Cessna) ChipX = Chip(TEXT("AUTO-SEITENRUDER"), ChipX, Y0 - 24, Dim);
	if (P->bAutopilot) ChipX = Chip(TEXT("AUTOPILOT"), ChipX, Y0 - 24, Good);

	// Elevator and trim bars beside the right panel (the paddles hold their position: you must see where it is)
	if (P->Craft() == ECraft::Cessna)
	{
		const float Bw = 76, Bx = X1 - Bw - 12, Cy = Y0 + 84, Half = 62;
		Panel(Bx, Y0, Bw, ClusterH, 0.72f);
		FCanvasPen Pen;
		auto Bar = [&](float V, float X, const TCHAR* Name, const FLinearColor& Col)
		{
			const float Len = FMath::Clamp(V, -1.f, 1.f) * Half, Top = Cy - FMath::Max(Len, 0.f), Hb = FMath::Abs(Len);
			Pen.RoundBox((X - 6) * Scale, (Cy - Half - 4) * Scale, 12 * Scale, (2 * Half + 8) * Scale, 6 * Scale, FLinearColor(0.35f, 0.5f, 0.7f, 0.16f));
			if (Hb > 0.5f) Pen.Box((X - 6) * Scale, Top * Scale, 12 * Scale, Hb * Scale, Fade(Col, 0.55f));
			Pen.RoundBox((X - 11) * Scale, (Cy - Len - 3) * Scale, 22 * Scale, 6 * Scale, 3 * Scale, Col);
			Label(Name, X, Y0 + 172, 14, Dim, true, 0.5f);
		};
		Bar(M.Controls.Elevator, Bx + 24, TEXT("HR"), Accent);
		Bar(M.Controls.Trim, Bx + 52, TEXT("TR"), Good);
		Pen.Line(FVector2D(Bx + 10, Cy) * Scale, FVector2D(Bx + Bw - 10, Cy) * Scale, Fade(White, 0.35f), Scale);
		Pen.Flush(Canvas);
	}

	if (const AFlightEggs* Eg = AFlightEggs::Get(GetWorld()))
	{
		if (!Eg->Message.IsEmpty() && EggMsgShown != Eg->Message) { EggMsgShown = Eg->Message; EggMsgTimer = 6.f; }
		if (EggMsgTimer > 0.f)
		{
			EggMsgTimer -= GetWorld()->GetDeltaSeconds();
			Toast(EggMsgShown, Accent, FMath::Clamp(EggMsgTimer, 0.f, 1.f));
		}
	}

	if (M.StallWarning > 0.5f && !M.bOnGround)
	{
		const FString S = P->IsJet() ? TEXT("ANSTELLWINKEL") : TEXT("STALL");
		const float Pulse = 0.72f + 0.28f * FMath::Sin(GetWorld()->GetTimeSeconds() * 14.f), Tw = HudText::Width(S, 40.f * Scale, EWeight::Bold, 3.f * Scale) / Scale + 60.f;
		FCanvasPen Pen;
		Pen.RoundBox((W - Tw) * 0.5f * Scale, (H * 0.3f - 32) * Scale, Tw * Scale, 64 * Scale, 14 * Scale, Fade(Warn, 0.9f * Pulse), Fade(FLinearColor(0.6f, 0.02f, 0.02f), 0.9f * Pulse));
		Pen.Flush(Canvas);
		Label(S, W * 0.5f, H * 0.3f, 40, White, true, 0.5f, 0.f, 3.f);
	}
	if (M.bCrashed)
	{
		Panel(W * 0.5f - 300, H * 0.42f, 600, 130, 0.9f);
		Label(M.CrashReason, W * 0.5f, H * 0.42f + 44, 38, Warn, true, 0.5f);
		Label(TEXT("Neustart gleich, oder R"), W * 0.5f, H * 0.42f + 92, 20, White, false, 0.5f);
	}
}

void AFlightHUD::DrawMenu(ACessnaPawn* P)
{
	const bool bPreview = Page == EPage::Sound;
	if (P->bSoundPreview != bPreview) { P->bSoundPreview = bPreview; P->RefreshSound(); }
	DrawRect(FLinearColor(0.002f, 0.004f, 0.008f, 0.62f), 0, 0, Canvas->ClipX, Canvas->ClipY);
	const float W = Canvas->ClipX / Scale;
	const float X = W * 0.5f - 420;
	const bool bWide = Page == EPage::Controls;
	const float Px = bWide ? X - 190 : X - 40, Pw = bWide ? 1220 : 920;
	float Y = 120;
	const float Ph = Page == EPage::Controls ? 920.f : Page == EPage::Choose ? 812.f : Page == EPage::Main ? 770.f : Page == EPage::Start ? 600.f : 560.f;
	Panel(Px, 74, Pw, Ph, 0.95f);
	{
		const float T = Label(TEXT("SPEEDSEAT"), X, Y - 8, 34, White, true, 0.f, 0.f, 3.f);
		Label(TEXT("FLIGHT"), X + T + 8, Y - 8, 34, Accent, true, 0.f, 0.f, 3.f);
		FCanvasPen Pen;
		Pen.Quad(FVector2D(X, 139) * Scale, Accent, FVector2D(X + 840, 139) * Scale, FCanvasPen::Clear(Accent), FVector2D(X + 840, 141) * Scale, FCanvasPen::Clear(Accent), FVector2D(X, 141) * Scale, Accent);
		Pen.Flush(Canvas);
	}
	if (Page != Home) Button(TEXT("Zurück  (Esc)"), "back", X + 680, 91, 160, 38);
	Y += 40;
	// this row only changes the page; what does something (fly on, quit) stands on the main page
	Button(Home == EPage::Start ? TEXT("Start") : TEXT("Hauptmenü"), "page_home", X, Y, 160, 34, Page == Home);
	Button(TEXT("Fahrzeuge"), "page_choose", X + 170, Y, 160, 34, Page == EPage::Choose);
	Button(TEXT("Grafik"), "page_graphics", X + 340, Y, 160, 34, Page == EPage::Graphics);
	Button(TEXT("Steuerung"), "page_controls", X + 510, Y, 160, 34, Page == EPage::Controls);
	Button(TEXT("Ton"), "page_sound", X + 680, Y, 160, 34, Page == EPage::Sound);
	Y += 60;

	const FCraftInfo& Craft = CraftInfo(P->Craft());
	if (Page == EPage::Choose) DrawChoosePage(P, X, Y);
	else if (Page == EPage::Start)
	{
		Text(FString::Printf(TEXT("%s auf der Karibikinsel  -  der SpeedSeat bewegt sich mit"), Craft.Name), X, Y, Dim); Y += 44;
		AircraftButtons(P, X, Y);
		Button(TEXT("Spiel beenden"), "quit", X + 680, Y, 160); Y += 56;
		Button(Craft.StartHere, "start_runway", X, Y, 560, 48); Y += 64;
		if (Craft.StartAir) { Button(Craft.StartAir, "start_air", X, Y, 560, 48); Y += 64; }
		if (!P->IsJeep() && !P->IsWalker()) { Button(TEXT("Rundflug über die Insel (Autopilot)"), "start_tour", X, Y, 560, 48); Y += 64; }
		Button(TEXT("Einstellungen"), "start_settings", X, Y, 560, 48); Y += 80;
		const FFlightControlsInput& In = P->Input;
		Text(FString::Printf(TEXT("Esc: Menü im Flug   %s: alle Tasten anzeigen   %s: Kamera   %s: Instrumente   %s: Neustart   %s: Pedale neu einlernen"),
			*In.KeyText("toggle_legend"), *In.KeyText("camera_next"), *In.KeyText("toggle_hud"), *In.KeyText("reset"), *In.KeyText("wheel_reset")), X, Y, Dim, 0.9f, false);
	}
	else if (Page == EPage::Main)
	{
		Button(P->IsWalker() ? TEXT("Weiterlaufen  (Esc)") : P->IsJeep() ? TEXT("Weiterfahren  (Esc)") : TEXT("Weiterfliegen  (Esc)"), "resume", X, Y, 420, 48);
		Button(TEXT("Spiel beenden"), "quit", X + 680, Y, 160, 48); Y += 68;
		AircraftButtons(P, X, Y); Y += 50;
		if (!P->IsWalker()) { Button(FString::Printf(TEXT("Kamera: %s"), *CameraName(P->CameraMode)), "camera", X, Y, 420); Y += 50; }
		Button(Craft.ResetLabel, "reset_runway", X, Y, 420); Y += 50;
		if (Craft.StartAir) { Button(Craft.StartAir, "reset_air", X, Y, 420); Y += 50; }
		if (!P->IsJeep() && !P->IsWalker()) { Button(P->bAutopilot ? TEXT("Demo-Autopilot: an") : TEXT("Demo-Autopilot: aus"), "autopilot", X, Y, 420, 34, P->bAutopilot); Y += 60; }
		Text(FString::Printf(TEXT("Tageszeit  %02d:%02d"), int32(AFlightDayNight::Hour), int32(FMath::Fmod(AFlightDayNight::Hour, 1.f) * 60.f)), X, Y + 6);
		static const TCHAR* TimeNames[5] = { TEXT("Morgen"), TEXT("Mittag"), TEXT("Nachmittag"), TEXT("Abendrot"), TEXT("Nacht") };
		for (int32 i = 0; i < 5; ++i) Button(TimeNames[i], FName(*FString::Printf(TEXT("tod_%d"), i)), X + 190 + i * 128, Y, 122);
		Y += 46;
		Text(TEXT("Zeit läuft"), X, Y + 6);
		static const float Speeds[4] = { 0.f, 1.f, 30.f, 120.f };
		static const TCHAR* SpeedNames[4] = { TEXT("steht"), TEXT("echt"), TEXT("30x"), TEXT("120x") };
		for (int32 i = 0; i < 4; ++i) Button(SpeedNames[i], FName(*FString::Printf(TEXT("tspd_%d"), i)), X + 190 + i * 128, Y, 122, 34, FMath::IsNearlyEqual(AFlightDayNight::Speed, Speeds[i]));
		Y += 60;
		if (const AFlightEggs* Eg = AFlightEggs::Get(GetWorld()))
		{
			Text(FString::Printf(TEXT("Easter Eggs gefunden: %d / %d   (tief fliegen lohnt sich)"), Eg->Found.Num(), Eg->Eggs.Num()), X, Y, Accent); Y += 34;
		}
		if (P->Telemetry)
		{
			// seat motion strength and on/off, saved in settings.ini [telemetry] (the gains per axis stay in the file)
			FSpeedSeatTelemetry& T = *P->Telemetry;
			Text(FString::Printf(TEXT("Sitz-Bewegung  %d %%"), FMath::RoundToInt(T.Strength * 100.f)), X, Y + 6);
			Button(TEXT("-"), "seat_down", X + 190, Y, 60);
			Button(TEXT("+"), "seat_up", X + 256, Y, 60);
			Button(T.bEnabled ? TEXT("Sitz: an") : TEXT("Sitz: aus"), "seat_toggle", X + 330, Y, 160, 34, T.bEnabled);
			Y += 46;
		}
		if (P->Telemetry) Text(FString::Printf(TEXT("Telemetrie: UDP an %s:%d (wie F1), Feineinstellung je Achse in Saved/settings.ini"), *P->Telemetry->Host, P->Telemetry->Port), X, Y, Dim, 0.9f, false);
	}
	else if (Page == EPage::Graphics)
	{
		Text(TEXT("Grafikstufe"), X, Y, Dim); Y += 32;
		const int32 Cur = FFlightGraphics::CurrentPreset();
		for (int32 i = 0; i < 5; ++i)
		{
			Button(FFlightGraphics::PresetNames()[i].ToString(), FName(*FString::Printf(TEXT("gfx_%d"), i)), X + i * 168, Y, 158, 34, i == Cur);
		}
		Y += 50;
		static const TCHAR* Desc[5] = {
			TEXT("Niedrig: für alte Laptops (GTX 965M): ohne Lumen/Wolken, FXAA, 75 % Auflösung"),
			TEXT("Mittel: Wolken, TAA, weniger Vegetation"),
			TEXT("Hoch: Lumen GI + Reflexionen, Nanite, virtuelle Schatten"),
			TEXT("Episch: volle Vegetation und Sichtweite"),
			TEXT("Kino: keine Grenzen, Raytracing-Lumen auf RTX-Karten") };
		Text(Desc[Cur], X, Y, White, 0.9f); Y += 44;
		Text(FString::Printf(TEXT("3D-Auflösung: %.0f %%"), FFlightGraphics::GetResolutionScale()), X, Y + 6);
		Button(TEXT("-"), "res_down", X + 300, Y, 50);
		Button(TEXT("+"), "res_up", X + 360, Y, 50);
		Y += 50;
		Button(FFlightGraphics::GetVSync() ? TEXT("VSync: an") : TEXT("VSync: aus"), "vsync", X, Y, 300); Y += 50;
		Button(TEXT("Automatisch erkennen"), "gfx_auto", X, Y, 300); Y += 60;
		Text(FString::Printf(TEXT("Renderer: %s"), *FFlightGraphics::RhiDescription()), X, Y, Dim, 0.9f, false); Y += 28;
		Text(FString::Printf(TEXT("%.0f fps"), FpsSmoothed), X, Y, Dim, 0.9f, false); Y += 28;
		Text(TEXT("Startet die Grafikkarte nicht: Start-FlightSim.bat compat (DirectX 11)."), X, Y, Dim, 0.9f, false);
	}
	else if (Page == EPage::Sound)
	{
		FlightAudio::FVolumes& V = FlightAudio::FVolumes::Get();
		struct FRow { const TCHAR* Label; float* Val; const TCHAR* Id; };
		const FRow Rows[] = { { TEXT("Gesamt"), &V.Master, TEXT("master") }, { TEXT("Motor und Propeller"), &V.Engine, TEXT("engine") },
			{ TEXT("Effekte (Wind, Reifen, Stallhorn, Klappen)"), &V.Effects, TEXT("effects") }, { TEXT("Umgebung (Brandung, Tiere, Dorf)"), &V.Ambience, TEXT("ambience") },
			{ TEXT("Menü-Klicks"), &V.Ui, TEXT("ui") } };
		for (const FRow& Rw : Rows)
		{
			Text(Rw.Label, X, Y + 6);
			const float Bx = X + 430;
			FCanvasPen Pen;
			Pen.RoundBox(Bx * Scale, (Y + 13) * Scale, 200 * Scale, 8 * Scale, 4 * Scale, KeyTop * 1.6f);
			Pen.RoundBox(Bx * Scale, (Y + 13) * Scale, FMath::Max(8.f, 200 * *Rw.Val) * Scale, 8 * Scale, 4 * Scale, Accent);
			Pen.Disk(FVector2D(Bx + FMath::Max(4.f, 200 * *Rw.Val), Y + 17) * Scale, 9 * Scale, White);
			Pen.Flush(Canvas);
			HudText::DrawNumber(Canvas, FString::Printf(TEXT("%.0f %%"), *Rw.Val * 100.f), (Bx + 276) * Scale, (Y + 17) * Scale, 18 * Scale, White, EWeight::SemiBold, 1.f);
			Button(TEXT("-"), FName(*FString::Printf(TEXT("vol_dn_%s"), Rw.Id)), Bx + 290, Y, 44);
			Button(TEXT("+"), FName(*FString::Printf(TEXT("vol_up_%s"), Rw.Id)), Bx + 340, Y, 44);
			Y += 48;
		}
		Y += 20;
		Text(TEXT("Alle Geräusche werden live erzeugt (48 kHz): Motor nach Drehzahl und Last, Propeller, Wind,"), X, Y, Dim, 0.9f, false); Y += 26;
		Text(TEXT("Stallhorn, Reifen, Klappen; Brandung, Vögel, Frösche, Dorf, Wasserfall räumlich nach Position."), X, Y, Dim, 0.9f, false); Y += 26;
		Text(TEXT("Während diese Seite offen ist, läuft der Ton weiter, sonst ist er in der Pause aus."), X, Y, Dim, 0.9f, false);
	}
	else
	{
		DrawControlsPage(P, X, Y);
	}
}

void AFlightHUD::FitText(const FString& S, float X, float Y, float W, const FLinearColor& C, float Size)
{
	const float Px = 18.f * Size * Scale, Tw = HudText::Width(S, Px);
	const float K = Tw > W * Scale ? W * Scale / Tw : 1.f;
	HudText::Draw(Canvas, S, X * Scale, (Y + 11.f * Size) * Scale, FMath::FloorToFloat(Px * K), C);
}

void AFlightHUD::ToggleLegend()
{
	const bool bVisible = bLegendPinned || HintTimer < 15.f;
	bLegendPinned = !bVisible;
	HintTimer = 15.f;
}

void AFlightHUD::DrawLegend(ACessnaPawn* P, float Alpha)
{
	const FFlightControlsInput& In = P->Input;
	const bool bWheel = In.WheelNames().Num() > 0;
	struct FLine { FString Label, Keys, Wheel; bool bGroup; };
	TArray<FLine> Lines;
	auto Join = [](const FString& A, const FString& B) { return A.IsEmpty() ? B : B.IsEmpty() ? A : A + TEXT("  /  ") + B; };
	const TCHAR* Group = nullptr;
	for (const FControlRow& R : ControlRows())
	{
		if (R.Group) Group = GroupLabel(R, P->Craft());
		const TCHAR* Label = RowLabel(R, P->Craft(), In.IsLatchThrottle());
		if (!Label) continue;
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
		if (Group) { Lines.Add({ Group, TEXT(""), TEXT(""), true }); Group = nullptr; }
		Lines.Add({ Label, Keys, Wheel, false });
	}
	const float RowH = 26.f, W = bWheel ? 880.f : 590.f;
	Panel(24, 20, W, Lines.Num() * RowH + 60, 0.80f * Alpha);
	float Y = 32;
	// every key in its own little cap; too many of them: all smaller
	auto Caps = [&](const FString& All, float X, float Room)
	{
		TArray<FString> Parts;
		All.ParseIntoArray(Parts, TEXT("  /  "));
		float Px = 15.f, Total = 0.f;
		auto Measure = [&]() { Total = 0.f; for (const FString& S : Parts) Total += HudText::Width(S, Px * Scale, EWeight::SemiBold) / Scale + 22.f; };
		for (Measure(); Total > Room && Px > 9.f; Measure()) Px -= 1.f;
		for (const FString& S : Parts)
		{
			const float Cw = HudText::Width(S, Px * Scale, EWeight::SemiBold) / Scale + 16.f;
			FCanvasPen Pen;
			Pen.RoundBox(X * Scale, (Y + 1) * Scale, Cw * Scale, 22 * Scale, 5 * Scale, Fade(KeyTop * 1.8f, Alpha), Fade(KeyBottom * 1.8f, Alpha));
			Pen.RoundFrame(X * Scale, (Y + 1) * Scale, Cw * Scale, 22 * Scale, 5 * Scale, FMath::Max(1.f, Scale), Fade(Accent, 0.55f * Alpha), Fade(Accent, 0.25f * Alpha));
			Pen.Flush(Canvas);
			HudText::Draw(Canvas, S, (X + Cw * 0.5f) * Scale, (Y + 12) * Scale, Px * Scale, Fade(White, Alpha), EWeight::SemiBold, 0.5f);
			X += Cw + 6.f;
		}
	};
	for (const FLine& L : Lines)
	{
		if (L.bGroup) Label(L.Label.ToUpper(), 40, Y + 13, 14, Fade(Accent, Alpha), true, 0.f, 0.f, 1.f);
		else
		{
			FitText(L.Label, 40, Y + 2, 290, Fade(White, Alpha), 0.92f);
			Caps(L.Keys, 340, 260);
			if (bWheel) Caps(L.Wheel, 610, 284);
		}
		Y += RowH;
	}
	const FString Toggle = In.KeyText("toggle_legend");
	FitText((Toggle.IsEmpty() ? FString() : Toggle + TEXT(": Legende ein / aus     ")) + TEXT("Ändern: Esc, dann Steuerung"), 40, Y + 8, W - 32, Fade(Dim, Alpha), 0.85f);
}

void AFlightHUD::BindingCell(const FString& Label, FName Id, float X, float Y, float W, bool bListening, bool bUsed, bool bDouble)
{
	const float H = 27.f;
	const bool bHover = Hovered(X, Y, W, H);
	const FLinearColor Edge = bListening ? Accent : bUsed ? Good : bHover ? Accent : bDouble ? Warn : FLinearColor(0.45f, 0.62f, 0.85f, 0.25f);
	const FLinearColor Fill = bListening ? Accent : bUsed ? FLinearColor(0.02f, 0.22f, 0.07f) : bDouble ? FLinearColor(0.30f, 0.015f, 0.015f) : bHover ? KeyTop * 2.2f : KeyTop;
	FCanvasPen Pen;
	Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, 6 * Scale, Fill);
	Pen.RoundFrame(X * Scale, Y * Scale, W * Scale, H * Scale, 6 * Scale, FMath::Max(1.f, 1.3f * Scale), Edge, Edge);
	Pen.Flush(Canvas);
	if (bListening) FitText(TEXT("wartet ..."), X + 9, Y + 3, W - 18, Ink, 0.9f);
	else if (Label.IsEmpty()) FitText(TEXT("+ zuweisen"), X + 9, Y + 3, W - 18, Fade(Dim, 0.7f), 0.85f);
	else FitText(Label, X + 9, Y + 3, W - 18, White, 0.9f);
	AddHitBox(FVector2D(X * Scale, Y * Scale), FVector2D(W * Scale, H * Scale), Id, true);
}

void AFlightHUD::DrawControlsPage(ACessnaPawn* P, float X, float Y)
{
	using ECapture = FFlightControlsInput::ECapture;
	FFlightControlsInput& In = P->Input;
	APlayerController* Pc = GetOwningPlayerController();
	X -= 160;                                                   // this page is wider than the others
	const float KeyX = X + 350, KeyW = 165, DevX = X + 700, DevW = 150, Gap = 6;

	const TArray<FFlightControlsInput::FDouble> Doubles = In.DoubleBindings();
	auto IsDouble = [&](ECapture Kind, FName A) { return Doubles.ContainsByPredicate([&](const FFlightControlsInput::FDouble& D) { return D.Kind == Kind && D.Actions.Contains(A); }); };

	// what to do, or what just happened
	if (In.IsCapturing())
	{
		const FName T = In.CaptureTarget();
		const FString What = FFlightControlsInput::ActionLabel(T);
		FString Ask;
		if (In.CaptureWhat() == ECapture::Key) Ask = FString::Printf(TEXT("Drücke jetzt die neue Taste für \"%s\""), *What);
		else if (In.CaptureWhat() == ECapture::Button) Ask = FString::Printf(TEXT("Drücke jetzt am Lenkrad oder Joystick den Knopf für \"%s\""), *What);
		else if (T == FName("roll")) Ask = TEXT("Drehe das Lenkrad (oder den Joystick) jetzt nach RECHTS");
		else if (T == FName("pitch")) Ask = TEXT("Ziehe den Joystick jetzt zu dir (Nase hoch)");
		else if (T == FName("yaw")) Ask = TEXT("Bewege das Seitenruder jetzt nach RECHTS");
		else Ask = FString::Printf(TEXT("Tritt jetzt das Pedal für \"%s\" ganz durch"), *What);
		FCanvasPen Bar;
		Bar.RoundBox(X * Scale, Y * Scale, 1160 * Scale, 34 * Scale, 8 * Scale, Accent);
		Bar.Flush(Canvas);
		FitText(FString::Printf(TEXT("%s     (Esc bricht ab, noch %.0f s)"), *Ask, In.CaptureSecondsLeft()), X + 12, Y + 5, 1136, Ink, 1.f);
	}
	else if (!In.LastCaptureText.IsEmpty()) FitText(In.LastCaptureText, X, Y + 5, 1160, In.bLastCaptureOk ? Good : Accent, 1.f);
	else if (Doubles.Num())
	{
		FString S;
		for (const FFlightControlsInput::FDouble& D : Doubles)
		{
			TArray<FString> Names;
			for (const FName& A : D.Actions) Names.Add(FString::Printf(TEXT("\"%s\""), *FFlightControlsInput::ActionLabel(A)));
			S += FString::Printf(TEXT("%s%s = %s"), S.IsEmpty() ? TEXT("") : TEXT(";  "), *D.Name, *FString::Join(Names, TEXT(" und ")));
		}
		FCanvasPen Bar;
		Bar.RoundBox(X * Scale, Y * Scale, 1160 * Scale, 34 * Scale, 8 * Scale, FLinearColor(0.30f, 0.015f, 0.015f));
		Bar.Flush(Canvas);
		FitText(FString::Printf(TEXT("Doppelt belegt: %s.  Zum Ändern auf ein rotes Feld klicken."), *S), X + 12, Y + 5, 1136, White, 1.f);
	}
	else FitText(TEXT("Zum Ändern auf ein Feld klicken und dann die neue Taste drücken. Was du gerade benutzt, leuchtet grün."), X, Y + 5, 1160, White, 1.f);
	Y += 42;

	const TArray<FString> Wheels = In.WheelNames();
	Text(TEXT("Tastatur"), KeyX, Y, Accent);
	FitText(Wheels.Num() ? TEXT("Lenkrad / Joystick: ") + FString::Join(Wheels, TEXT(", ")) : FString(TEXT("Lenkrad / Joystick (gerade nicht angeschlossen)")), DevX, Y, 460, Wheels.Num() ? Accent : Dim, 1.f);
	Y += 4;

	for (const FControlRow& R : ControlRows())
	{
		if (const TCHAR* Group = GroupLabel(R, P->Craft())) { Label(FString(Group).ToUpper(), X, Y + 14, 15, Accent, true, 0.f, 0.f, 1.f); Y += 28; }
		const TCHAR* Label = RowLabel(R, P->Craft(), In.IsLatchThrottle());
		if (!Label) continue;
		FitText(Label, X, Y + 3, KeyX - X - 12, White, 0.95f);
		float Kx = KeyX, Dx = DevX;
		if (R.A == FName("pause")) { FitText(TEXT("Esc (immer)"), Kx + 9, Y + 3, KeyW - 18, Dim, 0.85f); Kx += KeyW + Gap; }
		if (!R.Axis.IsNone())
		{
			float V = 0.f;
			const bool bLive = In.AxisPosition(R.Axis, V);
			BindingCell(In.AxisText(R.Axis), FName(*(TEXT("bindaxis_") + R.Axis.ToString())), Dx, Y, DevW, In.IsCapturing(R.Axis, ECapture::Axis), false, IsDouble(ECapture::Axis, R.Axis));
			if (bLive)
			{
				// where the wheel / pedal is right now
				FCanvasPen Dot;
				Dot.RoundBox((Dx + 4 + (FMath::Clamp(V, -1.f, 1.f) + 1.f) * 0.5f * (DevW - 20)) * Scale, (Y + 21) * Scale, 12 * Scale, 4 * Scale, 2 * Scale, Good);
				Dot.Flush(Canvas);
			}
			Dx += DevW + Gap;
		}
		for (const FName& A : { R.A, R.B })
		{
			if (A.IsNone()) continue;
			if (A != FName("pause") || !In.KeyText(A).IsEmpty())
			{
				bool bDown = false;
				for (const FKey& K : In.KeysOf(A)) bDown |= Pc && Pc->IsInputKeyDown(K);
				BindingCell(In.KeyText(A), FName(*(TEXT("bindkey_") + A.ToString())), Kx, Y, KeyW, In.IsCapturing(A, ECapture::Key), bDown, IsDouble(ECapture::Key, A));
				Kx += KeyW + Gap;
			}
			const FString Btn = In.ButtonText(A);
			if (R.bButtons || !Btn.IsEmpty())
			{
				BindingCell(Btn, FName(*(TEXT("bindbtn_") + A.ToString())), Dx, Y, DevW, In.IsCapturing(A, ECapture::Button), In.IsButtonHeld(A), IsDouble(ECapture::Button, A));
				Dx += DevW + Gap;
			}
		}
		// the same as the key, for everyone who does not know the key
		if (R.A == FName("wheel_reset"))
			Button(In.CalibrationTime > 0.f ? TEXT("Füße von den Pedalen lassen ...") : TEXT("Jetzt neu einlernen (Füße von den Pedalen)"), "wheel_reset", Dx, Y, DevX + 3 * DevW + 2 * Gap - Dx, 27, true);
		Y += 30;
	}

	Y += 10;
	Button(In.bWheelSteersGround ? TEXT("Lenkrad lenkt am Boden: an") : TEXT("Lenkrad lenkt am Boden: aus"), "opt_wheel_ground", X, Y, 330, 32, In.bWheelSteersGround);
	Button(In.bWheelRudderAir ? TEXT("Lenkrad bewegt Seitenruder in der Luft: an") : TEXT("Lenkrad bewegt Seitenruder in der Luft: aus"), "opt_wheel_air", X + 340, Y, 450, 32, In.bWheelRudderAir);
	const bool bSure = FPlatformTime::Seconds() - ResetAskedAt < 5.0;
	Button(bSure ? TEXT("Wirklich? Nochmal klicken") : TEXT("Alles auf Standard zurücksetzen"), "controls_reset", X + 800, Y, 360, 32, bSure);
	if (In.IsCapturing() && Pc && Pc->WasInputKeyJustPressed(EKeys::Escape))
	{
		In.CancelCapture();
	}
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
	else if (S.StartsWith(TEXT("tod_"))) { static const float H[5] = { 7.2f, 12.f, 16.f, 17.9f, 22.f }; AFlightDayNight::SetHour(H[FCString::Atoi(*S.RightChop(4))]); AFlightDayNight::Save(); }
	else if (S.StartsWith(TEXT("tspd_"))) { static const float Sp[4] = { 0.f, 1.f, 30.f, 120.f }; AFlightDayNight::SetSpeed(Sp[FCString::Atoi(*S.RightChop(5))]); AFlightDayNight::Save(); }
	else if (S.StartsWith(TEXT("vol_")))
	{
		FlightAudio::FVolumes& V = FlightAudio::FVolumes::Get();
		const float Step = S.StartsWith(TEXT("vol_up_")) ? 0.1f : -0.1f;
		const FString Id = S.RightChop(7);
		float* Val = Id == TEXT("master") ? &V.Master : Id == TEXT("engine") ? &V.Engine : Id == TEXT("effects") ? &V.Effects : Id == TEXT("ambience") ? &V.Ambience : &V.Ui;
		*Val = FMath::Clamp(FMath::RoundToFloat((*Val + Step) * 10.f) / 10.f, 0.f, 1.f);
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

// Displays of the fight on foot (Tools/dev/FOOT.md): crosshair, hit marker, points, combo, ammunition, health, who shot. Part of AFlightHUD.
#include "FlightHUD.h"
#include "CanvasPen.h"
#include "CessnaPawn.h"
#include "FootFight.h"
#include "HudStyle.h"
#include "HudText.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Canvas.h"
#include "GameFramework/PlayerController.h"

using namespace HudStyle;

namespace { const FLinearColor Shade(0.f, 0.004f, 0.010f, 0.6f), HeadGold(1.f, 0.78f, 0.12f); }

/** True while the fight is on: the usual instruments of walking stay away then. */
bool AFlightHUD::DrawFoot(ACessnaPawn* P)
{
	const UFootFight* F = UFootFight::Get(this);
	if (!F) return false;
	const FFootPlayer& S = F->Game().Player;
	const float Cx = FullW * 0.5f, Cy = FullH * 0.5f;
	FCanvasPen Pen;
	auto At = [this](float X, float Y) { return FVector2D(X, Y) * Scale; };
	auto Stroke = [&](const FVector2D& A, const FVector2D& B, const FLinearColor& C, float W)
	{
		Pen.Line(A * Scale, B * Scale, Fade(Shade, C.A), (W + 2.5f) * Scale);
		Pen.Line(A * Scale, B * Scale, C, W * Scale);
	};
	const bool bOn = F->IsOn();

	// ---- hurt: red edges, and an arc that points at who it was
	if (bOn)
	{
		const float Low = FMath::Clamp((0.45f - S.Health) / 0.45f, 0.f, 1.f), A = FMath::Max(0.75f * FMath::Exp(-S.SinceHurt * 3.f), Low * (0.45f + 0.1f * FMath::Sin(GetWorld()->GetTimeSeconds() * 6.f)));
		if (A > 0.01f)
		{
			const float W = FullW * Scale, H = FullH * Scale, D = 210.f * Scale;
			const FLinearColor C = Fade(Warn, A), O = Fade(Warn, 0.f);
			Pen.Quad({ 0, 0 }, C, { W, 0 }, C, { W - D, D }, O, { D, D }, O);
			Pen.Quad({ 0, H }, C, { W, H }, C, { W - D, H - D }, O, { D, H - D }, O);
			Pen.Quad({ 0, 0 }, C, { 0, H }, C, { D, H - D }, O, { D, D }, O);
			Pen.Quad({ W, 0 }, C, { W, H }, C, { W - D, H - D }, O, { W - D, D }, O);
		}
		const FVector Eye = P->GetActorLocation();
		for (const UFootFight::FSting& X : F->Stings)
		{
			const FVector To = X.From - Eye;
			const float Deg = FRotator::NormalizeAxis(float(FMath::RadiansToDegrees(FMath::Atan2(To.Y, To.X))) - P->Model.Walk.HeadingDeg), Al = FMath::Clamp(1.6f - X.Age, 0.f, 1.f);
			Pen.Arc(At(Cx, Cy), 150.f * Scale, 14.f * Scale, Deg - 24.f, Deg + 24.f, Fade(Warn, Al), Fade(Warn, Al));
		}
	}

	if (F->IsDown())
	{
		// eyes shut, then the blink beside the aircraft
		const float A = FMath::SmoothStep(0.5f, 1.7f, F->DownFor);
		Pen.Box(0, 0, FullW * Scale, FullH * Scale, FLinearColor(0.f, 0.f, 0.f, A));
	}
	else if (F->OnFor < 1.f && bOn && S.SinceShot > 90.f) {}
	else if (bOn)
	{
		// ---- crosshair: as wide as the shots spread
		const FLinearColor C = S.bOnEnemy ? FLinearColor(1.f, 0.16f, 0.10f, 0.95f) : FLinearColor(1.f, 1.f, 1.f, 0.9f);
		const float Fov = F->Fov(80.f), Gap = FMath::Max(5.f, FMath::Tan(FMath::DegreesToRadians(S.Spread)) / FMath::Tan(FMath::DegreesToRadians(Fov * 0.5f)) * FullW * 0.5f);
		if (S.Weapon == EFootWeapon::Blunderbuss)
		{
			Pen.Arc(At(Cx, Cy), Gap * Scale, 5.f * Scale, 0.f, 360.f, Shade, Shade);
			Pen.Arc(At(Cx, Cy), Gap * Scale, 2.5f * Scale, 0.f, 360.f, C, C);
		}
		else for (int32 K = 0; K < 4; ++K)
		{
			const FVector2D D(K == 0 ? 1 : K == 1 ? -1 : 0, K == 2 ? 1 : K == 3 ? -1 : 0), O(Cx, Cy);
			Stroke(O + D * Gap, O + D * (Gap + 11.f), C, 2.5f);
		}
		Pen.Disk(At(Cx, Cy), 3.2f * Scale, Shade);
		Pen.Disk(At(Cx, Cy), 2.f * Scale, C);
		if (S.Reload > 0.f) Pen.Arc(At(Cx, Cy), 34.f * Scale, 5.f * Scale, 0.f, 360.f * S.Reload, White, White);
	}

	// ---- hit marker: snaps outwards; head larger and golden, knock-out red
	const UFootFight::FMark& M = F->Mark;
	const float Stay = M.bOut ? 0.34f : 0.20f;
	if (M.Age < Stay)
	{
		const float X = M.Age / Stay, Snap = 1.f - FMath::Square(1.f - FMath::Min(X * 2.5f, 1.f)), Size = M.bOut ? 21.f : M.bHead ? 16.f : 11.f, In = 8.f + (M.bOut ? 14.f : 5.f) * Snap;
		const FLinearColor C = Fade(M.bOut ? Warn : M.bHead ? HeadGold : White, 1.f - X * X);
		for (int32 K = 0; K < 4; ++K)
		{
			const FVector2D D(K & 1 ? 0.7071 : -0.7071, K & 2 ? 0.7071 : -0.7071), O(Cx, Cy);
			Stroke(O + D * In, O + D * (In + Size), C, M.bOut ? 5.f : M.bHead ? 4.2f : 3.2f);
		}
	}

	if (bOn && !F->IsDown())
	{
		// ---- health and ammunition in the lower corners
		const float Y = FullH - 74.f, W = 300.f;
		Panel(24.f, Y - 32.f, W + 40.f, 76.f, 0.70f);
		const FLinearColor Hc = S.Health > 0.5f ? Good : S.Health > 0.25f ? Accent : Warn;
		Pen.RoundBox(44.f * Scale, (Y + 14.f) * Scale, W * Scale, 14.f * Scale, 7.f * Scale, Fade(Edge, 0.22f));
		if (S.Health > 0.03f) Pen.RoundBox(44.f * Scale, (Y + 14.f) * Scale, W * S.Health * Scale, 14.f * Scale, 7.f * Scale, Hc);
		Panel(FullW - 24.f - 340.f, Y - 32.f, 340.f, 76.f, 0.70f);
		for (int32 K = 0; K < FFootRules::FullCoconuts; ++K)
		{
			const FVector2D O(FullW - 24.f - 320.f + 14.f + K * 32.f, Y + 21.f);
			Pen.Disk(O * Scale, 11.f * Scale, K < S.Coconuts ? FLinearColor(0.30f, 0.12f, 0.03f) : Fade(Edge, 0.22f));
			if (K < S.Coconuts) for (const FVector2D& D : { FVector2D(-3, -4), FVector2D(3, -4), FVector2D(0, 1) }) Pen.Disk((O + D) * Scale, 1.9f * Scale, FLinearColor(0.02f, 0.01f, 0.f));
		}
	}
	Pen.Flush(Canvas);

	// ---- points that jump out of who was hit
	const APlayerCameraManager* Cam = GetOwningPlayerController() ? GetOwningPlayerController()->PlayerCameraManager : nullptr;
	if (Cam && !F->IsDown())
		for (const UFootFight::FPop& X : F->Pops)
		{
			if (FVector::DotProduct(X.At - Cam->GetCameraLocation(), Cam->GetCameraRotation().Vector()) < 10.0) continue;
			const FVector Q = Canvas->Project(X.At, false);
			const float Up = 46.f * (1.f - FMath::Square(1.f - X.Age / 0.9f)), Pop = 1.f + 0.6f * FMath::Exp(-X.Age * 16.f), Al = FMath::Clamp((0.9f - X.Age) * 4.f, 0.f, 1.f);
			Label(FString::Printf(TEXT("+%d"), X.Points), float(Q.X) / Scale + 26.f, float(Q.Y) / Scale - Up, (X.bOut ? 34.f : X.bHead ? 27.f : 21.f) * Pop, Fade(X.bOut ? Accent : X.bHead ? HeadGold : White, Al), true, 0.f, 1.f);
		}

	if (bOn && !F->IsDown())
	{
		const float Y = FullH - 74.f;
		Label(TEXT("Gesundheit"), 44.f, Y - 8.f, 19.f, Soft);
		Label(Whole(S.Health * 100.f), 344.f, Y - 8.f, 24.f, White, true, 1.f);
		Label(S.Weapon == EFootWeapon::Blunderbuss ? TEXT("Donnerbüchse") : TEXT("Knatterbüchse"), FullW - 344.f, Y - 8.f, 19.f, Soft);
		const float Nw = Label(FString::Printf(TEXT("/ %d"), S.RoundsFull), FullW - 44.f, Y + 12.f, 20.f, Dim, true, 1.f);
		Label(S.Reload > 0.f ? TEXT("lädt") : FString::FromInt(S.Rounds), FullW - 52.f - Nw, Y + 6.f, S.Reload > 0.f ? 27.f : 42.f, S.Rounds * 4 <= S.RoundsFull ? Warn : White, true, 1.f);

		// ---- points, how many are left, combo
		Label(FString::FromInt(S.Points), Cx, 40.f, 34.f, White, true, 0.5f, 1.f);
		Label(FString::Printf(TEXT("%d von %d K.O."), S.Out, S.OutToWin), Cx, 70.f, 19.f, Soft, true, 0.5f, 1.f);
		if (S.Combo > 1)
		{
			const float Pop = 1.f + 0.55f * FMath::Exp(-F->ComboAge * 11.f), Al = FMath::Min(S.ComboLeft * 1.5f, 1.f);
			Label(FString::Printf(TEXT("%d x K.O."), S.Combo), Cx + 230.f, Cy - 60.f, (30.f + FMath::Min(S.Combo, 8) * 2.5f) * Pop, Fade(Accent, Al), true, 0.f, 1.f);
			FCanvasPen Bar;
			Bar.RoundBox((Cx + 230.f) * Scale, (Cy - 34.f) * Scale, 120.f * S.ComboLeft / FFootRules::ComboTime * Scale, 5.f * Scale, 2.5f * Scale, Fade(Accent, Al));
			Bar.Flush(Canvas);
		}
		else if (F->OutAge < 0.8f) Label(TEXT("K.O.!"), Cx + 230.f, Cy - 60.f, 32.f * (1.f + 0.55f * FMath::Exp(-F->OutAge * 11.f)), Fade(Accent, FMath::Min((0.8f - F->OutAge) * 4.f, 1.f)), true, 0.f, 1.f);

		// ---- the keys, in the first half minute
		if (F->OnFor < 28.f)
		{
			const float Al = FMath::Min(FMath::Min(F->OnFor, 28.f - F->OnFor), 1.f);
			const FString Reload = P->Input.KeyText("reset"), Nut = P->Input.KeyText("flaps_down");
			Label(FString::Printf(TEXT("Linke Maustaste: schießen    Rechte: zielen    Mausrad: Waffe wechseln    %s: Knallkokosnuss    %s: nachladen"), *Nut, *Reload), Cx, FullH - 26.f, 19.f, Fade(White, Al), true, 0.5f, 1.f);
		}
	}

	// ---- banner
	if (F->BannerAge < F->BannerFor)
	{
		const float Al = FMath::Clamp(FMath::Min(F->BannerAge * 6.f, (F->BannerFor - F->BannerAge) * 2.5f), 0.f, 1.f), Pop = 1.f + 0.35f * FMath::Exp(-F->BannerAge * 12.f);
		Label(F->Banner, Cx, FullH * 0.25f, 52.f * Pop, Fade(White, Al), true, 0.5f, 1.f);
		Label(F->Under, Cx, FullH * 0.25f + 46.f, 24.f, Fade(Soft, Al), true, 0.5f, 1.f);
	}
	return bOn;
}

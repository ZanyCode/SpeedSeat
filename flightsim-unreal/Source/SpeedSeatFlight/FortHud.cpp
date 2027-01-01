// Displays of the arcade fight for Isla Tormenta: warning, weapons, damage, the banner at the end. Part of AFlightHUD; it only
// reads UFortState. A game: made for being understood at a glance, not after any real cockpit. The map's part is in FlightMap.cpp.
#include "FlightHUD.h"
#include "CanvasPen.h"
#include "CessnaPawn.h"
#include "ControlRows.h"
#include "FlightMap.h"
#include "FortLaunchers.h"
#include "FortState.h"
#include "HudStyle.h"
#include "HudText.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Canvas.h"
#include "GameFramework/PlayerController.h"
#include "ProfilingDebugging/CsvProfiler.h"

CSV_DEFINE_CATEGORY(FortHud, true);

using HudText::EWeight;
using namespace HudStyle;
using namespace ControlTable;

namespace
{
	const FLinearColor Seen(1.f, 0.62f, 0.04f);                          // step 1; step 2 is the accent orange, step 3 the warning red
	const FLinearColor Dark(0.f, 0.004f, 0.010f, 0.75f);                 // edge below every line that lies on the picture
	const FLinearColor AlarmTop(0.62f, 0.022f, 0.016f), AlarmBottom(0.34f, 0.008f, 0.006f);
	constexpr float TurnNow = 4.f;                                       // s before the hit: the right moment for the hard turn
	constexpr double ArmsNear = 900000.0;                                // cm from the middle of the island: weapons are shown
	constexpr float PanelW = 404.f, PanelH = 126.f, Margin = 24.f;       // the instruments in the corners (FlightHUD.cpp)

	/** "von links": eight directions as the pilot sees them, 0 = ahead, clockwise. */
	const TCHAR* const FromWhere[8] = { TEXT("von vorn"), TEXT("von rechts vorn"), TEXT("von rechts"), TEXT("von rechts hinten"), TEXT("von hinten"), TEXT("von links hinten"), TEXT("von links"), TEXT("von links vorn") };

	FString Km(double Cm)
	{
		const double M = Cm * 0.01;
		return M < 950.0 ? FString::Printf(TEXT("%d m"), FMath::RoundToInt32(M / 50.0) * 50) : FString::Printf(TEXT("%.1f km"), M * 0.001).Replace(TEXT("."), TEXT(","));
	}

	/** The jet's missile and the rocket of the warning, pointing up; S = half its length. */
	void Rocket(FCanvasPen& Pen, const FVector2D& O, const FVector2D& F, float S, const FLinearColor& C)
	{
		const FVector2D R(-F.Y, F.X);
		auto At = [&](double X, double Y) { return O + R * X * S + F * Y * S; };
		Pen.Convex({ At(0, 1.0), At(0.22, 0.58), At(0.22, -0.62), At(-0.22, -0.62), At(-0.22, 0.58) }, C);
		for (const double K : { -1.0, 1.0 }) Pen.Convex({ At(0.22 * K, -0.10), At(0.62 * K, -0.62), At(0.62 * K, -0.86), At(0.22 * K, -0.60) }, C);
	}
	void Flare(FCanvasPen& Pen, const FVector2D& O, float S, const FLinearColor& C)
	{
		Pen.Disk(O, S * 0.36f, C);
		for (int32 i = 0; i < 8; ++i)
		{
			const double A = i * PI / 4.0;
			const FVector2D D(FMath::Cos(A), FMath::Sin(A));
			Pen.Line(O + D * S * 0.56, O + D * S * (i % 2 ? 0.82 : 1.0), C, FMath::Max(1.5f, S * 0.16f));
		}
	}
	void Round(FCanvasPen& Pen, const FVector2D& O, float S, const FLinearColor& C)
	{
		for (const float X : { -0.52f, 0.f, 0.52f })
		{
			const FVector2D Q = O + FVector2D(X * S, 0);
			Pen.Convex({ Q + FVector2D(0, -0.92) * S, Q + FVector2D(0.18, -0.42) * S, Q + FVector2D(0.18, 0.80) * S, Q + FVector2D(-0.18, 0.80) * S, Q + FVector2D(-0.18, -0.42) * S }, C);
		}
	}
}

/** Follows the state of the fight and remembers what the displays need: everything here costs next to nothing without one. */
void AFlightHUD::UpdateFight(ACessnaPawn* P)
{
	Taken.Reset();
	FFight& Now = Fight;
	const UFortState* F = UFortState::Get(this);
	const float Dt = GetWorld()->GetDeltaSeconds();
	const double Dist = FVector::Dist2D(P->GetActorLocation(), UFortState::Centre);
	const bool bUp = F && F->bHostile && !P->Model.bCrashed;
	Now.bZone = F && F->bHostile && F->Alert != EFortAlert::Disarmed && F->Sites.Num() > 0;
	Now.bArms = P->IsHeli() ? F && !P->Model.bCrashed && F->Arms.bShown : bUp && Now.bZone && P->IsJet() && F->Arms.bShown && Dist < ArmsNear;      // the Apache may shoot everywhere
	Now.bTarget = Now.bArms && F->Arms.Target != 0;
	if (!F) return;

	// a warning goes up at once and down after a moment, so that it does not flicker at the edge
	const int32 Level = bUp && F->Alert != EFortAlert::Disarmed ? FMath::Clamp(F->Warning, 0, 3) : 0;
	if (Level >= Now.Level || !bUp) { Now.Level = Level; Now.Hold = 0.8f; }
	else if ((Now.Hold -= Dt) <= 0.f) { Now.Level = Level; Now.Hold = 0.8f; }

	// the rocket that arrives first
	float Best = 90.f;
	int32 Rockets = 0;
	Now.bRocket = false;
	for (const FFortThreat& T : F->Threats)
	{
		if (!T.bAtPlayer || T.TimeToGo >= 90.f) continue;
		++Rockets;
		if (T.TimeToGo < Best) { Best = T.TimeToGo; Now.From = T.Pos; Now.bRocket = true; }
	}
	Now.TimeToGo = Best;
	if (Now.Level == 3 && !Now.bRocket) Now.Level = Level == 3 ? 1 : Level;      // it has lost him: no "Rakete!" without a rocket
	Now.Hit -= Dt; Now.Dodged -= Dt; Now.SiteOff -= Dt; Now.Won -= Dt; Now.Mended -= Dt;
	// one that was on its way to him and is not any more: he got away, unless it hit
	if (Rockets < Now.Rockets && F->Hits <= Now.Hits && Now.Hit <= 0.f && bUp) Now.Dodged = 2.5f;
	Now.Rockets = Rockets;
	if (!Now.bRocket && Now.Level == 2)
	{
		// the launcher that points at him best
		const FFortSite* Aims = nullptr;
		double Most = -2.0;
		for (const FFortSite& S : F->Sites)
		{
			if (!S.bAlive) continue;
			const FVector To = (P->GetActorLocation() - S.Pos).GetSafeNormal();
			const double Fit = FVector::DotProduct(To, FRotator(S.AimPitchDeg, S.AimYawDeg, 0.f).Vector());
			if (Fit > Most) { Most = Fit; Aims = &S; }
		}
		if (Aims) { Now.From = Aims->Pos; Now.Site = Aims->Name; Now.SiteId = Aims->Id; }
	}
	else if (!Now.bRocket) Now.From = UFortState::Centre;
	if (Now.Level > 0)
	{
		const FVector To = Now.From - P->GetActorLocation();
		const float Deg = FRotator::NormalizeAxis(float(FMath::RadiansToDegrees(FMath::Atan2(To.Y, To.X))) - float(P->GetActorRotation().Yaw));
		if (FMath::Abs(FRotator::NormalizeAxis(Deg - Now.Sector * 45.f)) > 30.f) Now.Sector = (FMath::RoundToInt32(Deg / 45.f) + 8) % 8;      // stays a little longer than it has to
	}

	// what just happened
	if (F->Hits != Now.Hits) Now.MendAll = 0.f;
	if (F->Hits > Now.Hits) { Now.Hit = 4.f; Now.Dodged = 0.f; }
	if (F->Hits == 0 && Now.Hits > 0 && !P->Model.bCrashed) Now.Mended = 2.5f;
	Now.Hits = F->Hits;
	Now.MendAll = Now.Hits > 0 ? FMath::Max(Now.MendAll, F->MendIn) : 0.f;
	uint32 Alive = 0;
	for (const FFortSite& S : F->Sites) if (S.bAlive) Alive |= 1u << (S.Id & 31);
	if (Now.bKnown)
		for (const FFortSite& S : F->Sites) if (!S.bAlive && (Now.Alive & 1u << (S.Id & 31))) { Now.OffName = S.Name; Now.SiteOff = 5.f; }
	if (Now.bKnown && F->bHostile && F->Alert == EFortAlert::Disarmed && Now.Alert != EFortAlert::Disarmed) { Now.Won = WonTime; Now.SiteOff = 0.f; Now.bGoal = true; }
	if (F->Alert != EFortAlert::Disarmed || !F->bHostile || (P->Model.bOnGround && Dist < 300000.0)) Now.bGoal = false;      // landed: there
	Now.Alive = Alive; Now.Alert = F->Alert; Now.bKnown = true;
	// ammunition that comes back lights up for a moment
	const int32 Load[4] = { F->Arms.Missiles, F->Arms.Rounds, F->Arms.Flares, F->Arms.Rockets };
	for (int32 i = 0; i < 4; ++i)
	{
		Now.Refill[i] = Load[i] > Now.Load[i] ? 1.f : Now.Refill[i] - Dt;
		Now.Load[i] = Load[i];
	}
}

FString AFlightHUD::ActionKey(ACessnaPawn* P, FName Action) const
{
	// who has a wheel and a button for it gets that one
	if (P->Input.WheelNames().Num() > 0) if (const FString B = FirstOf(P->Input.ButtonText(Action)); !B.IsEmpty()) return B;
	return ShortKey(P->Input.KeyText(Action));
}

/** The sign at the top: which of the three steps, from where, how long yet, what to do. Drawn before all other messages, they move down. */
void AFlightHUD::DrawFightWarning(ACessnaPawn* P)
{
	const UFortState* F = UFortState::Get(this);
	const FFight& Now = Fight;
	if (!F || P->Model.bCrashed) return;
	CSV_SCOPED_TIMING_STAT(FortHud, Warning);
	if (Now.Hit > 2.8f)      // the edges of the picture turn red once
	{
		const float A = FMath::Min((Now.Hit - 2.8f) / 0.8f, 1.f) * 0.80f, W = FullW * Scale, H = FullH * Scale, D = 190.f * Scale;
		const FLinearColor C = Fade(Warn, A), O = Fade(Warn, 0.f);
		FCanvasPen Pen;
		Pen.Quad({ 0, 0 }, C, { W, 0 }, C, { W - D, D }, O, { D, D }, O);
		Pen.Quad({ 0, H }, C, { W, H }, C, { W - D, H - D }, O, { D, H - D }, O);
		Pen.Quad({ 0, 0 }, C, { 0, H }, C, { D, H - D }, O, { D, D }, O);
		Pen.Quad({ W, 0 }, C, { W, H }, C, { W - D, H - D }, O, { W - D, D }, O);
		Pen.Flush(Canvas);
	}
	// a hit is told alone, then the warning is back; a rocket that is almost here goes first
	const bool bHitAlone = Now.Hit > 1.8f && !(Now.Level == 3 && Now.TimeToGo < 2.5f);
	if (Now.Won > 0.f)
	{
		const float Alpha = FMath::Clamp(FMath::Min(Now.Won, (WonTime - Now.Won) * 3.f + 0.05f), 0.f, 1.f);
		const TCHAR* Title = TEXT("Geschafft! Alle Werfer sind aus");
		const FString Sub = P->IsToy() || P->IsJeep() || P->IsWalker() ? TEXT("Die Garnison winkt mit weißen Bettlaken. Du bist jetzt ihr Gast.") : TEXT("Die Garnison winkt mit weißen Bettlaken: Du darfst jetzt landen. Die Bahn ist grün markiert.");
		const float W = FMath::Max(TextWidth(Title, 27.f, true), TextWidth(Sub, 19.f)) + 108.f, H = 80.f, X = (FullW - W) * 0.5f;
		Panel(X, ToastY, W, H, 0.90f * Alpha);
		FCanvasPen Pen;
		const FVector2D O(X + 42.f, ToastY + H * 0.5f);
		Pen.Disk(O * Scale, 23.f * Scale, Fade(Good, Alpha));
		Pen.Line((O + FVector2D(-10, 1)) * Scale, (O + FVector2D(-3, 9)) * Scale, Fade(Ink, Alpha), 5.f * Scale);
		Pen.Line((O + FVector2D(-3, 9)) * Scale, (O + FVector2D(11, -8)) * Scale, Fade(Ink, Alpha), 5.f * Scale);
		Pen.Flush(Canvas);
		Label(Title, X + 82.f, ToastY + 27.f, 27.f, Fade(White, Alpha), true);
		Label(Sub, X + 82.f, ToastY + 57.f, 19.f, Fade(FLinearColor(0.80f, 0.86f, 0.94f), Alpha));
		ToastY += H + 8.f;
		++ToastCount;
	}
	else if (Now.Level > 0 && !bHitAlone)
	{
		const bool bRocket = Now.Level == 3, bNow = bRocket && Now.TimeToGo <= TurnNow, bTime = bRocket && Now.TimeToGo < 60.f;
		const FLinearColor Col = bRocket ? Warn : Now.Level == 2 ? Accent : Seen;
		const FString Title = bRocket ? FString(TEXT("Rakete ")) + FromWhere[Now.Sector] + TEXT("!") : Now.Level == 2 ? (Now.Site.IsEmpty() ? FString(TEXT("Ein Werfer zielt auf dich")) : TEXT("Werfer ") + Now.Site + TEXT(" zielt auf dich")) : FString(TEXT("Radar hat dich gesehen"));
		FString Hint = bNow ? TEXT("Jetzt scharf abdrehen!") : bRocket ? TEXT("Gleich scharf abdrehen") : Now.Level == 2 ? TEXT("Gleich kommt eine Rakete. Mach dich bereit") : Now.bArms ? TEXT("Flieg ganz tief übers Wasser oder greif an") : TEXT("Dreh ab oder flieg ganz tief übers Wasser");
		// the jet has a second way out
		const FString Key = bRocket && Now.bArms && F->Arms.Flares > 0 ? ActionKey(P, "flares") : FString();
		if (!Key.IsEmpty()) Hint = bNow ? TEXT("Jetzt scharf abdrehen oder") : TEXT("Gleich scharf abdrehen oder");
		const float Cap = Key.IsEmpty() ? 0.f : FMath::Max(TextWidth(Key, 17.f, true) + 17.f, 27.2f) + 8.f, Hw = TextWidth(Hint, 21.f, true);
		const float H = 88.f, Right = bTime ? 108.f : 26.f;
		const float W = FMath::Max(540.f, 88.f + FMath::Max(TextWidth(Title, 28.f, true), Hw + (Key.IsEmpty() ? 0.f : 8.f + Cap + TextWidth(TEXT("Fackeln"), 21.f, true))) + Right), X = (FullW - W) * 0.5f, Y = ToastY;
		FCanvasPen Pen;
		const float Pulse = 0.5f + 0.5f * FMath::Sin(GetWorld()->GetTimeSeconds() * (bNow ? 13.f : 7.f));
		if (bRocket) Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, 12.f * Scale, Fade(AlarmTop, 0.95f), Fade(AlarmBottom, 0.95f));
		else Pen.RoundBox(X * Scale, Y * Scale, W * Scale, H * Scale, 12.f * Scale, Fade(GlassTop, 0.90f), Fade(GlassBottom, 0.90f));
		const FLinearColor Rim = bRocket ? FMath::Lerp(FLinearColor(1.f, 0.30f, 0.22f), White, Pulse) : Col;
		Pen.RoundFrame(X * Scale, Y * Scale, W * Scale, H * Scale, 12.f * Scale, FMath::Max(1.5f, (bRocket ? 3.f : 2.f) * Scale), Rim, Fade(Rim, 0.7f));
		// the sign of the step
		const FVector2D O = FVector2D(X + 45.f, Y + 39.f) * Scale;
		const float S = 21.f * Scale;
		if (bRocket) Rocket(Pen, O, FVector2D(0.7071, -0.7071), S * 1.12f, White);
		else if (Now.Level == 2)
		{
			Pen.Arc(O, S * 0.72f, 3.f * Scale, 0.f, 360.f, Col, Col);
			for (int32 i = 0; i < 4; ++i) { const FVector2D D(i == 0 ? 1 : i == 1 ? -1 : 0, i == 2 ? 1 : i == 3 ? -1 : 0); Pen.Line(O + D * S * 0.45, O + D * S * 1.1, Col, 3.f * Scale); }
			Pen.Disk(O, S * 0.14f, Col);
		}
		else
		{
			const FVector2D Q = O + FVector2D(-0.55, 0.62) * S;
			Pen.Disk(Q, S * 0.20f, Col);
			for (const float R : { 0.62f, 1.06f, 1.5f }) Pen.Arc(Q, S * R, 3.f * Scale, 4.f, 86.f, Col, Col);
		}
		// three steps: how far it has got
		const float Bw = (W - 40.f - 12.f) / 3.f;
		for (int32 i = 0; i < 3; ++i)
			Pen.RoundBox((X + 20.f + i * (Bw + 6.f)) * Scale, (Y + H - 12.f) * Scale, Bw * Scale, 5.f * Scale, 2.5f * Scale, i < Now.Level ? (bRocket ? White : Col) : Fade(Edge, 0.22f));
		if (bTime) Pen.Line(FVector2D(X + W - 96.f, Y + 14.f) * Scale, FVector2D(X + W - 96.f, Y + H - 24.f) * Scale, Fade(White, 0.35f), FMath::Max(1.f, 1.5f * Scale));
		Pen.Flush(Canvas);
		Label(Title, X + 88.f, Y + 25.f, 28.f, White, true);
		Label(Hint, X + 88.f, Y + 56.f, 21.f, bRocket ? White : FLinearColor(0.84f, 0.89f, 0.96f), true);
		if (!Key.IsEmpty())
		{
			const float Kx = X + 88.f + Hw + 8.f;
			KeyCap(Key, Kx, Y + 56.f, 17.f);
			Label(TEXT("Fackeln"), Kx + Cap, Y + 56.f, 21.f, White, true);
		}
		if (bTime)
		{
			HudText::DrawNumber(Canvas, FString::FromInt(FMath::Max(1, FMath::CeilToInt32(Now.TimeToGo))), (X + W - 48.f) * Scale, (Y + 32.f) * Scale, 44.f * Scale, White, EWeight::SemiBold, 0.5f);
			Label(TEXT("Sek."), X + W - 48.f, Y + 62.f, 17.f, White, true, 0.5f);
		}
		ToastY += H + 8.f;
		++ToastCount;      // one more message has room below it
	}
	if (bHitAlone || (Now.Hit > 0.f && Now.Level < 3)) Toast(Now.Hits > 1 ? TEXT("Getroffen! Noch ein Treffer und du musst neu starten") : TEXT("Getroffen! Flieg weiter, das repariert sich von selbst"), Warn, FMath::Min(Now.Hit, 1.f));
	else if (Now.SiteOff > 0.f && F->SitesLeft() > 0) Toast(FString::Printf(TEXT("Werfer %s ist aus! Noch %d von %d"), *Now.OffName, F->SitesLeft(), F->Sites.Num()), Good, FMath::Min(Now.SiteOff, 1.f));
	else if (Now.Dodged > 0.f && Now.Level < 3) Toast(TEXT("Ausgewichen!"), Good, FMath::Min(Now.Dodged, 1.f));
	else if (Now.Mended > 0.f) Toast(TEXT("Alles wieder heil"), Good, FMath::Min(Now.Mended, 1.f));
}

bool AFlightHUD::OnScreen(const FVector& World, FVector2D& Out) const
{
	const APlayerCameraManager* Cam = GetOwningPlayerController() ? GetOwningPlayerController()->PlayerCameraManager : nullptr;
	if (!Cam || Cam->GetCameraRotation().UnrotateVector(World - Cam->GetCameraLocation()).X < 1.0) return false;
	const FVector S = Canvas->Project(World, false);
	Out = FVector2D(S.X, S.Y) / Scale;
	return Out.X > 40.0 && Out.X < FullW - 40.0 && Out.Y > 40.0 && Out.Y < FullH - 40.0;
}

void AFlightHUD::Take(float X, float Y, float W, float H)
{
	Taken.Add(FBox2D(FVector2D(X, Y), FVector2D(X + W, Y + H)));
}

/** A free place for a small sign of this size beside a point of the picture; false = none, better no sign than one on another text. */
bool AFlightHUD::Place(const FVector2D& O, float Off, const FVector2D& Size, FVector2D& Out, bool bAbove)
{
	const FVector2D Over(-Size.X * 0.5, -Off - Size.Y), Under(-Size.X * 0.5, Off);
	const FVector2D Tries[] = { bAbove ? Over : Under, { Off, -Size.Y * 0.5 }, { -Off - Size.X, -Size.Y * 0.5 }, bAbove ? Under : Over, { Off, Off }, { -Off - Size.X, Off }, { -Size.X * 0.5, Off + 60.0 }, { -Size.X * 0.5, Off + 130.0 } };
	constexpr int32 Num = UE_ARRAY_COUNT(Tries);
	for (int32 k = -1; k < Num; ++k)
	{
		// first where it was in the last frame, so that it does not jump to and fro
		const int32 i = k < 0 ? FMath::Clamp(LastPlace, 0, Num - 1) : k;
		const FBox2D B(O + Tries[i], O + Tries[i] + Size);
		if (B.Min.X < 12.0 || B.Min.Y < 12.0 || B.Max.X > FullW - 12.0 || B.Max.Y > FullH - 12.0) continue;
		if (Taken.ContainsByPredicate([&](const FBox2D& U) { return U.Intersect(B); })) continue;
		LastPlace = i;
		Out = B.Min;
		Taken.Add(B);
		return true;
	}
	return false;
}

/** Everything that lies on the picture itself, and the weapons and the damage above the left instrument. Last, because it goes out of the way of all others. */
void AFlightHUD::DrawFightMarks(ACessnaPawn* P)
{
	const UFortState* F = UFortState::Get(this);
	const FFight& Now = Fight;
	if (!F || P->Model.bCrashed || (Now.Level == 0 && !Now.bArms && !Now.bGoal && Now.Hits == 0)) return;
	CSV_SCOPED_TIMING_STAT(FortHud, Marks);
	const float LeftTop = FullH - Margin - PanelH - (bAllInstruments ? 82.f : 0.f);      // top of the instruments on the left

	// ---- where nothing may be written: messages, map, instruments, the sign of the stall warning
	Take(FullW * 0.5f - 480.f, 0.f, 960.f, FMath::Max(ToastY + 4.f, 60.f));
	Take(FullW - 312.f, 0.f, 312.f, 372.f);
	Take(0.f, LeftTop - 160.f, Margin + PanelW + 12.f, 400.f);
	Take(FullW - Margin - PanelW - 124.f, FullH - 290.f, 600.f, 290.f);
	Take(0.f, FullH - 76.f, FullW, 76.f);
	if (P->Model.StallWarning > 0.5f) Take(FullW * 0.5f - 210.f, FullH * 0.27f - 32.f, 420.f, 64.f);

	FCanvasPen Pen;
	// a line with a dark edge
	auto Stroke = [&](const FVector2D& A, const FVector2D& B, const FLinearColor& C, float W)
	{
		Pen.Line(A * Scale, B * Scale, Fade(Dark, C.A), (W + 3.f) * Scale);
		Pen.Line(A * Scale, B * Scale, C, W * Scale);
	};
	auto Ring = [&](const FVector2D& O, float R, float W, const FLinearColor& C)
	{
		Pen.Arc(O * Scale, R * Scale, (W + 3.f) * Scale, 0.f, 360.f, Fade(Dark, C.A), Fade(Dark, C.A));
		Pen.Arc(O * Scale, R * Scale, W * Scale, 0.f, 360.f, C, C);
	};

	// ---- where the danger comes from: a ring round the rocket in sight, else an arrow at the edge that says where to look
	const APlayerCameraManager* Cam = GetOwningPlayerController() ? GetOwningPlayerController()->PlayerCameraManager : nullptr;
	TArray<FVector2D, TInlineAllocator<8>> Rings;      // where rings are: no other small mark there
	auto Near = [](const FVector2D& A, const FVector2D& B, double D) { return FVector2D::DistSquared(A, B) < D * D; };
	auto AtRing = [&](const FVector2D& A, double D) { return Rings.ContainsByPredicate([&](const FVector2D& R) { return Near(A, R, D); }); };
	auto Point = [&](const FVector& World, const FLinearColor& C, float Size, bool bRing)
	{
		FVector2D S;
		if (OnScreen(World, S) && S.Y < FullH - 180.0)
		{
			if (!bRing || AtRing(S, 44.0)) return;
			Rings.Add(S);
			const float R = Size * 0.8f;
			Take(S.X - R - 14.f, S.Y - R - 14.f, 2.f * R + 28.f, 2.f * R + 28.f);
			Ring(S, R, 3.f, C);
			for (int32 i = 0; i < 4; ++i) { const double A = PI * (0.25 + 0.5 * i); const FVector2D D(FMath::Cos(A), FMath::Sin(A)); Stroke(S + D * (R + 3.0), S + D * (R + 12.0), C, 3.f); }
			return;
		}
		if (!Cam) return;
		const FVector V = Cam->GetCameraRotation().UnrotateVector(World - Cam->GetCameraLocation());
		FVector2D D(V.Y, -V.Z + (V.X < 0.0 ? -0.25 * V.X : 0.0));      // straight behind: down
		D = D.IsNearlyZero() ? FVector2D(0, 1) : D.GetSafeNormal();
		const FVector2D At(FullW * 0.5 + D.X * FullW * 0.385, FullH * 0.48 + D.Y * FullH * 0.285), R(-D.Y, D.X);
		const FVector2D Tip = (At + D * Size) * Scale, Tail = (At - D * Size * 0.28) * Scale, Left = (At - D * Size * 0.72 - R * Size * 0.95) * Scale, Rght = (At - D * Size * 0.72 + R * Size * 0.95) * Scale;
		auto Rim = [&](float W, const FLinearColor& Col)
		{
			const FVector2D P[4] = { Tip, Rght, Tail, Left };
			for (int32 i = 0; i < 4; ++i) { Pen.Line(P[i], P[(i + 1) % 4], Col, W * Scale); Pen.Disk(P[i], W * 0.5f * Scale, Col); }
		};
		Rim(9.f, FLinearColor(0.f, 0.004f, 0.010f));
		Rim(5.f, White);
		Pen.Tri(Tip, Rght, Tail, C);
		Pen.Tri(Tip, Tail, Left, C);
	};
	const float Beat = 1.f + 0.10f * FMath::Sin(GetWorld()->GetTimeSeconds() * 11.f);
	if (Now.Level == 3)
	{
		const UFortLaunchers* Bodies = GetWorld()->GetSubsystem<UFortLaunchers>();
		for (const FFortThreat& T : F->Threats)
		{
			if (!T.bAtPlayer || T.TimeToGo >= 90.f) continue;
			// round the body as it is drawn: its place and, close by, its size
			FVector At = T.Pos;
			float Size = FMath::GetMappedRangeValueClamped(FVector2f(1.f, 8.f), FVector2f(38.f, 25.f), T.TimeToGo);
			if (FTransform Body; Bodies && Cam && Bodies->Shown(T.Id, Body))
			{
				At = Body.GetLocation();
				const FVector Way = At - Cam->GetCameraLocation();
				const double Side = FVector::CrossProduct(Body.GetUnitAxis(EAxis::X), Way.GetSafeNormal()).Size(), Half = (230.0 * Side + 45.0) * Body.GetScale3D().X;
				const double Focal = FullW * 0.5 / FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(Cam->GetFOVAngle(), 20.f, 150.f) * 0.5f));
				Size = FMath::Clamp(float(Half / FMath::Max(Way.Size(), 100.0) * Focal * 1.4), Size, 120.f);
			}
			Point(At, Warn, Size * Beat, true);
		}
	}
	else if (Now.Level > 0) Point(Now.From, Now.Level == 2 ? Accent : Seen, 24.f, Now.Level == 2 && !(Now.bArms && F->Arms.Target == Now.SiteId));

	// ---- Eurofighter and Apache: launchers, the one the seeker looks at, where the cannon hits
	if (Now.bArms && P->bHudVisible)
	{
		const FFortArms& A = F->Arms;
		FVector2D S, Aimed(-1e4, -1e4);
		if (const FFortSite* T = F->Sites.FindByPredicate([&](const FFortSite& X) { return X.bAlive && X.Id == A.Target; })) if (OnScreen(T->Pos, S)) Aimed = S;
		for (const FFortSite& T : F->Sites)
		{
			// the others: small and quiet, not on mirrors and frames of the cockpit
			if (!T.bAlive || T.Id == A.Target || !OnScreen(T.Pos, S) || (P->InCockpitView() && !(GlassBox.bIsValid && GlassBox.IsInside(S)))) continue;
			const FVector2D Q = S - FVector2D(0, 16);
			if (AtRing(Q, 58.0) || Near(Q, Aimed, 78.0)) continue;
			Pen.Tri((Q + FVector2D(0, 10)) * Scale, (Q + FVector2D(-10, -7)) * Scale, (Q + FVector2D(10, -7)) * Scale, Dark);
			Pen.Tri((Q + FVector2D(0, 6)) * Scale, (Q + FVector2D(-6, -5)) * Scale, (Q + FVector2D(6, -5)) * Scale, Fade(White, 0.85f));
		}
		if (!A.Aim.IsZero() && OnScreen(A.Aim, S))
		{
			const FLinearColor C = A.bCannonOn ? Accent : A.Rounds > 0 ? Good : Dim;
			const float R = A.bCannonOn ? 11.f : 14.f;
			Ring(S, R, 2.5f, C);
			for (int32 i = 0; i < 4; ++i) { const FVector2D D(i == 0 ? 1 : i == 1 ? -1 : 0, i == 2 ? 1 : i == 3 ? -1 : 0); Stroke(S + D * R, S + D * (R + 8.0), C, 2.5f); }
			Pen.Disk(S * Scale, 2.8f * Scale, C);
		}
		// the target last: its sign with the text lies over all other marks
		for (const FFortSite& T : F->Sites)
		{
			if (!T.bAlive || T.Id != A.Target || !OnScreen(T.Pos, S)) continue;
			const bool bLocked = A.Lock >= 1.f, bFire = bLocked && A.bInRange && A.Missiles > 0;
			const FLinearColor C = bLocked ? Good : White;
			// four corners close in while the lock fills up, then the frame is whole
			const double K = FMath::Lerp(50.0, 30.0, double(FMath::Clamp(A.Lock, 0.f, 1.f))) * (bFire ? Beat : 1.f), L = bLocked ? K : 13.0;
			for (const double X : { -1.0, 1.0 })
				for (const double Y : { -1.0, 1.0 })
				{
					Stroke(S + FVector2D(X * K, Y * K), S + FVector2D(X * (K - L), Y * K), C, 3.f);
					Stroke(S + FVector2D(X * K, Y * K), S + FVector2D(X * K, Y * (K - L)), C, 3.f);
				}
			const FString Key = bFire ? ActionKey(P, "fire_missile") : FString();
			const FString Who = FString::Printf(TEXT("%s  %s"), *T.Name, *Km(FVector::Dist(T.Pos, P->GetActorLocation())));
			const TCHAR* Text = A.Missiles <= 0 ? TEXT("Raketen laden nach") : !A.bInRange ? TEXT("Näher heran") : bLocked ? TEXT("Feuer!") : TEXT("Ziel im Bild halten");
			const float Cap = Key.IsEmpty() ? 0.f : FMath::Max(TextWidth(Key, 16.f, true) + 16.f, 25.6f) + 8.f, Tw = TextWidth(Text, 20.f, true) + Cap;
			const FVector2D Size(FMath::Max(FMath::Max(TextWidth(Who, 18.f, true), Tw) + 28.f, 190.f), 66.f);
			if (FVector2D B; Place(S, 60.f, Size, B, !P->InCockpitView()))
			{
				Pen.Flush(Canvas);
				Panel(B.X, B.Y, Size.X, Size.Y, 0.80f);
				const float Mx = B.X + Size.X * 0.5f, Bw = Size.X - 28.f;
				Label(Who, Mx, B.Y + 17.f, 18.f, Soft, true, 0.5f);
				if (!Key.IsEmpty()) KeyCap(Key, Mx - Tw * 0.5f, B.Y + 41.f, 16.f);
				Label(Text, Mx - Tw * 0.5f + Cap, B.Y + 41.f, 20.f, bFire ? Good : White, true);
				Pen.RoundBox((B.X + 14.f) * Scale, (B.Y + 56.f) * Scale, Bw * Scale, 5.f * Scale, 2.5f * Scale, Fade(Edge, 0.25f));
				if (A.Lock > 0.02f) Pen.RoundBox((B.X + 14.f) * Scale, (B.Y + 56.f) * Scale, Bw * FMath::Min(A.Lock, 1.f) * Scale, 5.f * Scale, 2.5f * Scale, bLocked ? Good : Blue);
			}
		}
	}

	// ---- all launchers off: the runway is the goal until he has landed
	if (Now.bGoal && P->bHudVisible)
	{
		const FFlightMap::FRunway& R = FFlightMap::Get().Runways.Last();
		const FVector W(R.N * 100.0, R.E * 100.0, UFortState::Centre.Z + 3000.0);
		const double Dist = FVector::Dist(W, P->GetActorLocation());
		FVector2D S;
		if (Dist > 60000.0 && OnScreen(W, S))
		{
			const FVector2D Tip = S - FVector2D(0, 8);
			Pen.Tri((Tip + FVector2D(0, 5)) * Scale, (Tip + FVector2D(-17, -23)) * Scale, (Tip + FVector2D(17, -23)) * Scale, Dark);
			Pen.Tri(Tip * Scale, (Tip + FVector2D(-12, -19)) * Scale, (Tip + FVector2D(12, -19)) * Scale, Good);
			const FString Text = TEXT("Landebahn  ") + Km(Dist);
			const FVector2D Size(TextWidth(Text, 19.f, true) + 28.f, 32.f);
			if (FVector2D B; Place(S, 34.f, Size, B, false))
			{
				Pen.Flush(Canvas);
				Panel(B.X, B.Y, Size.X, Size.Y, 0.80f);
				Label(Text, B.X + 14.f, B.Y + 16.f, 19.f, White, true);
			}
		}
	}

	// ---- above the instrument on the left: what is on board, then what is broken
	float Y = LeftTop - 8.f;
	if (Now.bArms && P->bHudVisible)
	{
		const FFortArms& A = F->Arms;
		constexpr float H = 122.f;
		Y -= H;
		Pen.Flush(Canvas);
		Panel(Margin, Y, PanelW, H, 0.74f);
		struct FKind { int32 Icon; const TCHAR* Name; FName Action; int32 Has, Full; };      // Icon: also the place in Now.Load
		TArray<FKind, TInlineAllocator<4>> Kinds;
		const bool bRockets = A.RocketsFull > 0;      // the Apache: one key for both, with a target it is a guided one
		Kinds.Add({ 0, bRockets ? TEXT("Gelenkt") : TEXT("Raketen"), "fire_missile", A.Missiles, A.MissilesFull });
		if (bRockets) Kinds.Add({ 3, TEXT("Raketen"), "fire_missile", A.Rockets, A.RocketsFull });
		Kinds.Add({ 1, TEXT("Kanone"), "fire_cannon", A.Rounds, A.RoundsFull });
		Kinds.Add({ 2, TEXT("Fackeln"), "flares", A.Flares, A.FlaresFull });
		const float Tight = bRockets ? 0.8f : 1.f;
		for (int32 n = 0; n < Kinds.Num(); ++n)
		{
			const FKind& K = Kinds[n];
			const int32 i = K.Icon;
			const float W = PanelW / Kinds.Num(), X = Margin + n * W, Cx = X + W * 0.5f;
			const bool bEmpty = K.Has <= 0;
			const FLinearColor C = Now.Refill[i] > 0.f ? FMath::Lerp(White, Good, FMath::Min(Now.Refill[i] * 2.f, 1.f)) : bEmpty ? FLinearColor(1.f, 0.30f, 0.24f) : White;
			const FVector2D Io = FVector2D(X + 32.f * Tight * Tight, Y + 26.f) * Scale;
			if (i == 0 || i == 3) Rocket(Pen, Io, FVector2D(0, -1), (i == 3 ? 10.f : 15.f) * Scale, bEmpty ? Dim : Soft); else if (i == 1) Round(Pen, Io, 13.f * Scale, bEmpty ? Dim : Soft); else Flare(Pen, Io, 14.f * Scale, bEmpty ? Dim : Soft);
			if (n > 0) Pen.Line(FVector2D(X, Y + 14.f) * Scale, FVector2D(X, Y + H - 14.f) * Scale, Fade(Edge, 0.22f), FMath::Max(1.f, Scale));
			HudText::DrawNumber(Canvas, FString::FromInt(FMath::Max(K.Has, 0)), (X + 58.f * Tight * Tight) * Scale, (Y + 26.f) * Scale, 32.f * Tight * Scale, C, EWeight::SemiBold);
			// how much of the full load is left, and that it comes back by itself
			const float Bw = W - 32.f, Part = K.Full > 0 ? FMath::Clamp(float(K.Has) / K.Full, 0.f, 1.f) : 0.f;
			Pen.RoundBox((X + 16.f) * Scale, (Y + 47.f) * Scale, Bw * Scale, 5.f * Scale, 2.5f * Scale, Fade(Edge, 0.25f));
			if (Part > 0.03f) Pen.RoundBox((X + 16.f) * Scale, (Y + 47.f) * Scale, Bw * Part * Scale, 5.f * Scale, 2.5f * Scale, Now.Refill[i] > 0.f ? Good : Blue);
			if (bEmpty) { Fit(TEXT("lädt nach …"), Cx, Y + 82.f, W - 10.f, 18.f, White, true, 0.5f); continue; }
			const FString Key = ActionKey(P, K.Action);
			Label(K.Name, Cx, Y + (Key.IsEmpty() ? 82.f : 68.f), 17.f, Soft, true, 0.5f);
			if (!Key.IsEmpty()) KeyCap(Key, Cx - 0.5f * FMath::Max(TextWidth(Key, 15.f, true) + 15.f, 24.f), Y + 97.f, 15.f);
		}
		Y -= 8.f;
	}
	if (Now.Hits > 0)
	{
		constexpr float H = 58.f;
		Y -= H;
		const int32 Hits = FMath::Min(Now.Hits, 3), Left = FMath::CeilToInt32(F->MendIn);
		Pen.Flush(Canvas);
		Panel(Margin, Y, PanelW, H, 0.80f);
		for (int32 i = 0; i < 3; ++i)
		{
			const FVector2D O = FVector2D(Margin + 26.f + i * 24.f, Y + 22.f) * Scale;
			Pen.Disk(O, 9.f * Scale, i < Hits ? Warn : Fade(Edge, 0.28f));
			if (i < Hits) for (const double K : { -1.0, 1.0 }) Pen.Line(O - FVector2D(3.6, 3.6 * K) * Scale, O + FVector2D(3.6, 3.6 * K) * Scale, White, 2.f * Scale);
		}
		Label(FString::Printf(TEXT("Treffer %d von 3"), Hits), Margin + 98.f, Y + 22.f, 20.f, White, true);
		Label(Left > 0 ? FString::Printf(TEXT("repariert in %d s"), Left) : FString(TEXT("repariert sich")), Margin + PanelW - 18.f, Y + 22.f, 17.f, Soft, true, 1.f);
		// the bar fills up as it mends
		const float Bw = PanelW - 36.f;
		Pen.RoundBox((Margin + 18.f) * Scale, (Y + 43.f) * Scale, Bw * Scale, 6.f * Scale, 3.f * Scale, Fade(Edge, 0.25f));
		Pen.RoundBox((Margin + 18.f) * Scale, (Y + 43.f) * Scale, Bw * FMath::Clamp(1.f - F->MendIn / FMath::Max(Now.MendAll, 1.f), 0.03f, 1.f) * Scale, 6.f * Scale, 3.f * Scale, Hits > 1 ? Accent : Good);
	}
	Pen.Flush(Canvas);
}

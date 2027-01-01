// Displays of the campaign and its page in the menu. Part of AFlightHUD; what happens is decided in Campaign.cpp.
#include "FlightHUD.h"
#include "CampaignDirector.h"
#include "CanvasPen.h"
#include "CessnaPawn.h"
#include "HudStyle.h"
#include "HudText.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Canvas.h"
#include "GameFramework/PlayerController.h"

using namespace HudStyle;

namespace CampHud
{
	const FLinearColor CampShade(0.f, 0.004f, 0.010f, 0.75f), CampBean(0.16f, 0.045f, 0.012f), CampTin(0.55f, 0.58f, 0.62f), CampLabel(0.10f, 0.42f, 0.12f);
	// the panel of the menu, as in FlightMenu.cpp
	constexpr float CampX = 88.f, CampW = 636.f, CampTop = 262.f;

	/** Everybody has a colour and a letter. */
	FLinearColor CampColor(ECampWho W)
	{
		switch (W)
		{
		case ECampWho::Oma: return FLinearColor(0.62f, 0.10f, 0.42f);
		case ECampWho::General: return FLinearColor(0.55f, 0.06f, 0.03f);
		case ECampWho::Blitz: return FLinearColor(0.05f, 0.25f, 0.60f);
		case ECampWho::Ole: return FLinearColor(0.60f, 0.32f, 0.03f);
		case ECampWho::Pauli: return FLinearColor(0.07f, 0.38f, 0.16f);
		default: return FLinearColor(0.60f, 0.62f, 0.66f);
		}
	}
	const TCHAR* CampLetter(ECampWho W)
	{
		static const TCHAR* const L[] = { TEXT("O"), TEXT("G"), TEXT("B"), TEXT("Ö"), TEXT("P"), TEXT("K") };
		return W == ECampWho::Ole ? TEXT("Ole") : W == ECampWho::Gerda ? TEXT("Kjau") : L[int32(W)];
	}
	FString CampFar(double M) { return M < 950.0 ? FString::Printf(TEXT("%.0f m"), M) : FString::Printf(TEXT("%.1f km"), M * 0.001).Replace(TEXT("."), TEXT(",")); }
	FString CampClock(float S) { const int32 N = FMath::Max(FMath::CeilToInt32(S), 0); return FString::Printf(TEXT("%d:%02d"), N / 60, N % 60); }
}

/** Three bean tins in a row, the won ones in colour. Bits as in FCampaign::FResult. */
void AFlightHUD::DrawCans(float X, float Yc, float Size, uint8 Cans)
{
	using namespace CampHud;
	FCanvasPen Pen;
	for (int32 i = 0; i < 3; ++i)
	{
		const bool bHas = (Cans >> i) & 1;
		const float W = Size * 0.72f, L = X + i * Size * 0.95f, T = Yc - Size * 0.5f;
		Pen.RoundBox(L * Scale, T * Scale, W * Scale, Size * Scale, Size * 0.14f * Scale, bHas ? CampTin : Fade(Edge, 0.18f));
		if (!bHas) continue;
		Pen.Box(L * Scale, (T + Size * 0.24f) * Scale, W * Scale, Size * 0.52f * Scale, CampLabel);
		Pen.Disk(FVector2D(L + W * 0.5f, Yc) * Scale, Size * 0.15f * Scale, Accent);
	}
	Pen.Flush(Canvas);
}

void AFlightHUD::DrawCampaign(ACessnaPawn* P)
{
	using namespace CampHud;
	const UCampaignDirector* D = UCampaignDirector::Get(this);
	if (!D || (!D->IsOn() && D->Dark <= 0.f)) return;
	const FCampaign& G = D->Game;
	const float Cx = FullW * 0.5f, Now = GetWorld()->GetTimeSeconds();
	FCanvasPen Pen;

	// ---- beans on the windscreen: under everything that has to be read
	if (G.Phase == ECampPhase::Playing && G.Beans > 0.f)
	{
		FRandomStream R(77);
		const int32 Num = FMath::RoundToInt32(G.Beans * 70.f);
		for (int32 i = 0; i < Num; ++i)
		{
			const FVector2D O(R.FRandRange(0.f, FullW), R.FRandRange(0.f, FullH));
			const float S = R.FRandRange(14.f, 46.f), A = R.FRandRange(0.f, 360.f), C = FMath::Cos(FMath::DegreesToRadians(A)), N = FMath::Sin(FMath::DegreesToRadians(A));
			for (const float K : { -0.45f, 0.45f }) Pen.Disk((O + FVector2D(C, N) * (S * K)) * Scale, S * 0.62f * Scale, CampBean);
			Pen.Disk((O + FVector2D(-N, C) * (S * 0.2f)) * Scale, S * 0.55f * Scale, CampBean * 1.5f);
		}
		Pen.Flush(Canvas);
	}

	const bool bPlays = G.Phase == ECampPhase::Playing && D->Dark < 0.6f;
	if (bPlays)
	{
		const FCampStep& T = G.Step();
		// ---- where it goes: rings in the air for what has to be flown through, an arrow for everything else
		const APlayerCameraManager* Cam = GetOwningPlayerController() ? GetOwningPlayerController()->PlayerCameraManager : nullptr;
		if (G.bMarker && Cam)
		{
			const bool bRing = T.Goal == ECampGoal::Route, bBoss = T.Goal == ECampGoal::Boss;
			const FVector At = D->MarkerUe() + FVector(0, 0, bRing || bBoss ? 0.0 : 250.0);
			const double Dist = FVector::Dist(At, P->GetActorLocation()) * 0.01;
			const FString Text = FString(bRing ? TEXT("") : CampPlaceName(T.Place)) + (bRing ? TEXT("") : TEXT("  ")) + CampFar(Dist);
			FVector2D S;
			if (OnScreen(At, S) && S.Y > 120.0 && S.Y < FullH - 120.0)
			{
				if (bRing)
				{
					const double Focal = FullW * 0.5 / FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(Cam->GetFOVAngle(), 20.f, 150.f) * 0.5f));
					const float R = FMath::Clamp(float(G.MarkerRadius * 0.6 / FMath::Max(Dist, 1.0) * Focal), 18.f, 420.f), Pulse = 1.f + 0.04f * FMath::Sin(Now * 5.f);
					Pen.Arc(S * Scale, R * Pulse * Scale, 9.f * Scale, 0.f, 360.f, CampShade, CampShade);
					Pen.Arc(S * Scale, R * Pulse * Scale, 5.f * Scale, 0.f, 360.f, Accent, Accent);
					Pen.Flush(Canvas);
					Label(Text, S.X, S.Y + R + 22.f, 19.f, White, true, 0.5f, 1.f);
				}
				else if (!bBoss || Dist > 1800.0)      // near by the sign of the seeker stands there
				{
					const FVector2D Tip = S + FVector2D(0, 5.0 * FMath::Sin(Now * 4.0));
					Pen.Tri((Tip + FVector2D(0, 4)) * Scale, (Tip + FVector2D(-16, -23)) * Scale, (Tip + FVector2D(16, -23)) * Scale, CampShade);
					Pen.Tri(Tip * Scale, (Tip + FVector2D(-11, -19)) * Scale, (Tip + FVector2D(11, -19)) * Scale, Accent);
					Pen.Flush(Canvas);
					const float Nw = Label(Text, Tip.X, Tip.Y - 40.f, 19.f, White, true, 0.5f, 1.f);
					Take(Tip.X - Nw * 0.5f - 6.f, Tip.Y - 56.f, Nw + 12.f, 60.f);
				}
			}
			else
			{
				// out of sight: an arrow says where to turn
				const FVector V = Cam->GetCameraRotation().UnrotateVector(At - Cam->GetCameraLocation());
				FVector2D To(V.Y, -V.Z + (V.X < 0.0 ? -0.25 * V.X : 0.0));
				To = To.IsNearlyZero() ? FVector2D(0, 1) : To.GetSafeNormal();
				const FVector2D O(Cx + To.X * FullW * 0.33, FullH * 0.46 + To.Y * FullH * 0.22), Side(-To.Y, To.X);
				Pen.Tri((O + To * 22.f) * Scale, (O + Side * 16.f - To * 4.f) * Scale, (O - Side * 16.f - To * 4.f) * Scale, CampShade);
				Pen.Tri((O + To * 17.f) * Scale, (O + Side * 11.f - To * 1.f) * Scale, (O - Side * 11.f - To * 1.f) * Scale, Accent);
				Pen.Flush(Canvas);
				Label(Text, O.X - To.X * 74.f, O.Y - To.Y * 30.f, 19.f, White, true, 0.5f, 1.f);
			}
		}

		// ---- what to do, in the upper left corner
		const float X = 24.f, W = 470.f;
		const bool bUse = T.Goal == ECampGoal::Use && D->TakesUse(*P), bBar = G.Hold > 0.01f || bUse, bSeen = G.Seen > 0.f;
		const float H = 78.f + (bBar ? 44.f : 0.f) + (bSeen ? 44.f : 0.f);
		Panel(X, 24.f, W, H, 0.80f);
		Take(X, 24.f, W, H);
		Fit(FString::Printf(TEXT("Mission %d: %s"), G.Mission + 1, G.Current().Name), X + 18.f, 46.f, W - 130.f, 17.f, Soft);
		if (G.TimeLeft >= 0.f)
		{
			const bool bHurry = G.TimeLeft < 20.f;
			Label(CampClock(G.TimeLeft), X + W - 18.f, 46.f, bHurry && FMath::Frac(Now * 2.f) < 0.5f ? 27.f : 24.f, bHurry ? Warn : White, true, 1.f);
		}
		const FString Count = G.CountOf > 0 ? FString::Printf(TEXT("%d / %d"), G.Count, G.CountOf) : FString();
		const float Cw = Count.IsEmpty() ? 0.f : TextWidth(Count, 24.f, true) + 16.f;
		const float New = FMath::Clamp(1.f - (D->StepFor - 0.2f) * 0.7f, 0.f, 1.f);      // a new goal lights up
		Fit(T.Title, X + 18.f, 78.f, W - 36.f - Cw, 23.f, FMath::Lerp(White, Accent, New), true);
		if (!Count.IsEmpty()) Label(Count, X + W - 18.f, 78.f, 24.f, Accent, true, 1.f);
		float Y = 108.f;
		auto Bar = [&](const FString& Name, float Part, const FLinearColor& C)
		{
			Label(Name, X + 18.f, Y + 6.f, 17.f, Soft, true);
			Pen.RoundBox((X + 18.f) * Scale, (Y + 21.f) * Scale, (W - 36.f) * Scale, 9.f * Scale, 4.5f * Scale, Fade(Edge, 0.25f));
			if (Part > 0.02f) Pen.RoundBox((X + 18.f) * Scale, (Y + 21.f) * Scale, (W - 36.f) * FMath::Min(Part, 1.f) * Scale, 9.f * Scale, 4.5f * Scale, C);
			Pen.Flush(Canvas);
			Y += 44.f;
		};
		if (bBar) Bar(T.Goal == ECampGoal::Use ? P->Input.KeyText("use") + TEXT(" gedrückt halten") : T.Goal == ECampGoal::Photo ? FString(TEXT("Ruhig halten, Oma stellt scharf")) : T.Goal == ECampGoal::Still ? FString(TEXT("Nicht bewegen")) : FString(TEXT("Gleich geschafft")), G.Hold, Good);
		if (bSeen) Bar(TEXT("Das Radar sieht dich: tiefer!"), G.Seen, Warn);

		// ---- the name of the mission at its beginning
		if (G.StepIndex == 0 && G.Tries == 1 && G.Time < 5.f)
		{
			const float A = FMath::Clamp(FMath::Min(G.Time * 2.f, 5.f - G.Time), 0.f, 1.f);
			Label(FString::Printf(TEXT("Mission %d"), G.Mission + 1), Cx, FullH * 0.24f, 26.f, Fade(Accent, A), true, 0.5f, 1.f);
			Label(G.Current().Name, Cx, FullH * 0.24f + 48.f, 52.f, Fade(White, A), true, 0.5f, 1.f);
		}
	}

	// ---- what is said
	if (G.bLine && D->IsOn())
	{
		const float W = 860.f, H = 104.f, X = Cx - W * 0.5f, Y = FullH - 246.f, In = FMath::Min(G.LineAge * 6.f, 1.f);
		const FLinearColor C = CampColor(G.Line.Who);
		Panel(X, Y + (1.f - In) * 14.f, W, H, 0.86f * In);
		Take(X, Y, W, H);
		const float Speak = G.LineAge < 1.4f ? 2.5f * FMath::Abs(FMath::Sin(Now * 16.f)) : 0.f;      // the face moves while the voice is heard
		Pen.Disk(FVector2D(X + 54.f, Y + H * 0.5f) * Scale, (36.f + Speak) * Scale, White);
		Pen.Disk(FVector2D(X + 54.f, Y + H * 0.5f) * Scale, (33.f + Speak) * Scale, C);
		Pen.Flush(Canvas);
		const FString Letter = CampLetter(G.Line.Who);
		Label(Letter, X + 54.f, Y + H * 0.5f, Letter.Len() > 3 ? 20.f : Letter.Len() > 1 ? 24.f : 36.f, White, true, 0.5f);
		Label(CampWhoName(G.Line.Who), X + 108.f, Y + 24.f, 19.f, FMath::Lerp(C, White, 0.55f), true);
		Wrap(G.Line.Text, X + 108.f, Y + 51.f, W - 134.f, 22.f, White, 29.f);
	}

	// ---- lost or won
	if (G.Phase == ECampPhase::Failed)
	{
		const float A = FMath::Min(D->Since * 3.f, 1.f), W = 820.f, X = Cx - W * 0.5f, Y = FullH * 0.30f;
		Panel(X, Y, W, 150.f, 0.88f * A);
		Label(TEXT("Noch einmal!"), Cx, Y + 44.f, 42.f, Fade(Accent, A), true, 0.5f);
		Fit(G.FailText, Cx, Y + 92.f, W - 48.f, 22.f, Fade(White, A), false, 0.5f);
		Pen.RoundBox((X + 30.f) * Scale, (Y + 126.f) * Scale, (W - 60.f) * FMath::Clamp(D->Since / UCampaignDirector::FailFor, 0.02f, 1.f) * Scale, 6.f * Scale, 3.f * Scale, Fade(Blue, A));
		Pen.Flush(Canvas);
	}
	else if (G.Phase == ECampPhase::Won)
	{
		const FCampMission& M = G.Current();
		const float A = FMath::Min(D->Since * 3.f, 1.f), W = 760.f, X = Cx - W * 0.5f, Y = FullH * 0.20f;
		Panel(X, Y, W, 300.f, 0.90f * A);
		Label(TEXT("Mission geschafft!"), Cx, Y + 46.f, 44.f, Fade(White, A), true, 0.5f);
		struct FRow { FString Text; uint8 Bit; };
		const FRow Rows[3] = { { TEXT("Geschafft"), 1 }, { FString::Printf(TEXT("Unter %s Minuten (du: %s)"), *CampClock(M.ParTime), *CampClock(G.Time)), 2 }, { M.BonusText, 4 } };
		for (int32 i = 0; i < 3; ++i)
		{
			// one after the other, each with a little jump
			const float Age = D->Since - 0.5f - i * 0.55f;
			if (Age < 0.f) continue;
			const bool bHas = (G.WonCans & Rows[i].Bit) != 0;
			const float Ry = Y + 112.f + i * 50.f, Size = 36.f * (1.f + (bHas ? 0.6f * FMath::Exp(-Age * 9.f) : 0.f));
			const float Tw = Size * 0.72f;
			Pen.RoundBox((X + 76.f - Tw * 0.5f) * Scale, (Ry - Size * 0.5f) * Scale, Tw * Scale, Size * Scale, Size * 0.14f * Scale, bHas ? CampTin : Fade(Edge, 0.2f));
			if (bHas) { Pen.Box((X + 76.f - Tw * 0.5f) * Scale, (Ry - Size * 0.26f) * Scale, Tw * Scale, Size * 0.52f * Scale, CampLabel); Pen.Disk(FVector2D(X + 76.f, Ry) * Scale, Size * 0.15f * Scale, Accent); }
			Pen.Flush(Canvas);
			Fit(Rows[i].Text, X + 120.f, Ry, W - 160.f, 24.f, bHas ? White : Dim, bHas);
		}
		if (G.Mission == CampMissions().Num() - 1 && D->Since > 2.4f) Fit(FString::Printf(TEXT("%d von %d Dosen. Dein Rang: %s"), G.CansAll(), CampMissions().Num() * 3, CampRank(G.CansAll())), Cx, Y + 268.f, W - 40.f, 22.f, Accent, true, 0.5f);
	}

	if (D->Flash > 0.f) Pen.Box(0, 0, FullW * Scale, FullH * Scale, FLinearColor(1.f, 1.f, 1.f, D->Flash * 0.85f));
	if (D->Dark > 0.f) Pen.Box(0, 0, FullW * Scale, FullH * Scale, FLinearColor(0.f, 0.f, 0.f, D->Dark));
	Pen.Flush(Canvas);
}

void AFlightHUD::AddCampaignSymbol(FCanvasPen& Pen, const FFlightMap::FView& V, float S) const
{
	const UCampaignDirector* D = UCampaignDirector::Get(this);
	if (!D || D->Game.Phase != ECampPhase::Playing || !D->Game.bMarker) return;
	const FVector2D To = V.At(D->Game.Marker.X, D->Game.Marker.Y);
	// outside of the small map: at its edge, in the right direction
	const double Rim = 12.0 * S;
	const FVector2D Q(FMath::Clamp(To.X, V.Min.X + Rim, V.Max.X - Rim), FMath::Clamp(To.Y, V.Min.Y + Rim, V.Max.Y - Rim));
	Pen.Disk(Q, 9.f * S, FLinearColor(0.f, 0.004f, 0.010f, 0.9f));
	Pen.Disk(Q, 7.f * S, Accent);
	Pen.Disk(Q, 3.f * S, White);
}

// ------------------------------------------------------------------ menu ---

void AFlightHUD::DrawCampaignPage(ACessnaPawn* P)
{
	using namespace CampHud;
	UCampaignDirector* D = UCampaignDirector::Get(this);
	if (!D) return;
	const FCampaign& G = D->Game;
	const int32 Num = CampMissions().Num();
	if (CampPick < 0 || CampPick >= Num) CampPick = D->IsOn() ? G.Mission : G.NextMission();
	Title(TEXT("Kampagne: Omas Stuhl"), FString::Printf(TEXT("%d von %d Bohnendosen. Rang: %s"), G.CansAll(), Num * 3, CampRank(G.CansAll())));
	float Y = CampTop;
	constexpr float RowH = 48.f;
	for (int32 i = 0; i < Num; ++i, Y += RowH + 6.f)
	{
		const FCampMission& M = CampMissions()[i];
		const bool bOpen = G.IsOpen(i), bPick = i == CampPick, bHover = bOpen && Hovered(CampX, Y, CampW, RowH);
		FCanvasPen Pen;
		const float K = bHover ? 1.8f : bOpen ? 0.9f : 0.4f;
		Pen.RoundBox(CampX * Scale, Y * Scale, CampW * Scale, RowH * Scale, 8.f * Scale, KeyTop * K, KeyBottom * K);
		if (bPick) Pen.RoundFrame(CampX * Scale, Y * Scale, CampW * Scale, RowH * Scale, 8.f * Scale, 2.5f * Scale, Accent, Accent);
		Pen.Flush(Canvas);
		Label(FString::FromInt(i + 1), CampX + 26.f, Y + RowH * 0.5f, 24.f, bOpen ? Accent : Dim, true, 0.5f);
		DrawCraftIcon(M.Craft, CampX + 76.f, Y + RowH * 0.5f, 17.f, bOpen ? Soft : Fade(Dim, 0.5f));
		Fit(bOpen ? M.Name : TEXT("Noch verschlossen"), CampX + 112.f, Y + RowH * 0.5f, CampW - 230.f, 22.f, bOpen ? White : Dim, bOpen);
		DrawCans(CampX + CampW - 100.f, Y + RowH * 0.5f, 30.f, G.Results[i].Cans);
		if (bOpen) Hit(FName(*FString::Printf(TEXT("camp_pick_%d"), i)), CampX, Y, CampW, RowH);
	}
	const FCampMission& M = CampMissions()[CampPick];
	Y = Section(M.Name, Y + 8.f);
	Wrap(M.Brief, CampX + 4.f, Y + 10.f, CampW - 8.f, 19.f, White, 25.f);
	Y += 112.f;
	Fit(FString::Printf(TEXT("Dose 2: unter %s Minuten     Dose 3: %s"), *CampClock(M.ParTime), M.BonusText), CampX + 4.f, Y, CampW - 8.f, 18.f, Dim);
	// what goes on stands in the line of the footer, beside "Zurück"
	const bool bOn = D->IsOn(), bSame = bOn && G.Mission == CampPick;
	const float By = 948.f, Bx = CampX + 196.f, Bw = CampW - 196.f;
	if (bOn) Button(TEXT("Kampagne verlassen"), "camp_leave", Bx, By, Bw * 0.5f - 6.f, 48.f);
	Button(bSame ? TEXT("Neu beginnen") : TEXT("Mission starten"), "camp_go", bOn ? Bx + Bw * 0.5f + 6.f : Bx, By, bOn ? Bw * 0.5f - 6.f : Bw, 48.f, ELook::Main);
}

bool AFlightHUD::ClickCampaign(ACessnaPawn* P, const FString& Id)
{
	UCampaignDirector* D = UCampaignDirector::Get(this);
	if (!D) return false;
	if (Id == TEXT("page_campaign")) { Page = EPage::Campaign; CampPick = -1; return true; }
	if (Id.StartsWith(TEXT("camp_pick_"))) { CampPick = FCString::Atoi(*Id.RightChop(10)); Focus = "camp_go"; return true; }
	if (Id == TEXT("camp_leave")) { D->Leave(); P->SetMenuOpen(false); return true; }
	if (Id == TEXT("camp_go"))
	{
		if (!D->Game.IsOpen(CampPick)) return true;
		D->Begin(CampPick);
		P->SetMenuOpen(false);
		return true;
	}
	// any other start from the menu is the normal game again
	static const TSet<FString> Starts = { TEXT("start_runway"), TEXT("start_air"), TEXT("start_tour"), TEXT("reset_runway"), TEXT("reset_air") };
	if (D->IsOn() && (Starts.Contains(Id) || Id.StartsWith(TEXT("craft_")))) D->Leave();
	return false;
}

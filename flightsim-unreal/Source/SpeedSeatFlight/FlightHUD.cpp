#include "FlightHUD.h"
#include "FlightAudio.h"
#include "FlightDayNight.h"
#include "FlightEggs.h"
#include "CessnaPawn.h"
#include "CanvasPen.h"
#include "EurofighterRig.h"
#include "FlightGameMode.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/App.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Kismet/KismetSystemLibrary.h"

namespace
{
	const FLinearColor Accent(1.f, 0.78f, 0.25f);
	const FLinearColor Dim(0.75f, 0.78f, 0.8f);
	const FLinearColor Warn(1.f, 0.25f, 0.2f);
	const FLinearColor Good(0.4f, 1.f, 0.5f);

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
			{ nullptr, TEXT("Nase runter / hoch, bleibt stehen"), TEXT("Nase runter / hoch, federt zurueck"), "elevator_down", "elevator_up", NAME_None, true },
			{ nullptr, TEXT("Hoehenruder zur Mitte"), TEXT(""), "elevator_centre", NAME_None, NAME_None, true },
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
			{ nullptr, TEXT("Sitzhoehe: runter / hoch"), nullptr, "view_down", "view_up", NAME_None, true },
			{ nullptr, TEXT("Instrumente an / aus"), nullptr, "toggle_hud", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Tastenlegende an / aus"), nullptr, "toggle_legend", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Neustart auf der Piste"), nullptr, "reset", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Menue"), nullptr, "pause", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Lenkrad und Pedale neu einlernen"), nullptr, "wheel_reset", NAME_None, NAME_None, false } };
		return R;
	}

	/** Label of a row in the jeep, nullptr = the row does nothing here. */
	const TCHAR* JeepLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Other = {
			{ "roll_left", TEXT("Lenken: links / rechts") }, { "pitch_down", TEXT("Gas / Bremse, im Stand rueckwaerts") },
			{ "elevator_down", TEXT("Gang: vorwaerts / rueckwaerts") }, { "elevator_centre", nullptr }, { "yaw_left", nullptr }, { "trim_down", nullptr },
			{ "throttle_down", TEXT("Gas") }, { "throttle_reset", nullptr }, { "brake_left", nullptr }, { "parking_brake", TEXT("Handbremse an / aus") },
			{ "flaps_up", TEXT("Jeep aufrichten / Hupe") } };
		const TCHAR* const* L = Other.Find(R.A);
		return L ? *L : R.Label;
	}

	/** The same on foot. */
	const TCHAR* WalkLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Only = {
			{ "roll_left", TEXT("Seitwaerts: links / rechts") }, { "pitch_down", TEXT("Vorwaerts / rueckwaerts") }, { "yaw_left", TEXT("Umdrehen (oder Maus): links / rechts") },
			{ "throttle_up", TEXT("Rennen") }, { "jump", TEXT("Springen") }, { "use", TEXT("Einsteigen (am Fahrzeug)") },
			{ "toggle_hud", TEXT("Instrumente an / aus") }, { "toggle_legend", TEXT("Tastenlegende an / aus") }, { "pause", TEXT("Menue") } };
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
	UFont* F = GEngine->GetMediumFont();
	const float Sz = Scale * Size * 1.15f;
	if (bShadow)
	{
		DrawText(S, FLinearColor(0, 0, 0, 0.7f), X * Scale + 2, Y * Scale + 2, F, Sz);
	}
	DrawText(S, C, X * Scale, Y * Scale, F, Sz);
}

void AFlightHUD::Panel(float X, float Y, float W, float H, float Alpha)
{
	DrawRect(FLinearColor(0.02f, 0.03f, 0.05f, Alpha), X * Scale, Y * Scale, W * Scale, H * Scale);
}

void AFlightHUD::Button(const FString& Label, FName Id, float X, float Y, float W, float H, bool bActive)
{
	DrawRect(bActive ? FLinearColor(0.9f, 0.6f, 0.1f, 0.85f) : FLinearColor(0.15f, 0.2f, 0.28f, 0.9f), X * Scale, Y * Scale, W * Scale, H * Scale);
	Text(Label, X + 12, Y + 6, bActive ? FLinearColor::Black : FLinearColor::White, 1.f, false);
	if (!Id.IsNone())
	{
		AddHitBox(FVector2D(X * Scale, Y * Scale), FVector2D(W * Scale, H * Scale), Id, true);
		Items.Add({ Id, FVector2D(X, Y), FVector2D(W, H) });
	}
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
		Items.Reset();
		DrawMenu(P);
		DrawCalibrationNote(P);
		NavigateMenu(P);      // last: it may close the menu
		return;
	}
	bNavReady = false;
	if (P->IsJet() && P->InCockpitView()) DrawJetHud(P);
	if (P->Input.WasPressed("toggle_legend")) ToggleLegend();
	if (P->bHudVisible) DrawInstruments(P);
	else if (bLegendPinned) DrawLegend(P, 1.f);
	DrawDamageNote(P);
	DrawCalibrationNote(P);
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
	const FString S = bToy ? FString(TEXT("Kaputt     Am Boden geht es gleich mit einem heilen weiter")) : Key.IsEmpty() ? FString(TEXT("Beschaedigt     Esc: Menue, dann neu starten")) : Key + TEXT(": Abbrechen und neu starten");
	const float W = Canvas->ClipX / Scale;
	Panel(W * 0.5f - 270, 36, 540, 46, 0.5f);
	FitText(S, W * 0.5f - 250, 44, 500, FLinearColor::White, 1.2f);
}

void AFlightHUD::DrawCalibrationNote(ACessnaPawn* P)
{
	const FFlightControlsInput& In = P->Input;
	if (In.CalibrationTime <= -3.f) return;
	const float X = Canvas->ClipX / Scale * 0.5f - 300.f;
	Panel(X, 40, 600, 60, 0.7f);
	const bool bWheel = In.GetDevices().Num() > 0;
	Text(!bWheel ? TEXT("Kein Lenkrad gefunden") : In.CalibrationTime > 0.f ? TEXT("Pedale loslassen ...") : TEXT("Pedale sind neu eingelernt"),
		X + 20, 54, !bWheel || In.CalibrationTime > 0.f ? Accent : Good, 1.3f);
}

void AFlightHUD::AircraftButtons(ACessnaPawn* P, float X, float Y)
{
	Text(CraftInfo(P->Craft()).Name, X, Y + 5, Accent, 1.15f);
	Button(TEXT("Anderes Flugzeug oder Fahrzeug"), "page_choose", X + 230, Y, 330, 34);
}

void AFlightHUD::DrawChoosePage(ACessnaPawn* P, float X, float Y)
{
	Text(TEXT("Womit willst du los?"), X, Y, FLinearColor::White, 1.7f); Y += 58;
	int32 Number = 1;
	for (const FCraftInfo& C : CraftList())
	{
		const bool bNow = C.Craft == P->Craft();
		Button(TEXT(""), FName(*FString::Printf(TEXT("craft_%s"), C.Key)), X, Y, 840, 82, bNow);
		const FLinearColor Ink = bNow ? FLinearColor::Black : FLinearColor::White;
		Text(FString::Printf(TEXT("%d"), Number++), X + 18, Y + 20, bNow ? FLinearColor::Black : Accent, 1.7f, false);
		Text(C.Name, X + 66, Y + 9, Ink, 1.5f, false);
		Text(C.About, X + 66, Y + 48, Ink, 0.95f, false);
		Y += 96;
	}
	Y += 6;
	Text(TEXT("Maus: anklicken     Tastatur: Pfeiltasten und Enter, oder die Zahl"), X, Y, Dim, 0.95f); Y += 28;
	if (P->Input.WheelNames().Num() > 0) { Text(TEXT("Lenkrad: drehen oder Steuerkreuz, dann ein Knopf"), X, Y, Dim, 0.95f); Y += 28; }
	Text(TEXT("Wechseln geht jederzeit: Esc, dann \"Anderes Flugzeug oder Fahrzeug\""), X, Y, Dim, 0.95f);
}

void AFlightHUD::NavigateMenu(ACessnaPawn* P)
{
	const APlayerController* Pc = GetOwningPlayerController();
	// the controls page listens to keys, wheel and buttons itself
	if (!Pc || Page == EPage::Controls || P->Input.IsCapturing()) { bNavReady = false; return; }
	if (FocusPage != Page || !bNavReady)
	{
		FocusPage = Page;
		Focus = Page == EPage::Choose ? FName(*FString::Printf(TEXT("craft_%s"), CraftInfo(P->Craft()).Key)) : Page == EPage::Start ? FName("start_runway") : NAME_None;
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
		const float X = I->Pos.X - 5, Y = I->Pos.Y - 5, W = I->Size.X + 10, H = I->Size.Y + 10, T = 4;
		for (const FVector4f& R : { FVector4f(X, Y, W, T), FVector4f(X, Y + H - T, W, T), FVector4f(X, Y, T, H), FVector4f(X + W - T, Y, T, H) })
			DrawRect(FLinearColor::White, R.X * Scale, R.Y * Scale, R.Z * Scale, R.W * Scale);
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
		UFont* F = GEngine->GetLargeFont();
		float W = 0.f, H = 0.f;
		GetTextSize(S, W, H, F, 1.f);
		const float K = HeightCm * PxCm / FMath::Max(H, 1.f);
		const FVector2D Q = Screen(G);
		DrawText(S, FLinearColor(0.f, 0.05f, 0.f, 0.55f), Q.X - W * K * Align + 1.5f, Q.Y - H * K * 0.5f + 1.5f, F, K);   // readable over bright grass
		DrawText(S, Col, Q.X - W * K * Align, Q.Y - H * K * 0.5f, F, K);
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
	if (M.GearActual > 0.01f) Label(M.GearActual > 0.99f ? TEXT("FAHRWERK") : TEXT("FW LAEUFT"), FVector2D(Tx, Y - 8.0), 1.05f, 1.f);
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
	Pen.Flush(Canvas, SE_BLEND_Translucent);
}

void AFlightHUD::DrawJeepPanels(ACessnaPawn* P)
{
	const FJeepModel& M = P->Model;
	const float W = Canvas->ClipX / Scale, Y0 = 1080.f - 200, X1 = W - 440;
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	Panel(20, Y0, 420, 180);
	Text(FString::Printf(TEXT("%3.0f km/h"), FMath::Abs(M.SpeedKmh())), 36, Y0 + 10, FLinearColor::White, 1.8f);
	Text(TEXT("Tempo"), 36, Y0 + 52, Dim, 0.8f);
	Text(M.Gear < 0 ? FString(TEXT("R")) : FString::FromInt(M.Gear), 260, Y0 + 10, M.Gear < 0 ? Accent : FLinearColor::White, 1.8f);
	Text(TEXT("Gang"), 260, Y0 + 52, Dim, 0.8f);
	Text(FString::Printf(TEXT("Steigung %+3.0f Grad"), Pitch), 36, Y0 + 84);
	Text(FString::Printf(TEXT("Schraeglage %+3.0f"), Roll), 220, Y0 + 84);
	Text(FString::Printf(TEXT("Hoehe %4.0f m"), -M.PosNed.Z), 36, Y0 + 114);
	Text(FString::Printf(TEXT("Richtung %03.0f"), Heading), 220, Y0 + 114);
	Panel(X1, Y0, 420, 180);
	Text(FString::Printf(TEXT("Gas %3.0f %%   %4.0f U/min"), M.Controls.Throttle * 100.f, M.EngineRpm), X1 + 16, Y0 + 12);
	Text(M.Controls.bParkingBrake ? TEXT("HANDBREMSE") : M.Controls.Brake > 0.05f ? TEXT("Bremse") : TEXT(""), X1 + 16, Y0 + 42, M.Controls.bParkingBrake ? Warn : Accent);
	if (M.Tipped > 0.5f)
	{
		Panel(W * 0.5f - 270, 36, 540, 46, 0.5f);
		FitText(P->Input.KeyText("flaps_up") + TEXT(": Jeep aufrichten (geht gleich von selbst)"), W * 0.5f - 250, 44, 500, FLinearColor::White, 1.2f);
	}
}

void AFlightHUD::DrawWalkPanel(ACessnaPawn* P)
{
	const FWalkModel& M = P->Model;
	const float W = Canvas->ClipX / Scale, Y0 = 1080.f - 200, X1 = W - 440;
	Panel(20, Y0, 420, 180);
	Text(FString::Printf(TEXT("%2.0f km/h"), M.VelBody.Size() * 3.6f), 36, Y0 + 10, FLinearColor::White, 1.8f);
	Text(M.bSwimming ? TEXT("schwimmt") : M.WaterDepth > 0.1f ? TEXT("watet") : M.Mud > 0.4f ? TEXT("Sumpf") : TEXT("Tempo"), 36, Y0 + 52, Dim, 0.8f);
	Text(FString::Printf(TEXT("Hoehe %.0f m"), FMath::Max(-(M.PosNed.Z + FWalkModel::BodyCentre), 0.0)), 36, Y0 + 84);
	Text(FString::Printf(TEXT("Richtung %03.0f"), FRotator::ClampAxis(M.Walk.HeadingDeg)), 220, Y0 + 84);
	Panel(X1, Y0, 420, 180);
	if (P->CanGetIn())
	{
		Panel(W * 0.5f - 170, 36, 340, 46, 0.5f);
		FitText(P->Input.KeyText("use") + TEXT(": Einsteigen"), W * 0.5f - 150, 44, 300, FLinearColor::White, 1.2f);
	}
}

void AFlightHUD::DrawInstruments(ACessnaPawn* P)
{
	const FFlightModel& M = P->Model;
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	const float W = Canvas->ClipX / Scale;
	const float H = 1080.f;

	// Key legend, top left: by itself for the first 15 s, then with F1.
	HintTimer += GetWorld()->GetDeltaSeconds();
	const float LegendAlpha = bLegendPinned ? 1.f : FMath::Clamp(15.f - HintTimer, 0.f, 1.f);
	if (LegendAlpha > 0.f) DrawLegend(P, LegendAlpha);

	const float Y0 = H - 200;
	const float X1 = W - 440;
	if (P->IsWalker()) DrawWalkPanel(P);
	else if (P->IsJeep()) DrawJeepPanels(P);
	else
	{
	// Primary flight data, bottom left.
	Panel(20, Y0, 420, 180);
	if (P->IsToy())
	{
		Text(FString::Printf(TEXT("%2.0f km/h"), M.IasMs * 3.6f), 36, Y0 + 10, FLinearColor::White, 1.8f);
		Text(TEXT("Tempo"), 36, Y0 + 52, Dim, 0.8f);
		Text(FString::Printf(TEXT("%.1f m"), FMath::Max(P->AltitudeAglM, 0.f)), 220, Y0 + 10, FLinearColor::White, 1.8f);
		Text(TEXT("ueber dem Boden"), 220, Y0 + 52, Dim, 0.8f);
		Text(FString::Printf(TEXT("Meereshoehe %.0f m"), -M.PosNed.Z), 36, Y0 + 84);
		Text(FString::Printf(TEXT("Kurs %03.0f"), Heading), 36, Y0 + 114);
	}
	else
	{
	Text(FString::Printf(TEXT("%3.0f kt"), M.IasMs * 1.9438f), 36, Y0 + 10, FLinearColor::White, 1.8f);
	Text(TEXT("Fahrt"), 36, Y0 + 52, Dim, 0.8f);
	Text(FString::Printf(TEXT("%5.0f ft"), -M.PosNed.Z * 3.2808f), 220, Y0 + 10, FLinearColor::White, 1.8f);
	Text(TEXT("Hoehe (MSL)"), 220, Y0 + 52, Dim, 0.8f);
	Text(FString::Printf(TEXT("VS %+5.0f fpm"), P->VerticalSpeedMs * 196.85f), 36, Y0 + 84);
	Text(FString::Printf(TEXT("HDG %03.0f"), Heading), 220, Y0 + 84);
	Text(FString::Printf(TEXT("AGL %4.0f ft"), FMath::Max(P->AltitudeAglM, 0.f) * 3.2808f), 36, Y0 + 114);
	Text(FString::Printf(TEXT("Lage %+3.0f / %+3.0f"), Pitch, Roll), 220, Y0 + 114);
	Text(FString::Printf(TEXT("AoA %+4.1f"), M.AlphaDeg), 36, Y0 + 144, Dim, 0.9f);
	}

	// Engine / config, bottom right.
	Panel(X1, Y0, 420, 180);
	if (const FJetModel* J = P->Model.Jet())
	{
		Text(FString::Printf(TEXT("Gas %3.0f %%   %3.0f %% N"), M.Controls.Throttle * 100.f, M.EngineRpm), X1 + 16, Y0 + 12);
		if (J->Afterburner > 0.05f) Text(TEXT("NACHBRENNER"), X1 + 250, Y0 + 12, Accent);
		Text(J->GearActual > 0.99f ? TEXT("Fahrwerk aus") : J->GearActual < 0.01f ? TEXT("Fahrwerk ein") : TEXT("Fahrwerk faehrt"), X1 + 16, Y0 + 42,
			J->GearActual > 0.01f && J->GearActual < 0.99f ? Accent : FLinearColor::White);
		Text(FString::Printf(TEXT("Mach %.2f"), J->Mach), X1 + 220, Y0 + 42);
		Text(FString::Printf(TEXT("%.1f g"), J->LoadFactor), X1 + 16, Y0 + 72);
	}
	else if (P->IsToy())
	{
		Text(FString::Printf(TEXT("Gas %3.0f %%"), M.Controls.Throttle * 100.f), X1 + 16, Y0 + 12);
	}
	else
	{
		Text(FString::Printf(TEXT("Gas %3.0f %%   %4.0f U/min"), M.Controls.Throttle * 100.f, M.EngineRpm), X1 + 16, Y0 + 12);
		Text(FString::Printf(TEXT("Klappen %2.0f Grad"), M.FlapsActual * 30.f), X1 + 16, Y0 + 42);
		Text(FString::Printf(TEXT("Trimmung %+4.0f %%"), M.Controls.Trim * 100.f), X1 + 220, Y0 + 42);
		Text(FString::Printf(TEXT("Hoehenruder %+4.0f %%"), M.Controls.Elevator * 100.f), X1 + 16, Y0 + 72);
	}
	Text(M.Controls.bParkingBrake ? TEXT("PARKBREMSE") : (M.Controls.Brake > 0.05f ? (P->IsJet() && !M.bOnGround ? TEXT("Luftbremse") : TEXT("Bremse")) : TEXT("")), X1 + 220, Y0 + 72,
		M.Controls.bParkingBrake ? Warn : Accent);
	}
	if (P->Telemetry)
	{
		const FSpeedSeatTelemetry& T = *P->Telemetry;
		const bool bOk = T.bEnabled && T.bLastSendOk;
		Text(bOk ? FString::Printf(TEXT("SpeedSeat: sendet (seitl. %+.2f, vorn %+.2f)"), T.LastLateral, T.LastLongitudinal)
			: TEXT("SpeedSeat: aus"), X1 + 16, Y0 + 104, bOk ? Good : Dim, 0.9f);
	}
	Text(FString::Printf(TEXT("%s   %.0f fps   %s"), P->IsWalker() ? TEXT("Zu Fuss") : *CameraName(P->CameraMode), FpsSmoothed,
		*FFlightGraphics::PresetNames()[FFlightGraphics::CurrentPreset()].ToString()), X1 + 16, Y0 + 140, Dim, 0.85f);
	if (P->Input.bAutoRudder && P->Craft() == ECraft::Cessna)
	{
		Text(TEXT("Auto-Seitenruder"), X1 + 280, Y0 + 12, Dim, 0.8f);
	}
	if (P->bAutopilot)
	{
		Text(TEXT("AUTOPILOT (Demo)"), W * 0.5f - 90, 20, Accent);
	}

	// Elevator and trim bars beside the right panel (the paddles hold their position: you must see where it is)
	if (P->Craft() == ECraft::Cessna)
	{
		const float Bx = X1 - 70, By = Y0, Bh = 180;
		Panel(Bx, By, 56, Bh, 0.5f);
		const float Cy = By + Bh * 0.5f;
		DrawRect(FLinearColor(1, 1, 1, 0.25f), (Bx + 6) * Scale, Cy * Scale, 44 * Scale, 1.5f * Scale);
		auto Bar = [&](float V, float X, const FLinearColor& Col)
		{
			const float Len = FMath::Clamp(V, -1.f, 1.f) * (Bh * 0.5f - 12);
			const float Top = Len > 0 ? Cy - Len : Cy;
			DrawRect(Col, X * Scale, Top * Scale, 14 * Scale, FMath::Abs(Len) * Scale);
		};
		Bar(M.Controls.Elevator, Bx + 10, Accent);
		Bar(M.Controls.Trim, Bx + 32, Good);
		Text(TEXT("H"), Bx + 12, By + Bh - 22, Dim, 0.7f);
		Text(TEXT("T"), Bx + 34, By + Bh - 22, Dim, 0.7f);
	}

	if (const AFlightEggs* Eg = AFlightEggs::Get(GetWorld()))
	{
		if (!Eg->Message.IsEmpty() && EggMsgShown != Eg->Message) { EggMsgShown = Eg->Message; EggMsgTimer = 6.f; }
		if (EggMsgTimer > 0.f)
		{
			EggMsgTimer -= GetWorld()->GetDeltaSeconds();
			const float A = FMath::Clamp(EggMsgTimer, 0.f, 1.f);
			Panel(W * 0.5f - 330, 90, 660, 64, 0.6f * A);
			Text(EggMsgShown, W * 0.5f - 310, 104, FLinearColor(1.f, 0.85f, 0.3f, A), 1.4f);
		}
	}

	if (M.StallWarning > 0.5f && !M.bOnGround)
	{
		Text(P->IsJet() ? TEXT("ANSTELLWINKEL") : TEXT("STALL"), W * 0.5f - 50, H * 0.3f, Warn, 2.2f);
	}
	if (M.bCrashed)
	{
		Panel(W * 0.5f - 260, H * 0.42f, 520, 110, 0.6f);
		Text(M.CrashReason, W * 0.5f - 230, H * 0.42f + 14, Warn, 1.8f);
		Text(TEXT("Neustart gleich, oder R"), W * 0.5f - 230, H * 0.42f + 66, FLinearColor::White);
	}
}

void AFlightHUD::DrawMenu(ACessnaPawn* P)
{
	const bool bPreview = Page == EPage::Sound;
	if (P->bSoundPreview != bPreview) { P->bSoundPreview = bPreview; P->RefreshSound(); }
	DrawRect(FLinearColor(0, 0, 0, 0.55f), 0, 0, Canvas->ClipX, Canvas->ClipY);
	const float W = Canvas->ClipX / Scale;
	const float X = W * 0.5f - 420;
	float Y = 120;
	if (Page == EPage::Controls) Panel(X - 180, Y - 30, 1200, 925, 0.9f);
	else Panel(X - 20, Y - 30, 880, 860, 0.85f);
	Text(TEXT("SpeedSeat Flight"), X, Y - 14, Accent, 1.5f);
	Y += 40;
	Button(TEXT("Weiter"), "resume", X, Y, 160);
	Button(TEXT("Grafik"), "page_graphics", X + 175, Y, 160, 34, Page == EPage::Graphics);
	Button(TEXT("Steuerung"), "page_controls", X + 350, Y, 160, 34, Page == EPage::Controls);
	Button(TEXT("Ton"), "page_sound", X + 525, Y, 140, 34, Page == EPage::Sound);
	Button(TEXT("Beenden"), "quit", X + 680, Y, 160);
	Y += 60;

	const FCraftInfo& Craft = CraftInfo(P->Craft());
	if (Page == EPage::Choose) DrawChoosePage(P, X, Y);
	else if (Page == EPage::Start)
	{
		Text(FString::Printf(TEXT("%s auf der Karibikinsel  -  der SpeedSeat bewegt sich mit"), Craft.Name), X, Y, Dim); Y += 44;
		AircraftButtons(P, X, Y); Y += 56;
		Button(Craft.StartHere, "start_runway", X, Y, 560, 48); Y += 64;
		if (Craft.StartAir) { Button(Craft.StartAir, "start_air", X, Y, 560, 48); Y += 64; }
		if (!P->IsJeep() && !P->IsWalker()) { Button(TEXT("Rundflug ueber die Insel (Autopilot)"), "start_tour", X, Y, 560, 48); Y += 64; }
		Button(TEXT("Einstellungen"), "start_settings", X, Y, 560, 48); Y += 80;
		const FFlightControlsInput& In = P->Input;
		Text(FString::Printf(TEXT("Esc: Menue im Flug   %s: alle Tasten anzeigen   %s: Kamera   %s: Instrumente   %s: Neustart   %s: Pedale neu einlernen"),
			*In.KeyText("toggle_legend"), *In.KeyText("camera_next"), *In.KeyText("toggle_hud"), *In.KeyText("reset"), *In.KeyText("wheel_reset")), X, Y, Dim, 0.9f);
	}
	else if (Page == EPage::Main)
	{
		AircraftButtons(P, X, Y); Y += 50;
		if (!P->IsWalker()) { Button(FString::Printf(TEXT("Kamera: %s"), *CameraName(P->CameraMode)), "camera", X, Y, 420); Y += 50; }
		Button(Craft.ResetLabel, "reset_runway", X, Y, 420); Y += 50;
		if (Craft.StartAir) { Button(Craft.StartAir, "reset_air", X, Y, 420); Y += 50; }
		if (!P->IsJeep() && !P->IsWalker()) { Button(P->bAutopilot ? TEXT("Demo-Autopilot: an") : TEXT("Demo-Autopilot: aus"), "autopilot", X, Y, 420, 34, P->bAutopilot); Y += 60; }
		Text(FString::Printf(TEXT("Tageszeit  %02d:%02d"), int32(AFlightDayNight::Hour), int32(FMath::Fmod(AFlightDayNight::Hour, 1.f) * 60.f)), X, Y + 6);
		static const TCHAR* TimeNames[5] = { TEXT("Morgen"), TEXT("Mittag"), TEXT("Nachmittag"), TEXT("Abendrot"), TEXT("Nacht") };
		for (int32 i = 0; i < 5; ++i) Button(TimeNames[i], FName(*FString::Printf(TEXT("tod_%d"), i)), X + 190 + i * 128, Y, 122);
		Y += 46;
		Text(TEXT("Zeit laeuft"), X, Y + 6);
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
		if (P->Telemetry) Text(FString::Printf(TEXT("Telemetrie: UDP an %s:%d (wie F1), Feineinstellung je Achse in Saved/settings.ini"), *P->Telemetry->Host, P->Telemetry->Port), X, Y, Dim, 0.9f);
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
			TEXT("Niedrig: fuer alte Laptops (GTX 965M): ohne Lumen/Wolken, FXAA, 75 % Aufloesung"),
			TEXT("Mittel: Wolken, TAA, weniger Vegetation"),
			TEXT("Hoch: Lumen GI + Reflexionen, Nanite, virtuelle Schatten"),
			TEXT("Episch: volle Vegetation und Sichtweite"),
			TEXT("Kino: keine Grenzen, Raytracing-Lumen auf RTX-Karten") };
		Text(Desc[Cur], X, Y, FLinearColor::White, 0.9f); Y += 44;
		Text(FString::Printf(TEXT("3D-Aufloesung: %.0f %%"), FFlightGraphics::GetResolutionScale()), X, Y + 6);
		Button(TEXT("-"), "res_down", X + 300, Y, 50);
		Button(TEXT("+"), "res_up", X + 360, Y, 50);
		Y += 50;
		Button(FFlightGraphics::GetVSync() ? TEXT("VSync: an") : TEXT("VSync: aus"), "vsync", X, Y, 300); Y += 50;
		Button(TEXT("Automatisch erkennen"), "gfx_auto", X, Y, 300); Y += 60;
		Text(FString::Printf(TEXT("Renderer: %s"), *FFlightGraphics::RhiDescription()), X, Y, Dim, 0.9f); Y += 28;
		Text(FString::Printf(TEXT("%.0f fps"), FpsSmoothed), X, Y, Dim, 0.9f); Y += 28;
		Text(TEXT("Startet die Grafikkarte nicht: Start-FlightSim.bat compat (DirectX 11)."), X, Y, Dim, 0.9f);
	}
	else if (Page == EPage::Sound)
	{
		FlightAudio::FVolumes& V = FlightAudio::FVolumes::Get();
		struct FRow { const TCHAR* Label; float* Val; const TCHAR* Id; };
		const FRow Rows[] = { { TEXT("Gesamt"), &V.Master, TEXT("master") }, { TEXT("Motor und Propeller"), &V.Engine, TEXT("engine") },
			{ TEXT("Effekte (Wind, Reifen, Stallhorn, Klappen)"), &V.Effects, TEXT("effects") }, { TEXT("Umgebung (Brandung, Tiere, Dorf)"), &V.Ambience, TEXT("ambience") },
			{ TEXT("Menue-Klicks"), &V.Ui, TEXT("ui") } };
		for (const FRow& Rw : Rows)
		{
			Text(Rw.Label, X, Y + 6);
			const float Bx = X + 430;
			DrawRect(FLinearColor(0.15f, 0.15f, 0.15f, 1.f), (Bx) * Scale, (Y + 12) * Scale, 200 * Scale, 10 * Scale);
			DrawRect(Accent, (Bx) * Scale, (Y + 12) * Scale, 200 * *Rw.Val * Scale, 10 * Scale);
			Text(FString::Printf(TEXT("%3.0f %%"), *Rw.Val * 100.f), Bx + 210, Y + 6);
			Button(TEXT("-"), FName(*FString::Printf(TEXT("vol_dn_%s"), Rw.Id)), Bx + 290, Y, 44);
			Button(TEXT("+"), FName(*FString::Printf(TEXT("vol_up_%s"), Rw.Id)), Bx + 340, Y, 44);
			Y += 48;
		}
		Y += 20;
		Text(TEXT("Alle Geraeusche werden live erzeugt (48 kHz): Motor nach Drehzahl und Last, Propeller, Wind,"), X, Y, Dim, 0.9f); Y += 26;
		Text(TEXT("Stallhorn, Reifen, Klappen; Brandung, Voegel, Froesche, Dorf, Wasserfall raeumlich nach Position."), X, Y, Dim, 0.9f); Y += 26;
		Text(TEXT("Waehrend diese Seite offen ist, laeuft der Ton weiter, sonst ist er in der Pause aus."), X, Y, Dim, 0.9f);
	}
	else
	{
		DrawControlsPage(P, X, Y);
	}
}

void AFlightHUD::FitText(const FString& S, float X, float Y, float W, const FLinearColor& C, float Size)
{
	float Tw = 0.f, Th = 0.f;
	GetTextSize(S, Tw, Th, GEngine->GetMediumFont(), Scale * Size * 1.15f);
	const float K = Tw > W * Scale ? W * Scale / Tw : 1.f;
	Text(S, X, Y + Th / Scale * (1.f - K) * 0.5f, C, Size * K, false);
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
	const float RowH = 25.f, W = bWheel ? 860.f : 570.f;
	Panel(20, 20, W, Lines.Num() * RowH + 54, 0.62f * Alpha);
	float Y = 28;
	const FLinearColor White(1, 1, 1, Alpha), Key(Accent.R, Accent.G, Accent.B, Alpha), Soft(Dim.R, Dim.G, Dim.B, Alpha);
	for (const FLine& L : Lines)
	{
		if (L.bGroup) FitText(L.Label, 34, Y, 300, Soft, 0.8f);
		else
		{
			FitText(L.Label, 34, Y, 290, White, 0.85f);
			FitText(L.Keys, 334, Y, 244, Key, 0.85f);
			if (bWheel) FitText(L.Wheel, 594, Y, 274, Key, 0.85f);
		}
		Y += RowH;
	}
	const FString Toggle = In.KeyText("toggle_legend");
	FitText((Toggle.IsEmpty() ? FString() : Toggle + TEXT(": Legende ein / aus     ")) + TEXT("Aendern: Esc, dann Steuerung"), 34, Y + 6, W - 28, Soft, 0.85f);
}

void AFlightHUD::BindingCell(const FString& Label, FName Id, float X, float Y, float W, bool bListening, bool bUsed, bool bDouble)
{
	const float H = 27.f;
	float Mx = -1.f, My = -1.f;
	if (const APlayerController* Pc = GetOwningPlayerController()) Pc->GetMousePosition(Mx, My);
	const bool bHover = Mx >= X * Scale && Mx <= (X + W) * Scale && My >= Y * Scale && My <= (Y + H) * Scale;
	const FLinearColor Edge = bListening ? Accent : bUsed ? Good : bHover ? FLinearColor::White : bDouble ? Warn : FLinearColor(0.35f, 0.42f, 0.5f);
	const FLinearColor Fill = bListening ? FLinearColor(0.9f, 0.6f, 0.1f, 1.f) : bUsed ? FLinearColor(0.1f, 0.4f, 0.15f, 1.f) : bDouble ? FLinearColor(0.45f, 0.04f, 0.04f, 1.f) : bHover ? FLinearColor(0.22f, 0.3f, 0.42f, 1.f) : FLinearColor(0.1f, 0.14f, 0.2f, 1.f);
	DrawRect(Edge, X * Scale, Y * Scale, W * Scale, H * Scale);
	DrawRect(Fill, X * Scale + 1.5f, Y * Scale + 1.5f, W * Scale - 3.f, H * Scale - 3.f);
	if (bListening) FitText(TEXT("wartet ..."), X + 9, Y + 3, W - 18, FLinearColor::Black, 0.85f);
	else if (Label.IsEmpty()) FitText(TEXT("+ zuweisen"), X + 9, Y + 3, W - 18, FLinearColor(0.5f, 0.55f, 0.6f), 0.8f);
	else FitText(Label, X + 9, Y + 3, W - 18, FLinearColor::White, 0.85f);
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
		if (In.CaptureWhat() == ECapture::Key) Ask = FString::Printf(TEXT("Druecke jetzt die neue Taste fuer \"%s\""), *What);
		else if (In.CaptureWhat() == ECapture::Button) Ask = FString::Printf(TEXT("Druecke jetzt am Lenkrad oder Joystick den Knopf fuer \"%s\""), *What);
		else if (T == FName("roll")) Ask = TEXT("Drehe das Lenkrad (oder den Joystick) jetzt nach RECHTS");
		else if (T == FName("pitch")) Ask = TEXT("Ziehe den Joystick jetzt zu dir (Nase hoch)");
		else if (T == FName("yaw")) Ask = TEXT("Bewege das Seitenruder jetzt nach RECHTS");
		else Ask = FString::Printf(TEXT("Tritt jetzt das Pedal fuer \"%s\" ganz durch"), *What);
		DrawRect(FLinearColor(0.9f, 0.6f, 0.1f, 1.f), X * Scale, Y * Scale, 1160 * Scale, 34 * Scale);
		FitText(FString::Printf(TEXT("%s     (Esc bricht ab, noch %.0f s)"), *Ask, In.CaptureSecondsLeft()), X + 12, Y + 5, 1136, FLinearColor::Black, 1.f);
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
		DrawRect(FLinearColor(0.45f, 0.04f, 0.04f, 1.f), X * Scale, Y * Scale, 1160 * Scale, 34 * Scale);
		FitText(FString::Printf(TEXT("Doppelt belegt: %s.  Zum Aendern auf ein rotes Feld klicken."), *S), X + 12, Y + 5, 1136, FLinearColor::White, 1.f);
	}
	else FitText(TEXT("Zum Aendern auf ein Feld klicken und dann die neue Taste druecken. Was du gerade benutzt, leuchtet gruen."), X, Y + 5, 1160, FLinearColor::White, 1.f);
	Y += 42;

	const TArray<FString> Wheels = In.WheelNames();
	Text(TEXT("Tastatur"), KeyX, Y, Accent);
	FitText(Wheels.Num() ? TEXT("Lenkrad / Joystick: ") + FString::Join(Wheels, TEXT(", ")) : FString(TEXT("Lenkrad / Joystick (gerade nicht angeschlossen)")), DevX, Y, 460, Wheels.Num() ? Accent : Dim, 1.f);
	Y += 4;

	for (const FControlRow& R : ControlRows())
	{
		if (const TCHAR* Group = GroupLabel(R, P->Craft())) { Text(Group, X, Y, Accent); Y += 28; }
		const TCHAR* Label = RowLabel(R, P->Craft(), In.IsLatchThrottle());
		if (!Label) continue;
		FitText(Label, X, Y + 3, KeyX - X - 12, FLinearColor::White, 0.95f);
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
				DrawRect(Good, (Dx + 3 + (FMath::Clamp(V, -1.f, 1.f) + 1.f) * 0.5f * (DevW - 14)) * Scale, (Y + 22) * Scale, 8 * Scale, 4 * Scale);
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
		Y += 30;
	}

	Y += 10;
	Button(In.bWheelSteersGround ? TEXT("Lenkrad lenkt am Boden: an") : TEXT("Lenkrad lenkt am Boden: aus"), "opt_wheel_ground", X, Y, 330, 32, In.bWheelSteersGround);
	Button(In.bWheelRudderAir ? TEXT("Lenkrad bewegt Seitenruder in der Luft: an") : TEXT("Lenkrad bewegt Seitenruder in der Luft: aus"), "opt_wheel_air", X + 340, Y, 450, 32, In.bWheelRudderAir);
	const bool bSure = FPlatformTime::Seconds() - ResetAskedAt < 5.0;
	Button(bSure ? TEXT("Wirklich? Nochmal klicken") : TEXT("Alles auf Standard zuruecksetzen"), "controls_reset", X + 800, Y, 360, 32, bSure);
	if (In.IsCapturing() && Pc && Pc->WasInputKeyJustPressed(EKeys::Escape))
	{
		In.CancelCapture();
	}
}

void AFlightHUD::NotifyHitBoxClick(FName Box)
{
	ACessnaPawn* P = Plane();
	if (!P) return;
	const FString S = Box.ToString();
	if (!S.StartsWith(TEXT("bind"))) P->Input.CancelCapture();
	if (S != TEXT("controls_reset")) ResetAskedAt = -100.0;
	if (S.StartsWith(TEXT("page_"))) P->Input.LastCaptureText.Reset();
	if (S == TEXT("page_choose")) Page = EPage::Choose;
	else if (S == TEXT("resume")) { P->SetMenuOpen(false); Page = EPage::Main; }
	else if (S == TEXT("page_graphics")) Page = Page == EPage::Graphics ? EPage::Main : EPage::Graphics;
	else if (S == TEXT("page_controls")) Page = Page == EPage::Controls ? EPage::Main : EPage::Controls;
	else if (S == TEXT("page_sound")) Page = Page == EPage::Sound ? EPage::Main : EPage::Sound;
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
			P->Input.LastCaptureText = TEXT("Dafuer muss das Lenkrad oder der Joystick angeschlossen sein. Tasten der Tastatur gehen auch ohne.");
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

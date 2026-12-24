#include "FlightHUD.h"
#include "FlightAudio.h"
#include "FlightDayNight.h"
#include "FlightEggs.h"
#include "CessnaPawn.h"
#include "FlightGameMode.h"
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

	FString TargetLabel(FName T)
	{
		static const TMap<FName, FString> L = {
			{ "roll", TEXT("Querruder") }, { "pitch", TEXT("Hoehenruder") }, { "yaw", TEXT("Seitenruder") },
			{ "throttle", TEXT("Gas") }, { "brake", TEXT("Bremse") },
			{ "elevator_up", TEXT("Hoehenruder hoch (halten)") }, { "elevator_down", TEXT("Hoehenruder runter (halten)") },
			{ "elevator_centre", TEXT("Hoehenruder mitte") }, { "yaw_left", TEXT("Seitenruder links") },
			{ "yaw_right", TEXT("Seitenruder rechts") }, { "flaps_down", TEXT("Klappen aus") }, { "flaps_up", TEXT("Klappen ein") },
			{ "brake", TEXT("Bremse") }, { "parking_brake", TEXT("Parkbremse") }, { "trim_up", TEXT("Trimmung hoch") },
			{ "trim_down", TEXT("Trimmung runter") }, { "camera_next", TEXT("Kamera") }, { "toggle_hud", TEXT("HUD") },
			{ "wheel_reset", TEXT("Lenkrad neu einlernen") }, { "view_up", TEXT("Sitzhoehe hoch") }, { "view_down", TEXT("Sitzhoehe runter") },
			{ "reset", TEXT("Zuruecksetzen") }, { "pause", TEXT("Menue") } };
		const FString* S = L.Find(T);
		return S ? *S : T.ToString();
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
		DrawMenu(P);
		DrawCalibrationNote(P);
		return;
	}
	if (P->bHudVisible) DrawInstruments(P);
	DrawCalibrationNote(P);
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

void AFlightHUD::DrawInstruments(ACessnaPawn* P)
{
	const FFlightModel& M = P->Model;
	float Roll, Pitch, Heading;
	M.GetEulerDeg(Roll, Pitch, Heading);
	const float W = Canvas->ClipX / Scale;
	const float H = 1080.f;

	// Key hints, top left, fade out after 15 s.
	HintTimer += GetWorld()->GetDeltaSeconds();
	if (HintTimer < 15.f)
	{
		const float A = FMath::Clamp(15.f - HintTimer, 0.f, 1.f);
		Panel(20, 20, 520, 170, 0.4f * A);
		const FLinearColor C(1, 1, 1, A);
		Text(TEXT("W/S Hoehenruder   A/D Querruder   Q/E Seitenruder"), 34, 30, C, 0.9f);
		Text(TEXT("Shift/Strg Gas   F/V Klappen   B Bremse   P Parkbremse"), 34, 56, C, 0.9f);
		Text(TEXT("Pos1/Ende Trimmung   C Kamera   R Reset   H HUD"), 34, 82, C, 0.9f);
		Text(TEXT("Lenkrad: Querruder, Wippen Hoehenruder (halten), Steuerkreuz Seitenruder"), 34, 108, C, 0.9f);
		Text(TEXT("Esc Menue: Grafik, Steuerung"), 34, 134, C, 0.9f);
	}

	// Primary flight data, bottom left.
	const float Y0 = H - 200;
	Panel(20, Y0, 420, 180);
	Text(FString::Printf(TEXT("%3.0f kt"), M.IasMs * 1.9438f), 36, Y0 + 10, FLinearColor::White, 1.8f);
	Text(TEXT("Fahrt"), 36, Y0 + 52, Dim, 0.8f);
	Text(FString::Printf(TEXT("%5.0f ft"), -M.PosNed.Z * 3.2808f), 220, Y0 + 10, FLinearColor::White, 1.8f);
	Text(TEXT("Hoehe (MSL)"), 220, Y0 + 52, Dim, 0.8f);
	Text(FString::Printf(TEXT("VS %+5.0f fpm"), P->VerticalSpeedMs * 196.85f), 36, Y0 + 84);
	Text(FString::Printf(TEXT("HDG %03.0f"), Heading), 220, Y0 + 84);
	Text(FString::Printf(TEXT("AGL %4.0f ft"), FMath::Max(P->AltitudeAglM, 0.f) * 3.2808f), 36, Y0 + 114);
	Text(FString::Printf(TEXT("Lage %+3.0f / %+3.0f"), Pitch, Roll), 220, Y0 + 114);
	Text(FString::Printf(TEXT("AoA %+4.1f"), M.AlphaDeg), 36, Y0 + 144, Dim, 0.9f);

	// Engine / config, bottom right.
	const float X1 = W - 440;
	Panel(X1, Y0, 420, 180);
	Text(FString::Printf(TEXT("Gas %3.0f %%   %4.0f U/min"), M.Controls.Throttle * 100.f, M.EngineRpm), X1 + 16, Y0 + 12);
	Text(FString::Printf(TEXT("Klappen %2.0f Grad"), M.FlapsActual * 30.f), X1 + 16, Y0 + 42);
	Text(FString::Printf(TEXT("Trimmung %+4.0f %%"), M.Controls.Trim * 100.f), X1 + 220, Y0 + 42);
	Text(FString::Printf(TEXT("Hoehenruder %+4.0f %%"), M.Controls.Elevator * 100.f), X1 + 16, Y0 + 72);
	Text(M.Controls.bParkingBrake ? TEXT("PARKBREMSE") : (M.Controls.Brake > 0.05f ? TEXT("Bremse") : TEXT("")), X1 + 220, Y0 + 72,
		M.Controls.bParkingBrake ? Warn : Accent);
	if (P->Telemetry)
	{
		const FSpeedSeatTelemetry& T = *P->Telemetry;
		const bool bOk = T.bEnabled && T.bLastSendOk;
		Text(bOk ? FString::Printf(TEXT("SpeedSeat: sendet (seitl. %+.2f, vorn %+.2f)"), T.LastLateral, T.LastLongitudinal)
			: TEXT("SpeedSeat: aus"), X1 + 16, Y0 + 104, bOk ? Good : Dim, 0.9f);
	}
	Text(FString::Printf(TEXT("%s   %.0f fps   %s"), *CameraName(P->CameraMode), FpsSmoothed,
		*FFlightGraphics::PresetNames()[FFlightGraphics::CurrentPreset()].ToString()), X1 + 16, Y0 + 140, Dim, 0.85f);
	if (P->Input.bAutoRudder)
	{
		Text(TEXT("Auto-Seitenruder"), X1 + 280, Y0 + 12, Dim, 0.8f);
	}
	if (P->bAutopilot)
	{
		Text(TEXT("AUTOPILOT (Demo)"), W * 0.5f - 90, 20, Accent);
	}

	// Elevator and trim bars beside the right panel (the paddles hold their position: you must see where it is)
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
		Text(TEXT("STALL"), W * 0.5f - 50, H * 0.3f, Warn, 2.2f);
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
	Panel(X - 20, Y - 30, 880, 860, 0.85f);
	Text(TEXT("SpeedSeat Flight"), X, Y - 14, Accent, 1.5f);
	Y += 40;
	Button(TEXT("Weiter"), "resume", X, Y, 160);
	Button(TEXT("Grafik"), "page_graphics", X + 175, Y, 160, 34, Page == EPage::Graphics);
	Button(TEXT("Steuerung"), "page_controls", X + 350, Y, 160, 34, Page == EPage::Controls);
	Button(TEXT("Ton"), "page_sound", X + 525, Y, 140, 34, Page == EPage::Sound);
	Button(TEXT("Beenden"), "quit", X + 680, Y, 160);
	Y += 60;

	if (Page == EPage::Start)
	{
		Text(TEXT("Cessna 172 ueber der Karibikinsel  -  der SpeedSeat bewegt sich mit"), X, Y, Dim); Y += 50;
		Button(TEXT("Fliegen: Start auf der Piste"), "start_runway", X, Y, 560, 48); Y += 64;
		Button(TEXT("Fliegen: in der Luft (400 m)"), "start_air", X, Y, 560, 48); Y += 64;
		Button(TEXT("Rundflug ueber die Insel (Autopilot)"), "start_tour", X, Y, 560, 48); Y += 64;
		Button(TEXT("Einstellungen"), "start_settings", X, Y, 560, 48); Y += 80;
		Text(TEXT("Esc: Menue im Flug   C: Kamera   H: Instrumente   R: Neustart   Pfeil hoch/runter: Sitzhoehe   L: Pedale neu einlernen"), X, Y, Dim, 0.9f);
	}
	else if (Page == EPage::Main)
	{
		Button(FString::Printf(TEXT("Kamera: %s"), *CameraName(P->CameraMode)), "camera", X, Y, 420); Y += 50;
		Button(TEXT("Zurueck zur Startbahn"), "reset_runway", X, Y, 420); Y += 50;
		Button(TEXT("In der Luft starten (400 m)"), "reset_air", X, Y, 420); Y += 50;
		Button(P->bAutopilot ? TEXT("Demo-Autopilot: an") : TEXT("Demo-Autopilot: aus"), "autopilot", X, Y, 420, 34, P->bAutopilot); Y += 60;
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
		Text(TEXT("Telemetrie: UDP an 127.0.0.1:20777 (wie F1), Feineinstellung je Achse in Saved/settings.ini"), X, Y, Dim, 0.9f);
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

void AFlightHUD::DrawControlsPage(ACessnaPawn* P, float X, float Y)
{
	FFlightControlsInput& In = P->Input;
	const TArray<FJoyDeviceState>& Devs = In.GetDevices();
	if (Devs.Num() == 0)
	{
		Text(TEXT("Kein Lenkrad / Joystick gefunden (DirectInput)."), X, Y, Dim);
		Y += 34;
	}
	for (const FJoyDeviceState& D : Devs)
	{
		Text(D.Name, X, Y, Accent, 0.95f);
		Y += 26;
		for (int32 a = 0; a < FJoyDeviceState::NumAxes; ++a)
		{
			if (!D.bAxisPresent[a]) continue;
			const float Bx = X + (a % 4) * 210;
			const float By = Y + (a / 4) * 26;
			Text(FString::Printf(TEXT("%d %s"), a, FJoyDeviceState::AxisName(a)), Bx, By, Dim, 0.8f);
			DrawRect(FLinearColor(0.2f, 0.2f, 0.2f, 0.9f), (Bx + 90) * Scale, (By + 6) * Scale, 100 * Scale, 10 * Scale);
			DrawRect(Accent, (Bx + 140 + D.Axes[a] * 50 - 2) * Scale, (By + 3) * Scale, 4 * Scale, 16 * Scale);
		}
		Y += 56;
		FString Btns;
		for (int32 b = 0; b < FJoyDeviceState::NumButtons; ++b) if (D.Buttons[b]) Btns += FString::Printf(TEXT("%d "), b);
		Text(FString::Printf(TEXT("Tasten gedrueckt: %s   Steuerkreuz: %s"), Btns.IsEmpty() ? TEXT("-") : *Btns,
			D.Pov < 0 ? TEXT("-") : *FString::Printf(TEXT("%d Grad"), D.Pov)), X, Y, FLinearColor::White, 0.85f);
		Y += 34;
	}

	Text(FString::Printf(TEXT("Werte jetzt: Quer %+.2f  Hoehe %+.2f  Seite %+.2f  Gas %.2f  Bremse %.2f"),
		In.Roll, In.Pitch, In.Yaw, In.Throttle, In.Brake), X, Y, Good, 0.85f);
	Y += 36;

	if (In.IsCapturing())
	{
		Text(FString::Printf(TEXT("Jetzt %s bewegen / druecken ...  (Esc bricht ab)"), *TargetLabel(In.CaptureTarget())), X, Y, Accent);
		Y += 34;
	}
	else if (!In.LastCaptureText.IsEmpty())
	{
		Text(FString::Printf(TEXT("Gespeichert: %s"), *In.LastCaptureText), X, Y, Good, 0.9f);
		Y += 34;
	}

	Text(TEXT("Achse zuweisen:"), X, Y + 6, Dim, 0.9f);
	float Bx = X + 170;
	for (const FName& T : FFlightControlsInput::AxisTargets())
	{
		Button(TargetLabel(T), FName(*(TEXT("bindaxis_") + T.ToString())), Bx, Y, 128, 32);
		Bx += 136;
	}
	Y += 44;
	Text(TEXT("Taste zuweisen:"), X, Y + 6, Dim, 0.9f);
	static const FName Shown[] = { "elevator_up", "elevator_down", "elevator_centre", "yaw_left", "yaw_right", "flaps_down",
		"flaps_up", "parking_brake", "trim_up", "trim_down", "camera_next", "reset", "pause", "view_up", "view_down" };
	int32 i = 0;
	for (const FName& A : Shown)
	{
		const float Cx = X + 170 + (i % 3) * 225;
		const float Cy = Y + (i / 3) * 40;
		Button(TargetLabel(A), FName(*(TEXT("bindbtn_") + A.ToString())), Cx, Cy, 215, 32);
		++i;
	}
	Y += ((i + 2) / 3) * 40 + 16;
	Button(In.bWheelSteersGround ? TEXT("Lenkrad lenkt am Boden: an") : TEXT("Lenkrad lenkt am Boden: aus"), "opt_wheel_ground", X, Y, 300, 32, In.bWheelSteersGround);
	Button(In.bWheelRudderAir ? TEXT("Lenkrad -> Seitenruder in der Luft: an") : TEXT("Lenkrad -> Seitenruder in der Luft: aus"), "opt_wheel_air", X + 310, Y, 330, 32, In.bWheelRudderAir);
	Y += 40;
	Button(TEXT("Lenkrad + Pedale neu einlernen (L)"), "wheel_reset", X, Y, 300, 32);
	Button(TEXT("Standard wiederherstellen"), "controls_reset", X + 310, Y, 330, 32);
	Y += 38;
	Text(In.ConfigPath(), X, Y, Dim, 0.75f);
	if (In.IsCapturing() && GetOwningPlayerController() && GetOwningPlayerController()->WasInputKeyJustPressed(EKeys::Escape))
	{
		In.CancelCapture();
	}
}

void AFlightHUD::NotifyHitBoxClick(FName Box)
{
	ACessnaPawn* P = Plane();
	if (!P) return;
	const FString S = Box.ToString();
	if (S == TEXT("resume")) { P->SetMenuOpen(false); Page = EPage::Main; }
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
	else if (S == TEXT("camera")) P->CameraMode = EFlightCamera((uint8(P->CameraMode) + 1) % 4);
	else if (S == TEXT("start_runway")) { Page = EPage::Main; P->bAutopilot = false; P->ResetToRunway(); P->SetMenuOpen(false); }
	else if (S == TEXT("start_air")) { Page = EPage::Main; P->bAutopilot = false; P->ResetAirborne(); P->SetMenuOpen(false); }
	else if (S == TEXT("start_tour"))
	{
		Page = EPage::Main;
		P->StartTour();                // until the player takes over (menu: Demo-Autopilot aus) or quits
		P->SetMenuOpen(false);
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
	else if (S.StartsWith(TEXT("bindaxis_"))) P->Input.BeginCapture(FName(*S.RightChop(9)), false);
	else if (S.StartsWith(TEXT("bindbtn_"))) P->Input.BeginCapture(FName(*S.RightChop(8)), true);
	else if (S == TEXT("wheel_reset")) P->Input.RecalibrateWheel();
	else if (S == TEXT("controls_reset")) P->Input.ResetToDefaults();
	else if (S == TEXT("opt_wheel_ground")) P->Input.SetGeneralOption(TEXT("wheel_steers_ground"), P->Input.bWheelSteersGround ? TEXT("false") : TEXT("true"));
	else if (S == TEXT("opt_wheel_air")) P->Input.SetGeneralOption(TEXT("wheel_rudder_air"), P->Input.bWheelRudderAir ? TEXT("false") : TEXT("true"));
}

#pragma once

#include "CoreMinimal.h"
#include "Craft.h"

/** What can be bound, in the order of the controls page and of the key legend. */
namespace ControlTable
{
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

	inline const TArray<FControlRow>& ControlRows()
	{
		static const TArray<FControlRow> R = {
			{ TEXT("Fliegen"), TEXT("Neigen: links / rechts"), nullptr, "roll_left", "roll_right", "roll", false },
			{ nullptr, TEXT("Nase: runter / hoch"), nullptr, "pitch_down", "pitch_up", "pitch", false },
			{ nullptr, TEXT("Nase runter / hoch, bleibt stehen"), TEXT("Nase runter / hoch, federt zurück"), "elevator_down", "elevator_up", NAME_None, true },
			{ nullptr, TEXT("Höhenruder zur Mitte"), TEXT(""), "elevator_centre", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Seitenruder: links / rechts"), nullptr, "yaw_left", "yaw_right", "yaw", true },
			{ nullptr, TEXT("Rennen"), TEXT(""), "throttle_up", NAME_None, NAME_None, false },      // these two: on foot
			{ nullptr, TEXT("Springen"), TEXT(""), "jump", NAME_None, NAME_None, false },          // with the radio-controlled car: the handbrake
			{ nullptr, TEXT("Trimmung: runter / hoch"), TEXT(""), "trim_down", "trim_up", NAME_None, true },
			{ nullptr, TEXT("Bordkanone (bei Isla Tormenta)"), nullptr, "fire_cannon", NAME_None, NAME_None, true },      // these three: only the Eurofighter and the Apache
			{ nullptr, TEXT("Rakete abfeuern (bei Isla Tormenta)"), nullptr, "fire_missile", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Täuschfackeln (bei Isla Tormenta)"), nullptr, "flares", NAME_None, NAME_None, true },
			{ TEXT("Gas, Bremsen, Klappen"), TEXT("Gas: weniger / mehr"), nullptr, "throttle_down", "throttle_up", "throttle", false },
			{ nullptr, TEXT("Gas folgt wieder dem Pedal"), nullptr, "throttle_reset", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Bremse"), TEXT("Radbremse, in der Luft Luftbremse"), "brake", NAME_None, "brake", false },
			{ nullptr, TEXT("Radbremse einzeln: links / rechts"), nullptr, "brake_left", "brake_right", NAME_None, false },
			{ nullptr, TEXT("Parkbremse an / aus"), nullptr, "parking_brake", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Klappen: einfahren / ausfahren"), TEXT("Fahrwerk: einfahren / ausfahren"), "flaps_up", "flaps_down", NAME_None, true },
			{ TEXT("Ansicht und Spiel"), TEXT("Kamera wechseln"), nullptr, "camera_next", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Aussteigen (im Stand)"), nullptr, "use", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Ferngesteuertes Auto"), TEXT(""), "use_car", NAME_None, NAME_None, true },      // on foot
			{ nullptr, TEXT("Sitzhöhe: runter / hoch"), nullptr, "view_down", "view_up", NAME_None, true },
			{ nullptr, TEXT("Instrumente an / aus"), nullptr, "toggle_hud", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Karte"), nullptr, "map_toggle", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Alle Tasten anzeigen"), nullptr, "toggle_legend", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Neustart auf der Piste"), nullptr, "reset", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Menü"), nullptr, "pause", NAME_None, NAME_None, true },
			{ nullptr, TEXT("Lenkrad und Pedale neu einlernen"), nullptr, "wheel_reset", NAME_None, NAME_None, false } };
		return R;
	}

	/** Label of a row in the jeep, nullptr = the row does nothing here. */
	inline const TCHAR* JeepLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Other = {
			{ "roll_left", TEXT("Lenken: links / rechts") }, { "pitch_down", TEXT("Gas / Bremse, im Stand rückwärts") },
			{ "elevator_down", TEXT("Gang: vorwärts / rückwärts") }, { "elevator_centre", nullptr }, { "yaw_left", nullptr }, { "trim_down", nullptr },
			{ "throttle_down", TEXT("Gas") }, { "throttle_reset", nullptr }, { "brake_left", nullptr }, { "parking_brake", TEXT("Handbremse an / aus") },
			{ "flaps_up", TEXT("Jeep aufrichten / Hupe") } };
		const TCHAR* const* L = Other.Find(R.A);
		return L ? *L : R.Label;
	}

	/** The same for the radio-controlled car. */
	inline const TCHAR* CarLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Other = {
			{ "jump", TEXT("Handbremse (halten)") }, { "parking_brake", TEXT("Handbremse (halten)") }, { "flaps_up", TEXT("Auto aufrichten") }, { "use", TEXT("Zu Fuß weiter (im Stand)") }, { "view_down", nullptr } };
		const TCHAR* const* L = Other.Find(R.A);
		return L ? *L : JeepLabel(R);
	}

	/** The same for the Apache: holds its height, its speed and its balance by itself. */
	inline const TCHAR* HeliLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Other = {
			{ "roll_left", TEXT("Drehen: links / rechts") }, { "pitch_down", TEXT("Schneller / langsamer, rückwärts") }, { "elevator_down", TEXT("Schneller / langsamer, federt zurück") },
			{ "elevator_centre", nullptr }, { "yaw_left", TEXT("Seitwärts: links / rechts") }, { "trim_down", nullptr }, { "throttle_down", TEXT("Sinken / steigen") },
			{ "throttle_reset", nullptr }, { "brake", TEXT("Sinken") }, { "brake_left", nullptr }, { "flaps_up", nullptr },
			{ "fire_cannon", TEXT("Bordkanone (zielt, wohin du schaust)") }, { "fire_missile", TEXT("Raketen (halten), mit Ziel: Lenkrakete") }, { "flares", TEXT("Täuschfackeln") } };
		const TCHAR* const* L = Other.Find(R.A);
		return L ? *L : R.Label;
	}

	/** The same on foot. */
	inline const TCHAR* WalkLabel(const FControlRow& R)
	{
		static const TMap<FName, const TCHAR*> Only = {
			{ "roll_left", TEXT("Seitwärts: links / rechts") }, { "pitch_down", TEXT("Vorwärts / rückwärts") }, { "yaw_left", TEXT("Umdrehen (oder Maus): links / rechts") },
			{ "flaps_up", TEXT("Knallkokosnuss werfen (bei Isla Tormenta)") }, { "reset", TEXT("Nachladen (bei Isla Tormenta)") },
			{ "throttle_up", TEXT("Rennen") }, { "jump", TEXT("Springen") }, { "use", TEXT("Einsteigen, sonst Modellflugzeug") }, { "use_car", TEXT("Ferngesteuertes Auto") },
			{ "toggle_hud", TEXT("Instrumente an / aus") }, { "map_toggle", TEXT("Karte") }, { "toggle_legend", TEXT("Alle Tasten anzeigen") }, { "pause", TEXT("Menü") } };
		const TCHAR* const* L = Only.Find(R.A);
		return L ? *L : nullptr;
	}

	/** Label of a row for this aircraft, nullptr = the row does nothing here. */
	inline const TCHAR* RowLabel(const FControlRow& R, ECraft Craft, bool bLatch)
	{
		const bool bJet = Craft == ECraft::Jet;
		if (R.A == FName("reset")) return CraftInfo(Craft).ResetLabel;
		if (Craft == ECraft::Walker) return WalkLabel(R);
		if (R.A == FName("throttle_up") || R.A == FName("use_car") || (R.A == FName("jump") && Craft != ECraft::RcCar)) return nullptr;
		if (Craft == ECraft::RcCar) return CarLabel(R);
		if (Craft == ECraft::Heli) return HeliLabel(R);
		if (!bJet && (R.A == FName("fire_cannon") || R.A == FName("fire_missile") || R.A == FName("flares"))) return nullptr;
		if (Craft == ECraft::Jeep) return JeepLabel(R);
		if (Craft == ECraft::Toy)
		{
			// flies itself straight and level: no trim, flaps, wheel brakes or seat height
			for (const TCHAR* Off : { TEXT("trim_down"), TEXT("elevator_centre"), TEXT("brake_left"), TEXT("parking_brake"), TEXT("flaps_up"), TEXT("view_down") })
				if (R.A == FName(Off)) return nullptr;
			if (R.A == FName("elevator_down")) return R.JetLabel;
			if (R.A == FName("use")) return TEXT("Zu Fuß weiter (im Stand)");
			if (R.A == FName("brake")) return TEXT("Bremse, in der Luft langsamer");
		}
		if (R.A == FName("throttle_reset") && !bLatch) return nullptr;
		if (!bJet || !R.JetLabel) return R.Label;
		return *R.JetLabel ? R.JetLabel : nullptr;
	}

	inline const TCHAR* GroupLabel(const FControlRow& R, ECraft Craft)
	{
		if (Craft == ECraft::Walker && R.Group) return R.A == FName("roll_left") ? TEXT("Laufen, umsehen mit der Maus") : R.A == FName("throttle_down") ? nullptr : R.Group;
		if (Craft == ECraft::Heli && R.A == FName("throttle_down")) return TEXT("Steigen und sinken");
		if ((Craft != ECraft::Jeep && Craft != ECraft::RcCar) || !R.Group) return R.Group;
		return R.A == FName("roll_left") ? TEXT("Fahren") : R.A == FName("throttle_down") ? TEXT("Gas und Bremsen") : R.Group;
	}

	/** Only the first of several keys, for the legend. */
	inline FString FirstOf(const FString& S)
	{
		FString L, Rest;
		return S.Split(TEXT(" / "), &L, &Rest) ? L : S;
	}

	/** The same without the side of the keyboard, where there is little room: "Shift links" -> "Shift". */
	inline FString ShortKey(const FString& S)
	{
		FString K = FirstOf(S);
		if (K.StartsWith(TEXT("Shift")) || K.StartsWith(TEXT("Strg"))) K.RemoveFromEnd(TEXT(" links"));
		return K;
	}
}

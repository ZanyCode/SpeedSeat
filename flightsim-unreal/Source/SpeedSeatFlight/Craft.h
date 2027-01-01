#pragma once

#include "CoreMinimal.h"

/** Everything the player can fly or drive. */
enum class ECraft : uint8 { Cessna, Jet, Toy, Jeep, Walker, RcCar, Heli };

/**
 * One line per aircraft or vehicle. The choice at the first start, the start page, the pause menu, -aircraft=<Key> and
 * settings.ini [aircraft] type all read this list. A new one needs a line here, a value in ECraft, and its handling in
 * FPlayerModel (what moves it) and ACessnaPawn::SetCraft (what is shown).
 */
struct FCraftInfo
{
	ECraft Craft;
	const TCHAR* Key;         // settings.ini, command line, button id "craft_<Key>"
	const TCHAR* Name;
	const TCHAR* About;       // one short line under the name
	const TCHAR* StartHere;   // button: the normal start
	const TCHAR* StartAir;    // button: start in the air, nullptr = there is none
	const TCHAR* ResetLabel;  // the reset key in the key legend
};

inline const TArray<FCraftInfo>& CraftList()
{
	static const TArray<FCraftInfo> List = {
		{ ECraft::Cessna, TEXT("cessna"), TEXT("Cessna 172"), TEXT("Gemütlich über die Insel, kann beschädigt werden"),
			TEXT("Auf der Piste starten"), TEXT("In der Luft starten (400 m)"), TEXT("Neustart auf der Piste") },
		{ ECraft::Jet, TEXT("eurofighter"), TEXT("Eurofighter"), TEXT("Sehr schnell, mit Nachbrenner"),
			TEXT("Auf der Piste starten"), TEXT("In der Luft starten (600 m)"), TEXT("Neustart auf der Piste") },
		{ ECraft::Heli, TEXT("apache"), TEXT("Apache"), TEXT("Kampfhubschrauber: schwebt von selbst, landet überall"),
			TEXT("Neben der Piste starten"), TEXT("In der Luft starten (150 m)"), TEXT("Neustart am Startplatz") },
		{ ECraft::Toy, TEXT("modellflugzeug"), TEXT("Modellflugzeug"), TEXT("Nur 30 cm groß: zwischen den Bäumen durch, aber zerbrechlich"),
			TEXT("Am Waldrand starten"), TEXT("Über den Baumkronen starten"), TEXT("Neustart am Startplatz") },
		{ ECraft::Jeep, TEXT("jeep"), TEXT("Jeep"), TEXT("Gelände-Parcours mit Rampen und Steilkurven, danach über die ganze Insel"),
			TEXT("Am Parcours starten"), nullptr, TEXT("Zurück zum Start des Parcours") },
		{ ECraft::RcCar, TEXT("rcauto"), TEXT("Ferngesteuertes Auto"), TEXT("Buggy, 42 cm lang und 45 km/h schnell: driften, springen, überall durch"),
			TEXT("Im Dorf starten"), nullptr, TEXT("Zurück zum Start") },
		{ ECraft::Walker, TEXT("zufuss"), TEXT("Zu Fuß"), TEXT("Laufen, rennen, springen und schwimmen, mit Maus und Tastatur"),
			TEXT("Im Dorf loslaufen"), nullptr, TEXT("Zurück ins Dorf") },
	};
	return List;
}

inline const FCraftInfo& CraftInfo(ECraft C)
{
	for (const FCraftInfo& I : CraftList()) if (I.Craft == C) return I;
	return CraftList()[0];
}

inline const FCraftInfo* FindCraft(const FString& Key)
{
	for (const FCraftInfo& I : CraftList()) if (Key == I.Key) return &I;
	return nullptr;
}

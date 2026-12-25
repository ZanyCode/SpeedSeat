#pragma once

#include "CoreMinimal.h"

/** Everything the player can fly or drive. */
enum class ECraft : uint8 { Cessna, Jet, Toy, Jeep, Walker };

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
		{ ECraft::Cessna, TEXT("cessna"), TEXT("Cessna 172"), TEXT("Gemuetlich ueber die Insel, kann beschaedigt werden"),
			TEXT("Fliegen: Start auf der Piste"), TEXT("Fliegen: in der Luft (400 m)"), TEXT("Neustart auf der Piste") },
		{ ECraft::Jet, TEXT("eurofighter"), TEXT("Eurofighter"), TEXT("Sehr schnell, mit Nachbrenner"),
			TEXT("Fliegen: Start auf der Piste"), TEXT("Fliegen: in der Luft (600 m)"), TEXT("Neustart auf der Piste") },
		{ ECraft::Toy, TEXT("modellflugzeug"), TEXT("Modellflugzeug"), TEXT("Nur 30 cm gross: zwischen den Baeumen durch, aber zerbrechlich"),
			TEXT("Fliegen: Start am Waldrand"), TEXT("Fliegen: ueber den Baumkronen"), TEXT("Neustart am Waldrand") },
		{ ECraft::Jeep, TEXT("jeep"), TEXT("Jeep"), TEXT("Gelaende-Parcours mit Rampen und Steilkurven, danach ueber die ganze Insel"),
			TEXT("Fahren: Start am Parcours"), nullptr, TEXT("Zurueck zum Start des Parcours") },
		{ ECraft::Walker, TEXT("zufuss"), TEXT("Zu Fuss"), TEXT("Laufen, rennen, springen und schwimmen, mit Maus und Tastatur"),
			TEXT("Loslaufen: im Dorf"), nullptr, TEXT("Zurueck ins Dorf") },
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

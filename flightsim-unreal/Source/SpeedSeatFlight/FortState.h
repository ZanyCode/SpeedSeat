#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortState.generated.h"

/** Mood of the garrison on Isla Tormenta. */
enum class EFortAlert : uint8
{
	Calm,          // nobody near: daily routine
	Alarm,         // an aircraft is near and launchers are left: siren, people run to shelter, rockets
	Disarmed       // all launchers are destroyed: they give up, landing and exploring is safe
};

/** One rocket launcher position. */
struct FFortSite
{
	int32 Id = 0;
	FString Name;
	FVector Pos = FVector::ZeroVector;      // cm, world
	bool bAlive = true;
};

/** Something in the air that the map and the warnings show. */
struct FFortThreat
{
	uint32 Id = 0;
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;      // cm, cm/s, world
	bool bAtPlayer = true;                   // false = shot by the player
};

DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortAlert, EFortAlert /*Old*/, EFortAlert /*New*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortBlast, const FVector& /*Where, cm*/, float /*RadiusM*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnFortSite, const FFortSite&);

/**
 * What everybody knows about the military island: the combat code (FortCombat) writes it; the people and vehicles (FortLife),
 * the map and warnings (FlightMap, FlightHUD) and the sound (FortSound) only read it and listen to its events.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortState : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	/** Never null in a game world. */
	static UFortState* Get(const UObject* WorldContext);

	/** Centre of the island, cm (Tools/fort_layout.json: centre). */
	static const FVector Centre;
	/** From this distance on the launchers fire, m; the map draws it. */
	static constexpr float DangerRadiusM = 5000.f;

	EFortAlert Alert = EFortAlert::Calm;
	TArray<FFortSite> Sites;
	TArray<FFortThreat> Threats;
	/** 0 = nothing, 1 = the search radar sees the player, 2 = a launcher aims at him, 3 = a rocket is on its way to him. */
	int32 Warning = 0;

	FOnFortAlert OnAlert;
	FOnFortBlast OnBlast;           // every explosion, also into sea or ground
	FOnFortSite OnSiteDestroyed;

	int32 SitesLeft() const;
	void SetAlert(EFortAlert New);
	/** Launchers stand again, everybody goes back to work. */
	void Rearm();
};

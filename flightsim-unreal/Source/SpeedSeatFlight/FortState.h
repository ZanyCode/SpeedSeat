#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortState.generated.h"

// The arcade fight for Isla Tormenta. It is a game: simple rules that are fun, nothing here is meant to be realistic.

/** Mood of the garrison on Isla Tormenta. */
enum class EFortAlert : uint8
{
	Calm,          // nobody near: daily routine
	Alarm,         // an aircraft is near and launchers are left: siren, people run to shelter, rockets
	Disarmed       // all launchers are destroyed: they give up and are friendly hosts from then on, landing and exploring is safe
};

/** One rocket launcher position. */
struct FFortSite
{
	int32 Id = 0;
	FString Name;
	FVector Pos = FVector::ZeroVector;      // cm, world
	bool bAlive = true;
	// --- written by FortCombat every frame ---
	float AimYawDeg = 0.f;                  // where the arm points, world heading (0 = north, 90 = east)
	float AimPitchDeg = 0.f;                // 0 = lying flat .. 90 = straight up
	int32 Rockets = 4;                      // on the rails
	float Health = 1.f;                     // 1 = whole .. 0 = destroyed
	bool bUnderFire = false;                // a missile of the player is coming or his cannon hits: the crew runs now
};

/** Something in the air that the map and the warnings show. */
struct FFortThreat
{
	uint32 Id = 0;
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;      // cm, cm/s, world
	bool bAtPlayer = true;                   // false = shot by the player
	bool bBurning = true;                    // the motor burns (thick smoke, flame); afterwards it coasts
	float TimeToGo = 99.f;                   // s to the closest point, 99 = it goes nowhere near (lost him, went for a flare)
	int32 Site = 0;                          // launcher it came from, or the target of the player's missile

	/** How many times larger than it is a rocket at the player is drawn, body and flame alike; Cm = from the eye, Age = s since the launch. Slim when it leaves the
	    rail, then a big toy one sees coming: four times on the last kilometre, so that it grows as fast as it comes, up to seven times further out; it gives way
	    on the last 120 m, or it would fill the cockpit. */
	static float Drawn(double Cm, float Age)
	{
		const float M = float(Cm) * 0.01f, Full = 4.f * FMath::Clamp(M / 1000.f, 1.f, 1.75f) * (0.5f + 0.5f * FMath::SmoothStep(25.f, 120.f, M));
		return 1.f + (Full - 1.f) * FMath::SmoothStep(0.2f, 1.8f, Age);
	}
};

/** A burning flare of the player. */
struct FFortFlare
{
	uint32 Id = 0;
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;      // cm, cm/s, world
	float Age = 0.f;                         // s, gone after 4
};

/** What the Eurofighter or the Apache has on board against the launchers: FortCombat/FortWeapons write it every tick, the displays read it. */
struct FFortArms
{
	bool bShown = false;                     // the player sits in the jet or in the Apache and can use it
	int32 Missiles = 0, MissilesFull = 0;
	int32 Rockets = 0, RocketsFull = 0;      // small ones without a seeker, only the Apache (RocketsFull 0 = none)
	int32 Rounds = 0, RoundsFull = 0;        // cannon
	int32 Flares = 0, FlaresFull = 0;
	int32 Target = 0;                        // FFortSite::Id the seeker looks at, 0 = none
	float Lock = 0.f;                        // 0..1, 1 = locked, a missile would hit
	bool bInRange = false;                   // near enough to fire
	bool bCannonOn = false;                  // firing right now
	FVector Aim = FVector::ZeroVector;       // cm, world: where the cannon hits, zero = nowhere near
};

DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortAlert, EFortAlert /*Old*/, EFortAlert /*New*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortBlast, const FVector& /*Where, cm*/, float /*RadiusM*/);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnFortSite, const FFortSite&);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnFortLaunch, const FFortThreat&);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortFlares, const FVector& /*Where, cm*/, const FVector& /*Vel, cm/s*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortRound, const FVector& /*Where, cm*/, bool /*bOnTarget*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortHit, const FVector& /*Where, cm*/, bool /*bDown: this one ends the flight*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFortSound, FName /*What*/, const FVector& /*Where, cm*/);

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
	/** Every burning flare: combat moves them, the bodies and the sparks follow. */
	TArray<FFortFlare> Flares;
	/** What the hits have left on the player's aircraft: 0 = whole .. 1 = the next one ends the flight; mends itself. He draws a flag of smoke while it is over 0. */
	float PlayerDamage = 0.f;
	/** Rockets that hit him: 0, 1, 2 (the third ends the flight); one mends every 30 s. */
	int32 Hits = 0;
	/** s until the next one is mended, 0 = nothing to mend. */
	float MendIn = 0.f;
	/** 0 = nothing, 1 = the search radar sees the player, 2 = a launcher aims at him, 3 = a rocket is on its way to him. */
	int32 Warning = 0;
	FFortArms Arms;
	/** Menu: false = peaceful garrison, nobody fires, the island is open at once (as in the builds before 31.12.). */
	bool bHostile = true;
	/** Pictures of the displays (-menushots) set everything here themselves: combat leaves it alone. */
	bool bPosed = false;

	FOnFortAlert OnAlert;
	FOnFortBlast OnBlast;           // every explosion, also into sea or ground
	FOnFortSite OnSiteDestroyed;
	FOnFortLaunch OnLaunch;         // every rocket and every missile of the player, at the moment it leaves
	FOnFortFlares OnFlares;         // a salvo of the player
	FOnFortRound OnRound;           // a round of the cannon arrives (about 25 a second while he fires)
	FOnFortHit OnPlayerHit;         // a rocket hit the player
	/** From the life on the island: horn, whistle, cheer, march, barrier, siren_on, siren_off. */
	FOnFortSound OnSound;

	int32 SitesLeft() const;
	void SetAlert(EFortAlert New);
	/** Launchers stand again, everybody goes back to work. */
	void Rearm();
	FSimpleMulticastDelegate OnRearm;
};

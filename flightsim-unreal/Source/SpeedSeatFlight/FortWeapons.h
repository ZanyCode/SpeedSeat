#pragma once

#include "FortState.h"

/**
 * The arcade fight around Isla Tormenta, player's side: what the Eurofighter can do against the launchers. A game with made-up
 * numbers, tuned for fun. Plain C++ without world or rendering, so that tests play whole fights in no time. Metres, seconds,
 * axes of Unreal (x north, y east, z up); only FFortSite, FFortThreat and FFortFlare hold centimetres, because everybody reads them.
 */

/** The player in one step of the fight. */
struct FFortPlayer
{
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;      // m, m/s
	FVector Fwd = FVector(1, 0, 0);      // where the nose points
	FVector Right = FVector(0, 1, 0);
	float Height = 0.f;                  // m above ground or water
	bool bOverWater = true;
	bool bTarget = true;                 // flies an aircraft they fire at (not on the ground, on foot, in a car, crashed)
	bool bJet = false;
	bool bHeli = false;                  // Apache: more missiles, and rockets while the key is held without a lock
	bool bFireMissile = false, bFlares = false;      // pressed in this frame
	bool bCannon = false, bFireHeld = false;         // held
	bool HasArms() const { return bJet || bHeli; }
};

struct FFortEvent
{
	enum EKind : uint8 { Launch, Lost, Hit, Down, Blast, SiteDestroyed, Flares, Round, OutOfAmmo };
	EKind Kind;
	FVector Pos = FVector::ZeroVector;      // cm
	float Radius = 0.f;                     // m
	int32 Site = 0;
	bool bOnTarget = false;
	FFortThreat Threat;                     // Launch
	FVector Vel = FVector::ZeroVector;      // cm/s
};

class FFortArmoury
{
public:
	static constexpr int32 FullMissiles = 4, FullRounds = 250, FullFlares = 6, HeliMissiles = 8, FullRockets = 38;
	static constexpr float MissileDamage = 0.5f, RoundDamage = 0.022f;      // two missiles, or about 2 s of cannon
	static constexpr float LockTime = 1.f, LockRange = 5000.f, FireRange = 4000.f, LockCone = 14.f;
	static constexpr float CannonRange = 1800.f, CannonHelp = 6.f, RoundsPerS = 25.f, RoundSpeed = 1100.f;
	static constexpr float MissileRefill = 7.f, FlareRefill = 12.f, RoundsRefill = 40.f, RoundsPause = 4.f;
	static constexpr float RocketEvery = 0.14f, RocketDamage = 0.2f, RocketNear = 14.f, RocketRange = 1600.f, RocketsRefill = 5.f;      // s, -, m, m, per s

	struct FMissile { uint32 Id; int32 Site; FVector Pos, Vel; float Age = 0.f; FVector At = FVector::ZeroVector; };      // Site 0: a rocket without a seeker, flies to At
	struct FRound { float Left; FVector Pos; int32 Site; };

	int32 Missiles = FullMissiles, Flares = FullFlares;
	float Rounds = FullRounds, Rockets = FullRockets;      // Rockets: only the Apache has them
	int32 MostMissiles = FullMissiles;
	int32 Target = 0;
	float Lock = 0.f;
	bool bInRange = false, bCannonOn = false;
	FVector Aim = FVector::ZeroVector;      // m, zero = nothing near
	int32 AimSite = 0;
	TArray<FMissile> Flying;
	TArray<FRound> OnTheWay;

	/** Free view between two places (m)? Without one everything is in sight. */
	TFunction<bool(const FVector&, const FVector&)> InSight;
	/** Where a line meets the ground (m), false = nowhere. */
	TFunction<bool(const FVector&, const FVector&, FVector&)> GroundAt;

	void Refill();
	/** Another aircraft: its own load, full. */
	void Fit(bool bHeli);
	/** Time passes without a fight: what was used comes back. */
	void Rest(float Dt);
	/** Hurt(site id, damage) is called for every hit. bUsable = false: only what is already in the air goes on. */
	void Step(float Dt, const FFortPlayer& P, const TArray<FFortSite>& Sites, bool bUsable, uint32& NextId, TArray<FFortEvent>& Events, const TFunctionRef<void(int32, float)>& Hurt);
	void Clear();

private:
	float MissileTime = 0.f, FlareTime = 0.f, SinceShot = 100.f, RoundTime = 0.f, SightTime = 0.f, SinceMissile = 10.f, SinceRocket = 10.f;
	bool bTargetSeen = true, bSalvo = false;
	int32 Side = 1;
	FRandomStream Dice = FRandomStream(31);
	void Seek(float Dt, const FFortPlayer& P, const TArray<FFortSite>& Sites);
	void Cannon(float Dt, const FFortPlayer& P, const TArray<FFortSite>& Sites, bool bUsable, TArray<FFortEvent>& Events);
	void Rocket(const FFortPlayer& P, uint32& NextId, TArray<FFortEvent>& Events);
	void Fire(const FMissile& M, TArray<FFortEvent>& Events);
	float Coming(int32 Site) const;
};

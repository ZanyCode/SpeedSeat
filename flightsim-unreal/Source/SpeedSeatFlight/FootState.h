#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FootState.generated.h"

// The arcade fight on foot on Isla Tormenta (Tools/dev/FOOT.md). A game: made-up weapons and numbers, tuned only for fun.
// FootFight writes the player's side, FootEnemies the enemies; displays, effects, sounds and the weapon in the hands read it and listen to its events.
// All positions cm and cm/s, world.

enum class EFootPhase : uint8
{
	Off,           // not on foot on the island, peaceful garrison, or already won
	Fight,
	Down,          // the player is knocked out: a short fade, then he wakes up beside his aircraft
	Won            // the rest gives up; explore in peace from now on
};

enum class EFootWeapon : uint8 { Rifle, Blunderbuss, Coconut };

enum class EFootPart : uint8 { Body, Head, Legs };

enum class EFootDo : uint8
{
	Run,           // to the next cover
	Hide,          // crouches behind it, cannot be hit through it
	Aim,           // stands up or leans out: the moment to see him before he shoots
	Shoot,
	Flinch,        // hit: a jerk away from the shot
	Tumble,        // knocked out: falls over, stars around the head
	Dazed,         // sits on the ground with stars and a small white flag; stays for the rest of the fight
	GiveUp         // hands up, friendly from now on
};

enum class EFootKind : uint8 { Soldier, Heavy, Officer };

struct FFootEnemy
{
	int32 Id = 0;
	EFootKind Kind = EFootKind::Soldier;
	EFootDo Do = EFootDo::Run;
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;      // soles
	float YawDeg = 0.f;
	float DoFor = 0.f;                       // s in this state
	float Health = 1.f;                      // 1 .. 0
	bool bHelmet = true;                     // the first hit on the head knocks it off
	bool bCrouched = false;
	FVector Muzzle = FVector::ZeroVector;
	/** Balls that shots are tested against: they follow the drawn figure. */
	FVector Head = FVector::ZeroVector, Chest = FVector::ZeroVector, Hips = FVector::ZeroVector;
	bool IsUp() const { return Do < EFootDo::Tumble; }
};

/** One hit on an enemy, everything the feedback needs. */
struct FFootHit
{
	int32 Enemy = 0;
	EFootPart Part = EFootPart::Body;
	EFootWeapon Weapon = EFootWeapon::Rifle;
	FVector At = FVector::ZeroVector, Dir = FVector::ForwardVector;    // the way the shot flew
	float Damage = 0.f;                      // in parts of a full health
	bool bHelmetOff = false;
	bool bOut = false;                       // knocked out by this one
	int32 Combo = 0;                         // knock-outs in a row, 1 = the first
	int32 Points = 0;
};

/** A shot in the air that is drawn: slow bright balls of the enemies, thin streaks and coconuts of the player. */
struct FFootShot
{
	uint32 Id = 0;
	bool bEnemy = false;
	EFootWeapon Weapon = EFootWeapon::Rifle;
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;
	float Age = 0.f;
};

/** The player on foot, for the displays and the weapon in his hands. */
struct FFootPlayer
{
	EFootWeapon Weapon = EFootWeapon::Rifle;
	int32 Rounds = 0, RoundsFull = 0;        // of the weapon in the hands
	int32 Coconuts = 0;
	float Reload = 0.f;                      // 0 = ready, else 0..1 through it
	float Switch = 0.f;                      // the same for changing the weapon
	float Aim = 0.f;                         // 0 = hip .. 1 = sights
	float Spread = 0.f;                      // half angle in degrees: the size of the crosshair
	float SinceShot = 99.f;                  // s
	float Kick = 0.f;                        // 0..1 for the weapon in the hands
	float Health = 1.f;                      // comes back by itself after a pause
	float SinceHurt = 99.f;
	bool bOnEnemy = false;                   // the crosshair is on one: it turns red
	int32 Points = 0, Combo = 0;
	float ComboLeft = 0.f;                   // s
	int32 Out = 0, OutToWin = 0;             // enemies knocked out, needed until they give up
};

DECLARE_MULTICAST_DELEGATE_OneParam(FOnFootHit, const FFootHit&);
DECLARE_MULTICAST_DELEGATE_ThreeParams(FOnFootFire, EFootWeapon, const FVector& /*Muzzle*/, const FVector& /*Dir*/);
DECLARE_MULTICAST_DELEGATE_ThreeParams(FOnFootImpact, const FVector& /*Where*/, const FVector& /*Normal*/, FName /*What: metal, wood, stone, sand, grass, water*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFootBlast, const FVector& /*Where*/, float /*RadiusM*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFootHurt, const FVector& /*From*/, float /*Damage*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFootPhase, EFootPhase /*Old*/, EFootPhase /*New*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFootSay, FName /*What: spotted, reload, dry, empty, switch, throw, shout, giveup, near_miss*/, const FVector& /*Where*/);

UCLASS()
class SPEEDSEATFLIGHT_API UFootState : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	static UFootState* Get(const UObject* WorldContext);

	EFootPhase Phase = EFootPhase::Off;
	FFootPlayer Player;
	TArray<FFootEnemy> Enemies;
	TArray<FFootShot> Shots;
	bool bPosed = false;                     // pictures of the displays set everything themselves

	/** FootFight -> FootEnemies: this one is hit. FootEnemies answers with the state, the health and OnHit (bOut, bHelmetOff filled in). */
	TFunction<void(FFootHit)> HitEnemy;
	/** FootEnemies -> FootFight: an enemy shoots a slow ball from Muzzle at the player. */
	TFunction<void(int32 /*Enemy*/, const FVector& /*Muzzle*/, const FVector& /*Vel*/)> EnemyShoots;

	FOnFootHit OnHit;
	FOnFootFire OnFire;                      // the player
	FOnFootFire OnEnemyFire;
	FOnFootImpact OnImpact;
	FOnFootBlast OnBlast;                    // coconut
	FOnFootHurt OnHurt;                      // the player is hit
	FOnFootPhase OnPhase;
	FOnFootSay OnSay;

	void SetPhase(EFootPhase New);
};

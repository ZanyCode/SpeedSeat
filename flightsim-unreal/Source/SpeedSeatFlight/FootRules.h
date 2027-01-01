#pragma once

#include "FootTypes.h"

/**
 * Rules of the arcade fight on foot: weapons, enemies, waves, combo and the player's health. A game with made-up numbers, tuned for fun
 * (Tools/dev/FOOT.md). Plain C++ without world or rendering, so that tests play whole rounds in no time. Units: cm, s.
 */

/** What the rules ask of the world. */
struct FFootWorld
{
	/** First solid thing on the line; false = free. What = metal, wood, stone, sand, grass, water. */
	TFunction<bool(const FVector& /*From*/, const FVector& /*To*/, FVector& /*At*/, FVector& /*Normal*/, FName& /*What*/)> Trace;
	/** Can somebody stand there? Puts Z on the ground. */
	TFunction<bool(FVector& /*P*/)> Stand;
	/** Corners of the way from A to B, B included; false = there is none. */
	TFunction<bool(const FVector& /*A*/, const FVector& /*B*/, TArray<FVector>& /*Way*/)> Way;
	/** Where soldiers come from: doors and tents. */
	TArray<FVector> Doors;

	bool IsFree(const FVector& A, const FVector& B) const { FVector P, N; FName W; return !Trace || !Trace(A, B, P, N, W); }
};

/** What the player does in this frame. */
struct FFootInput
{
	FVector Feet = FVector::ZeroVector, Vel = FVector::ZeroVector;
	FVector Eye = FVector(0, 0, 170), Look = FVector(1, 0, 0);
	bool bFire = false;                      // held
	bool bAim = false;                       // held
	bool bFirePressed = false, bThrow = false, bReload = false;      // in this frame
	int32 Switch = 0;                        // wheel: one further or back
	int32 Choose = -1;                       // 0 rifle, 1 blunderbuss
	bool bRunning = false;
};

struct FFootEvent
{
	enum EKind : uint8 { Hit, Fire, EnemyFire, Impact, Blast, Hurt, Phase, Say, Wave, Wake };
	EKind Kind = Hit;
	FFootHit HitInfo;                        // Hit
	EFootWeapon Weapon = EFootWeapon::Rifle;
	FVector At = FVector::ZeroVector, Dir = FVector::ZeroVector;      // Fire: muzzle and way; Impact: place and normal; Hurt: where it came from
	FName What;                              // Impact: material; Say: spotted, reload, dry, empty, switch, throw, shout, giveup, near_miss
	float Amount = 0.f;                      // Hurt: damage; Blast: radius in m
	EFootPhase Old = EFootPhase::Off, New = EFootPhase::Off;
	int32 Number = 0;                        // Wave: 1 ..; Say: the enemy who says it
};

class FFootRules
{
public:
	/** Seconds between shots and for reloading; damage of one ball in parts of a soldier (far, head, near); spread in degrees. */
	struct FWeapon { int32 Full; float Every, Reload, Damage, Head, Near, Spread, SpreadAim, Bloom, Kick; int32 Balls; };
	static const FWeapon& Of(EFootWeapon W);

	static constexpr float Range = 15000.f;
	static constexpr float AimHelp = 1.2f, AimHelpNear = 45.f;             // degrees, cm beside the body: such a shot bends onto him
	static constexpr float SwitchTime = 0.35f;
	static constexpr int32 FullCoconuts = 3, CoconutEvery = 3;             // one more for every combo of three
	static constexpr float ThrowSpeed = 1700.f, ThrowUp = 420.f, Gravity = 1250.f, Fuse = 2.f, BlastRadius = 450.f;
	static constexpr float ComboTime = 4.5f;
	// ---- the player ----
	static constexpr float HealAfter = 4.f, HealRate = 0.35f, BallDamage = 0.13f, DownTime = 2.4f, Grace = 3.f;
	// ---- the enemies ----
	static constexpr float BallSpeed = 1700.f, BallRadius = 22.f, BallLife = 5.f;
	static constexpr float AimTime = 0.6f, BetweenBalls = 0.32f, RunningEvery = 2.2f;      // from the second wave on they also shoot while they run
	static constexpr float RunSpeed = 430.f, HeavySpeed = 260.f;
	static constexpr int32 MostUp = 10, MostAim = 3, Waves = 3;
	static constexpr float LostAfter = 14.f;                               // s out of sight until he comes from somewhere else
	static constexpr float Pause = 4.f;                                    // s between waves
	static int32 WaveSize(int32 Wave) { return Wave == 1 ? 8 : Wave == 2 ? 12 : 16; }
	static int32 AllWaves() { return WaveSize(1) + WaveSize(2) + WaveSize(3); }
	// balls that shots are tested against
	static constexpr float HeadR = 17.f, ChestR = 29.f, HipsR = 26.f, LegR = 20.f;

	FFootWorld World;
	EFootPhase Phase = EFootPhase::Off;
	FFootPlayer Player;
	TArray<FFootEnemy> Enemies;
	TArray<FFootShot> Shots;
	TArray<FFootEvent> Events;               // of the last Step
	int32 Wave = 0;
	/** How fast the world runs, for the short slow motion; counted in real seconds. */
	float TimeScale() const { return SlowLeft > 0.f ? SlowTo : 1.f; }

	FFootRules() { Reset(); }
	/** On foot on the island, and the garrison defends itself. */
	void Start(uint32 Seed = 1);
	/** Gone, in a vehicle, peaceful: everybody vanishes; the round goes on at the same wave next time. */
	void Leave();
	/** Everything anew ("Werfer wieder aufstellen"). */
	void Reset();
	/** Dt = s of the game, RealDt = s of the clock on the wall. */
	void Step(float Dt, float RealDt, const FFootInput& In);

	/** One hit on an enemy. */
	void Hurt(int32 Id, EFootPart Part, float Damage, EFootWeapon W, const FVector& At, const FVector& Dir);
	/** An enemy at a place (tests, poses); returns his number. */
	int32 Put(EFootKind Kind, const FVector& At);

	/** The nearest enemy that a ball flying from From along Dir hits, or bends to: index, or INDEX_NONE. */
	int32 Seek(const FVector& From, const FVector& Dir, float HelpDeg, float Most, EFootPart& Part, FVector& At) const;
	int32 Up() const;

private:
	struct FMind
	{
		TArray<FVector> Way;
		int32 WayAt = 0, Bursts = 0, Balls = 0;
		float Wait = 0.f, NextBall = 0.f, Search = 0.f, Stuck = 0.f, Lost = 0.f, LookAt = 0.f;
		bool bFirst = true, bAims = false;
		EFootDo After = EFootDo::Hide;       // what a flinch interrupted
	};
	TArray<FMind> Minds;                     // one for each enemy
	FRandomStream Rng{ 1 };
	int32 NextId = 1, ToCome = 0, Tries = 0;
	uint32 NextShot = 1;
	float GraceLeft = 0.f, PauseLeft = 0.f, NextOne = 0.f, DownLeft = 0.f, SlowLeft = 0.f, SlowTo = 1.f, SinceKo = 99.f, Bloom = 0.f, Cool = 0.f, ShoutIn = 0.f;
	int32 Ammo[2] = { 0, 0 };
	EFootWeapon Next = EFootWeapon::Rifle;
	FFootInput Now;

	FFootEvent& Tell(FFootEvent::EKind Kind, const FVector& At = FVector::ZeroVector, const FVector& Dir = FVector::ZeroVector);
	void Say(const TCHAR* What, const FVector& At, int32 Who = 0);
	void SetPhase(EFootPhase New);
	void Do(int32 I, EFootDo What);
	void Slow(float Seconds, float To);
	void Guns(float Dt);
	void Shoot(EFootWeapon W);
	void Throw();
	void Fly(float Dt);
	void Bang(const FVector& At);
	void Heal(float Dt);
	void HurtPlayer(const FVector& From, float Damage);
	void Send(float Dt);
	bool Entry(FVector& P);                 // where somebody can come from now
	bool Bring(EFootKind Kind);
	void Think(int32 I, float Dt);
	void ShootBack(int32 I);
	bool FindCover(int32 I);
	void Pose(FFootEnemy& E) const;
	int32 Aiming() const;
};

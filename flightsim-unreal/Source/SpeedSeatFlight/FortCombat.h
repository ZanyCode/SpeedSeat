#pragma once

#include "FortWeapons.h"
#include "Subsystems/WorldSubsystem.h"
#include "FortCombat.generated.h"

class ACessnaPawn;

/**
 * The arcade fight around Isla Tormenta, their side: a radar that sees the player, launchers that warn, turn and fire slow rockets he
 * can dodge, hits and mending. A game with made-up numbers, tuned for fun (Tools/dev/FORT.md, "The arcade fight"). Plain C++ without
 * world or rendering; UFortCombat below connects it to the game. Units as in FortWeapons.h.
 */
class FFortFight
{
public:
	// ---- radar and warnings ----
	static constexpr float LowOverWater = 60.f, LowOverLand = 30.f;      // m, below that nobody sees him
	static constexpr float AimAfter = 4.f, FireAfter = 8.5f;             // s after he was seen
	static constexpr float ForgetAfter = 6.f, CalmAfter = 20.f;          // s out of sight: the warning starts anew / everybody calms down
	// ---- launchers ----
	static constexpr float LaunchRange = 3000.f, LaunchRangeFast = 4500.f;      // m, for the Cessna and for a fast jet
	static constexpr float AimTime = 3.f, BetweenRockets = 6.5f, PauseAfterHit = 8.f, Reload = 15.f;      // s
	static constexpr float TurnRate = 45.f, LiftRate = 30.f, RestPitch = 18.f;      // degrees (per s)
	static constexpr int32 MostRockets = 2, RocketsOnRail = 4;
	static constexpr float UnderFireBeforeBang = 5.f;                    // s for the crew to run
	// ---- rockets ----
	static constexpr float RocketMin = 130.f, RocketMax = 340.f, RocketFaster = 1.35f;      // m/s; times as fast as the player
	static constexpr float RocketTurn = 30.f, Boost = 1.f, RocketLife = 26.f, PopAfter = 2.f;      // degrees per s, s
	static constexpr float HitRadius = 10.f;                             // m
	/** The last moment it flies straight on: who then turns so hard that he ends up DodgeM beside his old course, is missed, whichever way he turns. */
	static constexpr float BlindCessna = 2.f, BlindJet = 1.2f, DodgeM = 16.f;      // s, m
	/** Who flies away from their launcher for that long is let go, once he is so far off (the fast jet further). */
	static constexpr float FleeFor = 3.f, FleeRange = 1500.f;            // s, m
	static constexpr float FlaresFrom = 7.f, FlareLife = 4.f;            // s before it arrives, s
	// ---- the player ----
	static constexpr float BetweenHits = 3.f, MendTime = 30.f;           // s
	static constexpr int32 HitsToEnd = 3;

	struct FRocket
	{
		uint32 Id = 0;
		int32 Site = 0;
		FVector Pos, Vel;
		float Age = 0.f, LostFor = -1.f, TimeToGo = 99.f, HiddenFor = 0.f, Fleeing = 0.f, BlindFor = 0.f;
		FVector BlindPos = FVector::ZeroVector, BlindVel = FVector::ZeroVector;      // the player when it went blind
		bool bBlind = false, bToFlare = false;
		FVector FlareAt = FVector::ZeroVector;
		bool IsLost() const { return LostFor >= 0.f; }
	};

	TArray<FFortSite> Sites;
	FFortArmoury Arms;
	TArray<FRocket> Rockets;
	TArray<FFortFlare> Flares;
	/** What happened in the last Step. */
	TArray<FFortEvent> Events;
	EFortAlert Alert = EFortAlert::Calm;
	int32 Warning = 0;
	int32 Hits = 0;
	float MendIn = 0.f;
	bool bHostile = true;
	/** The rockets of the test poses hurt nobody. */
	bool bHarmless = false;

	/** Where the next rocket of a launcher leaves (m) and its direction; without it: 3 m above the place, along the arm. */
	TFunction<bool(int32, FVector&, FVector&)> Muzzle;

	/** The six places without the level (tests, and until the island is loaded). */
	static TArray<FFortSite> Places();
	FFortFight();
	void SetSites(const TArray<FFortSite>& New);
	/** Six whole launchers again. */
	void Rearm();
	/** Everything in the air is gone, nobody has seen anybody: he is far away or starts anew. Disabled launchers stay disabled. */
	void Clear();
	/** Far away: ammunition comes back, damage mends. */
	void Rest(float Dt, bool bOnGround);
	void Step(float Dt, const FFortPlayer& P);
	/** The Apache may shoot everywhere: weapons without a fight, nobody is hurt and nobody fires back. */
	void FreeFire(float Dt, const FFortPlayer& P);

	int32 Left() const;
	/** 0 = whole .. 1 = the next hit ends the flight; runs down while it mends. */
	float PlayerDamage() const { return Hits <= 0 ? 0.f : FMath::Min(0.5f * (Hits - 1 + MendIn / MendTime), 1.f); }
	bool IsQuiet() const { return Rockets.Num() == 0 && Flares.Num() == 0 && Arms.Flying.Num() == 0 && Arms.OnTheWay.Num() == 0; }
	FFortSite* Site(int32 Id) { return Sites.FindByPredicate([Id](const FFortSite& S) { return S.Id == Id; }); }
	float SeenFor() const { return SeenTime; }

	// ---- parts, also used by the test poses ----
	void Launch(FFortSite& S, const FVector& At, const FVector& Vel);
	void TurnArm(FFortSite& S, float Dt, const FVector* At) const;
	bool IsAligned(const FFortSite& S, const FVector& At) const;
	void StepRockets(float Dt, const FFortPlayer& P, bool bSeen);
	void ThrowFlares(const FFortPlayer& P);
	void StepFlares(float Dt);
	void Destroy(FFortSite& S);
	uint32 NextId = 1;

private:
	struct FMore { float RestYaw = 0.f, ReloadTime = 0.f, UnderFire = -1.f, SinceFire = 100.f, IdleFor = 100.f; };
	TArray<FMore> More;      // one for each site
	float SeenTime = 0.f, HiddenTime = 100.f, SinceLaunch = 100.f, SinceHit = 100.f, AimFor = 0.f;
	int32 AimSite = 0, LastSite = 0;
	void Sub(float Dt, const FFortPlayer& P);
	bool CanFire(const FFortSite& S, const FFortPlayer& P) const;
	void Command(float Dt, const FFortPlayer& P, bool bSeen);
	void Hurt(int32 Id, float Damage);
	void StepSites(float Dt);
	void Mend(float Dt);
	static void AimAt(const FFortSite& S, const FVector& At, float& Yaw, float& Pitch);
};

/**
 * Connects the fight with the game: reads the player's pawn, writes UFortState, passes hits on. Nothing of it runs further than 8 km
 * from Isla Tormenta.
 *   -nofight          switched off (also in photo, demo, tour and benchmark runs)
 *   -forttest=<state> shows and repeats a state without playing, for pictures and for trying the other areas:
 *                     warn, aim, launch, incoming, flares, lock, cannon, disabled, allout; -fortsite=<1..6> chooses the launcher (3).
 *                     Console: fort.test <state> [site], fort.test off. The player is the target when he flies near, else an unseen one.
 *   -fortpilot=<how>  the computer flies the player's aircraft (FortPilot.h) and logs the fight
 *   -fightpics=<folder> -fightevery=<s> -fightfor=<s>  a picture of the screen every few seconds, then the game ends
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFortCombat : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UFortCombat* Get(const UObject* WorldContext);
	static constexpr float FarM = 8000.f;

	/** Menu "Garnison: verteidigt sich / friedlich", saved in settings.ini [fort] hostile. */
	static void SetHostile(const UObject* WorldContext, bool bOn);
	/** Menu "Werfer wieder aufstellen". */
	static void Rearm(const UObject* WorldContext);

	void Pose(const FString& What, int32 Site);
	/** -fortpilot: sets the controls in place of the player; false = not wanted. */
	bool Fly(ACessnaPawn& Pawn, float Dt);

	FFortFight Fight;

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortCombat, STATGROUP_Tickables); }

private:
	bool bOff = false, bWasNear = false, bSites = false, bWasCrashed = false, bWasFree = false;
	FString PoseName;
	int32 PoseSite = 3, PosePart = -1;
	float PoseTime = 0.f, PoseRounds = 0.f;
	FVector GhostAt = FVector::ZeroVector;
	TSharedPtr<class FFortPilot> Pilot;
	FFortPlayer PilotKeys;
	float LogTime = 0.f;
	FString PicDir;
	float PicEvery = 4.f, PicFor = 120.f, PicTime = 0.f;
	int32 PicN = 0;
	void Pictures(float Dt);
	double Cost = 0.0, WorstCost = 0.0;
	int32 CostN = 0;

	void FindSites();
	FFortPlayer ReadPlayer(const ACessnaPawn& P) const;
	void Write(class UFortState& S, const ACessnaPawn* P, bool bArms);
	void Tell(class UFortState& S, ACessnaPawn* P);
	void PosePlay(float Dt, class UFortState& S, ACessnaPawn* P);
	void Damage(ACessnaPawn* P) const;
	void ReadKeys(FFortPlayer& Q, const ACessnaPawn& P) const;
	void FreeFire(float Dt, class UFortState& S, ACessnaPawn* P);
};

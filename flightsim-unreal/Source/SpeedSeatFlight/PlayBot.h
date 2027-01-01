#pragma once

#include "CoreMinimal.h"
#include "Craft.h"

class ACessnaPawn;
class APlayerController;
struct FFootEvent;

/**
 * A computer player for automatic play tests: presses the real keys and moves the real mouse (APlayerController::InputKey), so that everything
 * between the keyboard and the game is tested as well. It sees what the displays show: the marker of the mission, the height, the enemies.
 *
 *   -playbot=<file>      plays the script, one command per line, and ends the game; "Bot:" lines in the log (Tools/dev/playtest.py reads them)
 *   -playbotout=<folder> for the pictures
 *
 *   mission <key>        starts this mission of the campaign, all are open
 *   play <s>             plays on until the mission is won, at most that long
 *   until <step> <s>     plays on until this step begins
 *   key <Key> [s]        presses a key (Unreal's names), for that long
 *   hold <Key> / release <Key>
 *   mouse <dx> <dy> [s]  turns the view by this many degrees on foot
 *   wait <s>
 *   goto <n> <e> <up> <radius> <s>     in whatever it has; world metres, up above the sea
 *   land <n> <e> <up> <heading> <s>
 *   shot <name>          picture with the displays
 *   every <s>            a picture every so often, 0 = none
 *   craft <key> / reset / cmd <console command> / note <text>
 *   quit
 */
class FPlayBot
{
public:
	static TUniquePtr<FPlayBot> Create();
	~FPlayBot();
	/** Every frame, before the pawn reads its keys. */
	void Tick(ACessnaPawn& P, float Dt);

private:
	TArray<FString> Lines;
	int32 At = -1;
	FString Dir, Cmd;
	TArray<FString> Arg;
	float For = 0.f, Every = 0.f, ShotIn = 0.f, Clock = 0.f, LogIn = 0.f;
	int32 Pics = 0, Dumps = 0, NoWay = 0;
	float PicAt = -9.f, DroveAt = -9.f;
	bool bDone = true;

	ACessnaPawn* Me = nullptr;
	APlayerController* Pc = nullptr;
	float Dt = 0.f;
	TSet<FKey> Down;
	TMap<FKey, float> Taps;                 // released after this many seconds

	void Hold(const FKey& K, bool b);
	void Tap(const FKey& K, float Seconds = 0.08f);
	void AllUp();
	void Turn(float Yaw, float Pitch);      // degrees in this frame, by mouse
	/** Two keys that move a value between -1 and 1: presses them so that it follows Want. */
	void Follow(float Want, float Has, const FKey& Less, const FKey& More, float Slack = 0.08f);

	void Next();
	void Run();
	void Picture(const FString& Name);
	void Say(const FString& S) const;
	FString Where() const;
	void Watch();

	// ---- what it wants
	struct FWant
	{
		FVector To = FVector::ZeroVector;      // NED, m
		float Radius = 10.f, Heading = 0.f;
		bool bNose = false;                    // keeps the nose on it
		bool bLand = false, bHugGround = false;
		float Low = 0.f, Ceiling = 0.f;
	};
	void PlayMission();
	void Go(const FWant& W);
	void Walk(const FWant& W);
	void Drive(const FWant& W);
	void DriveCar(const FWant& W);
	void FlyCessna(const FWant& W);
	void FlyJet(const FWant& W);
	void FlyToy(const FWant& W);
	void FlyHeli(const FWant& W);
	void Land(const FWant& W);
	void Attack();
	void Hunt();
	void Shoot();
	float HighestAhead(float Seconds, float Side = 0.f) const;
	void CessnaKeys(float Bank, float WantVs, float Throttle);
	void JetKeys(float Bank, float Elevator, float Throttle, float Roll);
	void Throttle(float Want);

	// ---- ways on foot and with the small car
	TArray<FVector> Way;
	int32 WayAt = 0;
	FVector WayTo = FVector(1e9), LastPos = FVector::ZeroVector, StuckPos = FVector::ZeroVector;
	float WayAge = 0.f, StuckFor = 0.f, Sidestep = 0.f, SideDir = 1.f;
	int32 Stucks = 0, Plans = 0;
	TArray<FVector> Blocked;
	bool FindWay(const FVector& From, const FVector& To, float Radius, bool bCar);

	// ---- notes
	FString LastPhase;
	float StepTime = 0.f;
	int32 LastHits = 0, LastCrash = 0;
	FVector PrevPos = FVector::ZeroVector;
	float PrevDt = 0.f;
	FRotator PrevView = FRotator::ZeroRotator, PrevTurn = FRotator::ZeroRotator;
	bool bPrev = false;
	ECraft PrevCraft = ECraft::Cessna;
	float UseFor = 0.f, Side = 0.f, Reverse = 0.f, FireWait = 0.f, FlareWait = 0.f, Trig = 0.f;
	bool bRound = false;
	int32 Goal = 0, Turns = 0;
	float AimErrYaw = 0.f, AimErrPitch = 0.f, AimErrIn = 0.f, SeesFor = 0.f;
	int32 WalkSign = 1;
	FDelegateHandle FootEvents;
	TWeakObjectPtr<class UFootState> Foot;
	void OnFoot(const FFootEvent& E);
	int32 Shots = 0, HitsDone = 0, HurtCount = 0, EnemyShots = 0, HurtHidden = 0;
};

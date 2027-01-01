#pragma once

#include "CoreMinimal.h"
#include "Craft.h"

/**
 * The campaign "Omas Stuhl" on Isla Tormenta: missions, goals, dialogue and progress. Nothing here knows the engine, so whole
 * missions are played by the tests in seconds (CampaignTests.cpp, Tools/headless/run_campaign_tests.sh).
 *   CampaignStory.cpp  what happens and what is said; to change a mission only this file is needed
 *   Campaign.cpp       the rules
 * The game gives FCampaign::Tick what the player does (FCampSense) and carries out what it wants (TakeOrders).
 * Positions are north, east, down in metres, as in the flight models.
 */

enum class ECampWho : uint8 { Oma, General, Blitz, Ole, Pauli, Gerda };
const TCHAR* CampWhoName(ECampWho Who);

/** Everything a mission can lead to. The game fills in where it is (FCampMap). */
enum class ECampPlace : uint8
{
	None,
	// Isla Velocidad
	HomeRunway, IceCream, EastCoast,
	// Isla Tormenta
	Island, Runway, Canteen, Workshop, Office, GuardHouse, CampGate, Camp, Pitch, MotorPool, CampRoad, Harbour, PenHouse, SubPen, SubLever, Radar,
	Silo, SiloRoad, SiloButton, BunkerGate, BunkerHall, SecretSeat,
	// moves
	Boss,
	Count
};
const TCHAR* CampPlaceName(ECampPlace P);

struct FCampMap
{
	FVector At[int32(ECampPlace::Count)];
	const FVector& operator[](ECampPlace P) const { return At[int32(P)]; }
	FVector& operator[](ECampPlace P) { return At[int32(P)]; }
	/** The real places of both islands (CampaignPlaces.cpp). */
	static const FCampMap& Islands();
};

enum class ECampGoal : uint8
{
	Talk,         // over when everything has been said
	Height,       // flies at least Amount m above the ground
	Reach,        // within Radius of the place, seen from above; MaxAgl if it has to be low
	Route,        // through all points in their order
	Land,         // stands still on the ground within Radius
	GetOut, GetIn,
	Use,          // holds the use key for Amount s within Radius on foot; a vehicle only has to stand there
	Still,        // does not move for Amount s; moving starts it again
	Photo,        // has the place in the middle of the view for Amount s, nearer than Radius
	Launchers,    // Amount of the six launchers are off
	Soldiers,     // Amount soldiers knocked out since the goal began
	Leave,        // farther than Radius from the place
	Touch,        // nearer than Radius in all three directions, a crash counts too
	Boss
};

/** Who shoots at the player. Keep = as before. */
enum class ECampMood : uint8 { Keep, Friendly, Launchers, Soldiers };

struct FCampLine
{
	ECampWho Who;
	const TCHAR* Text;
	float Seconds() const;      // time to read it
};

/** Where and in what the player goes on; the screen goes dark for a moment. */
struct FCampStart
{
	bool bSet = false;
	ECraft Craft = ECraft::Cessna;
	ECampPlace Place = ECampPlace::None;
	float AheadOf = 0.f;        // m in front of the place, in the direction HeadingDeg leads to it
	float HeadingDeg = 0.f;
	float Altitude = 0.f;       // m above the sea, 0 = on the ground
	bool bOnlyAgain = false;    // only after a failure; who comes here by himself just goes on
	ECampPlace Parked = ECampPlace::None;      // on foot: here stands the Cessna he came with
};

struct FCampPoint
{
	ECampPlace From;            // the point lies at this place ...
	FVector Offset;             // ... plus this (north, east, down)
	float Radius;
};

struct FCampStep
{
	const TCHAR* Key = TEXT("");
	const TCHAR* Title = TEXT("");           // what to do, one short line
	ECampGoal Goal = ECampGoal::Talk;
	ECampPlace Place = ECampPlace::None;
	float Radius = 0.f, Amount = 0.f, MaxAgl = 0.f;
	float Limit = 0.f;                       // s, 0 = as long as it takes
	float Ceiling = 0.f;                     // m above the sea: higher than that the radar sees the player
	ECampMood Mood = ECampMood::Keep;
	bool bFreshLaunchers = false;            // all six work again
	FCampStart Start;                        // set = also a checkpoint
	const TCHAR* FailText = nullptr;         // when the time is over
	TArray<FCampPoint> Points;
	TArray<FCampLine> Say, Done, Hints, Counted;      // Counted: one after each launcher, point, or part of the boss

	FCampStep& To(ECampGoal G, ECampPlace P = ECampPlace::None, float R = 0.f, float N = 0.f) { Goal = G; Place = P; Radius = R; Amount = N; return *this; }
	FCampStep& Begin(ECraft C, ECampPlace P, float Heading = 0.f, float Alt = 0.f, float Ahead = 0.f) { Start.bSet = true; Start.Craft = C; Start.Place = P; Start.HeadingDeg = Heading; Start.Altitude = Alt; Start.AheadOf = Ahead; return *this; }
	FCampStep& Again(ECraft C, ECampPlace P, float Heading = 0.f) { Begin(C, P, Heading); Start.bOnlyAgain = true; return *this; }
	FCampStep& Plane(ECampPlace P) { Start.Parked = P; return *this; }
	FCampStep& Within(float Seconds, const TCHAR* Fail) { Limit = Seconds; FailText = Fail; return *this; }
	FCampStep& Below(float M) { Ceiling = M; return *this; }
	FCampStep& Low(float Agl) { MaxAgl = Agl; return *this; }
	FCampStep& With(ECampMood M) { Mood = M; return *this; }
	FCampStep& Fresh() { bFreshLaunchers = true; return *this; }
	FCampStep& Via(ECampPlace P, double N, double E, double Up, float R) { Points.Add({ P, FVector(N, E, -Up), R }); return *this; }
	FCampStep& Says(ECampWho W, const TCHAR* T) { Say.Add({ W, T }); return *this; }
	FCampStep& Ends(ECampWho W, const TCHAR* T) { Done.Add({ W, T }); return *this; }
	FCampStep& Hint(ECampWho W, const TCHAR* T) { Hints.Add({ W, T }); return *this; }
	FCampStep& Each(ECampWho W, const TCHAR* T) { Counted.Add({ W, T }); return *this; }
};

enum class ECampBonus : uint8 { NoHit, FirstTry, Visit };

struct FCampMission
{
	const TCHAR* Key = TEXT("");             // in the saved progress, never change it
	const TCHAR* Name = TEXT("");
	const TCHAR* Brief = TEXT("");           // two or three sentences before it starts
	ECraft Craft = ECraft::Cessna;           // picture on the card
	float Hour = 12.f;
	float ParTime = 300.f;                   // s, for the second can
	ECampBonus Bonus = ECampBonus::FirstTry;
	const TCHAR* BonusText = TEXT("");
	ECampPlace BonusPlace = ECampPlace::None;
	float BonusRadius = 0.f;
	TArray<FCampStep> Steps;

	FCampStep& Step(const TCHAR* StepKey, const TCHAR* Title) { FCampStep S; S.Key = StepKey; S.Title = Title; return Steps[Steps.Add(S)]; }
};

const TArray<FCampMission>& CampMissions();
/** What is said when something goes wrong, in turn. */
const TArray<FCampLine>& CampDownLines();
const TArray<FCampLine>& CampSeenLines();
/** After the last mission with every can. */
const TCHAR* CampRank(int32 Cans);

/** What the player does, filled in by the game every frame. */
struct FCampSense
{
	ECraft Craft = ECraft::Cessna;
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;      // north, east, down; m, m/s
	FVector View = FVector(1, 0, 0);                                    // where the camera looks
	float Agl = 0.f;
	bool bOnGround = false;
	bool bUse = false;               // the use key is held
	bool bDown = false;              // shot down, crashed or knocked out (not the model plane, which goes on by itself)
	int32 Hits = 0;                  // all hits taken since the game started
	int32 LaunchersOff = 0;
	int32 SoldiersOut = 0;           // all soldiers knocked out since the game started
	bool bGaveUp = false;            // the guard has given up: there is nobody left to knock out
};

/** The finale: the seat of 9.40 m, switched to XXL. It flies on three spindles, throws tins and loses one spindle after the other. */
class FFlyingSeat
{
public:
	static constexpr int32 Spindles = 3;      // front left, front right, back, like the real one
	static constexpr float SpindleHealth = 220.f;      // five missiles or four seconds of cannon (CampaignHunt.h)
	static constexpr float TinSpeed = 240.f, TinRadius = 18.f, TinLife = 9.f, ThrowsWithin = 1800.f;
	static constexpr float Size = 4.f;        // times the 9.40 m: smaller than that nobody found it in front of the sea

	struct FTin { FVector Pos, Vel; float Age; };

	bool bActive = false;
	FVector Centre = FVector::ZeroVector;
	FVector Pos = FVector::ZeroVector, Vel = FVector::ZeroVector;
	float HeadingDeg = 0.f, PitchDeg = 0.f, RollDeg = 0.f;
	float Health[Spindles] = {};
	float Tumble = 0.f;                       // s, right after losing a spindle: does not throw and cannot be hit
	float Warning = 0.f;                      // 0..1, full = it throws now
	TArray<FTin> Tins;

	void Start(const FVector& IslandCentre);
	/** Returns how many tins hit the player in this step. */
	int32 Tick(float Dt, const FVector& Player, const FVector& PlayerVel);
	/** A hit at a point in the world goes to the nearest spindle that still works. True = it broke. */
	bool Hit(const FVector& At, float Damage);
	/** Forward, right, down from the middle of the base, in the seat of 9.40 m: where SM_CampSeat has its nuts (Tools/tormenta/props_campaign.py). */
	static FVector SpindleBody(int32 I) { return I == 2 ? FVector(-3.33, 0, 0.10) : FVector(1.77, I == 0 ? -2.13 : 2.13, -0.09); }
	FVector SpindlePos(int32 I) const;
	/** Pos is the middle of its base; what is aimed at is the middle of the whole seat. */
	FVector Middle() const { return Pos - FVector(0, 0, 4.4 * Size); }
	int32 Left() const;
	bool IsBeaten() const { return bActive && Left() == 0; }

private:
	float Way = 0.f, Time = 0.f, Reload = 0.f, Wild = 0.f;
};

/** What the game has to do now; each is reported once. */
struct FCampOrders
{
	bool bPlace = false;             // put the player at Start
	FCampStart Start;
	bool bMood = false;
	ECampMood Mood = ECampMood::Friendly;
	bool bFreshLaunchers = false;
	bool bHour = false;
	float Hour = 12.f;
	bool bSave = false;              // write SaveText()
	bool bPhoto = false;             // white flash and a click
	bool bChecked = false;           // a goal was reached: sound
	bool bReleased = false;          // the campaign is over or left: the normal game goes on
};

enum class ECampPhase : uint8 { Off, Brief, Playing, Failed, Won };

class FCampaign
{
public:
	// ---- progress ----
	struct FResult { uint8 Cans = 0; float BestTime = 0.f; };      // bits: 1 finished, 2 in time, 4 bonus
	TArray<FResult> Results;
	bool IsOpen(int32 Mission) const;
	int32 CansOf(int32 Mission) const;
	int32 CansAll() const;
	/** The first mission that is not finished, else the last. */
	int32 NextMission() const;
	FString SaveText() const;
	void LoadText(const FString& Text);

	// ---- playing ----
	FCampaign();
	bool Open(int32 Mission);        // shows the briefing
	void Play();                     // from the briefing
	void Retry();                    // after a failure: from the last checkpoint
	void TryAgain();                 // the same while still playing: the reset key
	void Restart();                  // the whole mission again
	void Stop();                     // back to the normal game
	void SkipLine();
	void SkipStep();                 // for tests in the game: as if the goal had been reached
	void Tick(float Dt, const FCampSense& S, const FCampMap& Map);
	FCampOrders TakeOrders();

	// ---- for the displays ----
	ECampPhase Phase = ECampPhase::Off;
	int32 Mission = 0, StepIndex = 0;
	const FCampMission& Current() const { return CampMissions()[Mission]; }
	const FCampStep& Step() const { return Current().Steps[StepIndex]; }
	bool bLine = false;
	FCampLine Line = { ECampWho::Oma, TEXT("") };
	float LineAge = 0.f;
	FString FailText;
	bool bMarker = false;
	FVector Marker = FVector::ZeroVector;
	float MarkerRadius = 0.f;
	int32 Count = 0, CountOf = 0;    // points, launchers, soldiers
	float Hold = 0.f;                // 0..1: use key, photo, keeping still
	float TimeLeft = -1.f;           // s, -1 = no limit
	float Beans = 0.f;               // 0..1: how much of the windscreen they cover in the last fight; the wipers work
	float Seen = 0.f;                // 0..1: how far the radar is from seeing the player
	float Time = 0.f;                // s in this mission
	int32 Tries = 1, HitsTaken = 0;
	bool bBonusLost = false, bBonusFound = false;
	uint8 WonCans = 0;               // of the mission just won, bits as in FResult
	FFlyingSeat Seat;
	/** The player's view of the situation in one line, for logs. */
	FString Describe() const;

	static constexpr float SeenSeconds = 4.f;
	static constexpr float HintSeconds = 40.f;
	static constexpr float BeansPerTin = 0.16f, WipedPerSecond = 0.02f;      // on the windscreen, 1 = nothing to be seen any more

private:
	FCampOrders Orders;
	TArray<FCampLine> Queue;
	int32 QueueAt = 0, QueueKeep = 0;      // lines before QueueKeep belong to the story and are never dropped
	int32 Checkpoint = 0;
	ECampMood CheckpointMood = ECampMood::Friendly, MoodNow = ECampMood::Friendly;
	float StepTime = 0.f, HintTime = 0.f;
	int32 HintNext = 0, DownNext = 0, SeenNext = 0;
	int32 SoldiersBefore = 0, HitsBefore = 0, LastCount = 0;
	bool bSensed = false, bStepNew = false;
	FVector LastPos = FVector::ZeroVector;
	bool bWasOff = false;

	void EnterStep(int32 Index, bool bAgain = false);
	void FinishStep();
	void Fail(const FString& Why, const TArray<FCampLine>& Lines, int32& Next);
	void Win();
	void Add(const TArray<FCampLine>& Lines, bool bKeep);
	void Clear();
	void TickLines(float Dt);
	void Counted(int32 N);
	bool GoalReached(float Dt, const FCampSense& S, const FCampMap& Map, const FVector& From);
	FVector PlacePos(ECampPlace P, const FCampMap& Map) const;
	bool BonusWon() const;
};

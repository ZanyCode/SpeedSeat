#pragma once

#include "FortLifeSim.h"

/**
 * Where one can walk: a grid of one metre over the base, scanned once from the finished level (AFortLife, -fortbake) and stored in
 * Content/Data/fort_walk.bin. Never changes while the game runs, so ways may be searched on another thread.
 */
struct FFlGround
{
	enum : uint8_t { Blocked = 0, Free = 1, Slow = 2 };      // Slow: lanes, the parade square, the pitch: people go round if it is not far
	int X0 = 0, Y0 = 0, Nx = 0, Ny = 0;                      // corner in metres, cells along x and y; middle of cell i = X0 + i + 0.5
	std::vector<uint8_t> Kind;
	std::vector<int16_t> Height;                             // cm

	int Cell(double X, double Y) const
	{
		const int I = int(std::floor(X)) - X0, J = int(std::floor(Y)) - Y0;
		return I < 0 || J < 0 || I >= Nx || J >= Ny ? -1 : I * Ny + J;
	}
	bool CanStand(double X, double Y) const { const int C = Cell(X, Y); return C >= 0 && Kind[C] != Blocked; }
	double HeightAt(double X, double Y) const;
	/** Free the whole way, and not across slow ground unless it starts or ends there. */
	bool Clear(const FFlVec& A, const FFlVec& B) const;
	/** Shortest way, as few corners as possible; empty = there is none. A and B may stand in a blocked cell (a seat, a doorway).
	    bNear: only on the ground around the two, for who cannot wait for a search of the whole island. */
	bool FindWay(const FFlVec& A, const FFlVec& B, std::vector<FFlVec>& Out, bool bNear = false) const;
	int NearestFree(const FFlVec& P, int Reach) const;
	/** A small piece of ground without a way out (behind a stack of crates). */
	bool IsShut(int From) const;
	/** The same from cell S to G inside a window of cells. */
	bool FindWay(const FFlVec& A, const FFlVec& B, int S, int G, int I0, int I1, int J0, int J1, std::vector<FFlVec>& Out) const;
	void MarkSlow(const FFlVec& P, double Radius);
};

/** A place where somebody does something. Kept free for one person. */
struct FFlSpot
{
	FFlVec P;
	float Yaw = 0.f;            // rad
	std::string Clip;
	float Up = 0.f;             // m he stands over the ground, on a box
	float MinS = 20.f, MaxS = 60.f;
	int Owner = -1;
};

struct FFlPerson
{
	enum EState : uint8_t { Inside, Walking, Staying, InRank, Playing };
	std::string Figure, Role;
	int Home = 0;
	struct FDuty { float From, To; int Group; };             // hours of the day; the group of spots, or ~n = rank n, or -1000 = football
	std::vector<FDuty> Duties;

	EState State = Inside;
	FFlVec P;
	float Yaw = 0.f, V = 0.f;
	const char* Clip = "idle";
	float ClipSpeed = 0.f;      // m/s of the feet, 0 for clips on the spot
	int Seed = 0;

	int Duty = -1;              // group it is busy with (as above), -1 = at home
	int Spot = -1;
	float Wait = 0.f;
	std::vector<FFlVec> Way;
	size_t WayAt = 0;
	int Asked = 0;              // number of the way it waits for, 0 = none
	float Pace = 1.4f;
	float Stuck = 0.f, Side = 1.f, SideFor = 0.f, Back = 0.f, Astray = 0.f;
	FFlVec RunTo;                // a runner: his goal, how near he has been to it, s since then
	double RunNear = 0;
	float RunFor = 0.f;
	// what it does for a moment instead: greeting, looking up
	float React = 0.f, ReactYaw = 0.f, Calm = 0.f, Quiet = 0.f;
	const char* ReactClip = "";
	int Tries = 0;              // how often it got stuck on this way
	int Slot = 0;               // in a rank or a team
	int Check = -1, Phase = 0;  // guard at a barrier: the vehicle he looks after; 0 sees it come, 1 walks to its window, 2 papers, 3 back, 4 waves it through
	float CheckFor = 0.f;
	int Heed = -1;              // guard: the vehicle that passes behind or beside him and that he turns to
	// alarm
	uint64_t NoDoor = 0;        // bit n: he has found no way to house n, or a very long one
	int Door = 0;               // the house he is in or runs to; at other times his own
	int Post = -1;              // crew of that launcher (index in Sites)
	int Party = -1;             // his place when they line up and wave, in the group "aufgeben"
	enum EFright : uint8_t { None, Startled, WrongWay, ToCover };
	EFright Fright = None;
	float FrightIn = 0.f;       // s until he runs
	float Sprint = 4.2f;
};

/** People that keep their places relative to each other: a patrol of two, the squad. */
struct FFlRank
{
	std::string Name;
	const char* Clip = "walk";
	float Speed = 1.35f, Apart = 1.1f, Wide = 0.5f;
	int Files = 2;
	std::vector<FFlVec> Corners;          // of the round, as given
	std::vector<FFlVec> Line;             // every 0.5 m, closed
	std::vector<int> Members;
	double S = 0.0;
	bool bGoing = false;
	float Waits = 0.f, NextShout = 6.f;
};

/** What the garrison is up to; from UFortState::Alert, but only while the player is in the air. */
enum class EFlMood : uint8_t { Routine, Alarm, GivenUp };

class FFlCrowd
{
public:
	/** The launchers of the plan; the actor writes the two flags before every step. */
	struct FSite { FFlVec P; bool bAlive = true, bUnderFire = false; };
	std::vector<FSite> Sites;
	EFlMood Mood = EFlMood::Routine;
	float MoodAge = 0.f, PartyLeft = 0.f;
	std::vector<std::pair<FFlVec, float>> Dropped;      // crates that the porters let go at the alarm: place, heading
	FFlVec Plane;                         // where the aircraft is, to look and to wave at
	/** Alarm: everybody drops what he does and runs to the next door, crews to their launchers. Routine: all come out again.
	 *  GivenUp: with bParty they line up and wave for a while, then routine for good. */
	void SetMood(EFlMood New, bool bParty);
	FFlGround Ground;
	std::vector<FFlPerson> People;
	std::vector<std::vector<FFlSpot>> Groups;
	std::vector<std::string> GroupNames, HomeNames;
	std::vector<FFlSpot> Homes;           // doors; Yaw = out of the house
	std::vector<FFlRank> Ranks;
	std::vector<FFlEvent> Events;         // whistle, cheer, march, kick
	/** Somebody has something to say to the player: number of the person, or -1. The actor sets it back. */
	int Speaker = -1;
	/** How often somebody could not get where he wanted (tests). */
	int GaveUp = 0;

	struct FPitch { FFlVec C; float Yaw = 0.f, Half = 30.f, Wide = 20.f; bool bThere = false; } Pitch;
	/** Fork, cards and clipboard belong to some figures only. */
	static bool CanDo(const std::string& Figure, const std::string& Clip);
	FFlVec PitchPoint(double Along, double Across) const;
	FFlVec Ball, BallV;
	bool bBall = false, bBallLeft = false;      // left lying at the alarm
	int Goals[2] = { 0, 0 };

	bool Read(const std::string& Kind, const std::vector<std::string>& W);
	/** Lines beside the roads on which something drives too (the tour of the follow-me car). */
	std::vector<FFlVec> AlsoLanes;
	/** After reading and after the ground is there. */
	void Start(const FFlTraffic& T, uint32_t Seed);
	/** Everybody at once to where he belongs at this hour (start, coming back after a while, another time of day in the menu). */
	void Settle(float Hour);
	void Step(float Dt, float Hour, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles);
	/** An aircraft passes low over the base: heads up, arms up. */
	void LowPass(const FFlVec& P, float Reach);
	/** What the guards at the barriers tell the traffic; call it before every step of the traffic. */
	void AtTheGates(FFlTraffic& T);
	/** What drivers have to look out for. */
	void PeopleOnRoads(std::vector<FFlObstacle>& Out) const;
	bool Outside(const FFlPerson& Q) const { return Q.State != FFlPerson::Inside; }

	// ---- ways: Step only asks for them; search with Ground.FindWay on any thread and hand the result in
	struct FWish { int Id, Who; FFlVec A, B; };
	std::vector<FWish> Wishes;
	void Deliver(const FWish& W, std::vector<FFlVec>&& Way);

private:
	FFlRandom Rng;
	int NextId = 1;
	std::vector<uint8_t> NearLane;        // per cell of the ground
	float Hour = 12.f;
	int DutyNow(const FFlPerson& Q) const;
	int PartyGroup = -1;
	std::vector<int> AtLauncher, AtPost;      // groups per launcher
	float NextShout = 0.f;
	int Shouts = 0;
	void Cover(int Who);
	bool Frightened(int Who, float Dt);
	float SpeedOf(const FFlPerson& Q) const;
	void Decide(int Who);
	bool TakeSpot(int Who, int Group);
	void DropSpot(int Who);
	void WalkTo(int Who, const FFlVec& To);
	void Move(int Who, float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles, const FFlVec& Target, float Speed, bool bStopThere);
	bool Taken(const FFlVec& P, int Who, float R, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles) const;
	void StepRank(FFlRank& R, float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles);
	void StepFootball(float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles);
	std::vector<int> GateOf;              // per group: the barrier it guards, or -1
	std::vector<int> Cleared;             // barriers that may open
	bool Gate(int Who, float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles);
	bool Heeds(int Who, float Dt, const FFlTraffic& T);
	void Greet(int Who, const std::vector<FFlObstacle>& Obstacles);
	FFlVec SlotOf(const FFlRank& R, int Slot, float& Yaw) const;
};

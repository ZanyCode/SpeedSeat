#pragma once

#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

/**
 * The life on Isla Tormenta without anything of Unreal in it: who drives and walks where. AFortLife shows it, the desk test
 * (Tools/fort_desk/run.py) and SpeedSeat.Fort.* run it alone for 20 minutes in a second.
 *
 * Everything is in metres, local to the centre of the island: x = north, y = east, z = up. Input is Content/Data/fort_life.txt, written
 * by Tools/make_fort_life.py, one thing per line:
 *   seg <id> <lane|cross|bay> <name> <n> x y z v ...   a one-way line, a point every metre, v = how fast it may be driven there (m/s)
 *   next <id> <ids>                                    where one can go from its end
 *   zone <seg> <from> <to> <zone>                      this stretch touches other lanes: one way through the zone at a time
 *   stop <name> <seg> <at> <all|car|lorry|fuel> <cover 0|1> <s min> <s max>
 *   barrier <name> <seg> <at>
 *   light <name> <seg> <at>                            stop line that is red while somebody lands or takes off
 *   everything about people: FFlCrowd
 */

/** Small random generator, the same everywhere. */
struct FFlRandom
{
	uint32_t S = 4711;
	float Frand() { S = S * 196314165u + 907633515u; return float(S >> 8) / 16777216.f; }
	float Range(float A, float B) { return A + (B - A) * Frand(); }
	int Int(int N) { const int I = int(Frand() * N); return I < N ? I : N - 1; }      // 0..N-1
};

struct FFlVec
{
	double X = 0, Y = 0, Z = 0;
	FFlVec() = default;
	FFlVec(double InX, double InY, double InZ = 0) : X(InX), Y(InY), Z(InZ) {}
	FFlVec operator+(const FFlVec& B) const { return { X + B.X, Y + B.Y, Z + B.Z }; }
	FFlVec operator-(const FFlVec& B) const { return { X - B.X, Y - B.Y, Z - B.Z }; }
	FFlVec operator*(double K) const { return { X * K, Y * K, Z * K }; }
	double Size2D() const { return std::sqrt(X * X + Y * Y); }
	static double Dist2D(const FFlVec& A, const FFlVec& B) { return (A - B).Size2D(); }
};

/** Something the vehicles and people do not run into: the player, his vehicle. */
struct FFlObstacle
{
	FFlVec P;
	float R = 0.4f;
	bool bPlayer = false;       // hoot at him
};

/** A sound or another moment that the actor passes on. */
struct FFlEvent
{
	const char* What;           // horn, barrier, door, whistle, cheer, march
	FFlVec P;
};

// ---------------------------------------------------------------- vehicles

enum class EFlVehicle : uint8_t { Tarp, Open, Fuel, Car };

struct FFlShape { float Front, Rear, Base, Half, Track; };      // m: front axle to the bumper, rear axle to the tail, between the axles, half the width

struct FFlVehicle
{
	EFlVehicle Kind = EFlVehicle::Tarp;
	FFlShape Shape{ 1.0f, 2.1f, 3.9f, 1.25f, 2.0f };
	float V = 0.f, A = 0.f;             // m/s, m/s2
	bool bMoving = false;               // on the way to a stop; false = stands there
	float Wait = 0.f;                   // s until it leaves
	int Stop = -1;                      // where it stands or goes to
	double Way = 0.0, LeftAt = 0.0;     // m driven, for the wheels; when it last set off
	float SteerDeg = 0.f;               // right is positive
	float Blocked = 0.f;                // s it has stood on its way
	const char* Why = "";               // what it waits for
	bool bByPlayer = false;
	FFlVec FrontAxle, RearAxle;         // on the ground

	FFlVec Middle() const { return (FrontAxle + RearAxle) * 0.5; }
	double Yaw() const { return std::atan2(FrontAxle.Y - RearAxle.Y, FrontAxle.X - RearAxle.X); }
	float Length() const { return Shape.Front + Shape.Base + Shape.Rear; }
	bool IsLorry() const { return Kind != EFlVehicle::Car; }

	// where it is on its way; distances count on from trip to trip
	std::vector<int> Route;
	double Base = 0.0;                  // distance at which Route[0] begins
	double S = 0.0;                     // the front bumper
	double End = 0.0;                   // where the bumper has to stop
	struct FHeld { int Zone; int In, Out; double From, To; };
	std::vector<FHeld> Held;
	float HornIn = 0.f, BarrierWait = 0.f;
	bool bCheck = false;                // a guard is on his way to its window or looks at the papers
	bool bCamp = false;                 // stays inside the camp
	int Convoy = -1;                    // place in the convoy between the yard and the quay
	int Follow = -1, Trip = 0, Seen = 0;      // drives behind that vehicle wherever it goes; trips so far; the trip of the other that it has joined
	float Idle = 0.f;                   // s it has waited for the one that belongs to it
};

struct FFlSeg
{
	struct FPoint { float X, Y, Z, V; };
	struct FZone { int From, To, Id; };
	std::string Name, Kind;
	std::vector<FPoint> P;
	std::vector<int> Next;
	std::vector<FZone> Zones;
	std::vector<std::pair<int, int>> Barriers;       // at, barrier
	int Stop = -1;
	double Length() const { return double(P.size() - 1); }
	float Seconds = 0.f;
};

struct FFlStop
{
	std::string Name, Who;
	int Seg = 0;
	float At = 0.f, MinS = 30.f, MaxS = 60.f;
	bool bCover = false, bRunway = false;
	bool bExposed = false;      // beside a launcher: nobody stays there during an alarm
	int Convoy = -1, Side = 0;  // kept for that vehicle of the convoy; 0 = yard, 1 = quay
	float Pull = 0.f;           // how much more often than others it is chosen
	int Owner = -1;             // the vehicle that stands there or is on its way
};

struct FFlBarrier
{
	std::string Name;
	FFlVec P;
	float Open = 0.f;           // 0..1
	float Hold = 0.f;           // s it stays open
	bool bWanted = false;
	bool bLight = false;        // no arm: open while nobody uses the runway
};

class FFlTraffic
{
public:
	bool Read(const std::string& Kind, const std::vector<std::string>& W);
	/** After reading: puts the vehicles on their first places. */
	void Start(int Lorries, int Cars, uint32_t Seed);
	void Step(float Dt, const std::vector<FFlObstacle>& Obstacles);
	int ConvoySide = 0;         // where the convoy is or goes to
	bool bConvoy = false;
	/** false: an aircraft lands, takes off or taxies; whoever is on the runway leaves it, nobody crosses its ends. */
	bool bRunwayFree = true;
	/** Alarm: whoever is under way drives to the next free place and stays there; nobody sets off, nobody stays beside a launcher. */
	void SetAlarm(bool bOn);
	bool bAlarm = false;
	float AlarmAge = 0.f;
	std::vector<FFlVec> Launchers;
	void Expose(const FFlVec& Launcher);
	/** 1 by day; at night they stay longer and drive less. */
	float Busy = 1.f;

	std::vector<FFlSeg> Segs;
	std::vector<FFlStop> Stops;
	std::vector<FFlBarrier> Barriers;
	std::vector<FFlVehicle> Vehicles;
	std::vector<FFlEvent> Events;        // the actor empties it

	/** Corners of a vehicle seen from above, for the tests and for the people. Grow: m to all sides. */
	static void Corners(const FFlVehicle& V, float Grow, FFlVec Out[4]);
	static bool Overlap(const FFlVehicle& A, const FFlVehicle& B, float Grow);
	/** Is somebody on the runway? */
	bool RunwayBusy() const;
	/** Will this point be driven over within the next seconds? For people who want to cross. */
	bool Coming(const FFlVec& P, float Radius, float Seconds) const;

private:
	FFlRandom Rng;
	struct FOn { double A, B; int Who; };
	std::vector<std::vector<FOn>> Occupied;          // per stretch, this step
	std::vector<std::vector<int>> Holders;           // per zone
	FFlSeg::FPoint At(const FFlVehicle& V, double S) const;
	int IndexAt(const FFlVehicle& V, double S, double* SegStart = nullptr) const;
	void Place(FFlVehicle& V) const;
	void Occupy();
	bool Path(int From, int To, std::vector<int>& Out, float& Seconds) const;
	bool Suits(const FFlStop& S, const FFlVehicle& V) const;
	void GoTo(int Who, int Stop, size_t KeepSegs, const std::vector<int>& Way);
	bool Depart(int Who);
	bool LeaveRunway(int Who);
	double ZoneLimit(int Who, double Look);
	void Drive(int Who, float Dt, const std::vector<FFlObstacle>& Obstacles);
};

// ---------------------------------------------------------------- the follow-me car

/**
 * Leads an aircraft that has landed from the runway to its stand: drives out to meet it, turns round in front of it, keeps ahead of it as
 * fast as it taxis, waits when it waits, and drives home when it stands there, takes off again or goes its own way.
 *   guide home <x> <y> <yaw> stand <x> <y> runway <x1> <y1> <x2> <y2> tour <n> <x> <y> ... exit <x> <y> ...      (exit: from the runway to the stand)
 *
 * When nobody lands it shows a lorry the way round the apron: along the closed line `tour`, at whose first point the lorry is parked.
 */
class FFlGuide
{
public:
	enum EState : uint8_t { Home, Meet, Lead, Return, Tour };
	EState State = Home;
	FFlVec P;                       // middle between the axles, on the ground (z is up to the actor)
	double Yaw = 0.0, Way = 0.0;
	float V = 0.f, SteerDeg = 0.f;
	bool bThere = false;            // is there one at all?
	bool bArrived = false;          // the aircraft has just reached its stand; whoever reads it sets it back
	bool bMet = false;              // it has just taken over
	FFlVec Stand;

	bool Read(const std::vector<std::string>& W);
	/** Aircraft: middle, heading (rad), speed over ground; bTaxi = on the ground near the airfield and not taking off.
	 *  Road = whom not to run into; bMayTour = nobody lands or takes off. */
	void Step(float Dt, bool bTaxi, const FFlVec& Aircraft, double Heading, float Speed, const std::vector<FFlObstacle>* Road = nullptr, bool bMayTour = false);
	/** The lorry behind it, driven like the others; without a route. */
	FFlVehicle Guest;
	bool bGuest = false;
	std::vector<FFlVec> Loop;       // the tour, a point every metre, closed
	int Tours = 0;
	/** What others have to keep away from: itself and the lorry. */
	void Bodies(std::vector<FFlObstacle>& Out) const;
	void Settle(const std::vector<FFlObstacle>& Road);      // after a jump in time: under way with its lorry already
	/** The plan knows no heights: takes them from the ground, once, after it is loaded. */
	template<class FGround> void OnGround(const FGround& G)
	{
		for (FFlVec& L : Loop) L.Z = G.HeightAt(L.X, L.Y);
		HomeP.Z = P.Z = G.HeightAt(P.X, P.Y);
		if (bGuest) StepGuest(0.f, {});
	}
	std::vector<FFlVec> Ways() const;                      // where it drives on its tour, with the way from and to its own place
	bool Active() const { return State == Meet || State == Lead; }
	bool OnRunway(const FFlVec& Q, double Margin) const;

private:
	FFlVec HomeP, RunA, RunB;
	double HomeYaw = 0.0;
	std::vector<FFlVec> Exit;
	std::vector<FFlVec> Line;       // the way of the aircraft, a point every metre
	float Age = 0.f, Alone = 0.f, TourIn = 12.f;
	bool bServed = false;
	double AimS = 0.0, GuestS = 0.0;       // m along the tour: the point it steers to, the bumper of the lorry
	FFlVec OnLoop(double S) const;
	void StepGuest(float Dt, const std::vector<FFlObstacle>& Road);
	bool Clear(const std::vector<FFlObstacle>& Road, double Reach) const;
	void Plan(const FFlVec& From);
	void Steer(float Dt, const FFlVec& To, float Want);
	int Nearest(const FFlVec& Q) const;
};

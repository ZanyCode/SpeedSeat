// The vehicles of Isla Tormenta (FortLifeSim.h). Nobody can block anybody for good:
// a vehicle only leaves for a place that is free and reserves it, so nobody ever waits on the road for a place;
// where lanes touch ("zones") only one way through is in use at a time, and nobody enters one without room behind it.
#include "FortLifeSim.h"

#include <algorithm>
#include <cstdlib>
#include <functional>
#include <queue>

namespace
{
	constexpr double Brake = 1.6, Gap = 3.0, StopLine = 1.5;
	double Cap(double Metres) { return std::sqrt(2.0 * Brake * std::max(Metres, 0.0)); }      // how fast one may be that far before a stop
	float Num(const std::string& T) { return float(std::atof(T.c_str())); }
}

bool FFlTraffic::Read(const std::string& Kind, const std::vector<std::string>& W)
{
	if (Kind == "seg" && W.size() > 4)
	{
		FFlSeg S;
		S.Kind = W[1];
		S.Name = W[2];
		const int N = std::atoi(W[3].c_str());
		if (std::atoi(W[0].c_str()) != int(Segs.size()) || N < 2 || W.size() < size_t(4 + 4 * N)) return false;
		for (int i = 0; i < N; ++i)
		{
			const size_t k = 4 + 4 * i;
			S.P.push_back({ Num(W[k]), Num(W[k + 1]), Num(W[k + 2]), std::max(Num(W[k + 3]), 1.5f) });
			S.Seconds += 1.f / S.P.back().V;
		}
		Segs.push_back(S);
		return true;
	}
	const int Id = W.empty() ? -1 : std::atoi(W[0].c_str());
	if (Kind == "next" && Id >= 0 && Id < int(Segs.size()))
	{
		for (size_t i = 1; i < W.size(); ++i) Segs[Id].Next.push_back(std::atoi(W[i].c_str()));
		return true;
	}
	if (Kind == "zone" && W.size() >= 4 && Id >= 0 && Id < int(Segs.size()))
	{
		const int Z = std::atoi(W[3].c_str());
		if (Z >= int(Holders.size())) Holders.resize(Z + 1);
		Segs[Id].Zones.push_back({ std::atoi(W[1].c_str()), std::atoi(W[2].c_str()), Z });
		return true;
	}
	if (Kind == "stop" && W.size() >= 7)
	{
		FFlStop S;
		S.Name = W[0];
		S.Seg = std::atoi(W[1].c_str());
		S.At = Num(W[2]);
		S.Who = W[3];
		S.bCover = W[4] == "1";
		S.MinS = Num(W[5]);
		S.MaxS = Num(W[6]);
		S.bRunway = S.Name == "piste";
		if (S.Name.compare(0, 4, "stab") == 0) S.Pull = 60.f;      // inside the camp: the cars bring post, meals and officers
		if (S.Seg < 0 || S.Seg >= int(Segs.size())) return false;
		Segs[S.Seg].Stop = int(Stops.size());
		Stops.push_back(S);
		return true;
	}
	if ((Kind == "barrier" || Kind == "light") && W.size() >= 3)
	{
		const int Seg = std::atoi(W[1].c_str()), A = std::atoi(W[2].c_str());
		if (Seg < 0 || Seg >= int(Segs.size()) || A < 0 || A >= int(Segs[Seg].P.size())) return false;
		int B = 0;
		while (B < int(Barriers.size()) && Barriers[B].Name != W[0]) ++B;
		const FFlVec P(Segs[Seg].P[A].X, Segs[Seg].P[A].Y, Segs[Seg].P[A].Z);
		if (B == int(Barriers.size())) { FFlBarrier N; N.Name = W[0]; N.P = P; N.bLight = Kind == "light"; Barriers.push_back(N); }
		else Barriers[B].P = (Barriers[B].P + P) * 0.5;      // both lanes: the middle of the road
		Segs[Seg].Barriers.push_back({ A, B });
		return true;
	}
	return false;
}

bool FFlTraffic::Suits(const FFlStop& S, const FFlVehicle& V) const
{
	if (S.bRunway && !bRunwayFree) return false;
	if (V.bCamp && S.Pull <= 0.f) return false;
	if (S.Convoy != V.Convoy || S.Convoy >= 0 && S.Side != ConvoySide) return false;
	if (S.Who == "all") return true;
	if (S.Who == "car") return V.Kind == EFlVehicle::Car;
	if (S.Who == "lorry") return V.Kind == EFlVehicle::Tarp || V.Kind == EFlVehicle::Open;
	return V.Kind == EFlVehicle::Fuel;
}

void FFlTraffic::Start(int Lorries, int Cars, uint32_t Seed)
{
	Rng.S = Seed;
	Vehicles.clear();
	for (auto& H : Holders) H.clear();
	for (auto& S : Stops) S.Owner = -1;
	// a car and two lorries shuttle between the yard and the quay, one behind the other
	static const char* const Kept[2][3] = { { "hof_1", "hof_2", "hof_3" }, { "mole", "kai_kran", "kai_nord" } };
	int Found = 0;
	for (int Side = 0; Side < 2; ++Side)
		for (int k = 0; k < 3; ++k)      // nobody has to pass anybody: the car stands in the turning loop and leaves first
			for (FFlStop& S : Stops) if (S.Name == Kept[Side][k]) { S.Convoy = k; S.Side = Side; ++Found; }
	bConvoy = Found == 6 && Lorries >= 5 && Cars >= 1;
	if (!bConvoy) for (FFlStop& S : Stops) S.Convoy = -1;
	ConvoySide = 0;
	int InConvoy = 1;
	for (int i = 0; i < Lorries + Cars; ++i)
	{
		FFlVehicle V;
		if (i >= Lorries) { V.Kind = EFlVehicle::Car; V.Shape = { 0.7f, 0.75f, 2.4f, 0.95f, 1.4f }; }
		else V.Kind = i % 5 == 1 ? EFlVehicle::Fuel : i % 2 ? EFlVehicle::Open : EFlVehicle::Tarp;
		if (bConvoy && i == Lorries) V.Convoy = 0;
		else if (bConvoy && V.IsLorry() && V.Kind != EFlVehicle::Fuel && InConvoy < 3) V.Convoy = InConvoy++;
		// two pairs that always drive one behind the other: a car with a lorry, two lorries
		if (Lorries >= 8 && Cars >= 4) V.Follow = i == Lorries + 1 ? 5 : i == 8 ? 7 : -1;
		V.bCamp = i >= Lorries + Cars - 2 && Cars > 3 && std::any_of(Stops.begin(), Stops.end(), [](const FFlStop& P) { return P.Pull > 0.f; });
		int S = -1;
		for (int Try = 0; Try < 400 && S < 0; ++Try)
		{
			const int K = Rng.Int(int(Stops.size()));
			if (Stops[K].Owner < 0 && !Stops[K].bRunway && (Stops[K].Pull > 0.f) == V.bCamp && Suits(Stops[K], V)) S = K;
		}
		if (S < 0) break;
		Stops[S].Owner = i;
		V.Stop = S;
		V.Route = { Stops[S].Seg };
		V.S = V.End = std::min(double(Stops[S].At) + V.Length() * 0.5, Segs[Stops[S].Seg].Length());
		V.Wait = Rng.Range(1.f, 60.f);
		Place(V);
		Vehicles.push_back(V);
	}
}

int FFlTraffic::IndexAt(const FFlVehicle& V, double S, double* SegStart) const
{
	double B = V.Base;
	for (int i = 0; i < int(V.Route.size()); ++i)
	{
		const double L = Segs[V.Route[i]].Length();
		if (S <= B + L || i + 1 == int(V.Route.size()))
		{
			if (SegStart) *SegStart = B;
			return i;
		}
		B += L;
	}
	return 0;
}

FFlSeg::FPoint FFlTraffic::At(const FFlVehicle& V, double S) const
{
	double B = V.Base;
	const FFlSeg& G = Segs[V.Route[IndexAt(V, S, &B)]];
	const double U = std::min(std::max(S - B, 0.0), G.Length());
	const int I = std::min(int(U), int(G.P.size()) - 2);
	const float F = float(U - I);
	const FFlSeg::FPoint &P = G.P[I], &Q = G.P[I + 1];
	return { P.X + (Q.X - P.X) * F, P.Y + (Q.Y - P.Y) * F, P.Z + (Q.Z - P.Z) * F, P.V + (Q.V - P.V) * F };
}

void FFlTraffic::Place(FFlVehicle& V) const
{
	const double F = V.S - V.Shape.Front, R = F - V.Shape.Base;
	const FFlSeg::FPoint A = At(V, F), B = At(V, R);
	V.FrontAxle = { A.X, A.Y, A.Z };
	V.RearAxle = { B.X, B.Y, B.Z };
	// the front wheels point along the lane there
	const FFlSeg::FPoint C = At(V, F + 0.8), D = At(V, F - 0.8);
	double Steer = std::atan2(C.Y - D.Y, C.X - D.X) - V.Yaw();
	while (Steer > 3.14159265) Steer -= 6.2831853;
	while (Steer < -3.14159265) Steer += 6.2831853;
	V.SteerDeg = float(std::min(std::max(Steer * 57.29578, -35.0), 35.0));
}

void FFlTraffic::Occupy()
{
	Occupied.resize(Segs.size());
	for (auto& O : Occupied) O.clear();
	for (int i = 0; i < int(Vehicles.size()); ++i)
	{
		const FFlVehicle& V = Vehicles[i];
		double B = V.Base;
		for (int G : V.Route)
		{
			const double L = Segs[G].Length(), A = std::max(V.S - V.Length() - B, 0.0), E = std::min(V.S - B, L);
			if (E >= A && V.S >= B) Occupied[G].push_back({ A, E, i });
			B += L;
			if (B > V.S) break;
		}
	}
}

bool FFlTraffic::Path(int From, int To, std::vector<int>& Out, float& Seconds) const
{
	// shortest time from the end of From to the start of To
	std::vector<float> D(Segs.size(), 1e9f);
	std::vector<int> Prev(Segs.size(), -1);
	std::priority_queue<std::pair<float, int>, std::vector<std::pair<float, int>>, std::greater<>> Q;
	for (int N : Segs[From].Next) { D[N] = 0.f; Q.push({ 0.f, N }); }
	while (!Q.empty())
	{
		const auto [T, G] = Q.top();
		Q.pop();
		if (T > D[G]) continue;
		if (G == To) break;
		if (Segs[G].Kind == "bay" && Segs[G].Stop >= 0)      // no way through somebody's place; round an empty turning loop there is
			if (Segs[G].Name.rfind("schleife", 0) != 0 || Stops[Segs[G].Stop].Owner >= 0) continue;
		for (int N : Segs[G].Next)
		{
			const float U = T + Segs[G].Seconds;
			if (U < D[N]) { D[N] = U; Prev[N] = G; Q.push({ U, N }); }
		}
	}
	if (D[To] > 1e8f) return false;
	Seconds = D[To];
	Out.clear();
	for (int G = To; G >= 0; G = Prev[G]) Out.push_back(G);
	std::reverse(Out.begin(), Out.end());
	return true;
}

void FFlTraffic::GoTo(int Who, int Stop, size_t KeepSegs, const std::vector<int>& Way)
{
	FFlVehicle& V = Vehicles[Who];
	V.Route.resize(KeepSegs);
	V.Route.insert(V.Route.end(), Way.begin(), Way.end());
	double B = V.Base;
	for (size_t i = 0; i + 1 < V.Route.size(); ++i) B += Segs[V.Route[i]].Length();
	V.End = std::min(B + Stops[Stop].At + V.Length() * 0.5, B + Segs[V.Route.back()].Length());
	V.Stop = Stop;
	Stops[Stop].Owner = Who;
	V.bMoving = true;
	V.Blocked = 0.f;
}

bool FFlTraffic::Depart(int Who)
{
	FFlVehicle& V = Vehicles[Who];
	if (V.Stop < 0)      // pulled over: forget the rest of the old way
	{
		double Fixed = V.S + 2.0;
		for (const auto& H : V.Held) Fixed = std::max(Fixed, H.To + 0.5);
		V.Route.resize(IndexAt(V, Fixed) + 1);
	}
	const int Here = V.Route.back();
	std::vector<int> Best, Way;
	int To = -1;
	float BestScore = 1e9f;
	// inside the camp one visitor at a time, otherwise the car that belongs there finds no free place
	bool bVisited = false;
	for (const FFlStop& S : Stops) bVisited |= S.Pull > 0.f && S.Owner >= 0 && S.Owner != Who && !Vehicles[S.Owner].bCamp;
	for (int k = 0; k < int(Stops.size()); ++k)
	{
		if (Stops[k].Owner >= 0 || !Suits(Stops[k], V) || k == V.Stop) continue;
		if (Stops[k].Pull > 0.f && bVisited && !V.bCamp) continue;
		float T;
		if (!Path(Here, Stops[k].Seg, Way, T)) continue;
		// not always the nearest one: the far ends of the island get visitors too. The crane and the apron want lorries.
		float Score = Rng.Range(0.f, 100.f) + T * 0.12f;
		if (V.Follow >= 0)      // as near as possible to where the other one goes
		{
			const FFlSeg::FPoint &A = Segs[Stops[k].Seg].P[0], &B = Segs[Stops[Vehicles[V.Follow].Stop].Seg].P[0];
			Score = float(FFlVec::Dist2D({ A.X, A.Y }, { B.X, B.Y }));
			if (Score < BestScore) { BestScore = Score; To = k; Best = Way; }
			continue;
		}
		if (Stops[k].Name == "werkhof") Score -= 30.f;      // right through the yard, where one sees it
		if (Stops[k].Who != "all") Score -= 25.f;
		Score -= Stops[k].Pull;
		const FFlSeg::FPoint& Q = Segs[Stops[k].Seg].P[0];
		if (FFlVec::Dist2D({ Q.X, Q.Y }, { -470.0, 200.0 }) < 520.0) Score -= 38.f;      // between camp, yard, quay and apron there is always something to fetch
		if (Score < BestScore) { BestScore = Score; To = k; Best = Way; }
	}
	if (To < 0) return false;
	++V.Trip;
	GoTo(Who, To, V.Route.size(), Best);      // the old place stays reserved until its tail is out, see Drive
	return true;
}

void FFlTraffic::SetAlarm(bool bOn)
{
	if (bOn == bAlarm) return;
	bAlarm = bOn;
	AlarmAge = 0.f;
	for (int i = 0; i < int(Vehicles.size()); ++i)
	{
		FFlVehicle& V = Vehicles[i];
		if (!bOn) { if (!V.bMoving) V.Wait = Rng.Range(6.f, 45.f); }
		else if (V.bMoving && V.Convoy < 0 && V.Stop >= 0 && (Stops[V.Stop].bExposed || V.End - V.S > 60.0)) LeaveRunway(i);      // those of the convoy have places of their own
	}
}

void FFlTraffic::Expose(const FFlVec& L)
{
	Launchers.push_back(L);
	for (FFlStop& S : Stops)
		for (const auto& P : Segs[S.Seg].P) S.bExposed |= std::hypot(P.X - L.X, P.Y - L.Y) < 55.0;
}

/** An aircraft wants to land, or there is an alarm: on to the nearest free place. */
bool FFlTraffic::LeaveRunway(int Who)
{
	FFlVehicle& V = Vehicles[Who];
	double Fixed = V.S + V.V * V.V / (2.0 * Brake) + 2.0;
	for (const auto& H : V.Held) Fixed = std::max(Fixed, H.To + 0.5);
	const int I = IndexAt(V, Fixed), G = V.Route[I], Old = V.Stop;
	std::vector<int> Way, Best;
	int To = -1;
	float BestT = 1e9f, T;
	for (int k = 0; k < int(Stops.size()); ++k)
		if (Stops[k].Owner < 0 && !Stops[k].bRunway && !(bAlarm && Stops[k].bExposed) && Suits(Stops[k], V) && Path(G, Stops[k].Seg, Way, T) && T < BestT) { BestT = T; To = k; Best = Way; }
	if (To < 0) return false;
	bool bOnIt = false;      // then the runway stays taken until the tail is off it
	for (int k = 0; k <= I; ++k) bOnIt |= Segs[V.Route[k]].Stop == Old;
	if (!bOnIt) Stops[Old].Owner = -1;
	GoTo(Who, To, size_t(I) + 1, Best);
	return true;
}

/** How far ahead (from the bumper) the next zone begins that is not free; Look if none is that near. Takes the free ones that are due. */
double FFlTraffic::ZoneLimit(int Who, double Look)
{
	FFlVehicle& V = Vehicles[Who];
	struct FIval { int Zone, In, Out; double From, To; };
	FIval Ahead[24];
	int N = 0;
	double B = V.Base;
	const double Far = V.S + Look + 60.0;
	for (int G : V.Route)
	{
		for (const auto& Z : Segs[G].Zones)
		{
			const double F = B + Z.From, T = B + Z.To;
			if (T < V.S - V.Length() || F > Far) continue;
			if (N && Ahead[N - 1].Zone == Z.Id && F - Ahead[N - 1].To < 14.0) { Ahead[N - 1].To = T; Ahead[N - 1].Out = G; }
			else if (N < 24) Ahead[N++] = { Z.Id, G, G, F, T };
		}
		B += Segs[G].Length();
		if (B > Far) break;
	}
	auto Has = [&](const FIval& I) { for (const auto& H : V.Held) if (H.Zone == I.Zone && H.To >= I.From - 0.5) return true; return false; };
	for (int i = 0; i < N; ++i)
	{
		if (Ahead[i].From > V.S + Look) break;
		if (Has(Ahead[i])) continue;
		if (Ahead[i].From > V.End) break;
		// this one, and those behind it without room for me in between
		int Last = i;
		while (Last + 1 < N && Ahead[Last + 1].From - Ahead[Last].To < V.Length() + 3.0 && Ahead[Last + 1].From < V.End) ++Last;
		bool bFree = true;
		for (int k = i; k <= Last && bFree; ++k)
			for (int O : Holders[Ahead[k].Zone])
			{
				if (O == Who) continue;
				for (const auto& H : Vehicles[O].Held) if (H.Zone == Ahead[k].Zone && !(H.In == Ahead[k].In && H.Out == Ahead[k].Out)) { bFree = false; V.Why = "zone"; }
			}
		// whoever drives in front of me goes first, or he would wait for me and I for him
		double Q = V.Base;
		for (size_t r = 0; r < V.Route.size() && bFree && Q < Ahead[i].From; ++r)
		{
			for (const FOn& O : Occupied[V.Route[r]])
			{
				if (O.Who == Who || Q + O.B <= V.S || Q + O.A > Ahead[i].From) continue;
				bool bHolds = false;
				for (const auto& H : Vehicles[O.Who].Held) bHolds |= H.Zone == Ahead[i].Zone;
				if (!bHolds) { bFree = false; V.Why = "queue"; }
			}
			Q += Segs[V.Route[r]].Length();
		}
		// room behind it: nobody standing there
		const double Need = Ahead[Last].To + V.Length() + Gap;
		double C = V.Base;
		for (size_t r = 0; r < V.Route.size() && bFree; ++r)
		{
			const double L = Segs[V.Route[r]].Length();
			for (const FOn& O : Occupied[V.Route[r]])
				if (O.Who != Who && C + O.B > Ahead[i].From && C + O.A < Need && C + O.B > V.S && Vehicles[O.Who].V < 2.f) { bFree = false; V.Why = "room"; }
			C += L;
			if (C > Need) break;
		}
		if (!bFree) return Ahead[i].From - V.S - StopLine;
		for (int k = i; k <= Last; ++k)
		{
			if (Has(Ahead[k])) continue;
			V.Held.push_back({ Ahead[k].Zone, Ahead[k].In, Ahead[k].Out, Ahead[k].From, Ahead[k].To });
			Holders[Ahead[k].Zone].push_back(Who);
		}
		i = Last;
	}
	return 1e9;
}

void FFlTraffic::Drive(int Who, float Dt, const std::vector<FFlObstacle>& Obstacles)
{
	FFlVehicle& V = Vehicles[Who];
	V.HornIn = std::max(V.HornIn - Dt, 0.f);
	V.Why = "";
	V.bByPlayer = false;
	const bool bHurry = !bRunwayFree && Segs[V.Route[0]].Stop >= 0 && Stops[Segs[V.Route[0]].Stop].bRunway;
	if (!V.bMoving)
	{
		V.V = V.A = 0.f;
		if (Stops[V.Stop].bRunway && !bRunwayFree || bAlarm && Stops[V.Stop].bExposed) { LeaveRunway(Who); return; }
		if (bAlarm) return;
		V.Wait -= Dt * Busy;
		if (V.Wait > 0.f) return;
		if (V.Convoy >= 0 && Stops[V.Stop].Side == ConvoySide)
		{
			// they set off together, the car first, once all of them stand there and are ready
			for (const FFlVehicle& O : Vehicles) if (O.Convoy >= 0 && (O.bMoving || O.Wait > 0.f)) return;
			ConvoySide = 1 - ConvoySide;
			for (FFlVehicle& O : Vehicles) if (O.Convoy >= 0) O.Wait = 1.f;
			return;
		}
		if (V.Convoy > 0)      // the car first
			for (const FFlVehicle& O : Vehicles) if (O.Convoy >= 0 && O.Convoy < V.Convoy && !O.bMoving && Stops[O.Stop].Side != ConvoySide) { V.Wait = 4.f; return; }
		if (V.Follow >= 0)      // off as soon as the other one is out of its place
		{
			const FFlVehicle& L = Vehicles[V.Follow];
			if (L.Trip == V.Seen || !L.bMoving || L.Way - L.LeftAt < 9.0) return;
			V.Seen = L.Trip;
		}
		else
			for (const FFlVehicle& O : Vehicles)
				if (O.Follow == Who && (O.bMoving || O.Wait > 0.f) && (V.Idle += Dt) < 45.f) return;      // not without the one behind it
		V.Idle = 0.f;
		if (!Depart(Who)) V.Wait = 5.f;
		else V.LeftAt = V.Way;
		return;
	}
	const double Look = V.V * V.V / (2.0 * Brake) + 9.0;
	const FFlSeg::FPoint Here = At(V, V.S);
	double Want = Here.V * (bHurry || bAlarm ? 1.25 : V.IsLorry() ? 0.9 : 1.0);
	auto Limit = [&](double Metres, const char* Why) { const double C = Cap(Metres); if (C < Want) { Want = C; if (Metres < 1.0) V.Why = Why; } };
	Limit(V.End - V.S, "there");
	if (bAlarm && AlarmAge > 12.f && V.Held.empty())      // no lay-by near enough: at the edge of the road, but not at a crossing or beside a launcher
	{
		bool bHere = true;
		for (const FFlVec& L : Launchers) bHere &= FFlVec::Dist2D(L, V.FrontAxle) > 70.0;
		if (bHere) Limit(0.0, "alarm");
	}

	// whoever drives or stands in front
	{
		double B = V.Base;
		for (int G : V.Route)
		{
			const double L = Segs[G].Length();
			if (B + L > V.S)
				for (const FOn& O : Occupied[G])
				{
					if (O.Who == Who || B + O.B <= V.S) continue;
					const double D = B + O.A - V.S - Gap, Vo = Vehicles[O.Who].V;
					if (D > Look + 40.0) continue;
					const double C = std::sqrt(std::max(2.0 * Brake * std::max(D, 0.0) + (D > 0.0 ? Vo * Vo * 0.8 : 0.0), 0.0));
					if (C < Want) { Want = C; V.Why = "queue"; }
				}
			B += L;
			if (B > V.S + Look + 40.0) break;
		}
	}
	Limit(ZoneLimit(Who, Look), V.Why);

	// barriers
	{
		double B = V.Base;
		for (int G : V.Route)
		{
			for (const auto& R : Segs[G].Barriers)
			{
				const double D = B + R.first - V.S;
				FFlBarrier& Bar = Barriers[R.second];
				if (D < -V.Length() - 2.0 || D > 40.0 || B + R.first > V.End) continue;
				if (Bar.bLight)
				{
					// red: whoever can still stop does so
					if (!bRunwayFree && D - 2.0 > V.V * V.V / (2.0 * 3.5)) Limit(D - 2.0, "light");
					continue;
				}
				if (D < 0.5) { Bar.Hold = 1.5f; continue; }                                  // under it
				if (Bar.Open < 0.95f)
				{
					Limit(D - 3.0, "barrier");
					if (D < 7.0 && V.V < 0.5f) V.BarrierWait += Dt;
					if (V.BarrierWait > (V.bCheck ? 16.f : 2.5f)) Bar.Hold = 5.f;      // nobody there: it opens by itself
				}
				else if (D < 25.0) { Bar.Hold = std::max(Bar.Hold, 1.5f); V.BarrierWait = 0.f; }
			}
			B += Segs[G].Length();
			if (B > V.S + 40.0) break;
		}
	}

	// the player, people
	bool bClose = false;
	for (const FFlObstacle& O : Obstacles)
	{
		const double Dx = O.P.X - V.FrontAxle.X, Dy = O.P.Y - V.FrontAxle.Y, Reach = Look + 12.0 + O.R;
		if (Dx * Dx + Dy * Dy > Reach * Reach) continue;
		const double R = V.Shape.Half + O.R + 0.45;
		for (double D = -V.Shape.Front; D < Look + 6.0; D += 0.75)
		{
			const FFlSeg::FPoint P = At(V, V.S + D);
			const double X = P.X - O.P.X, Y = P.Y - O.P.Y;
			if (X * X + Y * Y > R * R || std::abs(P.Z - O.P.Z) > 4.0) continue;
			if (D - 2.2 < 2.0 && O.bPlayer) bClose = true;
			Limit(D - (O.bPlayer ? 2.6 : 1.6), "obstacle");
			if (O.bPlayer && V.V < 4.f) V.bByPlayer = true;
			break;
		}
	}
	if (V.bByPlayer && V.HornIn <= 0.f)
	{
		Events.push_back({ "horn", V.FrontAxle });
		V.HornIn = bClose ? Rng.Range(3.f, 7.f) : Rng.Range(7.f, 14.f);
	}

	const double Need = (Want - V.V) / std::max(Dt, 1e-3f);
	const double Lowest = V.Why[0] == 'o' ? -7.0 : -4.0;
	double A = std::min(std::max(Need, Lowest), V.IsLorry() ? 1.0 : 1.8);
	V.A += float((A - V.A) * std::min(1.0, (A < V.A ? 12.0 : 4.0) * Dt));
	double New = std::max(0.0, double(V.V + V.A * Dt));
	New = std::min(New, std::max(Want, V.V + Lowest * Dt));      // never past a line because of the soft pedal
	New = std::max(New, 0.0);
	const double Move = std::min((V.V + New) * 0.5 * Dt, std::max(V.End - V.S, 0.0));
	V.V = float(New);
	V.S += Move;
	V.Way += Move;
	V.Blocked = V.V < 0.15f ? V.Blocked + Dt : 0.f;

	// what lies behind the tail is free again
	const double Tail = V.S - V.Length();
	for (size_t i = 0; i < V.Held.size();)
	{
		if (Tail > V.Held[i].To + 0.3)
		{
			auto& H = Holders[V.Held[i].Zone];
			const auto It = std::find(H.begin(), H.end(), Who);
			if (It != H.end()) H.erase(It);
			V.Held.erase(V.Held.begin() + i);
		}
		else ++i;
	}
	while (V.Route.size() > 1 && V.Base + Segs[V.Route[0]].Length() < Tail - 0.5)
	{
		const int Left = Segs[V.Route[0]].Stop;
		if (Left >= 0 && Left != V.Stop && Stops[Left].Owner == Who) Stops[Left].Owner = -1;
		V.Base += Segs[V.Route[0]].Length();
		V.Route.erase(V.Route.begin());
	}
	if (V.End - V.S < 0.12 && V.V < 0.2f)
	{
		V.bMoving = false;
		V.V = V.A = 0.f;
		V.Blocked = 0.f;
		V.BarrierWait = 0.f;
		V.Wait = Rng.Range(Stops[V.Stop].MinS, Stops[V.Stop].MaxS) * 0.7f;
	}
	Place(V);
}

void FFlTraffic::Step(float Dt, const std::vector<FFlObstacle>& Obstacles)
{
	AlarmAge += Dt;
	if (!bRunwayFree)
		for (int i = 0; i < int(Vehicles.size()); ++i)
			if (Vehicles[i].bMoving && Stops[Vehicles[i].Stop].bRunway) LeaveRunway(i);
	Occupy();
	for (int i = 0; i < int(Vehicles.size()); ++i) Drive(i, Dt, Obstacles);
	for (FFlBarrier& B : Barriers)
	{
		if (B.bLight) { B.Open = bRunwayFree ? 1.f : 0.f; continue; }
		for (const FFlObstacle& O : Obstacles)          // a visitor, on foot or in the jeep
			if (O.bPlayer && FFlVec::Dist2D(O.P, B.P) < 14.0) B.Hold = std::max(B.Hold, 2.f);
		B.Hold = std::max(B.Hold - Dt, 0.f);
		const bool bWant = B.Hold > 0.f;
		if (bWant != B.bWanted) { B.bWanted = bWant; Events.push_back({ "barrier", B.P }); }
		B.Open = std::min(std::max(B.Open + (bWant ? Dt : -Dt) / 2.2f, 0.f), 1.f);
	}
}

bool FFlTraffic::RunwayBusy() const
{
	for (const FFlVehicle& V : Vehicles)
		for (int G : V.Route)
			if (Segs[G].Stop >= 0 && Stops[Segs[G].Stop].bRunway)
			{
				double B = V.Base;
				for (int R : V.Route) { if (R == G) break; B += Segs[R].Length(); }
				if (V.S > B && V.S - V.Length() < B + Segs[G].Length()) return true;
			}
	return false;
}

void FFlTraffic::Corners(const FFlVehicle& V, float Grow, FFlVec Out[4])
{
	const double Y = V.Yaw(), C = std::cos(Y), S = std::sin(Y);
	const double F = V.Shape.Base * 0.5 + V.Shape.Front + Grow, R = -V.Shape.Base * 0.5 - V.Shape.Rear - Grow, H = V.Shape.Half + Grow;
	const FFlVec M = V.Middle();
	const double L[4][2] = { { F, H }, { F, -H }, { R, -H }, { R, H } };
	for (int i = 0; i < 4; ++i) Out[i] = { M.X + C * L[i][0] - S * L[i][1], M.Y + S * L[i][0] + C * L[i][1], M.Z };
}

bool FFlTraffic::Overlap(const FFlVehicle& A, const FFlVehicle& B, float Grow)
{
	if (FFlVec::Dist2D(A.Middle(), B.Middle()) > 12.0 || std::abs(A.Middle().Z - B.Middle().Z) > 4.0) return false;
	FFlVec P[2][4];
	Corners(A, Grow, P[0]);
	Corners(B, Grow, P[1]);
	for (int k = 0; k < 2; ++k)
		for (int i = 0; i < 2; ++i)
		{
			const FFlVec Ax = P[k][i + 1] - P[k][i];
			double Lo[2] = { 1e18, 1e18 }, Hi[2] = { -1e18, -1e18 };
			for (int m = 0; m < 2; ++m)
				for (int c = 0; c < 4; ++c)
				{
					const double T = P[m][c].X * Ax.X + P[m][c].Y * Ax.Y;
					Lo[m] = std::min(Lo[m], T);
					Hi[m] = std::max(Hi[m], T);
				}
			if (Hi[0] < Lo[1] || Hi[1] < Lo[0]) return false;
		}
	return true;
}

bool FFlTraffic::Coming(const FFlVec& P, float Radius, float Seconds) const
{
	for (const FFlVehicle& V : Vehicles)
	{
		if (V.V < 0.3f && !(V.bMoving && V.Why[0] == 0)) continue;
		const double Ahead = std::max(double(V.V), 2.0) * double(Seconds) + 1.0;
		const double Dx = P.X - V.FrontAxle.X, Dy = P.Y - V.FrontAxle.Y, Reach = Ahead + Radius + 12.0;
		if (Dx * Dx + Dy * Dy > Reach * Reach) continue;
		const double R = Radius + V.Shape.Half + 0.3;
		for (double D = -V.Length(); D < Ahead; D += 1.0)
		{
			const FFlSeg::FPoint Q = At(V, V.S + D);
			const double X = Q.X - P.X, Y = Q.Y - P.Y;
			if (X * X + Y * Y < R * R) return true;
		}
	}
	return false;
}

// ---------------------------------------------------------------- the follow-me car

bool FFlGuide::Read(const std::vector<std::string>& W)
{
	for (size_t i = 0; i + 2 < W.size(); )
	{
		const std::string& K = W[i];
		const FFlVec A(Num(W[i + 1]), Num(W[i + 2]));
		if (K == "home" && i + 3 < W.size()) { HomeP = A; HomeYaw = Num(W[i + 3]) * 0.01745329252; i += 4; }
		else if (K == "stand") { Stand = A; i += 3; }
		else if (K == "runway" && i + 4 < W.size()) { RunA = A; RunB = { Num(W[i + 3]), Num(W[i + 4]) }; i += 5; }
		else if (K == "tour")
		{
			std::vector<FFlVec> C;
			int N = int(Num(W[i + 1]));
			for (i += 2; N-- > 0 && i + 1 < W.size(); i += 2) C.push_back({ Num(W[i]), Num(W[i + 1]) });
			for (size_t k = 0; k < C.size(); ++k)
			{
				const FFlVec D = C[(k + 1) % C.size()] - C[k];
				const int M = int(D.Size2D());
				for (int m = 0; m < M; ++m) Loop.push_back(C[k] + D * (double(m) / M));
			}
			const size_t M = Loop.size();
			for (int Pass = 0; Pass < 50; ++Pass)
				for (size_t k = 0; k < M; ++k) Loop[k] = (Loop[(k + M - 3) % M] + Loop[k] + Loop[(k + 3) % M]) * (1.0 / 3.0);
			bGuest = M > 60;
			Guest.Kind = EFlVehicle::Open;
			if (bGuest) StepGuest(0.f, {});
		}
		else if (K == "exit") { ++i; while (i + 1 < W.size()) { Exit.push_back({ Num(W[i]), Num(W[i + 1]) }); i += 2; } }
		else return false;
	}
	P = HomeP;
	Yaw = HomeYaw;
	bThere = Exit.size() >= 2;
	return bThere;
}

bool FFlGuide::OnRunway(const FFlVec& Q, double Margin) const
{
	const FFlVec D = RunB - RunA, R = Q - RunA;
	const double L = std::max(D.Size2D(), 1.0), A = (R.X * D.X + R.Y * D.Y) / L, B = (R.X * D.Y - R.Y * D.X) / L;
	return A > -60.0 && A < L + 60.0 && std::abs(B) < 23.0 + Margin;
}

void FFlGuide::Plan(const FFlVec& From)
{
	std::vector<FFlVec> C = { From };
	if (OnRunway(From, 2.0)) C.insert(C.end(), Exit.begin(), Exit.end());
	else
	{
		// already off the runway: join where the way is nearest
		size_t Best = 0;
		for (size_t i = 0; i < Exit.size(); ++i) if (FFlVec::Dist2D(Exit[i], From) < FFlVec::Dist2D(Exit[Best], From)) Best = i;
		C.insert(C.end(), Exit.begin() + Best, Exit.end());
	}
	C.push_back(Stand);
	Line.clear();
	for (size_t i = 0; i + 1 < C.size(); ++i)
	{
		const FFlVec D = C[i + 1] - C[i];
		const int N = int(D.Size2D());
		for (int k = 0; k < N; ++k) Line.push_back(C[i] + D * (double(k) / N));
	}
	Line.push_back(Stand);
	for (int Pass = 0; Pass < 60; ++Pass)
		for (size_t i = 3; i + 3 < Line.size(); ++i) Line[i] = (Line[i - 3] + Line[i] + Line[i + 3]) * (1.0 / 3.0);
}

int FFlGuide::Nearest(const FFlVec& Q) const
{
	int B = 0;
	double D = 1e18;
	for (int i = 0; i < int(Line.size()); ++i) if (const double E = FFlVec::Dist2D(Line[i], Q); E < D) { D = E; B = i; }
	return B;
}

/** A car that is steered towards a point; it cannot turn tighter than 6 m. */
void FFlGuide::Steer(float Dt, const FFlVec& To, float Want)
{
	const FFlVec D = To - P;
	double Off = std::atan2(D.Y, D.X) - Yaw;
	while (Off > 3.14159265) Off -= 6.2831853;
	while (Off < -3.14159265) Off += 6.2831853;
	const double Dist = std::max(D.Size2D(), 4.0);
	const double Bend = std::min(std::max(std::abs(Off) > 1.6 ? (Off > 0 ? 1.0 : -1.0) : 2.0 * std::sin(Off) / Dist, -1.0 / 6.0), 1.0 / 6.0);
	SteerDeg += float(std::min(std::max(std::atan(Bend * 2.4) * 57.3 - SteerDeg, -60.0 * Dt), 60.0 * Dt));
	const double Real = std::tan(SteerDeg / 57.3) / 2.4;
	Want = std::min(Want, float(std::sqrt(2.6 / std::max(std::abs(Real), 0.004))));
	V += std::min(std::max(Want - V, -3.5f * Dt), 2.f * Dt);
	V = std::max(V, 0.f);
	Yaw += V * Real * Dt;
	P = P + FFlVec(std::cos(Yaw), std::sin(Yaw)) * double(V * Dt);
	Way += V * Dt;
}

FFlVec FFlGuide::OnLoop(double S) const
{
	const int N = int(Loop.size());
	const double F = std::floor(S);
	const int i = ((int(F) % N) + N) % N;
	return Loop[i] + (Loop[(i + 1) % N] - Loop[i]) * (S - F);
}

void FFlGuide::Bodies(std::vector<FFlObstacle>& Out) const
{
	Out.push_back({ P, 2.2f, false });
	if (!bGuest) return;
	Out.push_back({ Guest.FrontAxle, 1.7f, false });
	Out.push_back({ Guest.Middle(), 1.7f, false });
	Out.push_back({ Guest.RearAxle, 1.9f, false });
}

void FFlGuide::Settle(const std::vector<FFlObstacle>& Road)
{
	if (!bThere || !bGuest || Loop.size() < 120 || State != Home && State != Tour && State != Return) return;
	const double Car = 62.0;
	const FFlVec At = OnLoop(Car), D = OnLoop(Car + 1.0) - OnLoop(Car - 1.0);
	for (const FFlObstacle& O : Road)
		for (double S = 28.0; S < Car + 8.0; S += 2.0)
			if (FFlVec::Dist2D(O.P, OnLoop(S)) < O.R + 3.0) return;
	State = Tour;
	P = At;
	Yaw = std::atan2(D.Y, D.X);
	V = Guest.V = 6.f;
	SteerDeg = Age = 0.f;
	GuestS = Car - 18.0;
	AimS = Car + 8.5;
	++Tours;
	StepGuest(0.f, {});
}

std::vector<FFlVec> FFlGuide::Ways() const
{
	std::vector<FFlVec> W = Loop;
	for (const size_t k : { size_t(0), size_t(30) })
		if (k < Loop.size())
			for (double T = 0.0, L = FFlVec::Dist2D(HomeP, Loop[k]); T < L; T += 1.0) W.push_back(HomeP + (Loop[k] - HomeP) * (T / L));
	return W;
}

/** Is the ground in front of it free that far? */
bool FFlGuide::Clear(const std::vector<FFlObstacle>& Road, double Reach) const
{
	const double C = std::cos(Yaw), S = std::sin(Yaw);
	for (const FFlObstacle& O : Road)
	{
		const FFlVec D = O.P - P;
		const double F = C * D.X + S * D.Y, R = std::abs(-S * D.X + C * D.Y);
		if (std::abs(D.Z) > 4.0) continue;
		if (F > 0.0 && F < Reach + 2.0 + O.R && R < 1.2 + O.R) return false;
		if (F > 0.3 && std::hypot(F, R) < 2.4 + O.R) return false;      // beside the bonnet: it may be about to turn that way
	}
	return true;
}

/** The lorry keeps to the line: behind the car while that leads, then on to its parking place. */
void FFlGuide::StepGuest(float Dt, const std::vector<FFlObstacle>& Road)
{
	const double L = double(Loop.size());
	FFlVehicle& G = Guest;
	double Room = State == Tour ? AimS - GuestS - 21.0 : std::ceil((GuestS - 0.3) / L) * L - GuestS;
	const double Look = G.V * G.V / 3.0 + 9.0;
	auto Hits = [&](const FFlVec& O, double R)
	{
		if (FFlVec::Dist2D(O, G.FrontAxle) > Look + 6.0 + R) return;
		for (double D = 0.0; D < Look; D += 1.0)
			if (FFlVec::Dist2D(OnLoop(GuestS + D), O) < R + 1.7) { Room = std::min(Room, D - 2.0); return; }
	};
	if (Dt > 0.f)
	{
		for (const FFlObstacle& O : Road) Hits(O.P, O.R);
		if (State != Home) Hits(P, 1.8);
	}
	const float Want = float(std::min(6.8, std::sqrt(2.0 * 1.4 * std::max(Room, 0.0))));
	const float New = std::max(0.f, G.V + std::min(std::max(Want - G.V, -5.f * Dt), 1.1f * Dt));
	G.A = Dt > 0.f ? (New - G.V) / Dt : 0.f;
	G.V = New < 0.03f && Room < 0.05 ? 0.f : New;
	GuestS += G.V * Dt;
	G.Way += G.V * Dt;
	G.bMoving = G.V > 0.05f;
	G.FrontAxle = OnLoop(GuestS - G.Shape.Front);
	G.RearAxle = OnLoop(GuestS - G.Shape.Front - G.Shape.Base);
	const FFlVec D = OnLoop(GuestS - G.Shape.Front + 0.8) - OnLoop(GuestS - G.Shape.Front - 0.8);
	double Off = std::atan2(D.Y, D.X) - G.Yaw();
	while (Off > 3.14159265) Off -= 6.2831853;
	while (Off < -3.14159265) Off += 6.2831853;
	G.SteerDeg = float(std::min(std::max(Off * 57.29578, -35.0), 35.0));
}

void FFlGuide::Step(float Dt, bool bTaxi, const FFlVec& A, double Heading, float Speed, const std::vector<FFlObstacle>* Road, bool bMayTour)
{
	if (!bThere) return;
	static const std::vector<FFlObstacle> Nobody;
	const std::vector<FFlObstacle>& Others = Road ? *Road : Nobody;
	P.Z = HomeP.Z;
	if (bGuest) StepGuest(Dt, Others);
	Age += Dt;
	const double ToStand = FFlVec::Dist2D(A, Stand);
	if (!bTaxi && FFlVec::Dist2D(A, Stand) > 60.0) bServed = false;         // it has gone: next time again
	if (State == Home || State == Return || State == Tour)
	{
		if (bTaxi && !bServed && Speed < 28.f && ToStand > 25.0)
		{
			State = Meet;
			Age = Alone = 0.f;
			Plan(A + FFlVec(std::cos(Heading), std::sin(Heading)) * double(Speed * 3.f));
		}
	}
	else if (!bTaxi) { State = Return; }
	if (State == Home)
	{
		V = SteerDeg = 0.f;
		if (!bGuest || !bMayTour || bTaxi && !bServed || Guest.V > 0.f || (TourIn -= Dt) > 0.f) return;
		State = Tour;
		Age = 0.f;
		GuestS = 0.0;
		AimS = 16.0;
		while (AimS < 60.0 && FFlVec::Dist2D(P, OnLoop(AimS)) > FFlVec::Dist2D(P, OnLoop(AimS + 1.0))) AimS += 1.0;
		AimS += 9.0;
		++Tours;
	}
	if (State == Tour)
	{
		const double L = double(Loop.size());
		while (FFlVec::Dist2D(P, OnLoop(AimS)) < 8.5) AimS += 0.5;
		if (AimS > L - 4.0 || !bMayTour) { State = Return; TourIn = 14.f + float(Tours * 7 % 17); }
		const double Behind = AimS - GuestS;      // not without the lorry
		const double Reach = V * V / 5.0 + 3.5;
		Steer(Dt, OnLoop(AimS), !Clear(Others, Reach) ? 0.f : Behind > 46.0 ? 1.5f : Behind > 36.0 ? 4.5f : 6.8f);
		return;
	}
	if (State == Return)
	{
		// round the stand, not through the aircraft on it
		FFlVec To = HomeP;
		if (bTaxi || ToStand < 40.0)
		{
			const FFlVec D = HomeP - P, R = A - P;
			const double L = std::max(D.Size2D(), 0.1), T = (R.X * D.X + R.Y * D.Y) / L, Side = (R.X * D.Y - R.Y * D.X) / L, Far = R.Size2D();
			if (T > 0.0 && T < L && std::abs(Side) < 17.0)
			{
				// round it on the side where the car is already, at 19 m
				const double K = Side >= 0.0 ? 1.0 : -1.0;
				const FFlVec N(-D.Y / L * K, D.X / L * K);
				To = A + N * 19.0;
				if (Far < 19.0) To = P + N * 12.0 - R * (8.0 / std::max(Far, 0.5));
			}
		}
		const double L = FFlVec::Dist2D(P, HomeP);
		if (L < 3.5)
		{
			// into its place, and straight
			State = Home;
			V = 0.f;
			return;
		}
		Steer(Dt, To, Clear(Others, V * V / 5.0 + 3.0) ? float(std::min(9.0, 0.8 + L * 0.5)) : 0.f);
		return;
	}
	if (FFlVec::Dist2D(A, Line[Nearest(A)]) > 18.0 && (State == Meet || OnRunway(A, 5.0)))      // it rolls the other way
	{
		Plan(A + FFlVec(std::cos(Heading), std::sin(Heading)) * double(Speed * 2.f));
		if (State == Lead && FFlVec::Dist2D(P, A) > 80.0) State = Meet;
	}
	const int N = int(Line.size()), Ia = Nearest(A), Ic = Nearest(P);
	const FFlVec Dir = [&]() { const FFlVec D = Line[std::min(Ia + 3, N - 1)] - Line[std::max(Ia - 3, 0)]; const double L = std::max(D.Size2D(), 0.1); return D * (1.0 / L); }();
	if (State == Meet)
	{
		// along its way towards it, to a point well ahead of it, then round into its direction
		const int M = std::min(Ia + 55 + int(Speed * 3.f), N - 1);
		const double Off = FFlVec::Dist2D(P, Line[Ic]);
		if (FFlVec::Dist2D(P, Line[M]) < 14.0 || Off < 12.0 && Ic < M + 20) { State = Lead; bMet = true; Age = 0.f; }
		else if (Off > 25.0 && Ic > M + 40) Steer(Dt, Line[Ic], 14.f);
		else
		{
			const int K = std::max(Ic - 18, M);
			const FFlVec D = Line[K] - Line[std::max(K - 4, 0)];
			const double L = std::max(D.Size2D(), 0.1);
			Steer(Dt, Line[K] + FFlVec(D.Y / L, -D.X / L) * (OnRunway(Line[K], 0.0) ? 14.0 : 5.0), 14.f);       // on its own side, clear of the wings
		}
		if (Age > 120.f) State = Return;
		return;
	}
	// ahead of it, never nearer than 22 m
	const double Ahead = std::min(double(Ic - Ia), FFlVec::Dist2D(A, P));
	float Want = float(Speed + (34.0 - Ahead) * 0.4);
	if (Speed < 0.6f && Ahead > 26.0) Want = 0.f;
	if (Ic >= N - 2 || FFlVec::Dist2D(P, Line[N - 1]) < 14.0) Want = Ahead < 22.0 ? 4.f : 0.f;      // it rolls on past the stand and makes room
	const FFlVec Aim = Ic + 9 < N ? Line[Ic + 9] : Line[N - 1] + (Line[N - 1] - Line[std::max(N - 12, 0)]) * 2.0;
	Steer(Dt, Aim, std::min(std::max(Want, 0.f), 16.f));
	(void)Dir;
	if (ToStand < 13.0 && Speed < 1.f) { bArrived = true; bServed = true; State = Return; return; }
	// it does not want to come along
	Alone = FFlVec::Dist2D(A, Line[Ia]) > 45.0 || Speed < 0.5f && Ahead < 60.0 ? Alone + Dt : 0.f;
	if (Alone > 120.f || FFlVec::Dist2D(A, P) > 260.0) { bServed = true; State = Return; }
}

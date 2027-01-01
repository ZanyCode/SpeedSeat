// The people of Isla Tormenta (FortLifeCrowd.h). Everybody has duties by the hour; a duty is a group of spots between which he walks,
// a rank (patrol, squad) or football. Nobody enters a blocked cell, another person, a vehicle or the player: a step that would is not made.
#include "FortLifeCrowd.h"

#include <unordered_set>
#include <algorithm>
#include <cstdlib>
#include <cmath>
#include <queue>

namespace
{
	constexpr float Pi = 3.14159265f, Body = 0.30f;
	constexpr int Football = -1000;

	float Num(const std::string& T) { return float(std::atof(T.c_str())); }
	float Turn(float A) { return std::remainder(A, 2 * Pi); }
	float TurnTo(float Yaw, float Want, float Most) { const float D = Turn(Want - Yaw); return Turn(Yaw + std::min(std::max(D, -Most), Most)); }
	bool InHours(float H, float From, float To) { return From <= To ? H >= From && H < To : H >= From || H < To; }
}

// ---------------------------------------------------------------- the ground

double FFlGround::HeightAt(double X, double Y) const
{
	const double U = X - X0 - 0.5, W = Y - Y0 - 0.5;
	const int I = std::min(std::max(int(std::floor(U)), 0), Nx - 2), J = std::min(std::max(int(std::floor(W)), 0), Ny - 2);
	if (Nx < 2 || Ny < 2) return 0.0;
	const double A = std::min(std::max(U - I, 0.0), 1.0), B = std::min(std::max(W - J, 0.0), 1.0);
	auto H = [&](int K, int L) { return double(Height[size_t(K) * Ny + L]); };
	return 0.01 * ((H(I, J) * (1 - A) + H(I + 1, J) * A) * (1 - B) + (H(I, J + 1) * (1 - A) + H(I + 1, J + 1) * A) * B);
}

bool FFlGround::Clear(const FFlVec& A, const FFlVec& B) const
{
	const double L = FFlVec::Dist2D(A, B);
	const int N = int(L / 0.12) + 1;
	const int CA = Cell(A.X, A.Y), CB = Cell(B.X, B.Y);
	const bool bSlow = CA >= 0 && CB >= 0 && (Kind[CA] == Slow || Kind[CB] == Slow);
	for (int i = 0; i <= N; ++i)
	{
		const FFlVec P = A + (B - A) * (double(i) / N);
		const int C = Cell(P.X, P.Y);
		if (C < 0 || Kind[C] == Blocked || Kind[C] == Slow && !bSlow) return false;
	}
	return true;
}

int FFlGround::NearestFree(const FFlVec& P, int Reach) const
{
	int Best = -1;
	double BestD = 1e9;
	for (int I = -Reach; I <= Reach; ++I)
		for (int J = -Reach; J <= Reach; ++J)
		{
			const int C = Cell(P.X + I, P.Y + J);
			if (C < 0 || Kind[C] == Blocked) continue;
			const double D = double(I) * I + double(J) * J;
			if (D < BestD) { BestD = D; Best = C; }
		}
	return Best;
}

void FFlGround::MarkSlow(const FFlVec& P, double Radius)
{
	const int R = int(Radius) + 1;
	for (int I = -R; I <= R; ++I)
		for (int J = -R; J <= R; ++J)
		{
			const int C = I * I + J * J <= Radius * Radius ? Cell(P.X + I, P.Y + J) : -1;
			if (C >= 0 && Kind[C] == Free) Kind[C] = Slow;
		}
}

bool FFlGround::FindWay(const FFlVec& A, const FFlVec& B, std::vector<FFlVec>& Out, bool bNear) const
{
	Out.clear();
	const int S = NearestFree(A, 4), G = NearestFree(B, 4);
	if (S < 0 || G < 0) return false;
	// first only the ground around the two, the whole island is 5 million cells; if there is no way in it, everywhere
	const int Edge = std::max(bNear ? 30 : 100, int((bNear ? 0.4 : 0.6) * FFlVec::Dist2D(A, B)));
	const int I0 = std::max(std::min(S / Ny, G / Ny) - Edge, 0), I1 = std::min(std::max(S / Ny, G / Ny) + Edge, Nx - 1);
	const int J0 = std::max(std::min(S % Ny, G % Ny) - Edge, 0), J1 = std::min(std::max(S % Ny, G % Ny) + Edge, Ny - 1);
	if (FindWay(A, B, S, G, I0, I1, J0, J1, Out)) return true;
	if (bNear || I0 == 0 && J0 == 0 && I1 == Nx - 1 && J1 == Ny - 1 || IsShut(S) || IsShut(G)) return false;
	return FindWay(A, B, S, G, 0, Nx - 1, 0, Ny - 1, Out);
}

bool FFlGround::IsShut(int From) const
{
	std::vector<int> All{ From };
	std::unordered_set<int> Seen{ From };
	for (size_t n = 0; n < All.size(); ++n)
	{
		if (All.size() > 4000) return false;
		const int C = All[n], I = C / Ny, J = C % Ny;
		for (const int N : { I > 0 ? C - Ny : -1, I < Nx - 1 ? C + Ny : -1, J > 0 ? C - 1 : -1, J < Ny - 1 ? C + 1 : -1 })
			if (N >= 0 && Kind[N] != Blocked && std::abs(Height[N] - Height[C]) <= 60 && Seen.insert(N).second) All.push_back(N);
	}
	return true;
}

bool FFlGround::FindWay(const FFlVec& A, const FFlVec& B, int S, int G, int I0, int I1, int J0, int J1, std::vector<FFlVec>& Out) const
{
	const int Wide = J1 - J0 + 1;
	auto At0 = [&](int C) { return size_t(C / Ny - I0) * Wide + (C % Ny - J0); };      // cell of the island -> of the window
	std::vector<float> Cost(size_t(I1 - I0 + 1) * Wide, 1e9f);
	std::vector<int8_t> From(Cost.size(), -1);
	const int Di[8] = { 1, -1, 0, 0, 1, 1, -1, -1 }, Dj[8] = { 0, 0, 1, -1, 1, -1, 1, -1 };
	const int Gi = G / Ny, Gj = G % Ny;
	auto Rest = [&](int C) { const float X = float(std::abs(C / Ny - Gi)), Y = float(std::abs(C % Ny - Gj)); return std::max(X, Y) + 0.414f * std::min(X, Y); };
	using FItem = std::pair<float, int>;
	std::priority_queue<FItem, std::vector<FItem>, std::greater<>> Q;
	Cost[At0(S)] = 0.f;
	Q.push({ Rest(S), S });
	while (!Q.empty())
	{
		const auto [F, C] = Q.top();
		Q.pop();
		if (C == G) break;
		const float Here = Cost[At0(C)];
		if (F > Here + Rest(C) + 0.01f) continue;
		const int I = C / Ny, J = C % Ny;
		for (int k = 0; k < 8; ++k)
		{
			const int U = I + Di[k], W = J + Dj[k];
			if (U < I0 || W < J0 || U > I1 || W > J1) continue;
			const int N = U * Ny + W;
			if (Kind[N] == Blocked) continue;
			if (k > 3 && (Kind[I * Ny + W] == Blocked || Kind[U * Ny + J] == Blocked)) continue;      // not across the corner of a wall
			if (std::abs(Height[N] - Height[C]) > 60) continue;
			const float T = Here + (k > 3 ? 1.414f : 1.f) * (Kind[N] == Slow ? 5.f : 1.f);
			const size_t M = At0(N);
			if (T < Cost[M] - 0.001f) { Cost[M] = T; From[M] = int8_t(k); Q.push({ T + Rest(N), N }); }
		}
	}
	if (Cost[At0(G)] > 1e8f) return false;
	std::vector<FFlVec> Cells;
	for (int C = G;; )
	{
		Cells.push_back({ X0 + C / Ny + 0.5, Y0 + C % Ny + 0.5 });
		if (C == S) break;
		const int k = From[At0(C)];
		C = (C / Ny - Di[k]) * Ny + C % Ny - Dj[k];
	}
	std::reverse(Cells.begin(), Cells.end());
	// as straight as possible
	size_t At = 0;
	if (Cells.size() > 1 && !Clear(A, Cells[1])) Out.push_back(Cells[0]);      // first to the middle of its own cell
	while (At + 1 < Cells.size())
	{
		size_t Far = At + 1;
		for (size_t Step = 32; Step; Step /= 2)
			while (Far + Step < Cells.size() && Far + Step - At < 80 && Clear(Cells[At], Cells[Far + Step])) Far += Step;
		Out.push_back(Cells[Far]);
		At = Far;
	}
	if (Out.empty()) Out.push_back(B);
	else Out.back() = B;
	return true;
}

// ---------------------------------------------------------------- reading

bool FFlCrowd::Read(const std::string& Kind, const std::vector<std::string>& W)
{
	auto Group = [&](const std::string& Name)
	{
		for (size_t i = 0; i < GroupNames.size(); ++i) if (GroupNames[i] == Name) return int(i);
		GroupNames.push_back(Name);
		Groups.emplace_back();
		return int(Groups.size()) - 1;
	};
	if (Kind == "spot" && W.size() >= 7)
	{
		FFlSpot S;
		S.P = { Num(W[1]), Num(W[2]) };
		S.Yaw = Num(W[3]) * Pi / 180.f;
		S.Clip = W[4];
		S.MinS = Num(W[5]);
		S.MaxS = Num(W[6]);
		if (W.size() > 7) S.Up = Num(W[7]);
		Groups[Group(W[0])].push_back(S);
		return true;
	}
	if (Kind == "home" && W.size() >= 4)
	{
		FFlSpot S;
		S.P = { Num(W[1]), Num(W[2]) };
		S.Yaw = Num(W[3]) * Pi / 180.f;
		Homes.push_back(S);
		HomeNames.push_back(W[0]);
		return true;
	}
	if (Kind == "rank" && W.size() >= 10)      // name clip speed files apart wide x y x y ...
	{
		static const char* const Clips[] = { "walk", "march", "run", "carry" };
		FFlRank R;
		R.Name = W[0];
		for (const char* C : Clips) if (W[1] == C) R.Clip = C;
		R.Speed = Num(W[2]);
		R.Files = std::max(std::atoi(W[3].c_str()), 1);
		R.Apart = Num(W[4]);
		R.Wide = Num(W[5]);
		for (size_t i = 6; i + 1 < W.size(); i += 2) R.Corners.push_back({ Num(W[i]), Num(W[i + 1]) });
		Ranks.push_back(R);
		return true;
	}
	if (Kind == "launcher" && W.size() >= 2)      // x y; its groups are werfer_<n>, posten_<n>, the crew has the role crew<n>
	{
		FSite L;
		L.P = { Num(W[0]), Num(W[1]) };
		Sites.push_back(L);
		return true;
	}
	if (Kind == "pitch" && W.size() >= 5)
	{
		Pitch.C = { Num(W[0]), Num(W[1]) };
		Pitch.Yaw = Num(W[2]) * Pi / 180.f;
		Pitch.Half = Num(W[3]);
		Pitch.Wide = Num(W[4]);
		Pitch.bThere = true;
		return true;
	}
	if (Kind == "person" && W.size() >= 4)     // figure role home from-to:group ...
	{
		FFlPerson Q;
		Q.Figure = W[0];
		Q.Role = W[1];
		int H = 0;
		while (H < int(HomeNames.size()) && HomeNames[H] != W[2]) ++H;
		if (H == int(HomeNames.size())) return false;
		Q.Home = H;
		for (size_t i = 3; i < W.size(); ++i)
		{
			const size_t D = W[i].find('-'), C = W[i].find(':');
			if (D == std::string::npos || C == std::string::npos) return false;
			const std::string Name = W[i].substr(C + 1);
			FFlPerson::FDuty Y{ Num(W[i].substr(0, D)), Num(W[i].substr(D + 1, C - D - 1)), -1 };
			if (Name == "football") Y.Group = Football;
			for (size_t r = 0; r < Ranks.size(); ++r) if (Ranks[r].Name == Name) Y.Group = -2 - int(r);
			if (Y.Group == -1) Y.Group = Group(Name);
			Q.Duties.push_back(Y);
		}
		People.push_back(Q);
		return true;
	}
	return false;
}

void FFlCrowd::Start(const FFlTraffic& T, uint32_t Seed)
{
	Rng.S = Seed;
	auto Find = [this](const std::string& N) { const auto I = std::find(GroupNames.begin(), GroupNames.end(), N); return I == GroupNames.end() ? -1 : int(I - GroupNames.begin()); };
	PartyGroup = Find("aufgeben");
	for (size_t i = 0; i < Sites.size(); ++i)
	{
		AtLauncher.push_back(Find("werfer_" + std::to_string(i + 1)));
		AtPost.push_back(Find("posten_" + std::to_string(i + 1)));
	}
	GateOf.assign(Groups.size(), -1);
	for (size_t g = 0; g < Groups.size(); ++g)
		for (size_t b = 0; b < T.Barriers.size() && GroupNames[g].compare(0, 6, "wache_") == 0; ++b)
			if (T.Barriers[b].Name == "schranke_" + GroupNames[g].substr(6)) GateOf[g] = int(b);
	NearLane.assign(Ground.Kind.size(), 0);
	auto Lane = [this](double X, double Y)
	{
		Ground.MarkSlow({ X, Y }, 2.2);
		for (int I = -3; I <= 3; ++I)
			for (int J = -3; J <= 3; ++J)
			{
				const int C = Ground.Cell(X + I, Y + J);
				if (C >= 0) NearLane[C] = 1;
			}
	};
	for (const FFlSeg& S : T.Segs) for (const auto& P : S.P) Lane(P.X, P.Y);
	for (const FFlVec& P : AlsoLanes) Lane(P.X, P.Y);
	if (Pitch.bThere)
		for (double A = -Pitch.Half; A <= Pitch.Half; A += 1.0)
			for (double B = -Pitch.Wide; B <= Pitch.Wide; B += 1.0) Ground.MarkSlow(PitchPoint(A, B), 1.0);
	for (FFlRank& R : Ranks)
	{
		// the round: from corner to corner where one can walk, a point every half metre
		std::vector<FFlVec> Round;
		for (size_t i = 0; i < R.Corners.size(); ++i)
		{
			std::vector<FFlVec> Leg;
			if (!Ground.FindWay(R.Corners[i], R.Corners[(i + 1) % R.Corners.size()], Leg)) { Round.clear(); break; }
			Round.insert(Round.end(), Leg.begin(), Leg.end());
		}
		R.Line.clear();
		for (size_t i = 0; i < Round.size(); ++i)
		{
			const FFlVec A = Round[i], D = Round[(i + 1) % Round.size()] - A;
			const int N = int(D.Size2D() / 0.5);
			for (int k = 0; k < N; ++k) R.Line.push_back(A + D * (double(k) / N));
		}
		for (int Pass = 0; Pass < 40 && R.Line.size() > 8; ++Pass)      // round corners
		{
			std::vector<FFlVec> Soft = R.Line;
			const size_t N = R.Line.size();
			for (size_t i = 0; i < N; ++i)
			{
				const FFlVec M = (R.Line[(i + N - 2) % N] + R.Line[i] + R.Line[(i + 2) % N]) * (1.0 / 3.0);
				if (Ground.CanStand(M.X, M.Y)) Soft[i] = M;
			}
			R.Line = Soft;
		}
		if (R.Speed < 1.3f || R.Clip[0] == 'm') for (const FFlVec& P : R.Line) Ground.MarkSlow(P, 1.6);
	}
	for (int i = 0; i < int(People.size()); ++i)
	{
		FFlPerson& Q = People[i];
		Q.Seed = i;
		Q.Pace = Rng.Range(1.25f, 1.6f);
		Q.Side = Rng.Frand() < 0.8f ? 1.f : -1.f;
		Q.Calm = Rng.Range(0.f, 20.f);
		Q.Door = Q.Home;
		Q.Sprint = Rng.Range(3.7f, 4.8f);
		if (Q.Role.compare(0, 4, "crew") == 0)
			if (const int N = std::atoi(Q.Role.c_str() + 4) - 1; N >= 0 && N < int(Sites.size()) && AtLauncher[N] >= 0 && AtPost[N] >= 0) { Q.Post = N; Q.Sprint = 6.3f + 0.2f * (i % 3); }
		for (const auto& D : Q.Duties)
			if (D.Group <= -2 && D.Group != Football)
			{
				auto& M = Ranks[-2 - D.Group].Members;
				if (M.empty() || M.back() != i) M.push_back(i);      // twice a day, but one place
			}
	}
}

int FFlCrowd::DutyNow(const FFlPerson& Q) const
{
	if (Q.Post >= 0)
	{
		const FSite& L = Sites[Q.Post];
		if (Mood == EFlMood::Alarm) return L.bAlive && !L.bUnderFire && MoodAge < 8.f ? AtLauncher[Q.Post] : AtPost[Q.Post];      // get it ready, then away from it
		if (!L.bAlive && (PartyLeft > 0.f || InHours(Hour, 6.f, 21.f))) return AtPost[Q.Post];                                    // nothing left to look after
	}
	else if (Mood == EFlMood::Alarm) return -1;
	else if (PartyLeft > 0.f && Q.Party >= 0) return PartyGroup;
	for (const auto& D : Q.Duties) if (InHours(Hour, D.From, D.To)) return D.Group;
	return -1;
}

FFlVec FFlCrowd::PitchPoint(double Along, double Across) const
{
	const double C = std::cos(Pitch.Yaw), S = std::sin(Pitch.Yaw);
	return { Pitch.C.X + C * Along - S * Across, Pitch.C.Y + S * Along + C * Across };
}

// ---------------------------------------------------------------- what to do next

void FFlCrowd::DropSpot(int Who)
{
	for (auto& G : Groups) for (FFlSpot& S : G) if (S.Owner == Who) S.Owner = -1;
	People[Who].Spot = -1;
}

bool FFlCrowd::CanDo(const std::string& Figure, const std::string& Clip)
{
	auto In = [&Figure](std::initializer_list<const char*> L) { return std::any_of(L.begin(), L.end(), [&](const char* F) { return Figure == F; }); };
	if (Clip == "eat") return In({ "soldier_b", "soldier_d", "soldier_g", "mechanic_f", "sailor", "sport" });
	if (Clip == "cards") return In({ "soldier_d", "sailor", "cook", "sport" });
	if (Clip == "clipboard") return In({ "soldier_c", "soldier_g", "officer", "radar" });
	return true;
}

bool FFlCrowd::TakeSpot(int Who, int Group)
{
	auto& G = Groups[Group];
	// where he has got what is needed there, and not beside his twin
	int Free[64], N = 0, Best = 99;
	const std::string& Me = People[Who].Figure;
	for (int i = 0; i < int(G.size()) && N < 64; ++i)
	{
		if (G[i].Owner >= 0) continue;
		bool bAlone = true;      // people join others sooner than sit down at an empty table
		int Bad = CanDo(Me, G[i].Clip) ? 0 : 2;
		for (const FFlSpot& O : G)
			if (O.Owner >= 0 && O.Owner != Who)
				if (const double D = FFlVec::Dist2D(O.P, G[i].P); D < 3.5)
				{
					bAlone &= D > 2.3;
					if (People[O.Owner].Figure == Me) Bad += 3;
				}
		Bad += bAlone;
		if (Bad < Best) { Best = Bad; N = 0; }
		if (Bad == Best) Free[N++] = i;
	}
	if (!N) return false;
	const int S = Free[Rng.Int(N)];
	DropSpot(Who);
	G[S].Owner = Who;
	People[Who].Spot = S;
	return true;
}

void FFlCrowd::WalkTo(int Who, const FFlVec& To)
{
	FFlPerson& Q = People[Who];
	Q.State = FFlPerson::Walking;
	Q.Way.clear();
	Q.WayAt = 0;
	Q.Asked = NextId++;
	Q.Stuck = Q.Astray = 0.f;
	Wishes.push_back({ Q.Asked, Who, Q.P, To });
}

void FFlCrowd::Deliver(const FWish& W, std::vector<FFlVec>&& Way)
{
	FFlPerson& Q = People[W.Who];
	if (Q.Asked != W.Id) return;
	Q.Asked = 0;
	Q.Way = std::move(Way);
	Q.WayAt = 0;
	if (Q.Fright == FFlPerson::ToCover && Q.Way.size())
	{
		// a fence between him and the door: perhaps there is a nearer one
		double L = FFlVec::Dist2D(W.A, Q.Way[0]);
		for (size_t i = 1; i < Q.Way.size(); ++i) L += FFlVec::Dist2D(Q.Way[i - 1], Q.Way[i]);
		int Tried = 0;
		for (uint64_t B = Q.NoDoor; B; B &= B - 1) ++Tried;
		if (Tried < 8 && L > 1.5 * FFlVec::Dist2D(W.A, W.B) + 35.0) { Q.NoDoor |= uint64_t(1) << (Q.Door & 63); Cover(W.Who); return; }
	}
	if (Q.Way.empty())      // no way there: another place, later
	{
		if (Q.Fright == FFlPerson::ToCover) Q.NoDoor |= uint64_t(1) << (Q.Door & 63);
		Q.State = FFlPerson::Staying;
		Q.Clip = "idle";
		Q.Wait = Q.Fright == FFlPerson::ToCover ? 0.3f : Rng.Range(4.f, 10.f);
		DropSpot(W.Who);
	}
}

void FFlCrowd::Decide(int Who)
{
	FFlPerson& Q = People[Who];
	const int Before = Q.Duty;
	Q.Duty = DutyNow(Q);
	if (Q.Duty == -1)      // home
	{
		DropSpot(Who);
		if (Q.State != FFlPerson::Inside) { Q.Door = Q.Home; WalkTo(Who, Homes[Q.Home].P); }
		else Q.Wait = Rng.Range(5.f, 40.f);
		return;
	}
	if (Q.State == FFlPerson::Inside)      // out of the door, one after the other
	{
		const FFlVec D = Homes[Q.Door].P;
		for (const FFlPerson& O : People)
			if (&O != &Q && O.State != FFlPerson::Inside && FFlVec::Dist2D(O.P, D) < 1.3) { Q.Wait = Mood == EFlMood::Routine ? Rng.Range(1.f, 4.f) : Rng.Range(0.3f, 1.f); return; }
		Q.P = D;
		Q.Yaw = Homes[Q.Door].Yaw;
	}
	if (Q.Duty == Football)
	{
		DropSpot(Who);
		int Slot = 0;
		for (int i = 0; i < Who; ++i) Slot += std::any_of(People[i].Duties.begin(), People[i].Duties.end(), [](const auto& D) { return D.Group == Football; });
		Q.Slot = Slot;
		const int Place = Slot / 2;
		WalkTo(Who, PitchPoint((Slot % 2 ? 1 : -1) * Pitch.Half * (0.25 + 0.2 * (Place % 3)), Pitch.Wide * (0.35 * (Place % 5) - 0.7)));
		return;
	}
	if (Q.Duty <= -2)
	{
		DropSpot(Who);
		const FFlRank& R = Ranks[-2 - Q.Duty];
		Q.Slot = int(std::find(R.Members.begin(), R.Members.end(), Who) - R.Members.begin());
		if (R.Line.empty()) { Q.State = FFlPerson::Staying; Q.Clip = "idle"; Q.Wait = 30.f; return; }
		float Yaw;
		WalkTo(Who, SlotOf(R, Q.Slot, Yaw));
		return;
	}
	if (Q.Duty == PartyGroup && Q.Party >= 0)
	{
		DropSpot(Who);
		Groups[PartyGroup][Q.Party].Owner = Who;
		Q.Spot = Q.Party;
		WalkTo(Who, Groups[PartyGroup][Q.Party].P);
	}
	else if (TakeSpot(Who, Q.Duty)) WalkTo(Who, Groups[Q.Duty][Q.Spot].P);
	else      // all taken: wait here; the old place belongs to another group and is given back
	{
		if (Q.Duty != Before) DropSpot(Who);
		Q.State = FFlPerson::Staying;
		Q.Clip = "idle";
		Q.Wait = Rng.Range(5.f, 15.f);
	}
}

// ---------------------------------------------------------------- alarm

void FFlCrowd::SetMood(EFlMood New, bool bParty)
{
	if (New == Mood) return;
	const EFlMood Old = Mood;
	Mood = New;
	MoodAge = 0.f;
	PartyLeft = New == EFlMood::GivenUp && bParty && PartyGroup >= 0 ? 110.f : 0.f;
	NextShout = 0.4f;
	Shouts = 0;
	for (FFlPerson& Q : People) Q.Party = -1;
	if (New == EFlMood::Alarm)
	{
		bBallLeft = bBall;
		BallV = {};
		Dropped.clear();
		for (int i = 0; i < int(People.size()); ++i)
		{
			FFlPerson& Q = People[i];
			if (Q.Post >= 0) { Q.Wait = Q.State == FFlPerson::Inside ? Rng.Range(0.f, 1.5f) : Q.Wait; continue; }
			if (Q.State == FFlPerson::Inside) continue;
			if (Q.State == FFlPerson::InRank && std::string(Q.Clip) == "carry_walk")      // the crate stays where it falls
				Dropped.push_back({ Q.P + FFlVec(std::cos(Q.Yaw + 0.5), std::sin(Q.Yaw + 0.5)) * 0.6, Q.Yaw + Rng.Range(-0.9f, 0.9f) });
			if (Q.State != FFlPerson::Staying) { DropSpot(i); Q.State = FFlPerson::Staying; Q.Way.clear(); Q.Asked = 0; }
			Q.Check = Q.Heed = -1;
			Q.React = 0.f;
			Q.Tries = 0;
			Q.Fright = FFlPerson::Startled;
			Q.NoDoor = 0;
			// one after the other gets it, those who sit last
			Q.FrightIn = Q.Role == "guard" || Q.Role == "officer" ? Rng.Range(0.3f, 1.2f) : Rng.Range(0.7f, 3.4f);
		}
		return;
	}
	if (PartyLeft > 0.f)
	{
		// the shortest ways first, so that the first groups stand there after a few seconds
		std::vector<std::pair<float, std::pair<int, int>>> Ways;
		for (int i = 0; i < int(People.size()); ++i)
		{
			const FFlPerson& Q = People[i];
			if (Q.Post >= 0 || Q.Role == "guard") continue;      // the guest may land at once: somebody has to be at the gates
			for (int s = 0; s < int(Groups[PartyGroup].size()); ++s)
				Ways.push_back({ float(FFlVec::Dist2D(Q.State == FFlPerson::Inside ? Homes[Q.Door].P : Q.P, Groups[PartyGroup][s].P)), { i, s } });
		}
		std::sort(Ways.begin(), Ways.end());
		std::vector<bool> Full(Groups[PartyGroup].size());
		for (const auto& W : Ways)
			if (People[W.second.first].Party < 0 && !Full[W.second.second]) { People[W.second.first].Party = W.second.second; Full[W.second.second] = true; }
	}
	for (int i = 0; i < int(People.size()); ++i)
	{
		FFlPerson& Q = People[i];
		const bool bBusy = Q.Fright == FFlPerson::None && Q.State != FFlPerson::Inside && Old != EFlMood::Alarm && Q.Party < 0;
		Q.Fright = FFlPerson::None;
		if (Q.Post >= 0 || bBusy) continue;
		if (Q.State == FFlPerson::Inside) { Q.Wait = Q.Party >= 0 || Q.Role == "guard" ? Rng.Range(0.3f, 3.5f) : Rng.Range(4.f, 35.f); continue; }
		DropSpot(i);
		Q.State = FFlPerson::Staying;
		Q.Way.clear();
		Q.Asked = 0;
		Q.Duty = -1;
		Q.React = 0.f;
		Q.Clip = "idle";
		Q.Wait = Rng.Range(0.5f, 4.f);
	}
}

float FFlCrowd::SpeedOf(const FFlPerson& Q) const
{
	if (Mood == EFlMood::Alarm || Q.Post >= 0 && Mood == EFlMood::GivenUp && MoodAge < 20.f) return Q.Sprint;
	if (Q.Duty <= -2 && Q.Duty != Football && Ranks[-2 - Q.Duty].bGoing) return Q.Pace * 1.7f;
	if (PartyLeft > 0.f && Q.Party >= 0)      // who comes from far away runs, so that he is there in time to wave
		return FFlVec::Dist2D(Q.P, Groups[PartyGroup][Q.Party].P) > 9.0 ? 4.6f : Q.Pace * 1.9f;
	return Q.Pace;
}

/** To the next door, but not all of them to the same one. */
void FFlCrowd::Cover(int Who)
{
	FFlPerson& Q = People[Who];
	DropSpot(Who);
	Q.Duty = -1;
	Q.Fright = FFlPerson::ToCover;
	double Best = 1e9;
	for (int h = 0; h < int(Homes.size()); ++h)
	{
		if (Q.NoDoor >> (h & 63) & 1 || HomeNames[h].compare(0, 6, "werfer") == 0) continue;
		bool bFar = false;      // beside a door behind the same fence
		for (int k = 0; k < int(Homes.size()); ++k) bFar |= (Q.NoDoor >> (k & 63) & 1) && FFlVec::Dist2D(Homes[k].P, Homes[h].P) < 60.0;
		int There = 0;
		for (const FFlPerson& O : People) There += &O != &Q && O.Fright == FFlPerson::ToCover && O.Door == h && O.State != FFlPerson::Inside;
		const double D = FFlVec::Dist2D(Q.P, Homes[h].P) + 3.0 * There + (bFar ? 150.0 : 0.0) + (Q.Tries > 2 ? Rng.Range(0.f, 60.f) : 0.0);
		if (D < Best) { Best = D; Q.Door = h; }
	}
	WalkTo(Who, Homes[Q.Door].P);
}

/** Alarm, everybody but the crews; false: he is on his way, the usual walking does the rest. */
bool FFlCrowd::Frightened(int Who, float Dt)
{
	FFlPerson& Q = People[Who];
	if (Q.State == FFlPerson::Inside) return true;
	if (MoodAge > 75.f)      // the last one behind a fence; the player is in the air and does not miss him
	{
		DropSpot(Who);
		Q.State = FFlPerson::Inside;
		Q.Asked = 0;
		return true;
	}
	if (Q.State == FFlPerson::Walking) return false;
	Q.V = Q.ClipSpeed = 0.f;
	if (Q.Fright == FFlPerson::Startled)
	{
		if (Q.Spot < 0)
		{
			Q.Clip = "look_up";
			Q.Yaw = TurnTo(Q.Yaw, float(std::atan2(Plane.Y - Q.P.Y, Plane.X - Q.P.X)), 4.f * Dt);
		}
		if ((Q.FrightIn -= Dt) > 0.f) return true;
		if (Who % 9 != 4) { Cover(Who); return true; }
		// this one is quick, but it is the wrong way
		int Near = 0;
		for (int h = 1; h < int(Homes.size()); ++h) if (FFlVec::Dist2D(Homes[h].P, Q.P) < FFlVec::Dist2D(Homes[Near].P, Q.P)) Near = h;
		FFlVec Away = Q.P - Homes[Near].P;
		Away = Away * (Rng.Range(13.f, 20.f) / std::max(Away.Size2D(), 0.5));
		const int C = Ground.NearestFree(Q.P + Away, 5);
		if (C < 0) { Cover(Who); return true; }
		DropSpot(Who);
		Q.Duty = -1;
		Q.Fright = FFlPerson::WrongWay;
		WalkTo(Who, { Ground.X0 + C / Ground.Ny + 0.5, Ground.Y0 + C % Ground.Ny + 0.5 });
		return true;
	}
	if (Q.Fright == FFlPerson::WrongWay && Q.React > 0.f)      // stops, looks about him ...
	{
		Q.React -= Dt;
		Q.Clip = "look_up";
		Q.Yaw = TurnTo(Q.Yaw, Q.ReactYaw, 5.f * Dt);
		return true;
	}
	if (Q.Fright == FFlPerson::ToCover && (Q.Wait -= Dt) > 0.f) { Q.Clip = "idle"; return true; }
	Cover(Who);                                                // ... and off in the other direction
	return true;
}

void FFlCrowd::Settle(float InHour)
{
	Hour = InHour;
	Wishes.clear();
	bBall = bBallLeft = false;
	for (auto& G : Groups) for (FFlSpot& S : G) S.Owner = -1;
	for (FFlRank& R : Ranks) { R.bGoing = false; R.Waits = 0.f; }
	for (int i = 0; i < int(People.size()); ++i)
	{
		FFlPerson& Q = People[i];
		Q.State = FFlPerson::Inside;
		Q.Asked = 0;
		Q.Way.clear();
		Q.React = Q.V = 0.f;
		Q.Check = Q.Heed = -1;
		Q.Spot = -1;
		Q.Door = Q.Home;
		Q.Fright = FFlPerson::None;
		Q.P = Homes[Q.Home].P;
		Q.Duty = DutyNow(Q);
		Q.Wait = Rng.Range(0.f, 25.f);
		if (Q.Duty == -1) continue;
		if (Q.Duty >= 0)
		{
			if (Q.Duty == PartyGroup && Q.Party >= 0) { Groups[PartyGroup][Q.Party].Owner = i; Q.Spot = Q.Party; }
			else if (!TakeSpot(i, Q.Duty)) continue;
			const FFlSpot& S = Groups[Q.Duty][Q.Spot];
			Q.P = S.P;
			Q.Yaw = S.Yaw;
			Q.Clip = S.Clip.c_str();
			Q.ClipSpeed = 0.f;
			Q.State = FFlPerson::Staying;
			Q.Wait = Rng.Range(2.f, S.MaxS);
			continue;
		}
		Decide(i);             // rank, football: put them where they want to go
		if (!Wishes.empty() && Wishes.back().Who == i)
		{
			Q.P = Wishes.back().B;
			Wishes.pop_back();
			Q.Asked = 0;
			Q.State = Q.Duty == Football ? FFlPerson::Playing : FFlPerson::InRank;
		}
	}
	for (FFlPerson& Q : People) Q.P.Z = Ground.HeightAt(Q.P.X, Q.P.Y);
}

// ---------------------------------------------------------------- moving

bool FFlCrowd::Taken(const FFlVec& P, int Who, float R, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles) const
{
	const FFlVec Now = People[Who].P;
	// closer than allowed counts only if the step makes it worse: whoever stands too near may always walk away
	for (int i = 0; i < int(People.size()); ++i)
	{
		const FFlPerson& O = People[i];
		if (i == Who || O.State == FFlPerson::Inside) continue;
		const double Dx = O.P.X - P.X, Dy = O.P.Y - P.Y, D2 = Dx * Dx + Dy * Dy;
		const bool bMates = O.State == FFlPerson::InRank && People[Who].Duty <= -2 && O.Duty == People[Who].Duty;      // into his place between those who stand in line already
		if (D2 < (bMates ? 0.22 : double(R + Body) * (R + Body)) && D2 < std::pow(FFlVec::Dist2D(O.P, Now), 2) - 1e-9) return true;
	}
	for (const FFlObstacle& O : Obstacles)
	{
		const double D = FFlVec::Dist2D(O.P, P);
		if (D < O.R + R + 0.25 && D < FFlVec::Dist2D(O.P, Now)) return true;
	}
	for (const FFlVehicle& V : T.Vehicles)
	{
		const FFlVec M = V.Middle(), D = P - M;
		if (std::abs(D.X) > 8.0 || std::abs(D.Y) > 8.0) continue;
		const double C = std::cos(V.Yaw()), S = std::sin(V.Yaw());
		// m from the bodywork: whoever is too near may go wherever it gets more
		auto Gap = [&](const FFlVec& E)
		{
			const double F = C * E.X + S * E.Y, L = std::abs(-S * E.X + C * E.Y) - V.Shape.Half;
			return std::hypot(std::max({ F - V.Shape.Base * 0.5 - V.Shape.Front, -F - V.Shape.Base * 0.5 - V.Shape.Rear, 0.0 }), std::max(L, 0.0));
		};
		const double G = Gap(D);
		if (G < R + 0.1 && G < Gap(Now - M)) return true;
	}
	return false;
}

void FFlCrowd::Move(int Who, float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles, const FFlVec& Target, float Speed, bool bStopThere)
{
	FFlPerson& Q = People[Who];
	const FFlVec To = Target - Q.P;
	const double Dist = To.Size2D();
	const bool bInto = Dist < 1.6 && Q.State != FFlPerson::Playing && !Ground.CanStand(Target.X, Target.Y);      // the last steps to a seat or into a door; a corner of the way is no reason to cut through a wall
	const float Want = float(std::atan2(To.Y, To.X));
	float V = Speed;
	if (bStopThere) V = std::min(V, float(0.35 + Dist * 1.6));
	else if (V > 2.5f && Q.State == FFlPerson::Walking) V = std::min(V, float((Q.Post >= 0 ? 2.6 : 1.3) + Dist * 2.2));      // or he runs in circles round a corner of his way

	// a runner who gets no nearer dances in a corner he was pushed into: Step looks for a new way from there
	if (Speed > 2.5f && Q.State == FFlPerson::Walking)
	{
		if (FFlVec::Dist2D(Q.RunTo, Target) > 0.1 || Dist < Q.RunNear - 0.5) { Q.RunTo = Target; Q.RunNear = Dist; Q.RunFor = 0.f; }
		Q.RunFor += Dt;
	}

	// a vehicle is coming: wait beside the road, but never stand still on it
	const int Here = Ground.Cell(Q.P.X, Q.P.Y);
	const FFlVec Next = Q.P + FFlVec(std::cos(Want), std::sin(Want)) * 1.0;
	const int There = Ground.Cell(Next.X, Next.Y);
	if (There >= 0 && NearLane[There] && T.Coming(Next, 0.6f, 5.5f) && !(Here >= 0 && NearLane[Here] && T.Coming(Q.P, 0.5f, 4.f))) V = 0.f;

	Q.SideFor = std::max(Q.SideFor - Dt, 0.f);
	Q.Back = std::max(Q.Back - Dt, 0.f);
	float Yaw = Want;
	bool bOpen = V <= 0.f;
	if (!bOpen)
	{
		static const float Tries[] = { 0.f, 0.45f, 0.9f, 1.35f, 1.8f, -0.45f, -0.9f, -1.35f, -1.8f, 2.4f, -2.4f, 3.14f };
		double Reach = Q.Stuck > 0.8f ? 0.25 : std::min(std::max(0.75, V * 0.55), std::max(Dist, 0.15));      // stuck: feel the way
		const int Last = int(sizeof(Tries) / sizeof(Tries[0])), Passes = V > 2.5f ? 2 : 1;
		for (int n = 0; n < Last * Passes; ++n)
		{
			if (n == Last) { Reach = std::min(Reach, 0.35); V = 2.2f; }      // a runner beside a corner: shorter steps instead of standing still
			const float A = Tries[n % Last];
			if (std::abs(A) > 2.f && Q.Stuck < 1.f && Q.Back <= 0.f) continue;      // steps back only when nothing else helps
			const float Y = Want + A * Q.Side;
			const FFlVec D(std::cos(Y), std::sin(Y));
			const FFlVec P1 = Q.P + D * (Reach * 0.5), P2 = Q.P + D * Reach;
			// the way leads round the walls already: a runner looks far ahead for people only, or he swerves for every wall that he passes
			const double Near = Q.State == FFlPerson::Walking ? std::min(Reach, 0.8) : Reach;
			const FFlVec P0 = Q.P + D * 0.1, F1 = Q.P + D * (Near * 0.5), F2 = Q.P + D * Near;
			const bool bFloor = (Ground.CanStand(P0.X, P0.Y) && Ground.CanStand(F1.X, F1.Y) && Ground.CanStand(F2.X, F2.Y)) || bInto || !Ground.CanStand(Q.P.X, Q.P.Y);
			if (!bFloor || Taken(Q.P + D * 0.04, Who, Body, T, Obstacles) || Taken(P1, Who, Body, T, Obstacles) || Taken(P2, Who, Body + 0.05f, T, Obstacles)) continue;
			Yaw = Y;
			bOpen = true;
			if (std::abs(A) > 2.f && Q.Back <= 0.f) Q.Back = Rng.Range(0.6f, 1.6f);
			if (A < 0.f && Q.SideFor <= 0.f) { Q.Side = -Q.Side; Q.SideFor = 2.5f; }
			break;
		}
		if (!bOpen) V = 0.f;
	}
	Q.Yaw = TurnTo(Q.Yaw, V > 0.f ? Yaw : Q.Yaw, (V > 2.5f ? 9.f : 6.f) * Dt);
	const float Off = std::abs(Turn(Yaw - Q.Yaw));
	if (Off > 0.9f) V *= 0.25f;
	Q.V += std::min(std::max(V - Q.V, -6.f * Dt), (Q.Post >= 0 ? 7.f : 3.f) * Dt);
	if (V < 0.03f && Q.V < 0.03f) Q.V = 0.f;      // only who stops: at 300 pictures a second the first step is smaller than that
	const double Go = std::min(double(Q.V * Dt), Dist);
	FFlVec P = Q.P + FFlVec(std::cos(Q.Yaw), std::sin(Q.Yaw)) * Go;
	bool bFloor = Ground.CanStand(P.X, P.Y) || bInto || !Ground.CanStand(Q.P.X, Q.P.Y);
	if (!bFloor && Go > 0.0)
	{
		// a hair's breadth from the corner of a wall: slide along it
		const FFlVec Px(P.X, Q.P.Y), Py(Q.P.X, P.Y);
		if (Ground.CanStand(Px.X, Px.Y)) { P = Px; bFloor = true; }
		else if (Ground.CanStand(Py.X, Py.Y)) { P = Py; bFloor = true; }
		bFloor = bFloor && FFlVec::Dist2D(P, Q.P) > Go * 0.2;      // straight against it: that is no sliding
	}
	if (Go > 0.0 && bFloor && !Taken(P, Who, Body, T, Obstacles)) Q.P = P;
	else Q.V = 0.f;
	Q.P.Z = Ground.HeightAt(Q.P.X, Q.P.Y);
	Q.Stuck = Q.V < 0.1f ? Q.Stuck + Dt : std::max(Q.Stuck - 2.f * Dt, 0.f);
	const bool bRun = Q.V > 2.3f;
	Q.Clip = Q.V < 0.12f ? "idle" : bRun ? "run" : "walk";
	Q.ClipSpeed = Q.V < 0.12f ? 0.f : std::max(Q.V, 0.5f);
}

/** Porters come as they come: no two gaps between them are the same. */
static double Uneven(const FFlRank& R, int Slot)
{
	const double F = Slot * 0.618034 + 0.31;
	return R.Clip[0] == 'c' ? (F - std::floor(F) - 0.5) * R.Apart * 0.62 : 0.0;
}

FFlVec FFlCrowd::SlotOf(const FFlRank& R, int Slot, float& Yaw) const
{
	const int N = int(R.Line.size());
	const double S = R.S - ((Slot / R.Files) * R.Apart + Uneven(R, Slot)) / 0.5;
	const double U = S - std::floor(S / N) * N;
	const int I = int(U) % N;
	auto On = [&](int K) { const FFlVec E = R.Line[(I + K + N) % N], G = R.Line[(I + K + 1 + N) % N]; return E + (G - E) * (U - std::floor(U)); };
	const FFlVec Q = On(5), Z = On(-4);
	Yaw = float(std::atan2(Q.Y - Z.Y, Q.X - Z.X));
	const double Side = R.Files > 1 ? (Slot % R.Files - 0.5 * (R.Files - 1)) * R.Wide * 2.0 : R.Clip[0] == 'c' ? (Slot * 7 % 5 - 2) * 0.11 : 0.0;
	const FFlVec P = On(0);
	return { P.X - std::sin(Yaw) * Side, P.Y + std::cos(Yaw) * Side };
}

void FFlCrowd::StepRank(FFlRank& R, float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles)
{
	int Here = 0, OnDuty = 0;
	const int Me = int(&R - Ranks.data());
	for (int i : R.Members)
	{
		const FFlPerson& Q = People[i];
		OnDuty += Q.Duty == -2 - Me;
		Here += Q.State == FFlPerson::InRank && Q.Duty == -2 - Me;
	}
	if (!Here || R.Line.empty()) { R.bGoing = false; return; }
	if (!R.bGoing && (Here == OnDuty || Here * 2 > OnDuty && R.Waits > 25.f)) R.bGoing = true;      // the last ones run after it
	// they stop for vehicles, for the player and for others in their way
	bool bWait = !R.bGoing;
	for (int i : R.Members)
	{
		const FFlPerson& Q = People[i];
		if (Q.State != FFlPerson::InRank || bWait) continue;
		if (Q.React > 0.f) { bWait = true; break; }
		const FFlVec P = Q.P + FFlVec(std::cos(Q.Yaw), std::sin(Q.Yaw)) * 0.8;
		const int C = Ground.Cell(P.X, P.Y), D = Ground.Cell(Q.P.X, Q.P.Y);
		if (C >= 0 && NearLane[C] && T.Coming(P, 0.8f, 6.f) && !(D >= 0 && NearLane[D])) bWait = true;
		for (int k = 0; k < int(People.size()) && !bWait; ++k)
			if (People[k].State != FFlPerson::Inside && !(People[k].State == FFlPerson::InRank && People[k].Duty == Q.Duty))
			{
				const double Next = FFlVec::Dist2D(People[k].P, Q.P + FFlVec(std::cos(Q.Yaw), std::sin(Q.Yaw)) * 0.15);      // somebody who comes from the side
				bWait = FFlVec::Dist2D(People[k].P, P) < 0.75 || Next < 0.60 && Next < FFlVec::Dist2D(People[k].P, Q.P);
			}
		for (const FFlObstacle& O : Obstacles) bWait |= FFlVec::Dist2D(O.P, P) < O.R + 0.8;
	}
	R.Waits = bWait ? R.Waits + Dt : 0.f;
	if (!bWait) R.S += R.Speed * Dt / 0.5;
	for (int i : R.Members)
	{
		FFlPerson& Q = People[i];
		if (Q.State != FFlPerson::InRank) continue;
		float Yaw;
		const FFlVec P = SlotOf(R, Q.Slot, Yaw);
		Q.P = P;
		Q.P.Z = Ground.HeightAt(P.X, P.Y);
		if (Q.React <= 0.f) Q.Yaw = TurnTo(Q.Yaw, Yaw, 4.f * Dt);
		Q.V = bWait ? 0.f : R.Speed;
		Q.Clip = bWait ? "idle" : R.Clip;
		if (R.Clip[0] == 'c')      // with a crate on the first half of the round, back without
		{
			const double N = double(R.Line.size()), U = R.S - ((Q.Slot / R.Files) * R.Apart + Uneven(R, Q.Slot)) / 0.5;
			const bool bFull = U - std::floor(U / N) * N < N * 0.5;
			Q.Clip = bFull ? "carry_walk" : bWait ? "idle" : "walk";
		}
		Q.ClipSpeed = Q.V;
	}
	if (R.Clip[0] == 'm' && !bWait && (R.NextShout -= Dt) < 0.f)
	{
		R.NextShout = Rng.Range(9.f, 16.f);
		Events.push_back({ Rng.Frand() < 0.7f ? "march" : "whistle", People[R.Members[0]].P });
	}
}

void FFlCrowd::StepFootball(float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles)
{
	int There[2] = { 0, 0 }, Chaser[2] = { -1, -1 };
	double Best[2] = { 1e9, 1e9 };
	for (int i = 0; i < int(People.size()); ++i)
	{
		const FFlPerson& Q = People[i];
		if (Q.State != FFlPerson::Playing) continue;
		const int Team = Q.Slot % 2;
		++There[Team];
		const double D = FFlVec::Dist2D(Q.P, Ball + BallV * 0.4);
		if (D < Best[Team] && Q.React <= 0.f) { Best[Team] = D; Chaser[Team] = i; }
	}
	if (There[0] + There[1] >= 4) bBallLeft = false;
	else if (bBallLeft)      // it lies where it was until they come back, or until the game would be over anyway
	{
		if (Mood != EFlMood::Alarm && std::none_of(People.begin(), People.end(), [this](const FFlPerson& Q) { return DutyNow(Q) == Football; })) bBall = bBallLeft = false;
		return;
	}
	if (There[0] + There[1] < 4) { bBall = false; }
	else if (!bBall) { bBall = true; Ball = Pitch.C; BallV = {}; Events.push_back({ "whistle", Pitch.C }); }
	const double Cy = std::cos(Pitch.Yaw), Sy = std::sin(Pitch.Yaw);
	auto Along = [&](const FFlVec& P) { return Cy * (P.X - Pitch.C.X) + Sy * (P.Y - Pitch.C.Y); };
	auto Across = [&](const FFlVec& P) { return -Sy * (P.X - Pitch.C.X) + Cy * (P.Y - Pitch.C.Y); };
	const double Ba = Along(Ball), Bc = Across(Ball);
	for (int i = 0; i < int(People.size()); ++i)
	{
		FFlPerson& Q = People[i];
		if (Q.State != FFlPerson::Playing) continue;
		if (Q.React > 0.f) { Q.V = 0.f; continue; }
		const int Team = Q.Slot % 2, Way = Team ? -1 : 1, Place = Q.Slot / 2;      // team 0 plays towards +
		// the whole game moves with the ball: nobody waits at the other end of the pitch
		const double Up = std::min(std::max(-Pitch.Half * (0.40 - 0.30 * (Place % 3)) + (Ba * Way) * 0.72, -Pitch.Half * 0.85), Pitch.Half * 0.85);
		// round the ball in a loose ring, one of each team stays behind as the last man
		FFlVec Goal = PitchPoint(Way * Up, std::min(std::max(Pitch.Wide * (0.28 * (Place % 5) - 0.56 + 0.12 * Team) + Bc * 0.45, -Pitch.Wide * 0.92), Pitch.Wide * 0.92));
		if (Place != 1 && Place != 4)
		{
			const double A = (Place * 2 + Team) * 0.785 + 0.4, R = 4.2 + 1.3 * (Place % 3);
			Goal = PitchPoint(std::min(std::max(Ba + R * std::cos(A), -Pitch.Half * 0.9), Pitch.Half * 0.9), std::min(std::max(Bc + R * std::sin(A), -Pitch.Wide * 0.92), Pitch.Wide * 0.92));
		}
		float Speed = 2.8f;
		if (Place == 4) { Goal = PitchPoint(-Way * (Pitch.Half - 1.8), std::min(std::max(Bc, -2.5), 2.5)); Speed = 2.0f; }      // keeper
		if (bBall && i == Chaser[Team])
		{
			Goal = Ball + BallV * 0.25 - FFlVec(Cy, Sy) * (0.25 * Way);
			Speed = 4.3f + 0.1f * (Q.Seed % 5);
			if (FFlVec::Dist2D(Q.P, Ball) < 0.75 && Q.Wait <= 0.f)
			{
				// at the goal when it is near, otherwise forwards to somebody
				const double ToGoal = Pitch.Half - Ba * Way;
				FFlVec Aim = PitchPoint(Way * (Pitch.Half + 2.0), Rng.Range(-3.4f, 3.4f));
				float Kick = Rng.Range(10.f, 14.f);
				if (ToGoal > 15.0)
				{
					Aim = PitchPoint(Ba + Way * Rng.Range(4.f, 14.f), std::min(std::max(Bc + Rng.Range(-10.f, 10.f), -Pitch.Wide * 0.9), Pitch.Wide * 0.9));
					Kick = Rng.Range(5.f, 9.f);
				}
				const FFlVec D = Aim - Ball;
				BallV = D * (Kick / std::max(D.Size2D(), 0.1));
				Q.Wait = 0.8f;
				Events.push_back({ "kick", Ball });
			}
		}
		Q.Wait -= Dt;
		const double Left = FFlVec::Dist2D(Goal, Q.P);
		if (Left < 0.5) { Q.V = 0.f; Q.Clip = "idle"; Q.ClipSpeed = 0.f; Q.Yaw = TurnTo(Q.Yaw, float(std::atan2(Ball.Y - Q.P.Y, Ball.X - Q.P.X)), 4.f * Dt); }
		else Move(i, Dt, T, Obstacles, Goal, Left < 3.0 && Speed < 4.f ? 1.5f : Speed, Speed < 4.f);
		Q.Stuck = 0.f;
	}
	if (!bBall) return;
	Ball = Ball + BallV * Dt;
	BallV = BallV * std::max(0.0, 1.0 - 0.55 * Dt);
	const double A = Along(Ball), C = Across(Ball);
	if (std::abs(A) > Pitch.Half && std::abs(C) < 3.66)
	{
		++Goals[A > 0 ? 0 : 1];
		Events.push_back({ "cheer", Ball });
		Events.push_back({ "whistle", Pitch.C });
		const int Team = A > 0 ? 0 : 1;
		for (FFlPerson& Q : People)
			if (Q.State == FFlPerson::Playing && Q.Slot % 2 == Team) { Q.React = Rng.Range(2.f, 3.5f); Q.ReactClip = "wave"; Q.ReactYaw = Q.Yaw; }
		Ball = Pitch.C;
		BallV = {};
	}
	else if (std::abs(A) > Pitch.Half || std::abs(C) > Pitch.Wide)      // throw-in: it comes back a little
	{
		const FFlVec In = PitchPoint(std::min(std::max(A, -Pitch.Half + 0.5), Pitch.Half - 0.5), std::min(std::max(C, -Pitch.Wide + 0.5), Pitch.Wide - 0.5));
		Ball = In;
		const FFlVec D = Pitch.C - In;
		BallV = D * (2.5 / std::max(D.Size2D(), 0.1));
	}
	else if (!Ground.CanStand(Ball.X, Ball.Y))      // under the net beside the pitch or against a post: it rolls back
	{
		const FFlVec D = Pitch.C - Ball;
		BallV = D * (2.5 / std::max(D.Size2D(), 0.1));
	}
	Ball.Z = Ground.HeightAt(Ball.X, Ball.Y);
}

// ---------------------------------------------------------------- visitors

void FFlCrowd::Greet(int Who, const std::vector<FFlObstacle>& Obstacles)
{
	FFlPerson& Q = People[Who];
	if (Q.React > 0.f || Q.Calm > 0.f) return;
	for (const FFlObstacle& O : Obstacles)
	{
		if (!O.bPlayer || std::abs(O.P.Z - Q.P.Z) > 3.0) continue;
		const double D = FFlVec::Dist2D(O.P, Q.P);
		if (D > (Q.Role == "guard" ? 14.0 : 7.5) || D < 0.2) continue;      // a guard sees across his whole gate
		const bool bStands = Q.State == FFlPerson::Staying;
		// whoever marches or plays goes on; some of the others are busy too, but never a guard
		if (Q.State == FFlPerson::InRank && Ranks[-2 - Q.Duty].Clip[0] == 'm' || Q.State == FFlPerson::Playing || Q.Role != "guard" && Rng.Frand() < 0.25f) { Q.Calm = Rng.Range(6.f, 15.f); return; }
		Q.React = Rng.Range(3.5f, 5.5f);
		Q.ReactYaw = float(std::atan2(O.P.Y - Q.P.Y, O.P.X - Q.P.X));
		Q.ReactClip = Q.Role == "guard" || Q.Role == "patrol" ? "salute" : Rng.Frand() < (bStands ? 0.4f : 0.7f) ? "wave" : "talk";
		Q.Calm = Rng.Range(25.f, 45.f);
		if (Q.Quiet <= 0.f && Speaker < 0 && D < 6.0) { Speaker = Who; Q.Quiet = 60.f; }
		return;
	}
}

void FFlCrowd::LowPass(const FFlVec& P, float Reach)
{
	if (Mood == EFlMood::Alarm) return;
	for (FFlPerson& Q : People)
	{
		const FFlVec D = P - Q.P;
		if (Q.State == FFlPerson::Inside || Q.React > 0.f || Q.Calm > 12.f || D.Size2D() > Reach) continue;
		if (Q.State == FFlPerson::InRank && Ranks[-2 - Q.Duty].Clip[0] == 'm') continue;      // eyes front
		const int C = Ground.Cell(Q.P.X, Q.P.Y);
		if (C >= 0 && NearLane[C]) continue;                                                   // not in the middle of the road
		Q.React = Rng.Range(3.f, 6.5f);
		Q.ReactYaw = float(std::atan2(D.Y, D.X));
		Q.ReactClip = Rng.Frand() < 0.55f ? "look_up" : "wave";
		Q.Calm = Rng.Range(25.f, 60.f);
	}
}

void FFlCrowd::PeopleOnRoads(std::vector<FFlObstacle>& Out) const
{
	for (const FFlPerson& Q : People)
	{
		if (Q.State == FFlPerson::Inside) continue;
		if (Q.State == FFlPerson::Staying && Q.Spot >= 0 && Q.Duty >= 0 && GateOf[Q.Duty] >= 0) continue;      // knows how far away to stay
		const int C = Ground.Cell(Q.P.X, Q.P.Y);
		if (C >= 0 && NearLane[C]) Out.push_back({ Q.P, Body, false });
		if (Q.V < 0.3f) continue;
		// and where he will be in a moment: drivers slow down for somebody who is about to step onto the road
		const FFlVec N = Q.P + FFlVec(std::cos(Q.Yaw), std::sin(Q.Yaw)) * double(Q.V * 1.1f);
		const int D = Ground.Cell(N.X, N.Y);
		if (D >= 0 && NearLane[D] && C >= 0 && NearLane[C]) Out.push_back({ N, Body, false });
	}
}

// ---------------------------------------------------------------- the barriers

void FFlCrowd::AtTheGates(FFlTraffic& T)
{
	for (FFlVehicle& V : T.Vehicles) V.bCheck = false;
	for (const FFlPerson& Q : People) if (Q.Check >= 0 && (Q.Phase == 1 || Q.Phase == 2)) T.Vehicles[Q.Check].bCheck = true;
	for (int B : Cleared) T.Barriers[B].Hold = std::max(T.Barriers[B].Hold, 6.f);
	Cleared.clear();
}

/** A guard on his place: turns to what comes, steps up to the window when it has stopped, looks at the papers, steps back and waves it through. */
bool FFlCrowd::Gate(int Who, float Dt, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles)
{
	FFlPerson& Q = People[Who];
	if (Q.State != FFlPerson::Staying || Q.Spot < 0 || Q.Duty < 0 || GateOf[Q.Duty] < 0) { Q.Check = -1; return false; }
	const FFlSpot& S = Groups[Q.Duty][Q.Spot];
	const FFlBarrier& B = T.Barriers[GateOf[Q.Duty]];
	double F = 0.0, R = 0.0;                                   // his place seen from the front axle: m ahead, m to the right
	auto See = [&](const FFlVehicle& V)
	{
		const double C = std::cos(V.Yaw()), Z = std::sin(V.Yaw());
		const FFlVec D = S.P - V.FrontAxle;
		F = C * D.X + Z * D.Y;
		R = -Z * D.X + C * D.Y;
	};
	if (Q.Check < 0)
	{
		double Best = 28.0;
		for (int v = 0; v < int(T.Vehicles.size()); ++v)
		{
			if (!T.Vehicles[v].bMoving) continue;
			See(T.Vehicles[v]);
			if (F > 0.0 && F < Best && R > (F > 10.0 ? -1.0 : 0.8) && R < (F > 10.0 ? 9.0 : 3.5)) { Best = F; Q.Check = v; }
		}
		if (Q.Check < 0) return false;
		Q.Phase = 0;
		Q.React = 0.f;
	}
	const FFlVehicle& V = T.Vehicles[Q.Check];
	See(V);
	const double Head = V.Yaw();
	const FFlVec Ahead(std::cos(Head), std::sin(Head)), Right(-Ahead.Y, Ahead.X);
	const FFlVec Window = V.FrontAxle - Ahead * (V.IsLorry() ? 0.9 : 1.25) + Right * double(V.Shape.Half + 0.45f);
	auto Face = [&](const FFlVec& P, float Speed) { Q.Yaw = TurnTo(Q.Yaw, float(std::atan2(P.Y - Q.P.Y, P.X - Q.P.X)), Speed * Dt); };
	auto Go = [&](const FFlVec& To)
	{
		const FFlVec D = To - Q.P;
		const double L = D.Size2D(), Way = std::min(L, 1.25 * Dt);
		if (L < 0.06) { Q.V = Q.ClipSpeed = 0.f; return true; }
		Face(To, 7.f);
		const FFlVec N = Q.P + D * (Way / L);
		bool bFree = std::abs(Turn(float(std::atan2(D.Y, D.X)) - Q.Yaw)) < 0.8f;
		for (const FFlObstacle& O : Obstacles) bFree &= FFlVec::Dist2D(O.P, N) > O.R + 0.35 || FFlVec::Dist2D(O.P, N) > FFlVec::Dist2D(O.P, Q.P);
		if (bFree) { Q.P = N; Q.P.Z = Ground.HeightAt(N.X, N.Y); }
		Q.V = Q.ClipSpeed = bFree ? 1.25f : 0.f;
		Q.Clip = bFree ? "walk" : "idle";
		return false;
	};
	const bool bRolls = V.V > 0.6f && B.Open > 0.5f;
	Q.V = Q.ClipSpeed = 0.f;
	Q.Clip = "idle";
	switch (Q.Phase)
	{
	case 0:
		Face(V.FrontAxle, 2.5f);
		if (V.BarrierWait > 0.4f && V.V < 0.3f) Q.Phase = 1;
		else if (bRolls && F < 9.0) { Q.Phase = 4; Q.CheckFor = 7.f; }
		else if (F < -2.0 || F > 34.0 || !V.bMoving) Q.Check = -1;
		break;
	case 1:
		if (bRolls) Q.Phase = 3;
		else if (Go(Window)) { Q.Phase = 2; Q.CheckFor = V.IsLorry() ? 4.5f : 3.4f; }
		break;
	case 2:
		Face(V.FrontAxle - Ahead * (V.IsLorry() ? 0.9 : 1.25), 5.f);
		Q.Clip = "check";
		if (bRolls) Q.Phase = 3;
		else if ((Q.CheckFor -= Dt) < 0.f) { Cleared.push_back(GateOf[Q.Duty]); Q.Phase = 3; }
		break;
	case 3:
		if (Go(S.P)) { Q.Phase = 4; Q.CheckFor = 7.f; }
		break;
	default:
		Face(V.FrontAxle + Ahead, 4.f);
		Q.Clip = "wave_through";
		if (F < -5.0 || (Q.CheckFor -= Dt) < 0.f) { Q.Check = -1; Q.Calm = std::max(Q.Calm, 3.f); }
	}
	Q.Wait = std::max(Q.Wait, 1.f);
	return true;
}

/** A guard who has nothing to check hears a vehicle come up behind or beside him: he turns to it, follows it with his eyes and lifts a hand to some. */
bool FFlCrowd::Heeds(int Who, float Dt, const FFlTraffic& T)
{
	FFlPerson& Q = People[Who];
	if (Q.Role != "guard" || Q.State != FFlPerson::Staying || Q.Spot < 0) { Q.Heed = -1; return false; }
	double F = 0.0, R = 0.0;      // he, seen from the front axle: m ahead, m to the side
	auto See = [&](const FFlVehicle& V)
	{
		const double C = std::cos(V.Yaw()), S = std::sin(V.Yaw());
		const FFlVec D = Q.P - V.FrontAxle;
		F = C * D.X + S * D.Y;
		R = std::abs(-S * D.X + C * D.Y);
		return V.bMoving && V.V > 0.8f && F < std::max(8.0, V.V * 2.2) && F > -V.Length() - 3.0 && R < 6.0;
	};
	if (Q.Heed >= 0 && !See(T.Vehicles[Q.Heed])) Q.Heed = -1;
	for (int v = 0; v < int(T.Vehicles.size()) && Q.Heed < 0; ++v) if (See(T.Vehicles[v]) && F > 0.0) Q.Heed = v;
	if (Q.Heed < 0) return false;
	const FFlVehicle& V = T.Vehicles[Q.Heed];
	See(V);
	const FFlVec P = V.FrontAxle - (V.FrontAxle - V.RearAxle) * 0.4;      // where the driver sits
	Q.Yaw = TurnTo(Q.Yaw, float(std::atan2(P.Y - Q.P.Y, P.X - Q.P.X)), 3.2f * Dt);
	Q.V = Q.ClipSpeed = 0.f;
	Q.Clip = F < 4.0 && (Q.Heed + Who) % 2 ? "wave_through" : "idle";
	Q.Wait = std::max(Q.Wait, 1.f);
	return true;
}

// ---------------------------------------------------------------- a step

void FFlCrowd::Step(float Dt, float InHour, const FFlTraffic& T, const std::vector<FFlObstacle>& Obstacles)
{
	Hour = InHour;
	MoodAge += Dt;
	if (!Dropped.empty() && Mood != EFlMood::Alarm && MoodAge > 40.f) Dropped.clear();      // the porters are back and have them on their shoulders again
	PartyLeft = std::max(PartyLeft - Dt, 0.f);
	if ((Mood == EFlMood::Alarm && Shouts < 7 || PartyLeft > 0.f && Shouts < 9) && (NextShout -= Dt) < 0.f)      // whistles at the alarm, cheers when it is over
	{
		int Who = -1;
		for (int k = 0; k < 40 && Who < 0; ++k)
		{
			const int i = Rng.Int(int(People.size()));
			const FFlPerson& Q = People[i];
			if (Q.State != FFlPerson::Inside && (Mood == EFlMood::Alarm ? Q.Post < 0 : Q.Party >= 0 && Q.State == FFlPerson::Staying)) Who = i;
		}
		NextShout = Mood == EFlMood::Alarm ? Rng.Range(0.6f, 2.f) : Rng.Range(5.f, 13.f);
		if (Who >= 0) { ++Shouts; Events.push_back({ Mood == EFlMood::Alarm ? "whistle" : "cheer", People[Who].P }); }
		else NextShout = 1.5f;
	}
	for (int i = 0; i < int(People.size()); ++i)
	{
		FFlPerson& Q = People[i];
		Q.Calm = std::max(Q.Calm - Dt, 0.f);
		Q.Quiet = std::max(Q.Quiet - Dt, 0.f);
		if (Mood == EFlMood::Alarm && Q.Post < 0 && Frightened(i, Dt)) continue;
		if (Q.Post >= 0 && (Mood == EFlMood::Alarm || MoodAge < 20.f && Mood == EFlMood::GivenUp) && DutyNow(Q) != Q.Duty && (Q.State != FFlPerson::Inside || Q.Wait <= 0.f))
		{
			Q.React = 0.f;      // no time to lose
			Decide(i);
			if (Q.State != FFlPerson::Walking && Q.State != FFlPerson::Inside) Q.Wait = 0.5f;
			continue;
		}
		if (Q.State == FFlPerson::Inside)
		{
			if ((Q.Wait -= Dt) < 0.f) Decide(i);
			continue;
		}
		if (Gate(i, Dt, T, Obstacles)) continue;
		Greet(i, Obstacles);
		const bool bNewDuty = (Q.State == FFlPerson::Staying || Q.State == FFlPerson::InRank || Q.State == FFlPerson::Playing) && DutyNow(Q) != Q.Duty;
		if (Q.React > 0.f)
		{
			// first turn, then lift the arm
			Q.React -= Dt;
			Q.V = 0.f;
			Q.Yaw = TurnTo(Q.Yaw, Q.ReactYaw, 5.f * Dt);
			Q.Clip = std::abs(Turn(Q.Yaw - Q.ReactYaw)) > 0.5f ? "idle" : Q.ReactClip;
			Q.ClipSpeed = 0.f;
			continue;
		}
		if (Heeds(i, Dt, T)) continue;
		if (bNewDuty && Rng.Frand() < Dt * 0.12f) { Decide(i); continue; }      // not all in the same second
		if (Q.State == FFlPerson::Staying)
		{
			if (Q.Spot >= 0 && Q.Duty >= 0)
			{
				const FFlSpot& S = Groups[Q.Duty][Q.Spot];
				Q.Yaw = TurnTo(Q.Yaw, S.Yaw, 3.f * Dt);
				Q.Clip = S.Clip.c_str();
				const bool bAtPost = Q.Post >= 0 && Q.Duty == AtPost[Q.Post];
				if (bAtPost && Mood == EFlMood::Alarm)
				{
					static const char* const Does[] = { "point", "look_up", "guide" };
					Q.Clip = Does[Q.Spot % 3];
				}
				else if (bAtPost && PartyLeft > 0.f) Q.Clip = Q.Spot % 2 ? "flag" : "wave";
				if (Q.Duty == PartyGroup || bAtPost && (Mood == EFlMood::Alarm || PartyLeft > 0.f)) Q.Yaw = TurnTo(Q.Yaw, float(std::atan2(Plane.Y - Q.P.Y, Plane.X - Q.P.X)), 5.f * Dt);
				if (Q.Duty == PartyGroup) { Q.Wait = 5.f; continue; }      // until the party is over, see bNewDuty
			}
			Q.ClipSpeed = 0.f;
			if ((Q.Wait -= Dt) < 0.f) Decide(i);
			continue;
		}
		if (Q.State != FFlPerson::Walking) continue;
		if (Q.Asked) { Q.V = 0.f; Q.Clip = "idle"; Q.ClipSpeed = 0.f; continue; }
		Q.Astray += Dt;
		const bool bLast = Q.WayAt + 1 >= Q.Way.size();
		Move(i, Dt, T, Obstacles, Q.Way[Q.WayAt], SpeedOf(Q), bLast && Mood != EFlMood::Alarm);
		const double D = FFlVec::Dist2D(Q.P, Q.Way[Q.WayAt]);
		if (D < (bLast && Q.Fright != FFlPerson::None ? 0.9 : bLast ? (Q.Stuck > 2.f && Q.Duty != Football ? (Q.Duty < -1 ? 1.2 : Q.Duty < 0 ? 0.9 : 0.35) : 0.12) : 0.35))
		{
			if (!bLast) { ++Q.WayAt; continue; }
			Q.V = 0.f;
			Q.Tries = 0;
			Q.Clip = "idle";
			Q.ClipSpeed = 0.f;
			if (Q.Fright == FFlPerson::WrongWay)
			{
				Q.State = FFlPerson::Staying;
				Q.React = Rng.Range(0.8f, 1.6f);
				Q.ReactYaw = Q.Yaw + 2.6f;
			}
			else if (Q.Duty == -1) { Q.State = FFlPerson::Inside; Q.Wait = Rng.Range(20.f, 90.f); }
			else if (Q.Duty == Football) { Q.State = FFlPerson::Playing; Q.Wait = 0.f; }
			else if (Q.Duty <= -2)
			{
				// the rank may have gone on in the meantime: after it
				float Yaw;
				const FFlVec P = SlotOf(Ranks[-2 - Q.Duty], Q.Slot, Yaw);
				bool bFree = true;      // the other squad may stand there
				for (const FFlPerson& O : People) bFree &= O.State != FFlPerson::InRank || O.Duty == Q.Duty || FFlVec::Dist2D(O.P, P) > 0.6;
				if (!bFree) { Q.State = FFlPerson::Staying; Q.Wait = 2.f; }
				else if (FFlVec::Dist2D(P, Q.P) < (Q.Stuck > 2.f ? 1.2 : 0.4)) Q.State = FFlPerson::InRank;
				else WalkTo(i, P);
			}
			else
			{
				Q.State = FFlPerson::Staying;
				const FFlSpot& S = Groups[Q.Duty][Q.Spot];
				Q.Wait = Rng.Range(S.MinS, S.MaxS);
			}
		}
		else if (Q.Fright == FFlPerson::ToCover && Q.Stuck > 2.5f) { Q.NoDoor |= uint64_t(1) << (Q.Door & 63); Q.Side = -Q.Side; Cover(i); }
		else if (Q.RunFor > 1.5f && Q.Tries < 3 && (Mood == EFlMood::Alarm || Q.Post >= 0)) { Q.RunFor = 0.f; ++Q.Tries; WalkTo(i, Q.Way.back()); }
		else if (Q.Stuck > 6.f || Q.Astray > 600.f)
		{
			Q.Side = -Q.Side;
			if (++Q.Tries < 4) WalkTo(i, Q.Way.back());      // from here anew
			else
			{
				// it does not work: stand here for a while, then something else
				Q.Tries = 0;
				Q.Stuck = Q.Astray = 0.f;
				Q.State = FFlPerson::Staying;
				Q.Clip = "idle";
				Q.ClipSpeed = 0.f;
				Q.Wait = Rng.Range(5.f, 12.f);
				DropSpot(i);
				++GaveUp;
			}
		}
	}
	for (FFlRank& R : Ranks) StepRank(R, Dt, T, Obstacles);
	if (Pitch.bThere) StepFootball(Dt, T, Obstacles);
}

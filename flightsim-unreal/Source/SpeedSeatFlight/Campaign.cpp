#include "Campaign.h"

const TCHAR* CampWhoName(ECampWho Who)
{
	switch (Who)
	{
	case ECampWho::Oma: return TEXT("Oma Hilde");
	case ECampWho::General: return TEXT("General Gewitter");
	case ECampWho::Blitz: return TEXT("Leutnant Blitz");
	case ECampWho::Ole: return TEXT("Ole, Küche");
	case ECampWho::Pauli: return TEXT("Gefreiter Pauli");
	default: return TEXT("Gerda, Möwe");
	}
}

const TCHAR* CampPlaceName(ECampPlace P)
{
	switch (P)
	{
	case ECampPlace::HomeRunway: return TEXT("Flugplatz");
	case ECampPlace::IceCream: return TEXT("Bestes Eis");
	case ECampPlace::EastCoast: return TEXT("Ostküste");
	case ECampPlace::Runway: return TEXT("Landebahn");
	case ECampPlace::Canteen: return TEXT("Kantine");
	case ECampPlace::Workshop: return TEXT("Werkstatt");
	case ECampPlace::Office: return TEXT("Stabsgebäude");
	case ECampPlace::GuardHouse: return TEXT("Wache");
	case ECampPlace::CampGate: case ECampPlace::Camp: return TEXT("Lager");
	case ECampPlace::Pitch: return TEXT("Fußballplatz");
	case ECampPlace::MotorPool: case ECampPlace::CampRoad: return TEXT("Fuhrpark");
	case ECampPlace::Harbour: return TEXT("Hafen");
	case ECampPlace::PenHouse: return TEXT("Treppe zum U-Boot");
	case ECampPlace::SubPen: return TEXT("U-Boot-Bunker");
	case ECampPlace::SubLever: return TEXT("Roter Hebel");
	case ECampPlace::Radar: return TEXT("Radarkuppel");
	case ECampPlace::Silo: case ECampPlace::SiloRoad: return TEXT("Raketenschacht");
	case ECampPlace::SiloButton: return TEXT("Roter Knopf");
	case ECampPlace::BunkerGate: return TEXT("Bunkertor");
	case ECampPlace::BunkerHall: return TEXT("Kommandobunker");
	case ECampPlace::SecretSeat: return TEXT("Heizungskeller");
	case ECampPlace::Boss: return TEXT("Fliegender Riesensitz");
	default: return TEXT("Isla Tormenta");
	}
}

float FCampLine::Seconds() const
{
	int32 N = 0;
	for (const TCHAR* C = Text; *C; ++C) ++N;
	return FMath::Clamp(1.4f + 0.055f * N, 2.f, 8.f);
}

// ------------------------------------------------------------------ progress ---

FCampaign::FCampaign()
{
	for (int32 i = 0; i < CampMissions().Num(); ++i) Results.Add(FResult());
}

bool FCampaign::IsOpen(int32 M) const
{
	return M == 0 || (M > 0 && M < Results.Num() && (Results[M - 1].Cans & 1));
}

int32 FCampaign::CansOf(int32 M) const
{
	const uint8 C = Results[M].Cans;
	return (C & 1) + ((C >> 1) & 1) + ((C >> 2) & 1);
}

int32 FCampaign::CansAll() const
{
	int32 N = 0;
	for (int32 i = 0; i < Results.Num(); ++i) N += CansOf(i);
	return N;
}

int32 FCampaign::NextMission() const
{
	for (int32 i = 0; i < Results.Num(); ++i) if (!(Results[i].Cans & 1)) return i;
	return Results.Num() - 1;
}

FString FCampaign::SaveText() const
{
	// <key>:<cans>:<seconds>,...   keys and not numbers, so missions can be added in between later
	FString S;
	for (int32 i = 0; i < Results.Num(); ++i)
	{
		if (!Results[i].Cans) continue;
		if (!S.IsEmpty()) S += FString(TEXT(","));
		S += FString::Printf(TEXT("%s:%d:%d"), CampMissions()[i].Key, int32(Results[i].Cans), int32(Results[i].BestTime));
	}
	return S;
}

void FCampaign::LoadText(const FString& Text)
{
	for (FResult& R : Results) R = FResult();
	const TCHAR* C = *Text;
	while (*C)
	{
		const TCHAR* Key = C;
		int32 KeyLen = 0;
		while (*C && *C != ':' && *C != ',') { ++C; ++KeyLen; }
		int64 Num[2] = { 0, 0 };
		for (int32 n = 0; n < 2 && *C == ':'; ++n)
		{
			++C;
			while (*C >= '0' && *C <= '9') { Num[n] = FMath::Min<int64>(Num[n] * 10 + (*C - '0'), 1000000); ++C; }
		}
		while (*C && *C != ',') ++C;
		if (*C) ++C;
		for (int32 i = 0; i < Results.Num(); ++i)
		{
			const TCHAR* K = CampMissions()[i].Key;
			int32 k = 0;
			while (k < KeyLen && K[k] && K[k] == Key[k]) ++k;
			if (k != KeyLen || K[k] || !(Num[0] & 1)) continue;      // the other cans only exist together with the first
			Results[i].Cans = uint8(Num[0] & 7);
			Results[i].BestTime = float(Num[1]);
		}
	}
}

// ------------------------------------------------------------------ what is said ---

void FCampaign::Clear()
{
	Queue.Reset();
	QueueAt = QueueKeep = 0;
	bLine = false;
}

void FCampaign::Add(const TArray<FCampLine>& Lines, bool bKeep)
{
	for (const FCampLine& L : Lines) Queue.Add(L);
	if (bKeep) QueueKeep = Queue.Num();
}

void FCampaign::SkipLine()
{
	if (bLine) LineAge = 1000.f;
}

void FCampaign::TickLines(float Dt)
{
	if (bLine)
	{
		LineAge += Dt;
		if (LineAge >= Line.Seconds()) bLine = false;
	}
	if (!bLine && QueueAt < Queue.Num())
	{
		Line = Queue[QueueAt++];
		LineAge = 0.f;
		bLine = true;
	}
}

void FCampaign::Counted(int32 N)
{
	Count = N;
	if (N <= LastCount) return;
	// several at once: the last one is said
	LastCount = N;
	Orders.bChecked = true;
	const TArray<FCampLine>& L = Step().Counted;
	if (N - 1 < L.Num() && QueueAt >= Queue.Num()) Queue.Add(L[N - 1]);
}

// ------------------------------------------------------------------ course of a mission ---

bool FCampaign::Open(int32 M)
{
	if (M < 0 || M >= CampMissions().Num() || !IsOpen(M)) return false;
	Clear();
	Mission = M;
	StepIndex = Checkpoint = 0;
	Phase = ECampPhase::Brief;
	return true;
}

void FCampaign::Play()
{
	if (Phase != ECampPhase::Brief) return;
	Clear();
	Time = 0.f;
	Tries = 1;
	HitsTaken = 0;
	WonCans = 0;
	bBonusLost = bBonusFound = false;
	bSensed = false;
	Checkpoint = 0;
	CheckpointMood = MoodNow = ECampMood::Friendly;
	Phase = ECampPhase::Playing;
	Orders.bHour = true;
	Orders.Hour = Current().Hour;
	Orders.bMood = true;
	Orders.Mood = ECampMood::Friendly;
	EnterStep(0);
}

void FCampaign::Restart()
{
	if (Phase == ECampPhase::Off) return;
	Phase = ECampPhase::Brief;
	Seat.bActive = false;
	Play();
}

void FCampaign::Retry()
{
	if (Phase != ECampPhase::Failed) return;
	Clear();
	++Tries;
	if (Current().Bonus == ECampBonus::FirstTry) bBonusLost = true;
	Phase = ECampPhase::Playing;
	Orders.bMood = true;
	Orders.Mood = MoodNow = CheckpointMood;
	bSensed = false;
	EnterStep(Checkpoint, true);
	// those knocked out before count anew, so there have to be enough of them again
	if (Step().Goal == ECampGoal::Soldiers) Orders.bFreshLaunchers = true;
}

void FCampaign::TryAgain()
{
	if (Phase != ECampPhase::Playing) return;
	Phase = ECampPhase::Failed;
	Retry();
}

void FCampaign::SkipStep()
{
	if (Phase == ECampPhase::Playing && !Orders.bPlace) FinishStep();
}

void FCampaign::Stop()
{
	if (Phase == ECampPhase::Off) return;
	Clear();
	Seat.bActive = false;
	bMarker = false;
	Phase = ECampPhase::Off;
	Orders = FCampOrders();
	Orders.bReleased = true;
}

void FCampaign::EnterStep(int32 Index, bool bAgain)
{
	StepIndex = Index;
	const FCampStep& T = Step();
	if (T.Start.bSet)
	{
		Checkpoint = Index;
		if (bAgain || !T.Start.bOnlyAgain)
		{
			bSensed = false;      // the player is somewhere else from now on
			Orders.bPlace = true;
			Orders.Start = T.Start;
		}
	}
	if (T.Mood != ECampMood::Keep)
	{
		Orders.bMood = true;
		Orders.Mood = MoodNow = T.Mood;
	}
	if (T.Start.bSet) CheckpointMood = MoodNow;
	// what the player has switched off stays off when he tries again
	const bool bKeep = bAgain && T.Goal == ECampGoal::Launchers;
	if (T.bFreshLaunchers && !bKeep) Orders.bFreshLaunchers = true;
	StepTime = HintTime = 0.f;
	Hold = Seen = 0.f;
	HintNext = 0;
	if (!bKeep) Count = LastCount = 0;
	CountOf = T.Goal == ECampGoal::Route ? T.Points.Num() : T.Goal == ECampGoal::Launchers || T.Goal == ECampGoal::Soldiers ? int32(T.Amount) : T.Goal == ECampGoal::Boss ? int32(FFlyingSeat::Spindles) : 0;
	TimeLeft = T.Limit > 0.f ? T.Limit : -1.f;
	bStepNew = true;
	Seat.bActive = false;
	Add(T.Say, T.Goal == ECampGoal::Talk);
}

void FCampaign::FinishStep()
{
	// what was only meant for this goal is not said any more
	TArray<FCampLine> Rest;
	for (int32 i = QueueAt; i < QueueKeep; ++i) Rest.Add(Queue[i]);
	Queue = Rest;
	QueueAt = 0;
	QueueKeep = Queue.Num();
	Add(Step().Done, true);
	Orders.bChecked = true;
	if (StepIndex + 1 < Current().Steps.Num()) EnterStep(StepIndex + 1);
	else Win();
}

void FCampaign::Fail(const FString& Why, const TArray<FCampLine>& Lines, int32& Next)
{
	Phase = ECampPhase::Failed;
	FailText = Why;
	bMarker = false;
	Clear();
	if (Lines.Num()) Queue.Add(Lines[Next++ % Lines.Num()]);
}

bool FCampaign::BonusWon() const
{
	switch (Current().Bonus)
	{
	case ECampBonus::Visit: return bBonusFound;
	case ECampBonus::NoHit: return HitsTaken == 0 && Tries == 1;
	default: return Tries == 1;
	}
}

void FCampaign::Win()
{
	Phase = ECampPhase::Won;
	bMarker = false;
	WonCans = uint8(1 | (Time <= Current().ParTime ? 2 : 0) | (BonusWon() ? 4 : 0));
	FResult& R = Results[Mission];
	R.BestTime = R.Cans ? FMath::Min(R.BestTime, Time) : Time;
	R.Cans |= WonCans;
	Orders.bSave = true;
	Orders.bMood = true;
	Orders.Mood = ECampMood::Friendly;
}

FCampOrders FCampaign::TakeOrders()
{
	const FCampOrders O = Orders;
	Orders = FCampOrders();
	return O;
}

// ------------------------------------------------------------------ goals ---

FVector FCampaign::PlacePos(ECampPlace P, const FCampMap& Map) const
{
	return P == ECampPlace::Boss ? Seat.Middle() : Map[P];
}

namespace
{
	/** Distance of a point from the way of the last frame: a jet covers 5 m between two pictures, a slow PC 20 m. */
	float DistToWay(const FVector& A, const FVector& B, const FVector& P)
	{
		const FVector D = B - A;
		const double L = D.SizeSquared();
		const double T = L > 1e-6 ? FMath::Clamp(FVector::DotProduct(P - A, D) / L, 0.0, 1.0) : 0.0;
		return float((A + D * T - P).Size());
	}
	bool IsVehicle(ECraft C) { return C != ECraft::Walker; }
}

bool FCampaign::GoalReached(float Dt, const FCampSense& S, const FCampMap& Map, const FVector& From)
{
	const FCampStep& T = Step();
	const FVector At = PlacePos(T.Place, Map);
	const float Flat = float((S.Pos - At).Size2D());
	bMarker = T.Place != ECampPlace::None;
	Marker = At;
	MarkerRadius = T.Radius;
	// counts up while it is done, falls back quickly when it is interrupted
	auto Holding = [&](bool b, float Seconds)
	{
		Hold = b ? Hold + Dt / FMath::Max(Seconds, 0.01f) : FMath::Max(Hold - Dt * 1.5f, 0.f);
		return Hold >= 1.f;
	};
	switch (T.Goal)
	{
	case ECampGoal::Talk: return !bLine && QueueAt >= Queue.Num();
	case ECampGoal::Height: return !S.bOnGround && S.Agl >= T.Amount;
	case ECampGoal::Reach: return Flat <= T.Radius && (T.MaxAgl <= 0.f || S.Agl <= T.MaxAgl);
	case ECampGoal::Route:
	{
		int32 N = Count;
		while (N < T.Points.Num())
		{
			const FCampPoint& P = T.Points[N];
			const FVector Q = PlacePos(P.From, Map) + P.Offset;
			if (DistToWay(From, S.Pos, Q) > P.Radius) break;
			++N;
		}
		Counted(N);
		if (N >= T.Points.Num()) return true;
		bMarker = true;
		Marker = PlacePos(T.Points[N].From, Map) + T.Points[N].Offset;
		MarkerRadius = T.Points[N].Radius;
		return false;
	}
	case ECampGoal::Land: return Holding(IsVehicle(S.Craft) && S.bOnGround && Flat <= T.Radius && S.Vel.Size() < 0.6, 0.6f);
	case ECampGoal::GetOut: return S.Craft == ECraft::Walker;
	case ECampGoal::GetIn: return S.Craft != ECraft::Walker && S.Craft != ECraft::Toy && S.Craft != ECraft::RcCar;
	case ECampGoal::Use:
		return Holding(Flat <= T.Radius && FMath::Abs(S.Pos.Z - At.Z) < 6.0 && (S.Craft == ECraft::Walker ? S.bUse : S.Vel.Size() < 0.5), T.Amount);
	case ECampGoal::Still:
		if (S.Vel.Size() > 0.4) { Hold = 0.f; return false; }
		return Holding(true, T.Amount);
	case ECampGoal::Photo:
	{
		const FVector D = At - S.Pos;
		const double L = D.Size();
		const bool bSees = L < T.Radius && L > 1.0 && FVector::DotProduct(D, S.View) > L * 0.97;      // 14 degrees
		if (!Holding(bSees, T.Amount)) return false;
		Orders.bPhoto = true;
		return true;
	}
	case ECampGoal::Launchers: Counted(FMath::Min(S.LaunchersOff, CountOf)); return S.LaunchersOff >= CountOf;
	case ECampGoal::Soldiers: Counted(FMath::Min(S.SoldiersOut - SoldiersBefore, CountOf)); return S.bGaveUp || S.SoldiersOut - SoldiersBefore >= CountOf;
	case ECampGoal::Leave: bMarker = false; return Flat >= T.Radius;
	case ECampGoal::Touch: return DistToWay(From, S.Pos, At) <= T.Radius;
	case ECampGoal::Boss: Counted(FFlyingSeat::Spindles - Seat.Left()); return Seat.IsBeaten();
	}
	return false;
}

void FCampaign::Tick(float Dt, const FCampSense& S, const FCampMap& Map)
{
	if (Phase == ECampPhase::Off || Phase == ECampPhase::Brief) return;
	TickLines(Dt);
	if (Phase != ECampPhase::Playing) return;
	// the game has not carried out the last move yet: what it reports is still the old place
	if (Orders.bPlace) return;

	if (!bSensed)
	{
		bSensed = true;
		LastPos = S.Pos;
		HitsBefore = S.Hits;
		bWasOff = S.bDown;      // a wreck from before does not count
	}
	const FVector From = LastPos;
	LastPos = S.Pos;
	Time += Dt;
	StepTime += Dt;
	if (bStepNew)
	{
		bStepNew = false;
		SoldiersBefore = S.SoldiersOut;
		Beans = 0.f;
		if (Step().Goal == ECampGoal::Boss) Seat.Start(Map[ECampPlace::Island]);
	}
	if (S.Hits > HitsBefore) HitsTaken += S.Hits - HitsBefore;
	HitsBefore = S.Hits;
	if (Seat.bActive)
	{
		const int32 N = Seat.Tick(Dt, S.Pos, S.Vel);
		HitsTaken += N;
		Beans = FMath::Max(Beans - WipedPerSecond * Dt, 0.f) + BeansPerTin * (N > 0);
		if (Beans >= 1.f) { Fail(TEXT("Die Scheibe ist voller Bohnen. Du siehst nur noch Mittagessen."), CampDownLines(), DownNext); return; }
	}
	const FCampMission& M = Current();
	if (M.Bonus == ECampBonus::NoHit && HitsTaken > 0) bBonusLost = true;
	if (M.Bonus == ECampBonus::Visit && !bBonusFound && (S.Pos - Map[M.BonusPlace]).Size() <= M.BonusRadius)
	{
		bBonusFound = true;
		Orders.bChecked = true;
	}

	if (!S.bDown) bWasOff = false;
	if (S.bDown && !bWasOff && S.Craft != ECraft::Toy && S.Craft != ECraft::RcCar)
	{
		// reaching the button with the last swing counts, everything else starts again
		Fail(TEXT("Das war nichts. Omas Kaffee ist noch warm, also gleich noch einmal."), CampDownLines(), DownNext);
		return;
	}

	const int32 StepBefore = StepIndex;
	if (GoalReached(Dt, S, Map, From)) { FinishStep(); return; }
	if (StepIndex != StepBefore) return;
	const FCampStep& T = Step();

	if (T.Ceiling > 0.f)
	{
		const bool bHigh = -S.Pos.Z > T.Ceiling;
		Seen = FMath::Clamp(Seen + (bHigh ? Dt / SeenSeconds : -Dt / SeenSeconds), 0.f, 1.f);
		if (Seen >= 1.f) { Fail(TEXT("Zu hoch geflogen: Das Radar hat dich gesehen."), CampSeenLines(), SeenNext); return; }
	}
	if (T.Limit > 0.f)
	{
		TimeLeft = FMath::Max(T.Limit - StepTime, 0.f);
		if (TimeLeft <= 0.f) { Fail(T.FailText, CampDownLines(), DownNext); return; }
	}
	if (T.Hints.Num() && !bLine && QueueAt >= Queue.Num())
	{
		HintTime += Dt;
		if (HintTime > HintSeconds)
		{
			HintTime = 0.f;
			Queue.Add(T.Hints[HintNext++ % T.Hints.Num()]);
		}
	}
}

FString FCampaign::Describe() const
{
	static const TCHAR* const Names[] = { TEXT("off"), TEXT("brief"), TEXT("playing"), TEXT("failed"), TEXT("won") };
	if (Phase == ECampPhase::Off) return Names[0];
	return FString::Printf(TEXT("%s %s/%s %d/%d t=%.0f try=%d hits=%d hold=%.2f"), Names[int32(Phase)], Current().Key, Step().Key, Count, CountOf, Time, Tries, HitsTaken, Hold);
}

// ------------------------------------------------------------------ the flying seat ---

void FFlyingSeat::Start(const FVector& IslandCentre)
{
	*this = FFlyingSeat();
	bActive = true;
	Centre = IslandCentre;
	for (float& H : Health) H = SpindleHealth;
	Reload = 8.f;
	Tick(0.f, FVector(1e7, 0, 0), FVector::ZeroVector);
}

int32 FFlyingSeat::Left() const
{
	int32 N = 0;
	for (float H : Health) if (H > 0.f) ++N;
	return N;
}

FVector FFlyingSeat::SpindlePos(int32 I) const
{
	// Pos = middle of its base; the spindles stand 3 m from there, times its size
	static const FVector Body[Spindles] = { FVector(3, -3, 0), FVector(3, 3, 0), FVector(-3, 0, 0) };
	const FQuat Q = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(HeadingDeg)) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(PitchDeg)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(RollDeg));
	return Pos + Q.RotateVector(Body[I] * double(Size));
}

int32 FFlyingSeat::Tick(float Dt, const FVector& Player, const FVector& PlayerVel)
{
	if (!bActive) return 0;
	const int32 N = Left();
	Time += Dt;
	Tumble = FMath::Max(Tumble - Dt, 0.f);
	// a large figure of eight round the island, above its summit (262 m); faster and wilder with every spindle it loses
	Wild = FMath::FInterpTo(Wild, float(3 - N), Dt, 0.6f);
	const float Speed = N == 3 ? 75.f : N == 2 ? 95.f : 115.f;
	constexpr float Rn = 1500.f, Re = 2100.f;
	const FVector Slope(Rn * 2.f * FMath::Cos(2.f * Way), Re * FMath::Cos(Way), 0);      // m per radian
	Way += Speed * Dt / FMath::Max(float(Slope.Size()), 300.f);
	const FVector Before = Pos;
	Pos = Centre + FVector(Rn * FMath::Sin(2.f * Way), Re * FMath::Sin(Way), 0);
	Pos.Z = -(620.f + 120.f * FMath::Sin(Time * 0.23f) + Wild * 25.f * FMath::Sin(Time * 1.1f));
	if (Dt > 0.f) Vel = (Pos - Before) / Dt;
	HeadingDeg = FMath::RadiansToDegrees(float(FMath::Atan2(Slope.Y, Slope.X)));
	// it hangs towards the corner that is missing, and wobbles
	const float Fl = Health[0] > 0.f ? 0.f : 1.f, Fr = Health[1] > 0.f ? 0.f : 1.f, Bk = Health[2] > 0.f ? 0.f : 1.f;
	const float Wob = Tumble > 0.f ? 25.f * FMath::Sin(Time * 7.f) * Tumble / 5.f : 0.f;
	PitchDeg = FMath::FInterpTo(PitchDeg, -12.f * (Fl + Fr) + 22.f * Bk + 4.f * FMath::Sin(Time * 1.3f), Dt, 1.5f);
	RollDeg = FMath::FInterpTo(RollDeg, 20.f * (Fr - Fl) + 4.f * FMath::Sin(Time * 0.9f) + Wob, Dt, 3.f);

	// tins, thrown to where the player will be if it flies straight on
	const FVector From = Middle();
	const float Dist = float((Player - From).Size());
	Warning = 0.f;
	if (N > 0 && Tumble <= 0.f && Dist < ThrowsWithin)
	{
		Reload -= Dt;
		Warning = FMath::Clamp(1.f - Reload / 1.5f, 0.f, 1.f);
		if (Reload <= 0.f)
		{
			Reload = N == 3 ? 7.f : N == 2 ? 5.5f : 4.5f;
			// time to meet: |Player + V t - From| = TinSpeed t, in a few steps; not if the player flies away too fast
			float T = Dist / TinSpeed;
			for (int32 i = 0; i < 8; ++i) T = FMath::Min(float((Player + PlayerVel * T - From).Size()) / TinSpeed, TinLife);
			const FVector Aim = (Player + PlayerVel * T - From).GetSafeNormal();
			FVector Side = FVector::CrossProduct(Aim, FVector(0, 0, 1)).GetSafeNormal();
			for (int32 i = -(4 - N) / 2; i <= (4 - N) / 2; ++i)      // one, then three beside each other
			{
				const FVector Dir = (Aim + Side * (0.07 * i)).GetSafeNormal();
				Tins.Add({ From, Dir * TinSpeed, 0.f });
			}
		}
	}
	int32 Hits = 0;
	TArray<FTin> Flying;
	for (const FTin& Old : Tins)
	{
		FTin C = Old;
		// in the player's view the tin moves by the difference of both ways
		const FVector A = C.Pos - (Player - PlayerVel * Dt);
		C.Pos += C.Vel * Dt;
		C.Age += Dt;
		const FVector B = C.Pos - Player;
		if (DistToWay(A, B, FVector::ZeroVector) < TinRadius) { ++Hits; continue; }
		if (C.Age < TinLife && C.Pos.Z < 0.0) Flying.Add(C);
	}
	Tins = Flying;
	return Hits;
}

bool FFlyingSeat::Hit(const FVector& At, float Damage)
{
	if (!bActive || Tumble > 0.f) return false;
	int32 Best = -1;
	double BestD = 1e18;
	for (int32 i = 0; i < Spindles; ++i)
	{
		if (Health[i] <= 0.f) continue;
		const double D = (SpindlePos(i) - At).SizeSquared();
		if (D < BestD) { BestD = D; Best = i; }
	}
	if (Best < 0) return false;
	Health[Best] = FMath::Max(Health[Best] - Damage, 0.f);
	if (Health[Best] > 0.f) return false;
	Tumble = 5.f;
	Tins.Reset();
	return true;
}

// The rules of the arcade fight on foot (FootRules.h): a game, made-up numbers, nothing here knows the world or draws anything.
#include "FootRules.h"

namespace
{
	FVector Flat(const FVector& V) { return FVector(V.X, V.Y, 0.0).GetSafeNormal(); }
	float YawOf(const FVector& D) { return FMath::RadiansToDegrees(FMath::Atan2(float(D.Y), float(D.X))); }
	FVector Along(float YawDeg) { const float A = FMath::DegreesToRadians(YawDeg); return FVector(FMath::Cos(A), FMath::Sin(A), 0.0); }
	/** Any direction within a cone; more of them in its middle. */
	FVector Within(const FVector& Dir, float Deg, FRandomStream& R)
	{
		const FVector Side = (FMath::Abs(Dir.Z) < 0.95 ? FVector::CrossProduct(FVector(0, 0, 1), Dir) : FVector(0, 1, 0)).GetSafeNormal(), Up = FVector::CrossProduct(Dir, Side);
		const float A = R.FRandRange(0.f, 2.f * PI), T = FMath::Tan(FMath::DegreesToRadians(Deg * R.FRand()));
		return (Dir + (Side * FMath::Cos(A) + Up * FMath::Sin(A)) * T).GetSafeNormal();
	}
	/** Distance along the ray to a ball, < 0 = beside it. */
	double RayBall(const FVector& From, const FVector& Dir, const FVector& C, double R)
	{
		const FVector To = C - From;
		const double Far = To | Dir, Off = To.SizeSquared() - Far * Far;
		return Far < 0.0 || Off > R * R ? -1.0 : FMath::Max(Far - FMath::Sqrt(R * R - Off), 0.0);
	}
	float Toughness(EFootKind K) { return K == EFootKind::Heavy ? 3.f : K == EFootKind::Officer ? 2.f : 1.f; }
	int32 SlotOf(EFootWeapon W) { return W == EFootWeapon::Blunderbuss ? 1 : 0; }
}

const FFootRules::FWeapon& FFootRules::Of(EFootWeapon W)
{
	//                                    full every  reload dmg    head   near   spread aim  bloom  kick  balls
	static const FWeapon Rifle       = { 30, 0.10f, 1.4f, 0.26f, 0.55f, 0.26f, 0.9f, 0.25f, 0.28f, 0.35f, 1 };
	static const FWeapon Blunderbuss = {  6, 0.75f, 2.0f, 0.07f, 0.12f, 0.20f, 4.2f, 2.8f, 0.f, 1.f, 8 };
	return W == EFootWeapon::Blunderbuss ? Blunderbuss : Rifle;
}

FFootEvent& FFootRules::Tell(FFootEvent::EKind Kind, const FVector& At, const FVector& Dir)
{
	FFootEvent& E = Events.AddDefaulted_GetRef();
	E.Kind = Kind;
	E.At = At;
	E.Dir = Dir;
	return E;
}

void FFootRules::Say(const TCHAR* What, const FVector& At, int32 Who)
{
	FFootEvent& E = Tell(FFootEvent::Say, At);
	E.What = FName(What);
	E.Number = Who;
}

void FFootRules::SetPhase(EFootPhase New)
{
	if (New == Phase) return;
	FFootEvent& E = Tell(FFootEvent::Phase);
	E.Old = Phase;
	E.New = New;
	Phase = New;
}

void FFootRules::Reset()
{
	Enemies.Reset();
	Minds.Reset();
	Shots.Reset();
	Player = FFootPlayer();
	Wave = ToCome = 0;
	SlowLeft = Bloom = Cool = 0.f;
	Ammo[0] = Of(EFootWeapon::Rifle).Full;
	Ammo[1] = Of(EFootWeapon::Blunderbuss).Full;
	Next = EFootWeapon::Rifle;
	Player.Rounds = Player.RoundsFull = Ammo[0];
	Player.Coconuts = FullCoconuts;
	Player.OutToWin = AllWaves();
	SetPhase(EFootPhase::Off);
}

void FFootRules::Start(uint32 Seed)
{
	if (Phase != EFootPhase::Off) return;
	Rng.Initialize(int32(Seed));
	Player.Health = 1.f;
	GraceLeft = Grace;
	PauseLeft = NextOne = 0.f;
	SetPhase(EFootPhase::Fight);
	Say(TEXT("spotted"), Now.Eye);
}

void FFootRules::Leave()
{
	if (Phase == EFootPhase::Off || Phase == EFootPhase::Won) return;
	// who was up comes again later, who was knocked out stays out
	ToCome += Up();
	Enemies.Reset();
	Minds.Reset();
	Shots.Reset();
	Player.Combo = 0;
	Player.ComboLeft = SlowLeft = 0.f;
	SetPhase(EFootPhase::Off);
}

int32 FFootRules::Up() const
{
	int32 N = 0;
	for (const FFootEnemy& E : Enemies) N += E.IsUp();
	return N;
}

int32 FFootRules::Aiming() const
{
	int32 N = 0;
	for (const FMind& M : Minds) N += M.bAims;
	return N;
}

void FFootRules::Slow(float Seconds, float To)
{
	if (Seconds <= SlowLeft) return;
	SlowLeft = Seconds;
	SlowTo = To;
}

void FFootRules::Step(float Dt, float RealDt, const FFootInput& In)
{
	Events.Reset();
	Now = In;
	SlowLeft = FMath::Max(SlowLeft - RealDt, 0.f);
	if (Phase == EFootPhase::Off) return;
	SinceKo += Dt;
	ShoutIn -= Dt;
	if (Phase != EFootPhase::Down) Guns(Dt);
	else if ((DownLeft -= Dt) <= 0.f)
	{
		// he wakes up beside his aircraft; the others start again from their doors
		ToCome += Up();
		for (int32 I = Enemies.Num() - 1; I >= 0; --I) if (Enemies[I].IsUp()) { Enemies.RemoveAt(I); Minds.RemoveAt(I); }
		Shots.Reset();
		Player.Health = 1.f;
		Player.SinceHurt = 99.f;
		GraceLeft = Grace;
		Tell(FFootEvent::Wake);
		SetPhase(EFootPhase::Fight);
	}
	Heal(Dt);
	if (Phase == EFootPhase::Fight) Send(Dt);
	for (int32 I = 0; I < Enemies.Num(); ++I) Think(I, Dt);
	Fly(Dt);
	EFootPart Part;
	FVector At;
	Player.bOnEnemy = Phase == EFootPhase::Fight && Seek(In.Eye, In.Look, 0.f, Range, Part, At) != INDEX_NONE && World.IsFree(In.Eye, At);
}

// ------------------------------------------------------------------ the player's weapons ---

void FFootRules::Guns(float Dt)
{
	FFootPlayer& P = Player;
	P.SinceShot += Dt;
	P.Kick = FMath::Max(P.Kick - Dt * (P.Weapon == EFootWeapon::Blunderbuss ? 2.2f : 6.f), 0.f);
	Cool = FMath::Max(Cool - Dt, 0.f);
	Bloom = FMath::Max(Bloom - Dt * 3.5f, 0.f);
	if (P.ComboLeft > 0.f && (P.ComboLeft -= Dt) <= 0.f) { P.ComboLeft = 0.f; P.Combo = 0; }

	EFootWeapon Want = Next;
	if (Now.Switch) Want = Next == EFootWeapon::Rifle ? EFootWeapon::Blunderbuss : EFootWeapon::Rifle;
	if (Now.Choose == 0) Want = EFootWeapon::Rifle;
	if (Now.Choose == 1) Want = EFootWeapon::Blunderbuss;
	if (Want != Next)
	{
		Next = Want;
		P.Reload = 0.f;
		P.Switch = 0.001f;
		Say(TEXT("switch"), Now.Eye);
	}
	if (P.Switch > 0.f)
	{
		P.Switch += Dt / SwitchTime;
		if (P.Switch >= 0.5f) P.Weapon = Next;      // down with the old one, up with the new one
		if (P.Switch >= 1.f) P.Switch = 0.f;
	}
	const int32 Slot = SlotOf(P.Weapon);
	const FWeapon& W = Of(P.Weapon);
	P.RoundsFull = W.Full;
	if (P.Reload > 0.f)
	{
		P.Reload += Dt / W.Reload;
		if (P.Reload >= 1.f) { P.Reload = 0.f; Ammo[Slot] = W.Full; }
	}
	else if (P.Switch <= 0.f && Ammo[Slot] < W.Full && (Now.bReload || (Ammo[Slot] == 0 && P.SinceShot > 0.25f)))
	{
		P.Reload = 0.001f;
		Say(TEXT("reload"), Now.Eye);
	}
	P.Aim = FMath::Clamp(P.Aim + (Now.bAim && P.Reload <= 0.f && !Now.bRunning ? Dt : -Dt) / 0.14f, 0.f, 1.f);
	const float Moving = FMath::Clamp(float(Now.Vel.Size2D()) / 650.f, 0.f, 1.f);
	P.Spread = FMath::Lerp(W.Spread + Moving * 0.9f, W.SpreadAim + Moving * 0.3f, P.Aim) + Bloom;

	const bool bReady = P.Switch <= 0.f && P.Reload <= 0.f && Ammo[Slot] > 0;
	if (bReady && Cool <= 0.f && (Now.bFire || Now.bFirePressed))
	{
		--Ammo[Slot];
		Shoot(P.Weapon);
		if (Ammo[Slot] == 0) Say(TEXT("empty"), Now.Eye);
	}
	else if (Now.bFirePressed && !bReady) Say(TEXT("dry"), Now.Eye);
	P.Rounds = Ammo[Slot];
	if (!Now.bThrow) return;
	if (P.Coconuts > 0) Throw();
	else Say(TEXT("dry"), Now.Eye);
}

int32 FFootRules::Seek(const FVector& From, const FVector& Dir, float HelpDeg, float Most, EFootPart& Part, FVector& At) const
{
	int32 Best = INDEX_NONE;
	double Near = Most;
	for (int32 I = 0; I < Enemies.Num(); ++I)
	{
		const FFootEnemy& E = Enemies[I];
		if (!E.IsUp()) continue;
		auto Try = [&](const FVector& C, float R, EFootPart What)
		{
			const double D = RayBall(From, Dir, C, R);
			if (D < 0.0 || D >= Near) return;
			Near = D;
			Best = I;
			Part = What;
			At = From + Dir * D;
		};
		Try(E.Head, HeadR, EFootPart::Head);
		Try(E.Chest, ChestR, EFootPart::Body);
		Try(E.Hips, HipsR, EFootPart::Body);
		Try((E.Hips + E.Pos) * 0.5, LegR, EFootPart::Legs);
	}
	if (Best != INDEX_NONE || HelpDeg <= 0.f) return Best;
	// nobody in the line: the one it passes closest, if that is nearly a hit; to the head only if it passes there
	double Least = 1e9;
	const double Slope = FMath::Tan(FMath::DegreesToRadians(HelpDeg));
	for (int32 I = 0; I < Enemies.Num(); ++I)
	{
		const FFootEnemy& E = Enemies[I];
		if (!E.IsUp()) continue;
		for (int32 K = 0; K < 2; ++K)
		{
			const FVector To = (K ? E.Head : E.Chest) - From;
			const double Far = To | Dir, R = K ? HeadR : ChestR;
			if (Far < 50.0 || Far > Most) continue;
			const double Off = FMath::Sqrt(FMath::Max(To.SizeSquared() - Far * Far, 0.0)) - R;
			if (Off > FMath::Min(Far * Slope, double(AimHelpNear)) || Off >= Least) continue;
			Least = Off;
			Best = I;
			Part = K ? EFootPart::Head : EFootPart::Body;
			At = From + To - To.GetSafeNormal() * R;
		}
	}
	return Best;
}

void FFootRules::Shoot(EFootWeapon Which)
{
	const FWeapon& W = Of(Which);
	const FVector Right = FVector::CrossProduct(FVector(0, 0, 1), Now.Look).GetSafeNormal();
	const FVector Muzzle = Now.Eye + Now.Look * 60.0 + Right * (14.0 * (1.f - Player.Aim)) - FVector(0, 0, 12.0);
	Tell(FFootEvent::Fire, Muzzle, Now.Look).Weapon = Which;
	Cool = W.Every;
	Player.SinceShot = 0.f;
	Player.Kick = FMath::Min(Player.Kick + W.Kick, 1.f);

	// the balls of one shot count together: one marker, one sound, one number for each enemy
	struct FSum { int32 Id = 0; float Damage = 0.f; int32 Heads = 0; EFootPart Part = EFootPart::Body; FVector At, Dir; };
	TArray<FSum> Sums;
	for (int32 K = 0; K < W.Balls; ++K)
	{
		const FVector Dir = Within(Now.Look, Player.Spread, Rng);
		FVector At, Normal;
		FName What;
		EFootPart Part = EFootPart::Body;
		const int32 I = Seek(Now.Eye, Dir, W.Balls == 1 ? AimHelp : 0.4f, Range, Part, At);
		if (I != INDEX_NONE && World.IsFree(Now.Eye, At))
		{
			const FFootEnemy& E = Enemies[I];
			const float Far = FMath::Clamp((float(FVector::Dist(Now.Eye, At)) - 700.f) / 1800.f, 0.f, 1.f), Body = FMath::Lerp(W.Near, W.Damage, Far);
			const float D = Part == EFootPart::Head ? (W.Balls > 1 ? FMath::Lerp(0.26f, W.Head, Far) : W.Head) : Part == EFootPart::Legs ? 0.8f * Body : Body;
			FSum* S = Sums.FindByPredicate([&](const FSum& X) { return X.Id == E.Id; });
			if (!S)
			{
				S = &Sums.AddDefaulted_GetRef();
				S->Id = E.Id;
				S->Part = Part;
				S->At = At;
				S->Dir = (At - Now.Eye).GetSafeNormal();
			}
			S->Damage += D;
			S->Heads += Part == EFootPart::Head;
			if (W.Balls > 1) S->Part = S->Heads >= 3 ? EFootPart::Head : EFootPart::Body;
		}
		else if (World.Trace && World.Trace(Now.Eye, Now.Eye + Dir * Range, At, Normal, What))
		{
			FFootEvent& E = Tell(FFootEvent::Impact, At, Normal);
			E.What = What;
			E.Weapon = Which;
		}
		else At = Now.Eye + Dir * Range;
		// a thin streak, only to be seen; gone at the age of 0
		FFootShot& S = Shots.AddDefaulted_GetRef();
		S.Id = NextShot++;
		S.Weapon = Which;
		S.Pos = Muzzle;
		S.Vel = (At - Muzzle).GetSafeNormal() * 22000.0;
		S.Age = -float(FVector::Dist(At, Muzzle)) / 22000.f;
	}
	for (const FSum& S : Sums) Hurt(S.Id, S.Part, S.Damage, Which, S.At, S.Dir);
	Bloom = FMath::Min(Bloom + W.Bloom, 1.8f);
}

void FFootRules::Throw()
{
	--Player.Coconuts;
	FFootShot& S = Shots.AddDefaulted_GetRef();
	S.Id = NextShot++;
	S.Weapon = EFootWeapon::Coconut;
	S.Pos = Now.Eye + Now.Look * 40.0;
	S.Vel = Now.Look * ThrowSpeed + FVector(0, 0, ThrowUp) + Now.Vel * 0.5;
	Say(TEXT("throw"), S.Pos);
}

void FFootRules::Hurt(int32 Id, EFootPart Part, float Damage, EFootWeapon W, const FVector& At, const FVector& Dir)
{
	const int32 I = Enemies.IndexOfByPredicate([Id](const FFootEnemy& X) { return X.Id == Id; });
	if (I == INDEX_NONE || !Enemies[I].IsUp()) return;
	FFootEnemy& E = Enemies[I];
	FFootHit H;
	H.Enemy = Id;
	H.Part = Part;
	H.Weapon = W;
	H.At = At;
	H.Dir = Dir;
	H.Damage = Damage;
	H.bHelmetOff = Part == EFootPart::Head && E.bHelmet;
	if (H.bHelmetOff) E.bHelmet = false;
	E.Health -= Damage / Toughness(E.Kind);
	if (E.Health < 0.02f) E.Health = 0.f;
	H.bOut = E.Health <= 0.f;
	H.Points = Part == EFootPart::Head ? 25 : 10;
	if (H.bOut)
	{
		++Player.Combo;
		++Player.Out;
		Player.ComboLeft = ComboTime;
		H.Points += 100 * Player.Combo + (Part == EFootPart::Head ? 50 : 0) + (E.Kind == EFootKind::Soldier ? 0 : 150);
		if (Player.Combo % CoconutEvery == 0) Player.Coconuts = FMath::Min(Player.Coconuts + 1, FullCoconuts);
		E.Vel = Flat(Dir) * (W == EFootWeapon::Rifle ? 180.f : 520.f);
		Do(I, EFootDo::Tumble);
		if (ToCome == 0 && Up() == 0) Slow(0.6f, 0.25f);      // the last of a wave
		else Slow(SinceKo < 1.f ? 0.05f : 0.12f, 0.3f);
		SinceKo = 0.f;
	}
	else
	{
		// a heavy one only jerks at the head or when it is a lot at once, and nobody is held in it for ever
		const bool bJerk = E.Kind == EFootKind::Soldier || Part == EFootPart::Head || Damage > 0.5f;
		if (bJerk && (E.Do != EFootDo::Flinch || E.DoFor > 0.12f))
		{
			if (E.Do != EFootDo::Flinch) Minds[I].After = E.Do == EFootDo::Run ? EFootDo::Run : EFootDo::Hide;
			E.Vel = Flat(Dir) * (W == EFootWeapon::Rifle ? 60.f : 320.f);
			Do(I, EFootDo::Flinch);
		}
	}
	H.Combo = Player.Combo;
	Player.Points += H.Points;
	Tell(FFootEvent::Hit, At, Dir).HitInfo = H;
}

void FFootRules::Bang(const FVector& At)
{
	Tell(FFootEvent::Blast, At).Amount = BlastRadius * 0.01f;
	const TArray<FFootEnemy> Before = Enemies;
	for (const FFootEnemy& E : Before)
	{
		const float D = float(FVector::Dist(E.Chest, At)) / BlastRadius;
		if (!E.IsUp() || D >= 1.f || !World.IsFree(At + FVector(0, 0, 40), E.Chest)) continue;
		Hurt(E.Id, EFootPart::Body, FMath::Lerp(1.7f, 0.45f, FMath::SmoothStep(0.45f, 1.f, D)), EFootWeapon::Coconut, E.Chest, (E.Chest - At).GetSafeNormal());
	}
}

void FFootRules::Fly(float Dt)
{
	const FVector Shins = Now.Feet + FVector(0, 0, 35);
	for (int32 I = Shots.Num() - 1; I >= 0; --I)
	{
		FFootShot& S = Shots[I];
		S.Age += Dt;
		const FVector From = S.Pos;
		FVector To = From + S.Vel * Dt, At, Normal;
		FName What;
		bool bGone = false;
		if (S.bEnemy)
		{
			// the player: a post from the shins to the eyes
			FVector A, B;
			FMath::SegmentDistToSegment(From, To, Shins, Now.Eye, A, B);
			const double D = FVector::Dist(A, B);
			if (World.Trace && World.Trace(From, To, At, Normal, What) && FVector::DistSquared(From, At) < FVector::DistSquared(From, A))
			{
				Tell(FFootEvent::Impact, At, Normal).What = What;
				bGone = true;
			}
			else if (D < BallRadius + 24.f)
			{
				if (Phase == EFootPhase::Fight) HurtPlayer(From - S.Vel.GetSafeNormal() * 300.0, BallDamage);
				bGone = true;
			}
			else if (D < 150.0 && !S.bPassed) { S.bPassed = true; Say(TEXT("near_miss"), A); }
			bGone |= S.Age > BallLife;
		}
		else if (S.Weapon == EFootWeapon::Coconut)
		{
			S.Vel.Z -= Gravity * Dt;
			bool bBang = S.Age > Fuse;
			if (World.Trace && World.Trace(From, To, At, Normal, What))
			{
				FFootEvent& E = Tell(FFootEvent::Impact, At, Normal);
				E.What = What;
				E.Weapon = EFootWeapon::Coconut;
				S.Vel = (S.Vel - Normal * (2.0 * (S.Vel | Normal))) * 0.42;
				To = At + Normal * 8.0;
			}
			for (const FFootEnemy& E : Enemies) bBang |= E.IsUp() && (FVector::Dist(To, E.Chest) < 60.0 || FVector::Dist(To, E.Hips) < 55.0 || FVector::Dist(To, E.Head) < 40.0);
			if (bBang) { Shots.RemoveAt(I); Bang(To); continue; }
		}
		else bGone = S.Age >= 0.f;
		if (bGone) Shots.RemoveAt(I);
		else S.Pos = To;
	}
}

// ------------------------------------------------------------------ the player's health ---

void FFootRules::HurtPlayer(const FVector& From, float Damage)
{
	Player.Health = FMath::Max(Player.Health - Damage, 0.f);
	Player.SinceHurt = 0.f;
	Tell(FFootEvent::Hurt, From).Amount = Damage;
	if (Player.Health > 0.01f) return;
	Player.Health = 0.f;
	Player.Combo = 0;
	Player.ComboLeft = Player.Reload = Player.Switch = 0.f;
	Player.Weapon = Next;
	DownLeft = DownTime;
	SetPhase(EFootPhase::Down);
}

void FFootRules::Heal(float Dt)
{
	Player.SinceHurt += Dt;
	if (Phase != EFootPhase::Down && Player.SinceHurt > HealAfter) Player.Health = FMath::Min(Player.Health + HealRate * Dt, 1.f);
}

// ------------------------------------------------------------------ the enemies ---

void FFootRules::Send(float Dt)
{
	if (GraceLeft > 0.f) { GraceLeft -= Dt; return; }
	if (ToCome == 0 && Up() == 0)
	{
		if (Wave >= Waves) { SetPhase(EFootPhase::Won); Say(TEXT("giveup"), Now.Eye); return; }
		if (Wave > 0)
		{
			if (PauseLeft <= 0.f) PauseLeft = Pause;
			if ((PauseLeft -= Dt) > 0.f) return;
		}
		PauseLeft = NextOne = 0.f;
		ToCome = WaveSize(++Wave);
		Tell(FFootEvent::Wave).Number = Wave;
	}
	if (ToCome == 0 || Up() >= MostUp || (NextOne -= Dt) > 0.f) return;
	// heavy ones from the second wave on, the officer comes last
	const EFootKind Kind = Wave == Waves && ToCome == 1 ? EFootKind::Officer : Wave >= 2 && (ToCome == 4 || ToCome == 8) ? EFootKind::Heavy : EFootKind::Soldier;
	const bool bCame = Bring(Kind);
	if (bCame) --ToCome;
	NextOne = bCame ? Rng.FRandRange(0.5f, 1.5f) : 0.3f;
}

int32 FFootRules::Put(EFootKind Kind, const FVector& At)
{
	FFootEnemy& E = Enemies.AddDefaulted_GetRef();
	E.Id = NextId++;
	E.Kind = Kind;
	E.Pos = At;
	E.YawDeg = YawOf(Now.Feet - At);
	Minds.AddDefaulted();
	Pose(E);
	return E.Id;
}

bool FFootRules::Entry(FVector& P)
{
	// a door near enough to be there soon, but not right in front of his nose
	int32 Best = INDEX_NONE;
	double Least = 1e18;
	for (int32 K = 0; K < World.Doors.Num(); ++K)
	{
		const FVector& D = World.Doors[K];
		const double Far = FVector::Dist2D(D, Now.Feet);
		if (Far < 1500.0 || Far > 12000.0) continue;
		const bool bSeen = Far < 6000.0 && (Flat(D - Now.Eye) | Flat(Now.Look)) > 0.6 && World.IsFree(Now.Eye, D + FVector(0, 0, 120));
		const double Score = FMath::Abs(Far - 3500.0) + (bSeen ? 3000.0 : 0.0) + Rng.FRandRange(0.f, 2500.f);
		if (Score < Least) { Least = Score; Best = K; }
	}
	if (Best != INDEX_NONE)
	{
		P = World.Doors[Best];
		if (World.Stand) World.Stand(P);
	}
	else
	{
		// out in the open, far from every house: from 45 to 70 m away, unseen if possible
		P = Now.Feet + Along(Rng.FRandRange(0.f, 360.f)) * Rng.FRandRange(4500.f, 7000.f);
		if (World.Stand && !World.Stand(P)) return false;
		if (World.IsFree(Now.Eye, P + FVector(0, 0, 150)) && (Flat(P - Now.Feet) | Flat(Now.Look)) > 0.3) return false;
	}
	return true;
}

bool FFootRules::Bring(EFootKind Kind)
{
	FVector P;
	if (!Entry(P)) return false;
	Put(Kind, P);
	if (FindCover(Enemies.Num() - 1)) { Tries = 0; return true; }
	// no way to the player from there: another door in a moment; after many tries he comes anyway
	if (++Tries > 20) { Tries = 0; return true; }
	Enemies.Pop();
	Minds.Pop();
	return false;
}

void FFootRules::Do(int32 I, EFootDo What)
{
	FFootEnemy& E = Enemies[I];
	E.Do = What;
	E.DoFor = 0.f;
	E.bCrouched = What == EFootDo::Hide;
	Minds[I].bAims = What == EFootDo::Aim || What == EFootDo::Shoot;
}

/** A place 9 to 32 m from the player where something hides a crouching man and lets a standing one shoot over it. */
bool FFootRules::FindCover(int32 I)
{
	const FFootEnemy& E = Enemies[I];
	FMind& M = Minds[I];
	FVector Best = FVector::ZeroVector;
	double Least = 1e18;
	const float Yaw = YawOf(E.Pos - Now.Feet);
	for (int32 K = 0; K < 14; ++K)
	{
		// round the player, rather on the side where he is
		FVector P = Now.Feet + Along(Yaw + Rng.FRandRange(-1.f, 1.f) * (K < 9 ? 45.f : 110.f)) * Rng.FRandRange(900.f, E.Kind == EFootKind::Heavy ? 1800.f : 3200.f);
		if (World.Stand && !World.Stand(P)) continue;
		bool bTaken = false;
		for (int32 J = 0; J < Enemies.Num(); ++J)
			bTaken |= J != I && Enemies[J].IsUp() && FVector::Dist2D(Minds[J].Way.Num() ? Minds[J].Way.Last() : Enemies[J].Pos, P) < 220.0;
		if (bTaken) continue;
		const bool bLow = !World.IsFree(P + FVector(0, 0, 65), Now.Eye), bHigh = World.IsFree(P + FVector(0, 0, 150), Now.Eye);
		const double Score = FVector::Dist2D(P, E.Pos) + (bHigh ? 0.0 : 6000.0) + (bLow ? 0.0 : 2200.0);
		if (Score < Least) { Least = Score; Best = P; }
	}
	if (Least > 1e17) return false;
	TArray<FVector> Way;
	if (World.Way && !World.Way(E.Pos, Best, Way)) return false;
	if (Way.Num() == 0) Way.Add(Best);
	M.Way = MoveTemp(Way);
	M.WayAt = 0;
	M.Bursts = 0;
	M.Stuck = 0.f;
	Do(I, EFootDo::Run);
	return true;
}

void FFootRules::Pose(FFootEnemy& E) const
{
	const float S = (E.Kind == EFootKind::Heavy ? 1.12f : 1.f) * (E.bCrouched ? 0.6f : 1.f);
	const FVector F = Along(E.YawDeg);
	E.Head = E.Pos + FVector(0, 0, 164.f * S) + F * 6.0;
	E.Chest = E.Pos + FVector(0, 0, 128.f * S);
	E.Hips = E.Pos + FVector(0, 0, 92.f * S);
	E.Muzzle = E.Pos + FVector(0, 0, 140.f * S) + F * 65.0;
}

void FFootRules::ShootBack(int32 I)
{
	const FFootEnemy& E = Enemies[I];
	FMind& M = Minds[I];
	// half a lead: who keeps running sideways is missed. The first one always goes past him, and so do most from where he does not look
	const FVector Body = Now.Feet + FVector(0, 0, 115);
	const float Far = float(FVector::Dist(E.Muzzle, Body));
	const bool bBehind = (Flat(E.Pos - Now.Feet) | Flat(Now.Look)) < 0.5;
	float Off = Rng.FRandRange(-1.f, 1.f) * (30.f + 0.02f * Far);
	if (M.bFirst || (bBehind && Rng.FRand() < 0.7f)) Off = (Rng.FRand() < 0.5f ? -1.f : 1.f) * Rng.FRandRange(90.f, 140.f);
	M.bFirst = false;
	const FVector Side = FVector::CrossProduct(FVector(0, 0, 1), Flat(Now.Feet - E.Pos));
	const FVector At = Body + Now.Vel * (0.5f * Far / BallSpeed) + Side * Off + FVector(0, 0, Rng.FRandRange(-20.f, 25.f));
	FFootShot& S = Shots.AddDefaulted_GetRef();
	S.Id = NextShot++;
	S.bEnemy = true;
	S.Pos = E.Muzzle;
	S.Vel = (At - E.Muzzle).GetSafeNormal() * BallSpeed;
	Tell(FFootEvent::EnemyFire, S.Pos, S.Vel.GetSafeNormal()).Number = E.Id;
}

void FFootRules::Think(int32 I, float Dt)
{
	FFootEnemy& E = Enemies[I];
	FMind& M = Minds[I];
	E.DoFor += Dt;
	const FVector To = Now.Feet - E.Pos;
	const double Far = To.Size2D();
	auto Turn = [&](float Yaw, float Rate) { E.YawDeg = FRotator::NormalizeAxis(E.YawDeg + FMath::Clamp(FMath::FindDeltaAngleDegrees(E.YawDeg, Yaw), -Rate * Dt, Rate * Dt)); };
	auto Slide = [&](float Brake)
	{
		// pushed by the hit, not through walls
		FVector P = E.Pos + E.Vel * Dt;
		const FVector Up(0, 0, 60);
		if (E.Vel.SizeSquared() > 1.0 && World.IsFree(E.Pos + Up, P + Up + E.Vel.GetSafeNormal() * 35.0) && (!World.Stand || World.Stand(P))) E.Pos = P;
		E.Vel *= FMath::Max(1.f - Brake * Dt, 0.f);
	};
	// out of sight for long: he does not come near or hides too well. He comes from somewhere else, so that nobody has to be searched for
	if (Phase == EFootPhase::Fight && E.IsUp() && (M.Lost += Dt) > M.LookAt)
	{
		FVector P;
		M.LookAt = M.Lost + 0.5f;
		if (World.IsFree(Now.Eye, E.Chest) || World.IsFree(Now.Eye, E.Head)) M.Lost = M.LookAt = 0.f;
		else if (M.Lost > LostAfter && Entry(P) && !World.IsFree(Now.Eye, P + FVector(0, 0, 120)))
		{
			const FVector Old = E.Pos;
			E.Pos = P;
			if (FindCover(I)) M.Lost = M.LookAt = 0.f;
			else E.Pos = Old;
		}
	}
	if (Phase == EFootPhase::Won && E.IsUp()) { E.Vel = FVector::ZeroVector; Do(I, EFootDo::GiveUp); }

	switch (E.Do)
	{
	case EFootDo::Run:
	{
		const float Speed = E.Kind == EFootKind::Heavy ? HeavySpeed : RunSpeed;
		if (!M.Way.IsValidIndex(M.WayAt))
		{
			// nowhere to go: tries again, then fights from where he is
			E.Vel = FVector::ZeroVector;
			if ((M.Search -= Dt) > 0.f) break;
			M.Search = 0.4f;
			if (!FindCover(I) && E.DoFor > 2.f) { M.Wait = 0.3f; Do(I, EFootDo::Hide); }
			break;
		}
		const FVector Goal = M.Way[M.WayAt];
		if (FVector::Dist2D(Goal, E.Pos) <= Speed * Dt + 5.0)
		{
			E.Pos = Goal;
			if (++M.WayAt < M.Way.Num()) break;
			E.Vel = FVector::ZeroVector;
			M.Wait = Rng.FRandRange(0.4f, 1.3f);
			Do(I, EFootDo::Hide);
			break;
		}
		E.Vel = Flat(Goal - E.Pos) * Speed;
		FVector P = E.Pos + E.Vel * Dt;
		if (!World.Stand || World.Stand(P)) { E.Pos = P; M.Stuck = 0.f; }
		else if ((M.Stuck += Dt) > 0.5f) { M.Way.Reset(); M.Search = 0.f; }
		Turn(YawOf(E.Vel), 540.f);
		if (Wave >= 2 && E.Kind != EFootKind::Heavy && Phase == EFootPhase::Fight && Far < 4000.0 && (M.NextBall -= Dt) <= 0.f)
		{
			M.NextBall = RunningEvery * Rng.FRandRange(0.7f, 1.3f);
			if (Aiming() < MostAim && World.IsFree(E.Muzzle, Now.Eye)) ShootBack(I);
		}
		// the player has gone somewhere else in the meantime
		if (E.DoFor > 7.f && Far > 4500.0) { M.Way.Reset(); M.Search = 0.f; E.DoFor = 0.f; }
		break;
	}
	case EFootDo::Hide:
		E.Vel = FVector::ZeroVector;
		Turn(YawOf(To), 360.f);
		if ((M.Wait -= Dt) > 0.f || Phase != EFootPhase::Fight) break;
		if (M.Bursts >= 2 || Far > 5000.0 || Far < 350.0) { if (FindCover(I)) break; M.Bursts = 0; }
		if (Aiming() >= MostAim || GraceLeft > 0.f) { M.Wait = 0.25f; break; }
		if (!World.IsFree(E.Pos + FVector(0, 0, 150), Now.Eye)) { ++M.Bursts; M.Wait = 0.5f; break; }      // sees nothing from here
		Do(I, EFootDo::Aim);
		if (ShoutIn <= 0.f) { Say(TEXT("shout"), E.Head, E.Id); ShoutIn = 2.f; }
		break;
	case EFootDo::Aim:
		Turn(YawOf(To), 360.f);
		if (Phase != EFootPhase::Fight) { M.Wait = 1.f; Do(I, EFootDo::Hide); break; }
		if (E.DoFor < AimTime + (E.Kind == EFootKind::Heavy ? 0.3f : 0.f)) break;
		M.Balls = E.Kind == EFootKind::Heavy ? 5 : E.Kind == EFootKind::Officer ? 3 : Wave >= 2 ? 2 : 1;
		M.NextBall = 0.f;
		Do(I, EFootDo::Shoot);
		break;
	case EFootDo::Shoot:
		Turn(YawOf(To), 200.f);
		if ((M.NextBall -= Dt) > 0.f) break;
		if (M.Balls > 0 && Phase == EFootPhase::Fight)
		{
			--M.Balls;
			M.NextBall = BetweenBalls;
			ShootBack(I);
			break;
		}
		++M.Bursts;
		M.Wait = Rng.FRandRange(1.f, 2.4f);
		Do(I, EFootDo::Hide);
		break;
	case EFootDo::Flinch:
		Slide(7.f);
		if (E.DoFor < 0.35f) break;
		E.Vel = FVector::ZeroVector;
		M.Wait = Rng.FRandRange(0.3f, 0.9f);
		Do(I, M.After);
		break;
	case EFootDo::Tumble:
		Slide(3.f);
		if (E.DoFor > 1.6f) { E.Vel = FVector::ZeroVector; Do(I, EFootDo::Dazed); }
		break;
	default:
		break;
	}
	Pose(E);
}

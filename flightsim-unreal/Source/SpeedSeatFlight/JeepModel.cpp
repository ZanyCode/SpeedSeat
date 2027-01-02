#include "JeepModel.h"

namespace
{
	const FVector JeepInertia(750.f, 1950.f, 2150.f);   // kg m^2

	// springs and dampers per wheel
	constexpr float Spring = 33000.f;
	constexpr float DampIn = 3000.f, DampOut = 4200.f;
	constexpr float BumpFrom = 0.22f, BumpSpring = 180000.f, BumpDamp = 5000.f;
	constexpr float AntiRoll = 2500.f;
	// tyres: N/m and N s/m of the tread, metres rolled until a side force has built up
	constexpr float Tread = 80000.f, TreadDamp = 1500.f, Relax = 0.4f;
	constexpr float RollDrag = 65.f;                    // N per wheel
	constexpr float BrakeForce = 5200.f;                // N per wheel at full pedal
	// A slide can be caught by steering into it: the front wheels reach the direction of travel and beyond, and the turning is braked.
	constexpr float RearDrive = 0.65f;                      // share of the engine at the rear: throttle in a curve pushes the tail out; on steep ground half
	constexpr float SlideFrom = 0.10f, SlideFull = 0.45f;   // rad between nose and direction of travel
	constexpr float SlideDamp = 2.0f, CatchDamp = 3.5f;     // 1/s of the turning: far sideways, and in addition while steering into the slide
	constexpr float FarFrom = 0.5f, FarFull = 1.2f;         // rad, what far sideways is: before that the driver decides how far it slides
	constexpr float SwingDamp = 6.f, SwingFree = 0.6f, SwingKeep = 0.8f;   // 1/s of the turning back above this many rad/s, until so many s after the slide: the tail does not whip over to the other side
	constexpr float CatchBeyond = 10.f, CatchMax = 42.f;    // deg, full lock beyond the direction of travel, and at most
	// the side forces act this much of the way up from the ground to the centre of gravity: it slides before it rolls over
	constexpr float RollCentre = 0.5f;
	// drive
	constexpr float Power = 105000.f, MaxDrive = 12000.f;
	constexpr float TopSpeed = 40.f, TopReverse = 11.f; // m/s
	constexpr float GearTop[] = { 9.f, 16.f, 24.f, 33.f, 43.f };   // m/s at MaxRpm
	constexpr float IdleRpm = 800.f, MaxRpm = 5200.f;
	// low range on steep ground, slowly: more force and tyres that dig in, so that the jeep gets up almost every hill
	constexpr float CrawlDrive = 9000.f, CrawlGrip = 0.45f, CrawlSide = 0.35f;
	constexpr float StepRise = 1.5f;                    // m/s a wheel or corner is lifted by an edge that comes under it sideways; at once, it would be thrown; only up to the bump stop
	constexpr float WallHeight = 0.45f;                 // a solid thing higher than this is a wall for the wheel, not a step

	// body: corners that can touch the ground (body NED, m, from the centre of gravity)
	const FVector BodyPoints[] = {
		FVector(1.75f, -0.70f, 0.05f), FVector(1.75f, 0.70f, 0.05f), FVector(-1.70f, -0.70f, 0.05f), FVector(-1.70f, 0.70f, 0.05f),
		FVector(1.65f, -0.62f, -0.36f), FVector(1.65f, 0.62f, -0.36f), FVector(-1.75f, -0.72f, -0.40f), FVector(-1.75f, 0.72f, -0.40f),
		FVector(0.45f, -0.66f, -1.10f), FVector(0.45f, 0.66f, -1.10f), FVector(-0.85f, -0.64f, -1.16f), FVector(-0.85f, 0.64f, -1.16f),
		FVector(0.f, -0.80f, 0.20f), FVector(0.f, 0.80f, 0.20f),
	};
	// ... and lines that hit trees, houses and rocks
	struct FJeepLine { FVector A, B; float R; };
	const FJeepLine BodyLines[] = {
		{ FVector(1.80f, -0.72f, 0.12f), FVector(1.80f, 0.72f, 0.12f), 0.10f },
		{ FVector(1.65f, -0.62f, -0.30f), FVector(1.65f, 0.62f, -0.30f), 0.08f },
		{ FVector(-1.80f, -0.72f, 0.12f), FVector(-1.80f, 0.72f, 0.12f), 0.10f },
		{ FVector(-1.80f, -0.70f, -0.35f), FVector(-1.80f, 0.70f, -0.35f), 0.08f },
		{ FVector(-1.60f, -0.84f, 0.05f), FVector(1.60f, -0.84f, 0.05f), 0.06f },
		{ FVector(-1.60f, 0.84f, 0.05f), FVector(1.60f, 0.84f, 0.05f), 0.06f },
		{ FVector(0.45f, -0.66f, -1.08f), FVector(0.45f, 0.66f, -1.08f), 0.06f },
		{ FVector(-0.85f, -0.64f, -1.12f), FVector(-0.85f, 0.64f, -1.12f), 0.06f },
	};

	// ... and balls inside the body: a tip of rock between those lines, or a fall faster than the body springs can stop, must not get in
	const FVector CoreBalls[] = { FVector(1.10f, 0.f, -0.10f), FVector(0.f, -0.25f, -0.25f), FVector(0.f, 0.25f, -0.25f), FVector(-1.15f, 0.f, -0.15f), FVector(-0.25f, 0.f, -0.70f) };
	constexpr float CoreR = 0.40f;
	constexpr float SetDownClear = 0.25f;      // it is put down this far above its place

	float Between(float X, float A, float B) { return FMath::Clamp((X - A) / (B - A), 0.f, 1.f); }

	FVector UpOf(const FGroundSample& G)
	{
		const FVector N = G.Normal.GetSafeNormal();
		return N.Z > -0.2f ? FVector(0, 0, -1) : N;
	}
}

void FJeepModel::PlaceOn(const FVector& Ground, float HeadingDeg, float Clear)
{
	// lies on the slope as the wheels will
	const float H = FMath::DegreesToRadians(HeadingDeg);
	const FVector F(FMath::Cos(H), FMath::Sin(H), 0.f), R(-FMath::Sin(H), FMath::Cos(H), 0.f);
	float Top = float(Ground.Z), Pitch = 0.f, Roll = 0.f;
	if (GroundQuery)
	{
		float Z[4];
		for (int32 I = 0; I < 4; ++I)
		{
			const FVector P = FVector(Ground.X, Ground.Y, Ground.Z - 1.5f) + F * (I < 2 ? AxleX : -AxleX) + R * (I % 2 ? TrackY : -TrackY);
			Z[I] = GroundQuery(P).GroundDown;
		}
		Pitch = FMath::Clamp(FMath::Atan2((Z[2] + Z[3] - Z[0] - Z[1]) * 0.5f, 2.f * AxleX), -0.7f, 0.7f);
		Roll = FMath::Clamp(FMath::Atan2((Z[1] + Z[3] - Z[0] - Z[2]) * 0.5f, 2.f * TrackY), -0.7f, 0.7f);
		Top = FMath::Min(Top, (Z[0] + Z[1] + Z[2] + Z[3]) * 0.25f);
	}
	Attitude = FQuat(FVector(0, 0, 1), H) * FQuat(FVector(0, 1, 0), Pitch) * FQuat(FVector(1, 0, 0), Roll);
	const FVector Up = Attitude.RotateVector(FVector(0, 0, -1));
	PosNed = FVector(Ground.X, Ground.Y, Top) + Up * (RestHeight + Clear);
	VelBody = Omega = LastVelWorld = FVector(0, 0, 0);
	for (FWheel& W : Wheels) W = FWheel();
	for (float& In : BodyIn) In = 0.f;
	Tipped = Hanging = DeepTime = Swung = 0.f;
	Sink = JeepAirTime = 0.f;
	bJeepWasDown = true;
}

void FJeepModel::ResetOnRunway(const FVector& P, float HeadingDeg)
{
	FFlightModel::ResetOnRunway(P, HeadingDeg);
	PlaceOn(P, HeadingDeg, 0.f);
	DryPos = P;
	DryHeading = HeadingDeg;
	DryTimer = 0.f;
	EngineRpm = IdleRpm;
	bReverse = false;
	Gear = 1;
	SteerDeg = SlipAmount = WaterDepth = EngineLoad = 0.f;
	for (float& D : WheelDrop) D = Travel * 0.6f;
	for (float& S : WheelSpin) S = 0.f;
	for (bool& B : WheelDown) B = true;
}

void FJeepModel::ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs)
{
	// a jeep starts on the ground
	FVector At = P;
	if (GroundQuery) At.Z = GroundQuery(P).GroundDown;
	(void)SpeedMs;
	ResetOnRunway(At, HeadingDeg);
}

void FJeepModel::PutUpright()
{
	float Roll, Pitch, Heading;
	GetEulerDeg(Roll, Pitch, Heading);
	SetDown(PosNed, Heading, TEXT("put upright"));
}

bool FJeepModel::FitsHere(bool bOpenSky) const
{
	if (Attitude.RotateVector(FVector(0, 0, -1)).Z > -0.7f) return false;      // so steep that it would roll over again
	if (!FreeQuery) return true;
	// here, and where it is once it has come down on its wheels: no boulder between them that reaches into the body
	for (const float Down : { 0.f, SetDownClear })
	{
		for (const FVector& Ball : CoreBalls) if (!FreeQuery(PosNed + Attitude.RotateVector(Ball + FVector(0, 0, Down)), CoreR, bOpenSky)) return false;
	}
	return true;
}

/** From where it stands: no wall, block or drop within HangWayAhead, for both wheel tracks. */
bool FJeepModel::WayAhead(float HeadingDeg) const
{
	if (!GroundQuery) return true;
	constexpr float Stride = 0.5f, MaxClimb = 0.6f, MaxDrop = 1.f;      // m, and m per m
	const float A = FMath::DegreesToRadians(HeadingDeg);
	const FVector F(FMath::Cos(A), FMath::Sin(A), 0), R(-F.Y, F.X, 0);
	for (const float Side : { -TrackY, TrackY })
	{
		float Last = GroundQuery(PosNed + R * Side).GroundDown;
		for (float D = Stride; D <= HangWayAhead; D += Stride)
		{
			const FVector P = PosNed + F * D + R * Side;
			const FGroundSample Next = GroundQuery(FVector(P.X, P.Y, Last - 1.5f));
			if (Next.bWater || Last - Next.GroundDown > MaxClimb * Stride || Next.GroundDown - Last > MaxDrop * Stride) return false;
			Last = Next.GroundDown;
			// above what a wheel climbs, as high as the body
			if (FreeQuery && !FreeQuery(FVector(P.X, P.Y, Last - RestHeight - 0.1f), CoreR, true)) return false;
		}
	}
	return true;
}

/** Near: centre of gravity. Never into a rock or a house: looks for a place around it. bDriveOn: rather one from which it gets away. */
void FJeepModel::SetDown(FVector Near, float HeadingDeg, const TCHAR* Why, bool bDriveOn)
{
	const FVector From = PosNed;
	auto Try = [&](const FVector& P, bool bOpenSky)
	{
		FGroundSample G;
		if (GroundQuery) G = GroundQuery(P);
		else G.GroundDown = float(P.Z) + RestHeight;
		if (bOpenSky && ((G.bWater && G.GroundDown > 0.8f) || FMath::Abs(G.GroundDown - float(Near.Z)) > 12.f)) return false;
		PlaceOn(FVector(P.X, P.Y, G.GroundDown), HeadingDeg, SetDownClear);
		return FitsHere(bOpenSky) && (!bDriveOn || Attitude.RotateVector(FVector(0, 0, -1)).Z < -FMath::Cos(FMath::DegreesToRadians(HangLeanDeg)));
	};
	float Away = 0.f, SpareAway = -1.f;
	FVector Spare = Near;      // the first place that is free, although something is in the way in front of it
	auto Take = [&](const FVector& P, bool bOpenSky)
	{
		if (!Try(P, bOpenSky)) return false;
		if (!bDriveOn || WayAhead(HeadingDeg)) return true;
		if (SpareAway < 0.f) { Spare = P; SpareAway = Away; }
		return false;
	};
	bool bFound = Take(Near, false);
	// rings around it, first where it came from; on a slope the ground lies higher or lower than here. Open sky: not into the next room or cave
	for (float R = 1.5f; !bFound && R < 16.f; R += 1.5f)
	{
		Away = R;
		for (int32 K = 0; !bFound && K < 36; ++K)
		{
			const int32 Dir = K / 3, Level = K % 3;
			const float A = FMath::DegreesToRadians(HeadingDeg + 180.f + (Dir % 2 ? -30.f : 30.f) * float((Dir + 1) / 2));
			bFound = Take(Near + FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, Level == 0 ? 0.f : Level == 1 ? -0.8f * R : 0.8f * R), true);
		}
	}
	if (!bFound && SpareAway >= 0.f)
	{
		Away = SpareAway;
		bFound = Try(Spare, Away > 0.f);
	}
	if (!bFound)
	{
		Away = -1.f;
		PlaceOn(DryPos, DryHeading, 0.2f);
	}
	if (OnSetDown) OnSetDown(Why, From, Away);
}

void FJeepModel::WheelForce(int32 I, float H, FVector& FWorld, FVector& MBody)
{
	const bool bFront = I < 2;
	const float X = bFront ? AxleX : -AxleX, Y = I % 2 ? TrackY : -TrackY;
	const FVector Up = Attitude.RotateVector(FVector(0, 0, -1));
	const float SteerRad = bFront ? FMath::DegreesToRadians(SteerDeg) : 0.f;
	const FVector Roll = Attitude.RotateVector(FVector(FMath::Cos(SteerRad), FMath::Sin(SteerRad), 0.f));
	const FVector Hub = PosNed + Attitude.RotateVector(FVector(X, Y, HubTop + Travel));   // hanging free
	FWheel& W = Wheels[I];

	// The tyre is a ball against the ground below it and a little ahead and behind; the deepest contact counts.
	float Press = 0.f;
	FVector Nrm(0, 0, -1);
	bool bLoose = true, bPaved = false;
	for (const float Ahead : { 0.f, 0.22f, -0.22f })
	{
		const FVector P = Hub + Roll * Ahead;
		const FGroundSample Gs = GroundQuery ? GroundQuery(P) : FGroundSample();
		const FVector N = UpOf(Gs);
		const float Below = float(P.Z) + WheelR - Gs.GroundDown;
		if (Gs.bSolid && Below > WallHeight + 0.12f) continue;   // beside a wall, not on it
		const float Lean = float(FVector::DotProduct(N, Up));
		if (Lean < 0.3f) continue;                              // lying on the side: the body carries it
		// distance of the hub from the ground plane, seen along the normal
		const FVector OnGround(P.X, P.Y, Gs.GroundDown);
		const float Dist = float(FVector::DotProduct(Hub - OnGround, N));
		const float In = (WheelR - Dist) / Lean - (Ahead != 0.f ? 0.07f : 0.f);   // the ball is round
		if (In > Press) { Press = In; Nrm = N; bPaved = Gs.bRunway && !Gs.bLoose; bLoose = Gs.bLoose; }
	}
	Press = FMath::Clamp(Press, 0.f, 0.8f);
	// deeper than its own motion explains: the edge of a rock came under it
	if (Press > 0.f && W.Press >= 0.f)
	{
		const float In = -float(FVector::DotProduct(JeepPointVel(FVector(X, Y, FMath::Max(HubTop + Travel - Press, HubTop) + WheelR)), Nrm));
		Press = FMath::Min(Press, W.Press + (FMath::Max(In, 0.f) + (W.Press < BumpFrom ? StepRise : 0.f)) * H);
	}
	W.Press = Press;
	WheelDown[I] = Press > 0.f;
	if (!WheelDown[I])
	{
		WheelDrop[I] = FMath::Min(WheelDrop[I] + 2.5f * H, Travel);
		W.Grip = FVector(0, 0, 0);
		Load[I] = 0.f;
		return;
	}
	WheelDrop[I] = FMath::Max(Travel - Press, 0.f);

	const FVector Pb(X, Y, FMath::Max(HubTop + Travel - Press, HubTop) + WheelR);
	const FVector V = JeepPointVel(Pb);
	const float Closing = -float(FVector::DotProduct(V, Nrm));
	if (!bJeepWasDown) Sink = FMath::Max(Sink, Closing);
	float N = Spring * Press + (Closing > 0.f ? DampIn : DampOut) * Closing;
	if (Press > BumpFrom) N += BumpSpring * (Press - BumpFrom) + BumpDamp * FMath::Max(Closing, 0.f);
	const int32 Other = I ^ 1;
	N += AntiRoll * ((Travel - WheelDrop[I]) - (Travel - WheelDrop[Other]));
	N = FMath::Clamp(N, 0.f, 90000.f);

	// along and across the rolling direction, in the plane of the ground
	const FVector Fwd = (Roll - Nrm * FVector::DotProduct(Roll, Nrm)).GetSafeNormal();
	const FVector Side = FVector::CrossProduct(Fwd, Nrm);   // to the right
	const float VLong = float(FVector::DotProduct(V, Fwd)), VSide = float(FVector::DotProduct(V, Side));
	const float Speed = float(VelBody.X);
	const float Steep = Between(1.f + float(Nrm.Z), 0.05f, 0.16f);
	const float Crawl = bPaved ? 0.f : Steep * (1.f - Between(FMath::Abs(Speed), 6.f, 12.f));   // from 18 degrees, all of it from 33
	const float Mu = (bPaved ? 1.0f : bLoose ? 0.88f : 0.72f) * (WaterDepth > 0.1f ? 0.8f : 1.f);
	const float Carried = FMath::Min(N, 16000.f);
	const float Grip = (Mu + CrawlGrip * Crawl) * Carried;
	// sideways less of it: with full grip across the slope it would roll over instead of sliding down a little
	const float SideScale = (Mu + CrawlGrip * Crawl) / (Mu + CrawlGrip * CrawlSide * Crawl);

	float Drive = 0.f;
	if (bReverse) Drive = -FMath::Min(9000.f + CrawlDrive * Crawl, Power / FMath::Max(-Speed, 1.f)) * ThrottleActual * (1.f - Between(-Speed, TopReverse - 2.f, TopReverse));
	else Drive = FMath::Min(MaxDrive + CrawlDrive * Crawl, Power / FMath::Max(Speed, 1.f)) * ThrottleActual * (1.f - Between(Speed, TopSpeed - 5.f, TopSpeed));
	Drive *= LoadShare[I] * (1.f + (bFront ? 1.f : -1.f) * (1.f - 2.f * RearDrive) * (1.f - Steep));   // locked differentials: the force goes where the grip is
	float Hold = RollDrag + (1.f - ThrottleActual) * 170.f + BrakeForce * FMath::Clamp(Controls.Brake, 0.f, 1.f) * (bFront ? 1.15f : 0.85f);
	const bool bLocked = Controls.bParkingBrake && !bFront;
	if (bLocked) { Hold = 1e6f; Drive = 0.f; }

	W.Grip.X = FMath::Clamp(float(W.Grip.X) + VLong * H, -Hold / Tread, Hold / Tread);
	if (Hold < Grip * 0.5f && FMath::Abs(VLong) > 1.f) W.Grip.X = FMath::Sign(VLong) * Hold / Tread;
	W.Grip.Y += (VSide - FMath::Abs(bLocked ? 0.f : VLong) / Relax * float(W.Grip.Y)) * H;
	float FLong = Drive + FMath::Clamp(-Tread * float(W.Grip.X) - TreadDamp * VLong, -Hold, Hold);
	float FSide = -Tread * float(W.Grip.Y) - TreadDamp * VSide * (1.f - 0.8f * Between(FMath::Abs(VLong), 0.5f, 4.f));
	const float Want = FMath::Sqrt(FLong * FLong + FSide * FSide * SideScale * SideScale);
	if (Want > Grip)
	{
		// sliding: a locked wheel pulls against its motion, a rolling one shares its grip between both directions
		const float K = Grip / Want;
		FLong *= K;
		FSide *= K;
		const float Most = Grip / Tread;
		W.Grip.Y = FMath::Clamp(float(W.Grip.Y), -Most, Most);
		W.Grip.X = FMath::Clamp(float(W.Grip.X), -Most, Most);
		SlipAmount = FMath::Max(SlipAmount, FMath::Clamp((Want / FMath::Max(Grip, 1.f) - 1.f) * 1.5f, 0.f, 1.f) * Between(FMath::Abs(VLong) + FMath::Abs(VSide) + FMath::Abs(Drive) * 0.001f, 0.5f, 3.f));
	}
	const float Turn = bLocked ? 0.f : VLong / WheelR + (FMath::Abs(Drive) > Grip ? FMath::Sign(Drive) * 14.f : 0.f);
	W.Spin += (Turn - W.Spin) * FMath::Min(H * 25.f, 1.f);

	Load[I] = N;
	const FVector F = Nrm * N + Fwd * FLong + Side * FSide;
	FWorld += F;
	MBody += FVector::CrossProduct(Pb, Attitude.UnrotateVector(F));
	MBody.X += Pb.Z * RollCentre * (1.f - Crawl) * float(Attitude.UnrotateVector(Side * FSide).Y);
}

void FJeepModel::BodyForces(float H, FVector& FWorld, FVector& MBody)
{
	bHullContact = false;
	static_assert(UE_ARRAY_COUNT(BodyPoints) == UE_ARRAY_COUNT(BodyIn));
	for (int32 I = 0; I < UE_ARRAY_COUNT(BodyPoints); ++I)
	{
		const FVector& P = BodyPoints[I];
		const float Was = BodyIn[I];
		BodyIn[I] = 0.f;
		const FVector Pw = PosNed + Attitude.RotateVector(P);
		const FGroundSample Gs = GroundQuery ? GroundQuery(Pw) : FGroundSample();
		float In = (float(Pw.Z) - Gs.GroundDown) * float(-UpOf(Gs).Z);
		if (In <= 0.f || (Gs.bSolid && In > 0.5f)) continue;
		bHullContact = true;
		const FVector N = UpOf(Gs), V = JeepPointVel(P);
		const float Closing = -float(FVector::DotProduct(V, N));
		In = BodyIn[I] = FMath::Min(In, Was + (FMath::Max(Closing, 0.f) + (Was < 0.1f ? StepRise : 0.f)) * H);
		NoteImpact(Closing);
		const float Fn = FMath::Clamp(45000.f * FMath::Min(In, 0.5f) + 9000.f * Closing, 0.f, 80000.f);
		const FVector Slide = V + N * Closing;
		const float Vt = float(Slide.Size());
		const FVector F = N * Fn - (Vt > 1e-4f ? Slide * (FMath::Min(0.5f * Fn, 3000.f * Vt) / Vt) : FVector(0, 0, 0));
		FWorld += F;
		MBody += FVector::CrossProduct(P, Attitude.UnrotateVector(F));
	}
}

void FJeepModel::HitObstacles()
{
	if (!bObstaclesNear || !ObstacleQuery) { ImpulseTaken.Reset(); return; }
	struct FContact { FVector P, N; float Target, Left, Sum, Closing; uint64 Id; bool bGives; };
	FContact Found[UE_ARRAY_COUNT(BodyLines) * 2];
	int32 Num = 0;
	for (const FJeepLine& L : BodyLines)
	{
		// from both ends to the middle, so that a wall ahead is felt on both sides and does not spin the jeep
		const FVector Mid = (L.A + L.B) * 0.5f;
		for (const FVector& End : { L.A, L.B })
		{
			FObstacleHit Hit;
			if (!ObstacleQuery(PosNed + Attitude.RotateVector(End), PosNed + Attitude.RotateVector(Mid), JeepPointVel((End + Mid) * 0.5f), L.R, Hit)) continue;
			// fences and crates give way, everything from a thin tree upwards stops the jeep for good
			const bool bGives = Hit.MaxImpulse < 5000.f;
			const float Left = bGives ? Hit.MaxImpulse - ImpulseTaken.FindRef(Hit.Id) : 1e9f;
			if (Left <= 0.f) continue;
			// Pushed back along the floor of the jeep, not level: on a hill a level push would lift the nose and throw the
			// jeep over. Nor does it climb up a trunk or a wall.
			FVector N = Hit.Normal;
			if (FMath::Abs(float(N.Z)) < 0.7f)
			{
				N.Z = 0.f;
				const FVector Up = Attitude.RotateVector(FVector(0, 0, -1));
				if (Up.Z < -0.5f) N -= Up * FVector::DotProduct(N, Up);
			}
			N = N.GetSafeNormal();
			if (N.SizeSquared() < 0.5) continue;
			const FVector P = Attitude.UnrotateVector(Hit.Point - PosNed);
			const float Closing = -float(FVector::DotProduct(JeepPointVel(P), N));
			// bounces a little and comes free
			const float Target = bGives ? 0.f : 0.25f + 0.2f * FMath::Max(Closing, 0.f);
			Found[Num++] = { P, N, Target, Left, 0.f, Closing, Hit.Id, bGives };
		}
	}
	const FVector VelBefore = VelBody;
	for (int32 Round = 0; Round < 6; ++Round)
	{
		for (int32 I = 0; I < Num; ++I)
		{
			FContact& C = Found[I];
			auto Give = [&](const FVector& Dir)
			{
				const FVector D = Attitude.UnrotateVector(Dir);
				const FVector T = FVector::CrossProduct(C.P, D) / JeepInertia;
				return 1.f / JeepMass + float(FVector::DotProduct(FVector::CrossProduct(T, C.P), D));
			};
			const FVector V = JeepPointVel(C.P);
			const float Out = float(FVector::DotProduct(V, C.N));
			const float Before = C.Sum;
			C.Sum = FMath::Clamp(C.Sum + (C.Target - Out) / Give(C.N), 0.f, C.Left);
			const float Jn = C.Sum - Before;
			FVector J = C.N * Jn;
			const FVector Slide = V - C.N * Out;
			const float Vt = float(Slide.Size());
			if (Vt > 1e-3f && Jn > 0.f) J -= Slide / Vt * FMath::Min(Vt / Give(Slide / Vt), 0.25f * Jn);
			const FVector Jb = Attitude.UnrotateVector(J);
			VelBody += Jb / JeepMass;
			Omega += FVector::CrossProduct(C.P, Jb) / JeepInertia;
			FeltImpulse += J;
		}
	}
	for (int32 I = 0; I < Num; ++I) if (Found[I].bGives) ImpulseTaken.FindOrAdd(Found[I].Id) += Found[I].Sum;
	if (Num > 0) NoteImpact(float((VelBody - VelBefore).Size()));
}

void FJeepModel::KeepOutOfRock()
{
	if (!bObstaclesNear || !CoreQuery) return;
	const FVector VelBefore = VelBody;
	bool bAny = false;
	for (const FVector& Ball : CoreBalls)
	{
		FObstacleHit Hit;
		if (!CoreQuery(PosNed + Attitude.RotateVector(Ball), JeepPointVel(Ball), CoreR, Hit)) continue;
		bAny = true;
		const FVector N = Hit.Normal, P = Ball - Attitude.UnrotateVector(N) * CoreR;
		PosNed += N * FMath::Clamp(Hit.Depth, 0.f, 0.02f);
		auto Give = [&](const FVector& Dir)
		{
			const FVector D = Attitude.UnrotateVector(Dir);
			return 1.f / JeepMass + float(FVector::DotProduct(FVector::CrossProduct(FVector::CrossProduct(P, D) / JeepInertia, P), D));
		};
		const FVector V = JeepPointVel(P);
		const float Closing = -float(FVector::DotProduct(V, N));
		if (Closing <= 0.f) continue;
		const float Jn = 1.1f * Closing / Give(N);
		const FVector Slide = V + N * Closing;
		const float Vt = float(Slide.Size());
		FVector J = N * Jn;
		if (Vt > 1e-3f) J -= Slide / Vt * FMath::Min(Vt / Give(Slide / Vt), 0.4f * Jn);
		const FVector Jb = Attitude.UnrotateVector(J);
		VelBody += Jb / JeepMass;
		Omega += FVector::CrossProduct(P, Jb) / JeepInertia;
		FeltImpulse += J;
	}
	if (bAny) NoteImpact(float((VelBody - VelBefore).Size()));
}

void FJeepModel::Rescue(float H)
{
	const float UpZ = -float(Attitude.RotateVector(FVector(0, 0, -1)).Z);   // 1 = upright
	const bool bAllDown = WheelDown[0] && WheelDown[1] && WheelDown[2] && WheelDown[3];
	if (bAllDown && WaterDepth <= 0.f && UpZ > 0.85f)
	{
		DryTimer += H;
		if (DryTimer > 1.f)
		{
			DryTimer = 0.f;
			float R, P;
			DryPos = PosNed + FVector(0, 0, RestHeight);
			GetEulerDeg(R, P, DryHeading);
		}
	}
	DeepTime = WaterDepth > 1.35f ? DeepTime + H : 0.f;
	if (DeepTime > 1.5f || PosNed.Z > 400.f)
	{
		SetDown(DryPos - FVector(0, 0, RestHeight), DryHeading, DeepTime > 1.5f ? TEXT("deep water") : TEXT("below the world"));
		WaterDepth = 0.f;
		++RescueCount;
		return;
	}
	Tipped = UpZ < 0.45f && VelBody.SizeSquared() < 1.5f && Omega.SizeSquared() < 0.5f ? Tipped + H : 0.f;
	if (Tipped > 2.5f)
	{
		PutUpright();
		++RescueCount;
		return;
	}
	SinceThrottle = Controls.Throttle > HangThrottle ? 0.f : SinceThrottle + H;
	const bool bLeans = UpZ < FMath::Cos(FMath::DegreesToRadians(HangLeanDeg)) && WaterDepth <= 0.f;
	if (!bLeans || SinceThrottle > HangPause) Hanging = 0.f;
	else if (VelBody.SizeSquared() < HangSpeed * HangSpeed) Hanging += H;
	else Hanging = FMath::Max(Hanging - 4.f * H, 0.f);      // a jolt while the wheels spin does not get it away
	if (Hanging > HangSeconds)
	{
		float Roll, Pitch, Heading;
		GetEulerDeg(Roll, Pitch, Heading);
		SetDown(PosNed, Heading, TEXT("hung"), true);
		++RescueCount;
		return;
	}
	// it can also be wedged standing upright: a trunk in front and one behind let it in sideways and not out again, for minutes
	if (WaterDepth > 0.f || SinceThrottle > 4.f || FVector::DistSquared(PosNed, JamAt) > FMath::Square(JamReach))
	{
		JamAt = PosNed;
		JamTried[0] = JamTried[1] = 0.f;
	}
	else if (Controls.Throttle > HangThrottle) JamTried[bReverse ? 1 : 0] += H;
	if (JamTried[0] > JamSeconds && JamTried[1] > JamSeconds)
	{
		float Roll, Pitch, Heading;
		GetEulerDeg(Roll, Pitch, Heading);
		SetDown(PosNed, Heading, TEXT("wedged"), true);
		JamTried[0] = JamTried[1] = 0.f;
		++RescueCount;
	}
}

void FJeepModel::SubStepOnce(float H)
{
	SinceImpact += H;
	FeltImpulse = FVector(0, 0, 0);
	SlipAmount = FMath::Max(SlipAmount - 4.f * H, 0.f);
	ThrottleActual += (FMath::Clamp(Controls.Throttle, 0.f, 1.f) - ThrottleActual) * FMath::Min(H / 0.12f, 1.f);
	const float Speed = float(VelBody.X), Fast = FMath::Abs(Speed);

	// The wheel turns the front wheels less the faster the jeep goes, so that it can be held on the road.
	const float Lock = MaxSteerDeg / (1.f + FMath::Square(Fast / 13.f));
	// Into a slide it turns them further, or the slide could not be caught at speed.
	const float Wheel = FMath::Clamp(Controls.Aileron, -1.f, 1.f);
	const bool bRolls = WheelDown[0] || WheelDown[1] || WheelDown[2] || WheelDown[3];
	const float SlideRad = Speed > 0.f && bRolls ? FMath::Atan2(float(VelBody.Y), FMath::Max(Speed, 0.1f)) * Between(float(VelBody.Size()), 2.f, 5.f) : 0.f;   // + = it moves to the right of its nose
	const float Slide = Between(FMath::Abs(SlideRad), SlideFrom, SlideFull), Into = FMath::Max(Wheel * FMath::Sign(SlideRad), 0.f);
	const float Reach = Into > 0.f ? FMath::Lerp(Lock, FMath::Max(Lock, FMath::Min(FMath::RadiansToDegrees(FMath::Abs(SlideRad)) + CatchBeyond, CatchMax)), Slide) : Lock;
	SteerDeg = FMath::FInterpConstantTo(SteerDeg, Wheel * Reach, H, Into > 0.f && Slide > 0.f ? 260.f : 130.f);

	WaterDepth = FMath::Max(float(PosNed.Z) + RestHeight, 0.f);
	FVector F(0, 0, 0), M(0, 0, 0);
	const float AllLoad = Load[0] + Load[1] + Load[2] + Load[3];
	for (int32 I = 0; I < 4; ++I) LoadShare[I] = AllLoad > 1.f ? Load[I] / AllLoad : 0.25f;
	for (int32 I = 0; I < 4; ++I) WheelForce(I, H, F, M);
	BodyForces(H, F, M);

	const FVector Vw = VelWorld();
	F -= Vw * (0.95f * float(Vw.Size()));
	if (WaterDepth > 0.f)
	{
		const float In = FMath::Clamp(WaterDepth / 1.4f, 0.f, 1.f);
		F -= Vw * ((500.f + 420.f * float(Vw.Size())) * In);
		F.Z -= JeepMass * G * 0.45f * In;
		M -= Omega * (1500.f * In);
	}
	M -= Omega * 60.f;
	Swung = FMath::FInterpConstantTo(Swung, 0.f, H, 1.f / SwingKeep);
	if (Slide >= FMath::Abs(Swung)) Swung = Slide * FMath::Sign(SlideRad);
	const float OnGround = float(WheelDown[0] + WheelDown[1] + WheelDown[2] + WheelDown[3]) * 0.25f;
	// what turns it further into the slide, and what throws the tail over to the other side as it comes back
	if (Omega.Z * SlideRad < 0.f) M.Z -= JeepInertia.Z * float(Omega.Z) * OnGround * (SlideDamp * Between(FMath::Abs(SlideRad), FarFrom, FarFull) + CatchDamp * Slide * Into);
	if (Omega.Z * Swung > 0.f) M.Z -= JeepInertia.Z * FMath::Sign(float(Omega.Z)) * FMath::Max(FMath::Abs(float(Omega.Z)) - SwingFree, 0.f) * FMath::Abs(Swung) * OnGround * SwingDamp;
	if (!bJeepWasDown && !bHullContact && WaterDepth <= 0.f && VelBody.X > 4.f)
	{
		// a little help in the air: the nose follows the flight path and the jeep stops turning, so it lands on its wheels
		const FVector Path = Attitude.UnrotateVector(Vw.GetSafeNormal());
		const FVector Up = Attitude.UnrotateVector(FVector(0, 0, -1));
		if (Up.Z < -0.5f)
		{
			M.Y += JeepInertia.Y * (-9.f * float(Path.Z) - 3.5f * float(Omega.Y));
			M.X += JeepInertia.X * (6.f * float(Up.Y) - 3.f * float(Omega.X));
		}
	}
	SpecificForceBody = Attitude.UnrotateVector(F) / (JeepMass * G);
	F.Z += JeepMass * G;

	const FVector A = Attitude.UnrotateVector(F) / JeepMass - FVector::CrossProduct(Omega, VelBody);
	VelBody += A * H;
	const FVector IOmega(JeepInertia.X * Omega.X, JeepInertia.Y * Omega.Y, JeepInertia.Z * Omega.Z);
	Omega += (M - FVector::CrossProduct(Omega, IOmega)) / JeepInertia * H;
	Omega = Omega.GetClampedToMaxSize(9.f);
	HitObstacles();
	KeepOutOfRock();
	if (!FeltImpulse.IsZero()) SpecificForceBody += (Attitude.UnrotateVector(FeltImpulse) / (JeepMass * G * H)).GetClampedToMaxSize(1.5f);

	const float W = float(Omega.Size());
	if (W > 1e-6f)
	{
		Attitude = Attitude * FQuat(Omega / W, W * H);
		Attitude.Normalize();
	}
	PosNed += Attitude.RotateVector(VelBody) * H;
	for (int32 I = 0; I < 4; ++I)
	{
		if (!WheelDown[I]) Wheels[I].Spin += ((bReverse ? -1.f : 1.f) * ThrottleActual * 90.f - Wheels[I].Spin) * FMath::Min(H * (ThrottleActual > 0.05f ? 3.f : 0.4f), 1.f);
		WheelSpin[I] = FMath::Fmod(WheelSpin[I] + Wheels[I].Spin * H, 2.f * PI);
	}

	// engine speed and gears, for the sound and the instruments
	if (bReverse) Gear = -1;
	else
	{
		if (Gear < 1) Gear = 1;
		const float R = Fast / GearTop[Gear - 1];
		if (Gear < 5 && R > 0.62f + 0.30f * ThrottleActual) ++Gear;
		else if (Gear > 1 && Fast / GearTop[Gear - 2] < 0.42f + 0.33f * ThrottleActual) --Gear;
	}
	const float Rolling = Fast / GearTop[bReverse ? 0 : Gear - 1] * MaxRpm;
	const bool bAnyDown = WheelDown[0] || WheelDown[1] || WheelDown[2] || WheelDown[3];
	float Rpm = FMath::Max(Rolling, IdleRpm + ThrottleActual * (Gear == 1 || bReverse ? 1500.f : 500.f));
	if (!bAnyDown) Rpm = FMath::Max(Rpm, IdleRpm + ThrottleActual * 4200.f);
	EngineRpm = FMath::FInterpTo(EngineRpm, FMath::Min(Rpm, MaxRpm + 200.f), H, 7.f);

	bOnGround = bAnyDown || bHullContact;
	if (bAnyDown && !bJeepWasDown)
	{
		if (JeepAirTime > 0.2f && Sink > 1.2f)
		{
			++TouchdownCount;
			LastTouchdownSink = Sink;
		}
		Sink = 0.f;
	}
	JeepAirTime = bAnyDown ? 0.f : JeepAirTime + H;
	bJeepWasDown = bAnyDown;
	AirspeedMs = IasMs = float(VelBody.Size());
	AlphaDeg = BetaDeg = StallWarning = 0.f;
	bStalled = bCrashed = false;
	Rescue(H);
}

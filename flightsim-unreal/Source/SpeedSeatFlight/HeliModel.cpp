#include "HeliModel.h"

const FVector FHeliModel::HeliWheels[3] = { FVector(1.05f, -1.02f, 1.95f), FVector(1.05f, 1.02f, 1.95f), FVector(-9.45f, 0.f, 1.48f) };
const FVector FHeliModel::HeliHub(0.f, 0.f, -2.05f);
const FVector FHeliModel::HeliTailHub(-8.95f, -0.72f, -1.62f);

namespace
{
	const FVector HeliInertia(9000.f, 46000.f, 42000.f);       // kg m^2
	constexpr float DragK = 9.84e-4f;                          // 1/m: the full tilt holds the top speed
	constexpr float HullShare = 0.6f;                          // share of the tilt for steady flight that the disc takes, not the fuselage
	constexpr float HeliGivesWay = 8000.f;                     // N s, FObstacleHit::MaxImpulse: thinner things are simply cut down
	constexpr float SoftBump = 4.5f, HardBump = 13.f;          // m/s: pushed away / tail rotor lost / crash
	constexpr float HeliDeg = PI / 180.f;

	struct FHullPoint { FVector P; bool bRotor; };
	const FHullPoint HullPoints[] = {
		{ FVector(4.9f, 0.f, 0.55f), false }, { FVector(3.2f, 0.f, 1.35f), false }, { FVector(-2.f, 0.f, 0.85f), false },          // nose, gun, belly
		{ FVector(-0.3f, -2.6f, 0.75f), false }, { FVector(-0.3f, 2.6f, 0.75f), false }, { FVector(-9.3f, 0.f, -2.4f), false },     // wing stores, fin
		{ FVector(7.2f, 0.f, -2.05f), true }, { FVector(-7.2f, 0.f, -2.05f), true }, { FVector(0.f, -7.2f, -2.05f), true }, { FVector(0.f, 7.2f, -2.05f), true },
	};

	float HeliSmooth(float A, float B, float X) { const float T = FMath::Clamp((X - A) / (B - A), 0.f, 1.f); return T * T * (3.f - 2.f * T); }
	float HeliAtan(float X) { return FMath::Atan2(X, 1.f); }
}

void FHeliModel::ResetHeli()
{
	SpeedRef = HeightRef = YawWish = LowAhead = Flap = 0.f;
	bHoldSpeed = bHoldHeight = bTailLost = bTerrainHelp = false;
	DiscPitch = DiscRoll = Torque = 0.f;
	SinceBump = 1.f;
	LookTick = 0;
	LoadFactor = 1.f;
	GearActual = 1.f;
	Afterburner = AirbrakeActual = Spool = 0.f;
	SurfacePitch = SurfaceRoll = SurfaceYaw = 0.f;
	for (float& P : WheelPress) P = 0.f;
}

void FHeliModel::ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg)
{
	FFlightModel::ResetOnRunway(PosNedOnGround, HeadingDeg);
	// the tail wheel hangs higher than the main wheels: it stands nose up
	const float Stand = HeliAtan(float((HeliWheels[0].Z - HeliWheels[2].Z) / (HeliWheels[0].X - HeliWheels[2].X)));
	Attitude = FQuat(FVector(0, 0, 1), HeadingDeg * HeliDeg) * FQuat(FVector(0, 1, 0), Stand);
	PosNed = PosNedOnGround - FVector(0, 0, Attitude.RotateVector(HeliWheels[0]).Z - 0.05);
	ResetHeli();
	RotorSpeed = 0.5f;             // already turning up
	EngineRpm = 50.f;
	Coning = 0.f;
	bHeliLanded = true;
}

void FHeliModel::ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs)
{
	const float V = FMath::Clamp(SpeedMs, 0.f, HeliTopSpeed);
	FFlightModel::ResetAirborne(PosNedCg, HeadingDeg, V);
	ResetHeli();
	const float Trim = HeliAtan(DragK * V * V / G), Hull = -Trim * (1.f - HullShare);
	Attitude = FQuat(FVector(0, 0, 1), HeadingDeg * HeliDeg) * FQuat(FVector(0, 1, 0), Hull);
	VelBody = Attitude.UnrotateVector(FVector(FMath::Cos(HeadingDeg * HeliDeg), FMath::Sin(HeadingDeg * HeliDeg), 0.f) * V);
	LastVelWorld = VelWorld();
	Flap = Trim * HullShare;
	SpeedRef = V;
	HeightRef = -PosNedCg.Z;
	bHoldSpeed = bHoldHeight = true;
	RotorSpeed = 1.f;
	EngineRpm = 100.f;
	Coning = 0.5f;
	bHeliLanded = false;
}

void FHeliModel::HeliCrash(const TCHAR* Why)
{
	if (bCrashed) return;
	bCrashed = true;
	CrashReason = Why;
	++ImpactCount;
	LastImpactSpeed = FMath::Max(float(VelBody.Size()), 5.f);
}

void FHeliModel::HeliBump(float Speed)
{
	if (SinceBump < 0.35f) return;
	SinceBump = 0.f;
	++ImpactCount;
	LastImpactSpeed = Speed;
}

void FHeliModel::HeliHit()
{
	HeliBump(8.f);
	if (bTailLost) HeliCrash(TEXT("Abgeschossen"));
	else bTailLost = true;
}

void FHeliModel::HeliWheel(int32 I, FVector& FWorld, FVector& MBody, bool& bTouch)
{
	const FVector Arm = Attitude.RotateVector(HeliWheels[I]), Pw = PosNed + Arm;
	const FGroundSample Gs = GroundQuery ? GroundQuery(Pw) : FGroundSample();
	const float Pen = Pw.Z - Gs.GroundDown;
	const float Was = WheelPress[I];
	WheelPress[I] = FMath::Max(Pen, 0.f);
	if (Pen <= 0.f || (Gs.bSolid && Pen > 0.8f)) return;
	FVector Nrm = Gs.Normal.GetSafeNormal();
	if (Nrm.Z > -0.2f) Nrm = FVector(0, 0, -1);
	const FVector Vp = PointVelWorld(HeliWheels[I]);
	const float Close = -FVector::DotProduct(Vp, Nrm);
	if (Gs.bWater)
	{
		// a dip of the wheels does nothing, then the sea holds it fast
		if (Pen > 0.9f || Close > SoftBump) HeliCrash(TEXT("Ins Wasser gestürzt"));
		FWorld += (Nrm * Pen * 90000.f - Vp * 6000.f) * 0.5;
		return;
	}
	if ((Was <= 0.f && Close > 7.5f) || Pen > 0.75f) { HeliCrash(TEXT("Harte Landung")); return; }
	if (!bWasOnGround) PendingTouchdownSink = FMath::Max(PendingTouchdownSink, Close);
	bTouch = true;
	// main wheels carry nearly everything; long soft legs
	const float Spring = I == 2 ? 130000.f : 420000.f, Damp = I == 2 ? 16000.f : 46000.f;
	const float N = FMath::Max(Spring * Pen + Damp * Close, 0.f);
	FVector Fwd = Attitude.RotateVector(FVector(1, 0, 0));
	Fwd = (Fwd - Nrm * FVector::DotProduct(Fwd, Nrm)).GetSafeNormal();
	const FVector Side = FVector::CrossProduct(Fwd, Nrm);
	const float Roll = bHeliLanded && FMath::Abs(Controls.Elevator) > 0.05f && !Controls.bParkingBrake ? 0.03f : VelBody.SizeSquared() < 2.0 ? 0.5f : 0.28f;
	const float FLong = -FMath::Clamp(float(FVector::DotProduct(Vp, Fwd)) * 250000.f, -Roll * N, Roll * N);
	const float FLat = I == 2 ? 0.f : -FMath::Clamp(float(FVector::DotProduct(Vp, Side)) * 250000.f, -0.7f * N, 0.7f * N);      // the tail wheel swivels
	const FVector Fw = Nrm * N + Fwd * FLong + Side * FLat;
	if (I < 2) StandOn = (StandOn + (Nrm - StandOn) * 0.02).GetSafeNormal();
	FWorld += Fw;
	MBody += FVector::CrossProduct(HeliWheels[I], Attitude.UnrotateVector(Fw));
}

void FHeliModel::HeliHull(FVector& FWorld, FVector& MBody)
{
	if (!GroundQuery) return;
	for (const FHullPoint& Hp : HullPoints)
	{
		const FVector Pw = PosNed + Attitude.RotateVector(Hp.P);
		const FGroundSample Gs = GroundQuery(Pw);
		const float Pen = Pw.Z - Gs.GroundDown;
		if (Pen <= 0.f || (Gs.bSolid && Pen > 0.8f)) continue;      // below a roof: HeliObstacles
		if (Hp.bRotor)
		{
			if (RotorSpeed > 0.4f) { HeliBump(5.f); bTailLost = true; }
			if (Pen > 1.2f) { HeliCrash(TEXT("Rotor am Boden")); return; }
			continue;
		}
		FVector Nrm = Gs.Normal.GetSafeNormal();
		if (Nrm.Z > -0.2f) Nrm = FVector(0, 0, -1);
		const FVector Vp = PointVelWorld(Hp.P);
		const float Close = -FVector::DotProduct(Vp, Nrm);
		if (Close > 7.5f || Pen > 1.f) { HeliCrash(Gs.bWater ? TEXT("Ins Wasser gestürzt") : TEXT("Bodenberührung")); return; }
		if (Close > 1.f) HeliBump(Close);
		const FVector Fw = Nrm * FMath::Max(300000.f * Pen + 30000.f * Close, 0.f) - (Vp + Nrm * Close) * 4000.f;
		FWorld += Fw;
		MBody += FVector::CrossProduct(Hp.P, Attitude.UnrotateVector(Fw));
	}
}

void FHeliModel::HeliObstacles()
{
	if (!bObstaclesNear || !ObstacleQuery) return;
	struct FLine { FVector A, B; float R; bool bRotor; };
	static const FLine Lines[] = {
		{ FVector(4.8f, 0.f, 0.2f), FVector(-2.f, 0.f, 0.f), 0.9f, false }, { FVector(-2.f, 0.f, 0.f), FVector(-9.2f, 0.f, -0.5f), 0.45f, false },
		{ FVector(-0.3f, -2.6f, 0.5f), FVector(-0.3f, 2.6f, 0.5f), 0.4f, false }, { FVector(-8.9f, 0.f, 0.f), FVector(-9.3f, 0.f, -2.4f), 0.5f, false },
		{ FVector(7.f, 0.f, -2.1f), FVector(-7.f, 0.f, -2.1f), 0.3f, true }, { FVector(0.f, -7.f, -2.1f), FVector(0.f, 7.f, -2.1f), 0.3f, true },
		{ FVector(5.f, -5.f, -2.1f), FVector(-5.f, 5.f, -2.1f), 0.3f, true }, { FVector(5.f, 5.f, -2.1f), FVector(-5.f, -5.f, -2.1f), 0.3f, true },
	};
	for (const FLine& L : Lines)
	{
		FObstacleHit Hit;
		if (!ObstacleQuery(PosNed + Attitude.RotateVector(L.A), PosNed + Attitude.RotateVector(L.B), PointVelWorld((L.A + L.B) * 0.5f), L.R, Hit)) continue;
		const FVector V = VelWorld();
		FVector N(Hit.Normal.X, Hit.Normal.Y, L.bRotor ? 0.0 : Hit.Normal.Z);
		// a wall met by the disc pushes away sideways: from the contact towards the middle
		if (N.Size() < 0.3) N = FVector(PosNed.X - Hit.Point.X, PosNed.Y - Hit.Point.Y, 0.0);
		N = N.GetSafeNormal();
		const float Close = -FVector::DotProduct(V, N);
		if (Hit.MaxImpulse < HeliGivesWay) { HeliBump(1.5f); continue; }
		if (Close > HardBump) { HeliCrash((Hit.Id >> 63) ? TEXT("Zusammenstoß mit einem Hindernis") : TEXT("Zusammenstoß mit einem Baum")); return; }
		if (Close > SoftBump) bTailLost = true;
		if (Close > 0.3f) HeliBump(Close);
		// pushed off with a little more speed than it came with
		if (Close > -1.5f) VelBody = Attitude.UnrotateVector(V + N * (Close + 1.5f + 0.25f * FMath::Max(Close, 0.f)));
		SpeedRef = 0.f;
		bHoldSpeed = true;
		return;
	}
}

void FHeliModel::SubStepOnce(float H)
{
	SinceBump += H;
	const FQuat Q = Attitude;
	float RollDeg, PitchDeg, HeadingDeg;
	GetEulerDeg(RollDeg, PitchDeg, HeadingDeg);
	const float Roll = RollDeg * HeliDeg, Pitch = PitchDeg * HeliDeg, Heading = HeadingDeg * HeliDeg;
	const FVector V = VelWorld();
	const FVector Ahead(FMath::Cos(Heading), FMath::Sin(Heading), 0.f), Right(-FMath::Sin(Heading), FMath::Cos(Heading), 0.f);
	const float Vf = FVector::DotProduct(V, Ahead), Vr = FVector::DotProduct(V, Right), Up = -V.Z, Speed = float(FVector(V.X, V.Y, 0).Size());
	AirspeedMs = V.Size();
	IasMs = FMath::Abs(Vf);
	Mach = AirspeedMs / 340.f;

	// --- what the player wants ---
	const float Stick = FMath::Clamp(-Controls.Elevator, -1.f, 1.f);        // + = forward
	const float Yoke = FMath::Clamp(Controls.Aileron, -1.f, 1.f), Slide = FMath::Clamp(Controls.Rudder, -1.f, 1.f);
	const float Climb = FMath::Clamp(Controls.Throttle, 0.f, 1.f) - FMath::Clamp(Controls.Brake, 0.f, 1.f);
	const float K = 1.f - FMath::Exp(-H * 8.f);
	SurfacePitch += (-Stick - SurfacePitch) * K;
	SurfaceRoll += (Yoke - SurfaceRoll) * K;
	SurfaceYaw += (Slide - SurfaceYaw) * K;

	float Hag = 1000.f;
	bool bOverWater = false;
	if (GroundQuery)
	{
		const FGroundSample Gs = GroundQuery(PosNed);
		LastGroundDown = Gs.GroundDown;
		Hag = float(Gs.GroundDown - PosNed.Z) - HeliStand;
		bOverWater = Gs.bWater;
		// where it will be soon: 30 times a second is enough
		if (LookTick++ % 8 == 0)
		{
			LowAhead = 0.f;
			if (Speed > 6.f && !bOnGround && !bTailLost)
			{
				for (const float T : { 0.6f, 1.2f, 2.f, 3.f })
				{
					// at the height it is at now; what stands on the ground (a wall, a palm) it does not see
					const FGroundSample A = GroundQuery(PosNed + FVector(V.X, V.Y, 0) * T);
					if (A.bSolid) continue;
					const float Need = float(PosNed.Z - A.GroundDown) + HeliStand + 5.f;        // how much higher it has to be there
					if (Need > 0.f) LowAhead = FMath::Max(LowAhead, Need / T);
				}
			}
		}
	}

	// --- rotor: 4 s from half to full speed ---
	const bool bReady = RotorSpeed > 0.92f;
	RotorSpeed = FMath::FInterpConstantTo(RotorSpeed, bTailLost && bHeliLanded ? 0.f : 1.f, H, 0.125f);
	RotorAngle = FMath::Fmod(RotorAngle + RotorSpeed * RotorRate * H, 200.f * PI);
	EngineRpm = 100.f * RotorSpeed;

	const bool bWantsUp = Climb > 0.05f && bReady;
	if (bHeliLanded && bWantsUp && !bTailLost) { bHeliLanded = false; bHoldHeight = false; bHoldSpeed = true; SpeedRef = 0.f; }

	// --- height ---
	float Lift = 0.f;                                  // N / kg along the disc's axis
	bTerrainHelp = false;
	const float CosTilt = FMath::Max(FMath::Cos(Roll + DiscRoll) * FMath::Cos(Pitch - DiscPitch), 0.45f);
	if (!bHeliLanded)
	{
		float Want;                                       // m/s up
		if (FMath::Abs(Climb) > 0.05f)
		{
			Want = Climb > 0.f ? Climb * ClimbRate : Climb * SinkRate;
			bHoldHeight = false;
		}
		else
		{
			if (!bHoldHeight && FMath::Abs(Up) < 1.5f) { bHoldHeight = true; HeightRef = -PosNed.Z; }
			Want = bHoldHeight ? FMath::Clamp((HeightRef + float(PosNed.Z)) * 0.9f, -4.f, 4.f) : 0.f;
		}
		// slower and slower towards the ground; it stays 2.5 m above water, and 1.5 m above ground while it is too fast to land
		const bool bNoLanding = bOverWater || Speed > 14.f;
		const float Room = bOverWater ? Hag - 2.5f : bNoLanding ? Hag - 1.5f : Hag;
		Want = FMath::Max(Want, bNoLanding ? -FMath::Clamp(0.6f * Room, -2.f, 30.f) : -(0.9f + 0.5f * FMath::Max(Room, 0.f)));
		if (LowAhead > FMath::Max(Want, 0.f) && Climb > -0.3f)
		{
			Want = FMath::Min(LowAhead, 22.f);
			bTerrainHelp = true;
			bHoldHeight = false;
		}
		const float Acc = FMath::Clamp(1.8f * (Want - Up), -7.5f, bTerrainHelp ? 11.f : 7.f);
		Lift = FMath::Clamp((G + Acc) / CosTilt, 0.1f * G, 2.3f * G);
		// without the tail rotor: down at about 6 m/s; the throttle brakes that over the last metres, but never climbs
		if (bTailLost) Lift = FMath::Min(Lift, G * (Hag < 12.f && Up < -1.5f ? 0.93f + 0.4f * FMath::Max(Climb, 0.f) : 0.93f) / CosTilt);
		Lift *= FMath::Square(FMath::Min(RotorSpeed, 1.f));
	}
	else Lift = 0.06f * G * RotorSpeed;
	Torque += (FMath::Clamp(Lift / (1.7f * G) * 0.85f + FMath::Pow(FMath::Clamp(Speed / HeliTopSpeed, 0.f, 1.f), 3.f) * 0.25f, 0.05f, 1.f) - Torque) * (1.f - FMath::Exp(-H * 5.f));
	ThrottleActual = Torque;
	Coning += (FMath::Clamp(Lift / (2.f * G), 0.f, 1.2f) - Coning) * (1.f - FMath::Exp(-H * 12.f));

	// --- speed: the stick tilts the disc, hands off it keeps the speed ---
	const float Drag = DragK * Vf * FMath::Abs(Vf) * (Vf < 0.f ? 25.f : 1.f);
	const float TrimTilt = HeliAtan(Drag / G);
	float Tilt;                                        // rad, + = forward
	if (FMath::Abs(Stick) > 0.05f)
	{
		const float S = Stick * (0.55f + 0.45f * FMath::Abs(Stick));
		Tilt = S * MaxTiltDeg * HeliDeg;
		if (Stick > 0.f) Tilt = FMath::Max(Tilt, FMath::Min(TrimTilt + 0.10f * Stick, MaxTiltDeg * HeliDeg));      // forward never brakes
		else if (Vf < 4.f) Tilt *= FMath::Clamp((Vf + 13.f) / 8.f, 0.f, 0.6f);                              // backwards at 45 km/h at most
		bHoldSpeed = false;
		bBraked = Stick < 0.f;
	}
	else
	{
		if (!bHoldSpeed) { bHoldSpeed = true; SpeedRef = FMath::Abs(Vf) < (bBraked ? 14.f : 7.f) ? 0.f : Vf; }
		Tilt = HeliAtan((DragK * SpeedRef * FMath::Abs(SpeedRef) * (SpeedRef < 0.f ? 25.f : 1.f) + FMath::Clamp(0.7f * (SpeedRef - Vf), -3.5f, 3.5f)) / G);
	}

	// steeper ahead than it can climb: slower
	if (LowAhead > 14.f && !bTailLost && !bHeliLanded) Tilt = FMath::Min(Tilt, -FMath::Min((LowAhead - 14.f) * 0.03f, 0.5f) * HeliSmooth(3.f, 15.f, Vf));

	// --- curves and sliding ---
	const float Bend = Yoke * (0.35f + 0.65f * FMath::Abs(Yoke));
	const float FastTurn = G * FMath::Tan(MaxHeliBankDeg * HeliDeg) / FMath::Max(Speed, 1.f);
	YawWish += (Bend * FMath::Min(TurnRateDeg * HeliDeg, FastTurn) - YawWish) * (1.f - FMath::Exp(-H * 4.f));
	const float SideAcc = FMath::Clamp(0.9f * (Slide * SlideSpeed - Vr), -4.5f, 4.5f);
	const float Lean = 7.f * HeliDeg * Bend * (1.f - HeliSmooth(4.f, 14.f, Speed));       // in the hover the fuselage leans into the turn, the disc stays level
	const float Bank = FMath::Clamp(HeliAtan((Vf * YawWish + SideAcc) / G), -MaxHeliBankDeg * HeliDeg, MaxHeliBankDeg * HeliDeg);

	const float FlapWant = TrimTilt * HullShare;
	Flap += (FlapWant - Flap) * (1.f - FMath::Exp(-H * 3.f));
	if (bHeliLanded) { DiscPitch += (Stick * 4.f * HeliDeg - DiscPitch) * K; DiscRoll += (Yoke * 4.f * HeliDeg - DiscRoll) * K; }
	else { DiscPitch = Flap; DiscRoll += (-Lean - DiscRoll) * K; }

	// --- turning the fuselage towards it ---
	FVector Acc(0, 0, 0);                             // rad/s^2
	const float Auth = FMath::Square(FMath::Min(RotorSpeed, 1.f));
	if (!bHeliLanded && !bTailLost)
	{
		// low above the ground only as far as the rotor has room
		const float RoomTilt = FMath::Asin(FMath::Clamp((Hag + 2.2f) / 7.2f, 0.1f, 1.f));
		const float PitchGoal = FMath::Clamp(Flap - Tilt, -RoomTilt, RoomTilt), RollGoal = FMath::Clamp(Bank + Lean, -RoomTilt, RoomTilt);
		const float DRoll = FMath::Clamp(3.2f * (RollGoal - Roll), -1.7f, 1.7f), DPitch = FMath::Clamp(2.6f * (PitchGoal - Pitch), -1.1f, 1.1f);
		const float Sr = FMath::Sin(Roll), Cr = FMath::Cos(Roll), Sp = FMath::Sin(Pitch), Cp = FMath::Cos(Pitch);
		const FVector Rate(DRoll - YawWish * Sp, DPitch * Cr + YawWish * Cp * Sr, -DPitch * Sr + YawWish * Cp * Cr);
		const FVector Miss = Rate - Omega;
		Acc = FVector(FMath::Clamp(float(Miss.X) * 9.f, -9.f, 9.f), FMath::Clamp(float(Miss.Y) * 8.f, -5.f, 5.f), FMath::Clamp(float(Miss.Z) * 6.f, -4.f, 4.f)) * Auth;
	}
	else if (!bHeliLanded)
	{
		// without the tail rotor the fuselage turns against the main rotor; stick and wheel still hold it about level
		const float DRoll = FMath::Clamp(2.f * (Yoke * 0.15f + 0.08f - Roll), -0.8f, 0.8f), DPitch = FMath::Clamp(2.f * (-Stick * 0.15f - 0.08f - Pitch), -0.8f, 0.8f);
		const FVector Miss = FVector(DRoll, DPitch, 3.6f) - Omega;
		Acc = FVector(float(Miss.X) * 5.f, float(Miss.Y) * 5.f, FMath::Clamp(float(Miss.Z) * 2.f, -3.5f, 3.5f));
	}
	else
	{
		const float Turn = bReady && !bTailLost ? Bend * 0.6f : 0.f;
		Acc = FVector(-1.5f * float(Omega.X), -1.5f * float(Omega.Y), FMath::Clamp((Turn - float(Omega.Z)) * 6.f, -3.f, 3.f));
		// the legs are narrow and it is top-heavy: on a slope it would fall over, here it does not
		const FVector Tip = FVector::CrossProduct(FVector(0, 0, -1), Q.UnrotateVector(StandOn));
		if (bOnGround) Acc += FVector(float(Tip.X) * 14.f - 3.f * float(Omega.X), float(Tip.Y) * 4.f - 1.5f * float(Omega.Y), 0.f);
	}

	// --- forces ---
	const FVector Axis = Q.RotateVector((FQuat(FVector(1, 0, 0), DiscRoll) * FQuat(FVector(0, 1, 0), -DiscPitch)).RotateVector(FVector(0, 0, -1)));
	FVector F = Axis * (Lift * HeliMass);
	FVector M(0, 0, 0);
	F -= (Ahead * Drag + Right * (0.25f * Vr + 0.02f * Vr * FMath::Abs(Vr)) + FVector(0, 0, V.Z * 0.12f)) * HeliMass;
	if (bHeliLanded && bReady && !bTailLost && bOnGround) F += Ahead * (HeliMass * FMath::Clamp((Stick * 6.f - Vf) * 1.2f, -1.6f, 1.6f) * (FMath::Abs(Stick) > 0.05f ? 1.f : 0.f));

	bool bTouch = false;
	for (int32 I = 0; I < 3 && !bCrashed; ++I) HeliWheel(I, F, M, bTouch);
	if (!bCrashed && Hag < 9.f) HeliHull(F, M);
	if (bCrashed) return;
	bOnGround = bTouch;
	if (bTouch && (Climb <= 0.05f || bTailLost) && Up < 1.f && Speed < 14.f && !bTerrainHelp) bHeliLanded = true;
	else if (!bTouch && bHeliLanded && Hag > 0.6f) { bHeliLanded = false; bHoldSpeed = bHoldHeight = false; }      // the ground is gone: over an edge, off a slope
	if (bOnGround && !bWasOnGround)
	{
		if (AirTime >= 0.3f) { ++TouchdownCount; LastTouchdownSink = PendingTouchdownSink; }
		PendingTouchdownSink = 0.f;
	}
	AirTime = bOnGround ? 0.f : AirTime + H;
	bWasOnGround = bOnGround;

	// a helicopter shakes a little between hovering and flying, and when it brakes hard
	StallWarning = bOnGround || bHeliLanded ? 0.f : 0.42f * FMath::Max(HeliSmooth(6.f, 9.f, Speed) * (1.f - HeliSmooth(12.f, 16.f, Speed)), HeliSmooth(12.f, 22.f, PitchDeg) * HeliSmooth(8.f, 14.f, Vf));
	bStalled = false;
	AlphaDeg = BetaDeg = 0.f;
	if (AirspeedMs > 3.f) BetaDeg = FMath::Atan2(Vr, FMath::Max(FMath::Abs(Vf), 1.f)) / HeliDeg;

	SpecificForceBody = Q.UnrotateVector(F / (HeliMass * G));
	LoadFactor = -SpecificForceBody.Z;
	const FVector Vn = V + (F / HeliMass + FVector(0, 0, G)) * H;
	Omega += (Acc + FVector(M.X / HeliInertia.X, M.Y / HeliInertia.Y, M.Z / HeliInertia.Z)) * H;
	const double W = Omega.Size();
	if (W > 1e-9) { Attitude = Attitude * FQuat(Omega / W, W * H); Attitude.Normalize(); }
	VelBody = Attitude.UnrotateVector(Vn);
	if (bHeliLanded && bOnGround && Vn.Size() < 0.05 && FMath::Abs(Stick) < 0.05f) { VelBody *= 0.9; Omega *= 0.98; }
	PosNed += Vn * H;
	HeliObstacles();
}

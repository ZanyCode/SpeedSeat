#include "RcCarModel.h"

namespace
{
	const FVector CarInertia(0.010f, 0.026f, 0.032f);      // kg m^2

	constexpr float CarSpring = 294.f;                     // N/m: 1.5 cm of travel under its own weight
	constexpr float CarDampIn = 14.f, CarDampOut = 18.f;
	constexpr float CarBumpFrom = 0.030f, CarBumpSpring = 4000.f;
	constexpr float CarLift = 1.2f;                        // m/s an edge that comes under a wheel sideways can lift it
	constexpr float CarStep = 0.10f;                       // m: something solid higher than this is a wall for the wheel
	constexpr float CarDrive = 16.f, CarPower = 110.f, CarBack = 9.f;      // N, W, N
	constexpr float CarBrake = 17.f, CarCoast = 2.0f;      // N, all wheels
	constexpr float Stick = 36.f;                          // N per m/s and wheel: more would shake at 240 steps per second

	// what touches the ground when it is not the wheels (body NED, m from the centre of gravity): bumper, rear, roof, wing, sides
	const FVector Shell[] = {
		FVector(0.235f, -0.05f, 0.015f), FVector(0.235f, 0.05f, 0.015f), FVector(-0.215f, -0.06f, 0.f), FVector(-0.215f, 0.06f, 0.f),
		FVector(0.01f, -0.045f, -0.075f), FVector(0.01f, 0.045f, -0.075f), FVector(-0.18f, -0.09f, -0.10f), FVector(-0.18f, 0.09f, -0.10f),
		FVector(0.15f, -0.12f, -0.02f), FVector(0.15f, 0.12f, -0.02f), FVector(-0.15f, -0.12f, -0.02f), FVector(-0.15f, 0.12f, -0.02f),
	};
	// balls that hit trunks, walls and rocks; high enough that the wheels meet a kerb first
	const FVector CarBalls[] = { FVector(0.155f, -0.055f, -0.03f), FVector(0.155f, 0.055f, -0.03f), FVector(-0.135f, -0.055f, -0.03f), FVector(-0.135f, 0.055f, -0.03f) };
	constexpr float CarBallR = 0.075f;

	/** The ground is never quite even for wheels this small: a few millimetres, m. */
	float Roughness(const FVector& P, const FGroundSample& G)
	{
		if (G.bRunway && !G.bLoose) return 0.f;
		const float X = float(FMath::Fmod(P.X, 1000.0)), Y = float(FMath::Fmod(P.Y, 1000.0));
		return (G.bSolid ? 0.001f : 0.004f) * (FMath::Sin(X * 19.f) * FMath::Sin(Y * 23.f) + 0.6f * FMath::Sin(X * 47.f + Y * 31.f));
	}

	FVector Upwards(const FGroundSample& G)
	{
		const FVector N = G.Normal.GetSafeNormal();
		return N.Z > -0.2f ? FVector(0, 0, -1) : N;
	}
}

void FRcCarModel::Stand(const FVector& P, float HeadingDeg)
{
	FVector N(0, 0, -1);
	if (GroundQuery) N = Upwards(GroundQuery(P - FVector(0, 0, 0.1)));
	const float Yaw = FMath::DegreesToRadians(HeadingDeg);
	const FVector Fwd(FMath::Cos(Yaw), FMath::Sin(Yaw), 0), Right(-Fwd.Y, Fwd.X, 0);
	// lies on the slope: nose along the ground, both sides on it
	const float Pitch = FMath::Atan2(float(FVector::DotProduct(N, Fwd)), -float(N.Z)) * -1.f;
	const float Roll = FMath::Atan2(float(FVector::DotProduct(N, Right)), -float(N.Z));
	Attitude = FQuat(FVector(0, 0, 1), Yaw) * FQuat(FVector(0, 1, 0), Pitch) * FQuat(FVector(1, 0, 0), Roll);
	PosNed = P + N * CarRest;
	VelBody = Omega = LastVelWorld = FVector(0, 0, 0);
	for (FTyre& T : Tyres) T = FTyre();
	WetTime = RoofTime = AirTime2 = SinkSeen = 0.f;
}

void FRcCarModel::ResetOnRunway(const FVector& P, float HeadingDeg)
{
	FFlightModel::ResetOnRunway(P, HeadingDeg);
	Stand(P, HeadingDeg);
	Dry[0] = Dry[1] = P;
	DryHeadingDeg[0] = DryHeadingDeg[1] = HeadingDeg;
	DryClock = 0.f;
	EngineRpm = ThrottleActual = SteerDeg = SlipAmount = WaterDepth = Tipped = Hanging = 0.f;
	bReverse = bHandbrake = false;
	for (float& D : WheelDrop) D = CarTravel * 0.6f;
	for (float& S : WheelSpin) S = 0.f;
	for (bool& B : WheelDown) B = true;
}

void FRcCarModel::ResetAirborne(const FVector& P, float HeadingDeg, float)
{
	FVector At = P;
	if (GroundQuery) At.Z = GroundQuery(P).GroundDown;
	ResetOnRunway(At, HeadingDeg);
}

void FRcCarModel::FlipOver()
{
	float Roll, Pitch, Heading;
	GetEulerDeg(Roll, Pitch, Heading);
	const FVector At = PosNed;
	Stand(FVector(At.X, At.Y, FMath::Min(double(GroundQuery ? GroundQuery(At - FVector(0, 0, 0.05)).GroundDown : 0.f), At.Z + CarRest)), Heading);
	PosNed.Z -= 0.06;      // drops back onto its wheels
}

void FRcCarModel::TyreForce(int32 I, float H, FVector& F, FVector& M)
{
	FTyre& T = Tyres[I];
	const bool bFront = I < 2;
	const float X = bFront ? CarAxleX : -CarAxleX, Y = I % 2 ? CarTrackY : -CarTrackY;
	const FVector Up = Attitude.RotateVector(FVector(0, 0, -1));
	const float Steer = bFront ? FMath::DegreesToRadians(SteerDeg) : 0.f;
	const FVector Rolls = Attitude.RotateVector(FVector(FMath::Cos(Steer), FMath::Sin(Steer), 0.f));
	const FVector Hub = PosNed + Attitude.RotateVector(FVector(X, Y, CarHubTop + CarTravel));      // hanging free

	float Press = 0.f;
	FVector N(0, 0, -1);
	FGroundSample On;
	for (const float Ahead : { 0.f, VelBody.X >= 0.f ? 0.03f : -0.03f })
	{
		const FVector P = Hub + Rolls * Ahead;
		const FGroundSample Gs = GroundQuery ? GroundQuery(P - FVector(0, 0, 0.06)) : FGroundSample();
		if (Gs.bSolid && float(P.Z) + CarWheelR - Gs.GroundDown > CarStep) continue;      // beside a wall, not on it
		const FVector Ng = Upwards(Gs);
		const float Lean = float(FVector::DotProduct(Ng, Up));
		if (Lean < 0.3f) continue;                                                        // on its side: the shell carries it
		const float Dist = float(FVector::DotProduct(Hub - FVector(P.X, P.Y, Gs.GroundDown - Roughness(P, Gs)), Ng));
		const float In = (CarWheelR - Dist) / Lean - (Ahead != 0.f ? 0.0115f : 0.f);      // the tyre is round
		if (In > Press) { Press = In; N = Ng; On = Gs; }
	}
	Press = FMath::Min(Press, 0.08f);
	if (Press > 0.f && T.Press >= 0.f)
	{
		// deeper than its own motion explains: an edge came under it
		const float In = -float(FVector::DotProduct(VelAt(FVector(X, Y, CarHubTop + CarTravel - FMath::Min(Press, CarTravel) + CarWheelR)), N));
		Press = FMath::Min(Press, T.Press + (FMath::Max(In, 0.f) + CarLift) * H);
	}
	T.Press = Press;
	WheelDown[I] = Press > 0.f;
	if (!WheelDown[I])
	{
		WheelDrop[I] = FMath::Min(WheelDrop[I] + 0.6f * H, CarTravel);
		T.Load = 0.f;
		const float Free = bFront || !bHandbrake ? (bReverse ? -60.f : 290.f) * ThrottleActual : 0.f;
		T.Spin += (Free - T.Spin) * FMath::Min(H * (ThrottleActual > 0.05f ? 8.f : 1.5f), 1.f);
		return;
	}
	WheelDrop[I] = FMath::Max(CarTravel - Press, 0.f);

	const FVector Pb(X, Y, CarHubTop + WheelDrop[I] + CarWheelR);
	const FVector V = VelAt(Pb);
	const float Closing = -float(FVector::DotProduct(V, N));
	SinkSeen = FMath::Max(SinkSeen, Closing);
	const float Carried = FMath::Clamp(CarSpring * Press + (Closing > 0.f ? CarDampIn : CarDampOut) * Closing + CarBumpSpring * FMath::Max(Press - CarBumpFrom, 0.f), 0.f, 150.f);
	T.Load = Carried;

	const FVector Ahead = (Rolls - N * FVector::DotProduct(Rolls, N)).GetSafeNormal(), Aside = FVector::CrossProduct(Ahead, N);      // to the right
	const float Va = float(FVector::DotProduct(V, Ahead)), Vs = float(FVector::DotProduct(V, Aside));
	const float Mu = (On.bRunway && !On.bLoose ? 1.0f : On.bSolid ? 0.95f : On.bLoose ? 0.85f : 0.78f) * (WaterDepth > 0.02f ? 0.7f : 1.f);
	// slowly up a steep slope the studs dig in
	const float Crawl = On.bRunway && !On.bLoose ? 0.f : 0.35f * FMath::Clamp((1.f + float(N.Z) - 0.04f) / 0.10f, 0.f, 1.f) * FMath::Clamp((8.f - FMath::Abs(float(VelBody.X))) / 4.f, 0.f, 1.f);
	const float Grip = (Mu + Crawl) * FMath::Min(Carried, 20.f);

	float Fa, Fs;
	if (bHandbrake && !bFront)
	{
		// locked: rubs against its motion, in whatever direction that is
		const float Slide = FMath::Sqrt(Va * Va + Vs * Vs), Rub = FMath::Min(Grip * 0.85f, Stick * Slide);
		Fa = Slide > 1e-4f ? -Va / Slide * Rub : 0.f;
		Fs = Slide > 1e-4f ? -Vs / Slide * Rub : 0.f;
		SlipAmount = FMath::Max(SlipAmount, FMath::Clamp(Slide / 4.f, 0.f, 1.f));
		T.Spin = 0.f;
	}
	else
	{
		// most side force at about 8 degrees, and still three quarters of it when it slides across
		const float Slip = Vs / FMath::Max(FMath::Abs(Va), 0.35f);
		Fs = -Grip * FMath::Sin(1.45f * FMath::Atan2(9.f * Slip, 1.f));
		Fs = FMath::Clamp(Fs, -Stick * FMath::Abs(Vs), Stick * FMath::Abs(Vs));
		const float Speed = float(VelBody.X), Share = bFront ? 0.16f : 0.34f;      // rather pushed than pulled: gas in a curve lets the tail come round
		const float Force = bReverse ? -CarBack * (1.f - FMath::Clamp((-Speed - CarTopReverse + 1.f) / 1.f, 0.f, 1.f))
			: FMath::Min(CarDrive, CarPower / FMath::Max(Speed, 1.f)) * (1.f - FMath::Clamp((Speed - CarTopSpeed + 1.5f) / 1.5f, 0.f, 1.f));
		const float Drive = Force * ThrottleActual * Share;
		// the tyres may spin, but keep enough grip to be steered
		const float Most = 0.88f * Grip;
		const float Pull = FMath::Clamp(Drive, -Most, Most);
		const float Hold = (CarCoast * FMath::Max(1.f - 8.f * ThrottleActual, 0.f) + CarBrake * FMath::Clamp(Controls.Brake, 0.f, 1.f)) * 0.25f + (On.bRunway ? 0.02f : 0.05f) * Carried;
		Fa = Pull - FMath::Clamp(Va * Stick, -Hold, Hold);
		const float All = FMath::Sqrt(Fa * Fa + Fs * Fs);
		if (All > Grip && All > 1e-4f) { Fa *= Grip / All; Fs *= Grip / All; }
		const bool bSpins = FMath::Abs(Drive) > Most;
		SlipAmount = FMath::Max(SlipAmount, FMath::Clamp((FMath::Abs(Slip) - 0.15f) * 1.6f, 0.f, 1.f) * FMath::Clamp(FMath::Abs(Vs), 0.f, 1.f));
		if (bSpins) SlipAmount = FMath::Max(SlipAmount, 0.35f);
		T.Spin += (Va / CarWheelR + (bSpins ? FMath::Sign(Drive) * 60.f : 0.f) - T.Spin) * FMath::Min(H * 40.f, 1.f);
	}
	const FVector Fw = N * Carried + Ahead * Fa + Aside * Fs;
	F += Fw;
	M += FVector::CrossProduct(Pb, Attitude.UnrotateVector(Fw));
}

void FRcCarModel::ShellForces(float H, FVector& F, FVector& M)
{
	(void)H;
	bHullContact = false;
	for (const FVector& P : Shell)
	{
		const FVector Pw = PosNed + Attitude.RotateVector(P);
		const FGroundSample Gs = GroundQuery ? GroundQuery(Pw - FVector(0, 0, 0.06)) : FGroundSample();
		const FVector N = Upwards(Gs);
		const float In = (float(Pw.Z) - Gs.GroundDown) * float(-N.Z);
		if (In <= 0.f || (Gs.bSolid && In > 0.08f)) continue;
		bHullContact = true;
		const FVector V = VelAt(P);
		const float Closing = -float(FVector::DotProduct(V, N));
		if (Closing > 1.f) NoteImpact(FMath::Max(1.f, Closing * 0.35f));
		const float Fn = FMath::Clamp(2500.f * FMath::Min(In, 0.05f) + 12.f * Closing, 0.f, 120.f);
		const FVector Slide = V + N * Closing;
		const float Vt = float(Slide.Size());
		const FVector Fw = N * Fn - (Vt > 1e-4f ? Slide * (FMath::Min(0.45f * Fn, 8.f * Vt) / Vt) : FVector(0, 0, 0));
		F += Fw;
		M += FVector::CrossProduct(P, Attitude.UnrotateVector(Fw));
	}
}

void FRcCarModel::HitThings()
{
	if (!bObstaclesNear || !BallQuery) return;
	for (const FVector& Ball : CarBalls)
	{
		FObstacleHit Hit;
		if (!BallQuery(PosNed + Attitude.RotateVector(Ball), VelAt(Ball), CarBallR, Hit)) continue;
		const FVector N = Hit.Normal, P = Ball - Attitude.UnrotateVector(N) * CarBallR;
		PosNed += N * FMath::Clamp(Hit.Depth, 0.f, 0.02f);
		auto Give = [&P](const FVector& Db) { return 1.f / CarMass + float(FVector::DotProduct(FVector::CrossProduct(FVector::CrossProduct(P, Db) / CarInertia, P), Db)); };
		const FVector V = VelAt(P);
		const float Closing = -float(FVector::DotProduct(V, N));
		if (Closing <= 0.f) continue;
		const FVector Nb = Attitude.UnrotateVector(N);
		const float Jn = (Closing > 0.5f ? 1.35f : 1.f) * Closing / Give(Nb);
		FVector J = Nb * Jn;
		const FVector Sb = Attitude.UnrotateVector(V + N * Closing);
		const float Vt = float(Sb.Size());
		if (Vt > 1e-3f) J -= Sb / Vt * FMath::Min(Vt / Give(Sb / Vt), 0.2f * Jn);
		VelBody += J / CarMass;
		Omega += FVector::CrossProduct(P, J) / CarInertia;
		if (Closing > 1.f) NoteImpact(FMath::Max(1.f, Closing * 0.35f));
	}
}

void FRcCarModel::ComeBack(float H)
{
	const float UpZ = -float(Attitude.RotateVector(FVector(0, 0, -1)).Z);
	const bool bAllDown = WheelDown[0] && WheelDown[1] && WheelDown[2] && WheelDown[3];
	if (bAllDown && WaterDepth <= 0.f && UpZ > 0.85f)
	{
		DryClock += H;
		if (DryClock > 1.f)
		{
			DryClock = 0.f;
			float R, P;
			Dry[0] = Dry[1];
			DryHeadingDeg[0] = DryHeadingDeg[1];
			Dry[1] = PosNed + FVector(0, 0, CarRest);
			GetEulerDeg(R, P, DryHeadingDeg[1]);
		}
	}
	WetTime = WaterDepth > 0.20f ? WetTime + H : 0.f;
	const bool bLost = PosNed.Z > 400.0;
	if (WetTime > 1.2f || bLost)
	{
		// turned round: it came from there, ahead is the water
		Stand(Dry[0], DryHeadingDeg[0] + 180.f);
		Dry[1] = Dry[0];
		DryHeadingDeg[0] = DryHeadingDeg[1] = DryHeadingDeg[0] + 180.f;
		DryClock = WaterDepth = 0.f;
		++RescueCount;
		return;
	}
	Tipped = UpZ < 0.35f && VelBody.SizeSquared() < 0.25f && Omega.SizeSquared() < 4.f ? Tipped + H : 0.f;
	if (Tipped > 1.f)
	{
		FlipOver();
		Tipped = 0.f;
		++RescueCount;
	}
}

void FRcCarModel::SubStepOnce(float H)
{
	SinceImpact += H;
	SlipAmount = FMath::Max(SlipAmount - 5.f * H, 0.f);
	ThrottleActual += (FMath::Clamp(Controls.Throttle, 0.f, 1.f) - ThrottleActual) * FMath::Min(H / 0.06f, 1.f);

	const float Speed = float(VelBody.X), Fast = FMath::Abs(Speed), In = FMath::Clamp(Controls.Aileron, -1.f, 1.f);
	float Want = In * CarMaxSteer / (1.f + FMath::Square(Fast / 9.f));
	if (Speed > 2.f)
	{
		// the gyro: into the slide, and against turning faster than the wheel asks for
		const float Drift = FMath::RadiansToDegrees(FMath::Atan2(float(VelBody.Y), Speed));
		const float Turn = FMath::Clamp(Speed * FMath::Tan(FMath::DegreesToRadians(Want)) / (2.f * CarAxleX), -9.f / Speed, 9.f / Speed);
		Want += FMath::Clamp(0.45f * Drift - 5.f * (float(Omega.Z) - Turn), -25.f, 25.f) * FMath::Clamp(Speed - 2.f, 0.f, 1.f);
	}
	SteerDeg = FMath::FInterpConstantTo(SteerDeg, FMath::Clamp(Want, -34.f, 34.f), H, 280.f);

	const FGroundSample Below = GroundQuery ? GroundQuery(PosNed - FVector(0, 0, 0.06)) : FGroundSample();
	WaterDepth = Below.bWater ? FMath::Max(float(PosNed.Z) + CarRest - Below.WaterDown, 0.f) : 0.f;

	FVector F(0, 0, 0), M(0, 0, 0);
	SinkSeen = 0.f;
	for (int32 I = 0; I < 4; ++I) TyreForce(I, H, F, M);
	ShellForces(H, F, M);
	const FVector Vw = VelWorld();
	F -= Vw * (0.018f * float(Vw.Size()));
	if (WaterDepth > 0.f)
	{
		const float Sunk = FMath::Clamp(WaterDepth / 0.15f, 0.f, 1.f);
		F -= Vw * ((4.f + 6.f * float(Vw.Size())) * Sunk);
		F.Z -= CarMass * G * 0.6f * Sunk;
		M -= Omega * (0.15f * Sunk);
	}
	M -= Omega * 0.004f;
	const bool bAnyDown = WheelDown[0] || WheelDown[1] || WheelDown[2] || WheelDown[3], bAllDown = WheelDown[0] && WheelDown[1] && WheelDown[2] && WheelDown[3];
	if (!bAnyDown && !bHullContact && WaterDepth <= 0.f)
	{
		const FVector Up = Attitude.UnrotateVector(FVector(0, 0, -1)), Path = Attitude.UnrotateVector(Vw.GetSafeNormal());
		if (Up.Z < -0.3f)
		{
			// the turning wheels hold it, the brake lowers the nose, the steering turns it a little
			const float Along = Speed > 2.f ? -40.f * float(Path.Z) : 0.f;
			M.Y += CarInertia.Y * (Along - 11.f * float(Omega.Y) - 25.f * Controls.Brake);
			M.X += CarInertia.X * (40.f * float(Up.Y) - 11.f * float(Omega.X));
			M.Z += CarInertia.Z * (6.f * In - 4.f * float(Omega.Z));
		}
	}
	SpecificForceBody = (Attitude.UnrotateVector(F) / (CarMass * G)).GetClampedToMaxSize(3.f);
	F.Z += CarMass * G;
	const FVector Ab = Attitude.UnrotateVector(F) / CarMass;
	VelBody += (Ab - FVector::CrossProduct(Omega, VelBody)) * H;
	const FVector Io(CarInertia.X * Omega.X, CarInertia.Y * Omega.Y, CarInertia.Z * Omega.Z);
	Omega += (M - FVector::CrossProduct(Omega, Io)) / CarInertia * H;
	Omega = Omega.GetClampedToMaxSize(22.f);
	HitThings();
	// parked: tyres that only push back when they move would creep down every slope
	if (bAllDown && ThrottleActual < 0.03f && VelBody.SizeSquared() < 0.0049f && Omega.SizeSquared() < 0.09f && FMath::Abs(float(Ab.Z)) < 0.8f && Below.Normal.Z < -0.8f)
		VelBody = Omega = FVector(0, 0, 0);

	const float W = float(Omega.Size());
	if (W > 1e-6f)
	{
		Attitude = Attitude * FQuat(Omega / W, W * H);
		Attitude.Normalize();
	}
	PosNed += Attitude.RotateVector(VelBody) * H;
	float Turns = 0.f;
	for (int32 I = 0; I < 4; ++I)
	{
		WheelSpin[I] = FMath::Fmod(WheelSpin[I] + Tyres[I].Spin * H, 2.f * PI);
		Turns = FMath::Max(Turns, FMath::Abs(Tyres[I].Spin));
	}
	EngineRpm = FMath::FInterpTo(EngineRpm, Turns * 9.55f * 8.f, H, 25.f);      // motor, geared 8 : 1; about 23000 at full speed

	bOnGround = bAnyDown || bHullContact;
	if (bAnyDown)
	{
		if (AirTime2 > 0.12f && SinkSeen > 0.8f)
		{
			++TouchdownCount;
			LastTouchdownSink = FMath::Min(SinkSeen * 0.4f, 2.f);
		}
		AirTime2 = 0.f;
	}
	else AirTime2 += H;
	AirspeedMs = IasMs = float(VelBody.Size());
	AlphaDeg = BetaDeg = StallWarning = 0.f;
	bStalled = bCrashed = false;
	ComeBack(H);
}

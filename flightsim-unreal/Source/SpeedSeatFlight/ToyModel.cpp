#include "ToyModel.h"

namespace
{
	float WrapRad(float A)
	{
		while (A > PI) A -= 2.f * PI;
		while (A < -PI) A += 2.f * PI;
		return A;
	}
	float Deg(float D) { return FMath::DegreesToRadians(D); }
}

void FToyModel::ResetToy()
{
	Sep = 0.f;
	SwingTime = PushTime = 0.f;
	SlopeN = FVector(0, 0, -1);
	bStalled = false;
	StallWarning = 0.f;
	AlphaDeg = BetaDeg = 0.f;
	FlapsActual = 0.f;
	NoseWheelLoadN = 0.f;
	SpecificForceBody = SpecificForceAvg = FVector(0, 0, -1);
}

void FToyModel::ResetOnRunway(const FVector& P, float HeadingDeg)
{
	FFlightModel::ResetOnRunway(P, HeadingDeg);
	PosNed = P - FVector(0, 0, WheelHeight);
	EngineRpm = 0.f;
	ResetToy();
}

void FToyModel::ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs)
{
	FFlightModel::ResetAirborne(P, HeadingDeg, FMath::Clamp(SpeedMs, 6.f, 9.f));
	ThrottleActual = 0.5f;
	ResetToy();
}

void FToyModel::StepWhole(float Dt)
{
	Dt = FMath::Min(Dt, 0.1f);
	if (Dt <= 0.f) return;
	int32 N = 1;
	while (Dt / N > SubStep) ++N;
	SfAccum = FVector::ZeroVector;
	for (int32 i = 0; i < N; ++i)
	{
		SubStepOnce(Dt / N);
		SfAccum += SpecificForceBody;
	}
	SpecificForceAvg = SfAccum / float(N);
	Accum = 0.f;
}

float FToyModel::Bounce(FVector& V, const FVector& N)
{
	const float Closing = -float(FVector::DotProduct(V, N));
	if (Closing <= 0.f) return 0.f;
	// a light tap just stops, a real hit springs back a little
	V += N * (Closing * (Closing > 0.6f ? 1.35f : 1.f));
	return Closing;
}

void FToyModel::Collide(FVector& V)
{
	if (!bObstaclesNear || !BallQuery) return;
	for (int32 Round = 0; Round < 3; ++Round)      // up to three things at once: a fork, a corner
	{
		FObstacleHit Hit;
		if (!BallQuery(PosNed, V, Radius, Hit)) return;
		const FVector N = Hit.Normal;
		PosNed += N * FMath::Clamp(Hit.Depth, 0.f, 0.03f);
		const float Closing = Bounce(V, N);
		if (Closing > 1.f) NoteImpact(FMath::Max(Closing * 0.35f, 1.f));

		const FVector Nose = Attitude.RotateVector(FVector(1, 0, 0));
		if (N.Z < -0.75f) { PushPitch = 0.12f; PushTime = 0.25f; continue; }     // on top of something
		if (N.Z > 0.75f) { PushPitch = -0.2f; PushTime = 0.3f; continue; }       // under a ceiling or a branch
		const FVector Nf = FVector(N.X, N.Y, 0).GetSafeNormal();
		const float Into = -float(FVector::DotProduct(Nose, Nf));
		if (Into < -0.1f || SwingTime > 0.2f) continue;                          // already turning away
		// swing past it, to the side the player steers to, else to the side the nose already points to
		const FVector Side(-Nf.Y, Nf.X, 0);                                      // to the right when facing the obstacle is -Side
		const FVector Right = Attitude.RotateVector(FVector(0, 1, 0));
		const float Steer = Controls.Aileron + Controls.Rudder;
		float Sign = FVector::DotProduct(Nose, Side) >= 0.0 ? 1.f : -1.f;
		if (FMath::Abs(Steer) > 0.1f && Into > 0.3f) Sign = (FVector::DotProduct(Right, Side) >= 0.0 ? 1.f : -1.f) * (Steer > 0.f ? 1.f : -1.f);
		const FVector Go = Side * Sign + Nf * 0.45f;
		SwingTo = FMath::Atan2(float(Go.Y), float(Go.X));
		SwingTime = 0.5f;
	}
}

void FToyModel::SubStepOnce(float H)
{
	Clock = FMath::Fmod(Clock + H, 1000.f);
	SinceImpact += H;
	const float Thr = FMath::Clamp(Controls.Throttle, 0.f, 1.f);
	const bool bDrive = Thr > 0.03f;
	ThrottleActual += (Thr - ThrottleActual) * FMath::Min(H / 0.35f, 1.f);      // motor and propeller spool up
	EngineRpm += ((bDrive ? 3000.f + 9000.f * ThrottleActual : 0.f) - EngineRpm) * FMath::Min(H * 6.f, 1.f);
	const float Prop = FMath::Clamp(EngineRpm / 12000.f, 0.f, 1.f);

	FVector V = VelWorld();
	const FVector V0 = V;
	const float Speed = float(V.Size());
	float RollDeg, PitchDeg, HeadingDeg;
	GetEulerDeg(RollDeg, PitchDeg, HeadingDeg);
	const float Phi = Deg(RollDeg), Theta = Deg(PitchDeg), Psi = Deg(HeadingDeg);
	const float CosTheta = FMath::Max(FMath::Cos(Theta), 0.2f);
	const FVector Vb = Attitude.UnrotateVector(V);
	const float Slow = FMath::Clamp(Speed / 1.5f, 0.f, 1.f);                      // standing still there is no angle of attack
	const float Alpha = FMath::Atan2(float(Vb.Z), FMath::Max(float(Vb.X), Speed < 0.1f ? 0.1f : -100.f)) * Slow;
	const float Beta = Speed > 0.1f ? FMath::Asin(FMath::Clamp(float(Vb.Y) / Speed, -1.f, 1.f)) * Slow : 0.f;
	const float Gamma = Speed > 0.5f ? FMath::Asin(FMath::Clamp(-float(V.Z) / Speed, -1.f, 1.f)) : Theta;

	// --- stall: the flow separates beyond StallDeg and only comes back well below it ---
	const float AlphaDegNow = FMath::RadiansToDegrees(Alpha);
	const bool bWasStalled = Sep > 0.5f;
	const float WantSep = bOnGround ? 0.f : FMath::Clamp((FMath::Abs(AlphaDegNow) - (bWasStalled ? 9.f : StallDeg)) / 3.f, 0.f, 1.f);
	Sep += (WantSep - Sep) * FMath::Min(H / 0.12f, 1.f);
	if (!bWasStalled && Sep > 0.5f) DropSide = FMath::Abs(Phi) > 0.12f ? FMath::Sign(Phi) : (FMath::Sin(Clock * 5.f) >= 0.f ? 1.f : -1.f);

	// --- forces per mass ---
	const float Brake = FMath::Clamp(FMath::Max(Controls.Brake, Controls.bParkingBrake ? 1.f : 0.f), 0.f, 1.f);
	const float Q = LiftK * Speed * Speed;
	const float Attached = CL0 + CLAlpha * FMath::Clamp(Alpha, -0.3f, 0.3f);
	const float CL = FMath::Lerp(Attached, 0.75f * FMath::Sin(2.f * Alpha), Sep);
	const float SinA = FMath::Sin(Alpha);
	float CD = CD0 + CDInduced * Attached * Attached * (1.f - Sep) + Sep * (0.12f + 1.3f * SinA * SinA) + 0.10f * Brake;
	if (!bOnGround) CD += 0.12f * Leaves;                                        // brushing through a crown
	CD += 0.5f * FMath::Square(FMath::Sin(Beta));
	const FVector Nose = Attitude.RotateVector(FVector(1, 0, 0)), Right = Attitude.RotateVector(FVector(0, 1, 0));
	const FVector Dir = Speed > 0.05f ? V / Speed : Nose;
	const FVector LiftDir = FVector::CrossProduct(Dir, Right).GetSafeNormal() * -1.0;      // up, at right angles to the flow
	const float LiftAcc = Q * CL;
	const float Thrust = G * ThrustG * FMath::Max(Prop * (Prop - FMath::Max(float(Vb.X), 0.f) / PitchSpeed), 0.f);
	FVector Acc = FVector(0, 0, G) + LiftDir * LiftAcc - Dir * (Q * CD) + Nose * Thrust - Right * (Q * 1.4f * FMath::Sin(Beta));

	// --- what the pilot asks for, as turning rates of the body ---
	const float Stick = FMath::Clamp(Controls.Elevator + Controls.Trim * 0.3f, -1.f, 1.f);
	// air over the tail: from the speed and a little from the propeller
	const float Grip = FMath::Clamp((Speed * Speed + 5.f * Prop) / 25.f, 0.04f, 1.f);
	float P, Qr, R;
	if (bOnGround)
	{
		// sits on the slope; the stick lifts the nose once there is enough air over the tail
		const FVector Flat(FMath::Cos(Psi), FMath::Sin(Psi), 0), FlatR(-FMath::Sin(Psi), FMath::Cos(Psi), 0);
		const float Nz = FMath::Min(float(SlopeN.Z), -0.3f);
		const float Up = FMath::Atan2(float(FVector::DotProduct(SlopeN, Flat)) / Nz, 1.f);
		const float Bank = -FMath::Atan2(float(FVector::DotProduct(SlopeN, FlatR)) / Nz, 1.f);
		const float Rotate = FMath::Max(Stick, 0.f) * Deg(10.f) * FMath::Clamp((Speed - 3.4f) / 1.2f, 0.f, 1.f);
		const float Steer = FMath::Clamp((Controls.bWheelSteersGround ? Controls.Aileron : 0.f) + Controls.Rudder, -1.f, 1.f);
		P = 8.f * (Bank - Phi);
		Qr = FMath::Clamp(6.f * (Up + Rotate - Theta), -4.f, Theta < Up - 0.02f ? 4.f : 0.7f);
		R = Steer * 1.4f * FMath::Clamp((Speed + 1.2f * Prop) / 1.5f, 0.f, 1.f);      // the propeller blows at the rudder: it also turns on the spot
	}
	else
	{
		float WantPhi = Controls.Aileron * Deg(MaxBankDeg);
		WantPhi += 0.015f * FMath::Sin(Clock * 2.3f) + 0.009f * FMath::Sin(Clock * 5.1f);   // never quite still
		if (SwingTime > 0.f) WantPhi *= 0.3f;
		// trimmed for level flight; with a lot of power it climbs a little by itself
		const float WantGamma = Stick * Deg(MaxClimbDeg) + Deg(3.f) * FMath::Clamp((Thr - 0.7f) / 0.3f, 0.f, 1.f);
		// lift for the wanted path. The angle of attack is limited; only a stick well back pulls it into the stall
		const float Load = FMath::Cos(Gamma) / FMath::Max(FMath::Cos(Phi), 0.5f) + FMath::Clamp((WantGamma - Gamma > 0.5f ? 3.5f : 1.6f) * (WantGamma - Gamma) * Speed / G, -1.f, 2.5f);
		const float Pull = FMath::Clamp((Stick - 0.45f) / 0.35f, 0.f, 1.f);
		float WantAlpha = (G * FMath::Clamp(Load, -0.6f, 3.5f) / FMath::Max(Q, 0.5f) - CL0) / CLAlpha;
		WantAlpha = FMath::Clamp(WantAlpha, Deg(-8.f), Deg(FMath::Lerp(SafeAlphaDeg, 22.f, Pull)));
		if (Sep > 0.3f && Stick < 0.45f) WantAlpha = FMath::Min(WantAlpha, Deg(2.f - 6.f * FMath::Max(-Stick, 0.f)));

		// the nose follows the curving path (that alone keeps the angles), the surfaces correct what is left
		const FVector Turn = Speed > 1.f ? FVector::CrossProduct(Dir, Acc) / FMath::Max(Speed, 2.5f) : FVector::ZeroVector;
		const FVector TurnB = Attitude.UnrotateVector(Turn);
		P = FMath::Clamp(4.5f * WrapRad(WantPhi - Phi), -2.6f, 2.6f) * Grip * (1.f - 0.7f * Sep) + float(TurnB.X) * Grip;
		Qr = float(TurnB.Y) * Grip + FMath::Clamp(4.5f * (WantAlpha - Alpha), -2.5f, 1.6f) * Grip;
		R = float(TurnB.Z) * Grip + 5.f * Beta * Grip + Controls.Rudder * 0.8f * Grip;
		// stalled: the nose falls and one wing drops
		P += Sep * DropSide * 1.5f * (1.f - 0.6f * FMath::Clamp(FMath::Abs(Phi), 0.f, 1.2f));
		Qr -= Sep * 0.9f;
		// hardly any speed: heavy nose, it tips forward
		Qr -= FMath::Clamp(1.f - Speed / 3.f, 0.f, 1.f) * 1.4f * FMath::Clamp(Theta + 0.5f, 0.f, 1.f);
	}
	if (PushTime > 0.f)
	{
		PushTime -= H;
		if (!bOnGround) Qr = FMath::Clamp(5.f * (PushPitch - Theta), -2.5f, 2.5f);
	}
	if (SwingTime > 0.f)
	{
		SwingTime -= H;
		const float Yaw = FMath::Clamp(WrapRad(SwingTo - Psi) * 9.f, -6.f, 6.f);
		P -= Yaw * FMath::Sin(Theta);
		Qr += Yaw * FMath::Sin(Phi) * CosTheta;
		R = Yaw * FMath::Cos(Phi) * CosTheta;
	}

	// --- attitude: the surfaces turn it with some inertia ---
	const float Lag = FMath::Min(H * (SwingTime > 0.f || bOnGround ? 14.f : 9.f), 1.f);
	Omega += (FVector(P, Qr, R) - Omega) * Lag;
	const float Rate = float(Omega.Size());
	if (Rate > 1e-5f) Attitude = Attitude * FQuat(Omega / Rate, Rate * H);
	Attitude.Normalize();

	// --- wheels ---
	if (bOnGround)
	{
		const FVector Side = FVector::CrossProduct(SlopeN * -1.0, Nose).GetSafeNormal();
		const FVector Ahead = FVector::CrossProduct(Side, SlopeN * -1.0).GetSafeNormal();
		const float Along = float(FVector::DotProduct(V, Ahead)), Across = float(FVector::DotProduct(V, Side));
		const float Weight = FMath::Clamp(1.f - LiftAcc / G, 0.f, 1.f);
		const float Friction = G * Weight * (bDrive ? 0.07f + 0.45f * Brake : 0.35f);           // short grass; motor off: it stays put
		const float Push = float(FVector::DotProduct(Acc, Ahead));
		if (FMath::Abs(Along) < 0.05f && FMath::Abs(Push) < Friction) Acc -= Ahead * Push + Ahead * (Along / 0.05f);
		else Acc -= Ahead * (FMath::Sign(Along != 0.f ? Along : Push) * FMath::Min(Friction, FMath::Abs(Along) / H + FMath::Abs(Push)));
		Acc -= Side * FMath::Clamp(Across * 9.f, -12.f, 12.f);
	}
	V += Acc * H;
	PosNed += V * H;

	// --- ground and water: it rolls on both ---
	const bool bWas = bOnGround;
	bOnGround = false;
	FGroundSample Gs = GroundQuery ? GroundQuery(PosNed) : FGroundSample();
	const float Pen = float(PosNed.Z) + WheelHeight - Gs.GroundDown;
	if (Pen > -0.004f)
	{
		FVector N = Gs.bWater ? FVector(0, 0, -1) : Gs.Normal.GetSafeNormal();
		if (N.Z > -0.05f) N = FVector(0, 0, -1);
		if (Pen > 0.f)
		{
			// out along the slope's normal; whatever is left (a step in the ground) straight up
			PosNed += N * (Pen * -N.Z);
			const float Left = float(PosNed.Z) + WheelHeight - (GroundQuery ? GroundQuery(PosNed).GroundDown : 0.f);
			if (Left > 0.f) PosNed.Z -= Left;
		}
		const float Closing = Bounce(V, N);
		if (N.Z > -0.45f)
		{
			// steeper than 63 degrees: a wall, not a floor
			if (Closing > 1.f) NoteImpact(FMath::Max(Closing * 0.35f, 1.f));
			const FVector Nf = FVector(N.X, N.Y, 0).GetSafeNormal();
			if (SwingTime < 0.2f && FVector::DotProduct(Nose, Nf) < 0.1)
			{
				const FVector Side(-Nf.Y, Nf.X, 0);
				const FVector Go = Side * (FVector::DotProduct(Nose, Side) >= 0.0 ? 1.0 : -1.0) + Nf * 0.45;
				SwingTo = FMath::Atan2(float(Go.Y), float(Go.X));
				SwingTime = 0.5f;
			}
		}
		else
		{
			bOnGround = true;
			SlopeN = N;
			if (!bWas && Closing > 0.8f)
			{
				++TouchdownCount;
				LastTouchdownSink = FMath::Min(Closing * 0.4f, 2.f);
			}
			if (!bDrive && Speed < 0.08f) V = FVector::ZeroVector;
		}
	}
	Collide(V);
	Leaves = bObstaclesNear && FoliageQuery ? FoliageQuery(PosNed) : 0.f;

	// --- outputs ---
	VelBody = Attitude.UnrotateVector(V);
	AirspeedMs = IasMs = float(V.Size());
	AlphaDeg = bOnGround ? 0.f : AlphaDegNow;
	BetaDeg = FMath::RadiansToDegrees(Beta);
	bStalled = !bOnGround && Sep > 0.5f;
	StallWarning = bOnGround ? 0.f : FMath::Max(Sep, FMath::Clamp((AlphaDegNow - 10.5f) / 6.f, 0.f, 0.6f)) * FMath::Clamp(Speed / 2.f, 0.f, 1.f);
	// felt acceleration; the hit itself reaches the seat as a small, bounded jolt (ImpactCount)
	const FVector Felt = ((V - V0) / H / G).GetClampedToMaxSize(3.f);
	// the seat shows the attitude like in the Cessna: sideways shoves (a bump, a slip) would tilt it against the bank
	const FVector Level = Attitude.UnrotateVector(FVector(0, 0, -1));
	SpecificForceBody = Level + Attitude.UnrotateVector(Felt);
	SpecificForceBody.Y = Level.Y * 0.1;
}

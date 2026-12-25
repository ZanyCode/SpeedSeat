#include "ToyModel.h"

namespace
{
	float WrapRad(float A)
	{
		while (A > PI) A -= 2.f * PI;
		while (A < -PI) A += 2.f * PI;
		return A;
	}
	/** Critically damped-ish spring towards a wanted angle. */
	void Follow(float& Rate, float Angle, float Want, float W, float MaxRate, float H)
	{
		Rate += (W * W * (Want - Angle) - 1.8f * W * Rate) * H;
		Rate = FMath::Clamp(Rate, -MaxRate, MaxRate);
	}
}

void FToyModel::ResetToy()
{
	RollRate = PitchRate = YawRate = 0.f;
	SwingTime = PushTime = 0.f;
	bClimbOut = false;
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
	FFlightModel::ResetAirborne(P, HeadingDeg, FMath::Clamp(SpeedMs, MinSpeed, MaxSpeed));
	ThrottleActual = 0.35f;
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
	ThrottleActual += (Thr - ThrottleActual) * FMath::Min(H / 0.12f, 1.f);
	EngineRpm += ((Thr > 0.01f ? 3000.f + 9000.f * ThrottleActual : 0.f) - EngineRpm) * FMath::Min(H * 8.f, 1.f);

	FVector V = VelWorld();
	const FVector V0 = V;
	const float Speed = float(V.Size());
	float RollDeg, PitchDeg, HeadingDeg;
	GetEulerDeg(RollDeg, PitchDeg, HeadingDeg);
	float Phi = FMath::DegreesToRadians(RollDeg), Theta = FMath::DegreesToRadians(PitchDeg), Psi = FMath::DegreesToRadians(HeadingDeg);
	const FVector Flat(FMath::Cos(Psi), FMath::Sin(Psi), 0), FlatR(-FMath::Sin(Psi), FMath::Cos(Psi), 0);
	const bool bDrive = Thr > 0.03f;

	// --- what the pilot asks for ---
	const float Stick = FMath::Clamp(Controls.Elevator + Controls.Trim * 0.3f, -1.f, 1.f);
	float WantPhi = Controls.Aileron * FMath::DegreesToRadians(MaxBankDeg);
	float WantTheta = Stick * FMath::DegreesToRadians(MaxClimbDeg);
	float WantYaw = 0.f;
	if (bOnGround)
	{
		// sits on the slope; with throttle it lifts off by itself unless the stick is pushed
		const float Nz = FMath::Min(float(SlopeN.Z), -0.3f);
		const float Up = FMath::Atan2(float(FVector::DotProduct(SlopeN, Flat)) / Nz, 1.f);
		const float Bank = -FMath::Atan2(float(FVector::DotProduct(SlopeN, FlatR)) / Nz, 1.f);
		WantTheta = FMath::Max(WantTheta, Up);
		if (bDrive && Stick > -0.1f && Speed > 2.2f) WantTheta = FMath::Max(WantTheta, Up + 0.10f);
		WantPhi = Bank;
		const float Steer = FMath::Clamp((Controls.bWheelSteersGround ? Controls.Aileron : 0.f) + Controls.Rudder, -1.f, 1.f);
		WantYaw = Steer * 2.6f * FMath::Clamp(Speed / 1.5f, 0.f, 1.f);
	}
	else
	{
		if (!bDrive) WantTheta -= 0.12f;                  // no power: a flat glide
		else if (bClimbOut) WantTheta = FMath::Max(WantTheta, 0.26f);
		WantPhi += 0.02f * FMath::Sin(Clock * 2.3f) + 0.012f * FMath::Sin(Clock * 5.1f);   // never quite still
		WantTheta += 0.010f * FMath::Sin(Clock * 1.7f);
		WantYaw = FMath::Clamp(G * FMath::Tan(Phi) / FMath::Max(Speed, 3.f), -3.2f, 3.2f) + Controls.Rudder * 1.6f;
	}
	if (PushTime > 0.f)
	{
		PushTime -= H;
		WantTheta = PushPitch > 0.f ? FMath::Max(WantTheta, PushPitch) : FMath::Min(WantTheta, PushPitch);
	}
	if (SwingTime > 0.f)
	{
		SwingTime -= H;
		WantYaw = FMath::Clamp(WrapRad(SwingTo - Psi) * 9.f, -6.f, 6.f);
		if (!bOnGround) WantPhi = FMath::Clamp(WantYaw * 0.12f, -0.6f, 0.6f);
	}

	// --- attitude ---
	Follow(RollRate, Phi, WantPhi, 11.f, 9.f, H);
	Follow(PitchRate, Theta, WantTheta, 8.f, 5.f, H);
	YawRate += (WantYaw - YawRate) * FMath::Min(H * 12.f, 1.f);
	Phi = FMath::Clamp(Phi + RollRate * H, -1.4f, 1.4f);
	Theta = FMath::Clamp(Theta + PitchRate * H, -1.2f, 1.2f);
	Psi += YawRate * H;
	Attitude = FQuat(FVector(0, 0, 1), Psi) * FQuat(FVector(0, 1, 0), Theta) * FQuat(FVector(1, 0, 0), Phi);
	Attitude.Normalize();
	Omega = FVector(RollRate - YawRate * FMath::Sin(Theta), PitchRate * FMath::Cos(Phi) + YawRate * FMath::Sin(Phi) * FMath::Cos(Theta),
		-PitchRate * FMath::Sin(Phi) + YawRate * FMath::Cos(Phi) * FMath::Cos(Theta));

	// --- speed: follows the nose, uphill slower, downhill faster ---
	const FVector Nose = Attitude.RotateVector(FVector(1, 0, 0));
	const float Brake = FMath::Clamp(FMath::Max(Controls.Brake, Controls.bParkingBrake ? 1.f : 0.f), 0.f, 1.f);
	float Want = MinSpeed + (MaxSpeed - MinSpeed) * ThrottleActual;
	if (bOnGround) Want = bDrive && Brake < 0.5f ? Want : 0.f;
	else Want = FMath::Max(FMath::Lerp(Want, 2.6f, Brake) - 4.f * FMath::Sin(Theta), 2.6f);
	if (Leaves > 0.f && !bOnGround) Want = FMath::Max(Want * (1.f - 0.3f * Leaves), 2.6f);
	const float Along = float(FVector::DotProduct(V, Nose));
	const FVector Slip = V - Nose * Along;
	const float Lift = bOnGround ? 1.f : FMath::Clamp(FMath::Square(Speed / 2.2f), 0.f, 1.f);   // too slow after a hit: it sags
	FVector Acc = Nose * FMath::Clamp((Want - Along) / 0.45f, -9.f, 11.f) - Slip * ((bOnGround ? 9.f : 7.f) * Lift);
	Acc += FVector(0, 0, G * (1.f - Lift));
	V += Acc * H;
	PosNed += V * H;

	// --- ground and water: it rolls on both ---
	const bool bWas = bOnGround;
	bOnGround = false;
	FGroundSample Gs = GroundQuery ? GroundQuery(PosNed) : FGroundSample();
	const float Pen = float(PosNed.Z) + WheelHeight - Gs.GroundDown;
	if (Pen < -1.f || !bDrive || FMath::Abs(Stick) > 0.15f) bClimbOut = false;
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
			bClimbOut = true;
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
	AlphaDeg = BetaDeg = 0.f;
	// felt acceleration; the hit itself reaches the seat as a small, bounded jolt (ImpactCount)
	const FVector Felt = ((V - V0) / H / G).GetClampedToMaxSize(3.f);
	// the seat shows the attitude like in the Cessna: the sideways shove of a bump would tilt it against the bank for a moment
	const FVector Level = Attitude.UnrotateVector(FVector(0, 0, -1));
	SpecificForceBody = Level + Attitude.UnrotateVector(Felt);
	if (SinceImpact < 1.f) SpecificForceBody.Y = Level.Y * 0.1;
}

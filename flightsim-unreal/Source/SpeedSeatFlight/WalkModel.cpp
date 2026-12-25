#include "WalkModel.h"

namespace
{
	constexpr float JumpSpeed = 4.6f;          // 1.1 m high
	constexpr float StickDown = 0.35f;         // follows the ground down a step this high
	constexpr float SwimDepth = 1.4f;          // soles below the surface while swimming
	constexpr float TooSteep = 1.2f;           // 50 degrees: slides down
}

void FWalkModel::ResetOnRunway(const FVector& P, float HeadingDeg)
{
	FFlightModel::ResetOnRunway(P, HeadingDeg);
	PosNed = P - FVector(0, 0, BodyCentre);
	Walk = FWalkInput();
	Walk.HeadingDeg = HeadingDeg;
	Attitude = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(HeadingDeg));
	VelBody = Omega = Move = LastVelWorld = FVector(0, 0, 0);
	SpecificForceBody = SpecificForceAvg = FVector(0, 0, -1);
	EngineRpm = ThrottleActual = IasMs = AirspeedMs = AlphaDeg = BetaDeg = StallWarning = NoseWheelLoadN = FlapsActual = 0.f;
	bStalled = bSwimming = false;
	bDown = bOnGround = true;
	WaterDepth = Mud = 0.f;
	SlopeX = SlopeY = SlopeTimer = JumpWish = SinceDown = 0.f;
	Phase = BobSize = StepLag = Dip = SafeTimer = 0.f;
	SafePos = P;
	Under = GroundAt(P);
}

void FWalkModel::ResetAirborne(const FVector& P, float HeadingDeg, float SpeedMs)
{
	// a person starts on the ground
	(void)SpeedMs;
	FVector At = P;
	if (GroundQuery) At.Z = GroundQuery(P).GroundDown;
	ResetOnRunway(At, HeadingDeg);
}

FGroundSample FWalkModel::GroundAt(const FVector& Feet) const
{
	// asked from the height of a step: what is higher is a wall
	if (GroundQuery) return GroundQuery(Feet - FVector(0, 0, StepUp));
	FGroundSample S;
	S.GroundDown = float(Feet.Z);
	return S;
}

void FWalkModel::FeelSlope(const FVector& Feet)
{
	// The gentler side counts: at the edge of a pier or in front of a step one side falls away, but it is no slope.
	auto Along = [&](const FVector& D)
	{
		constexpr float Reach = 0.2f;
		const float Mid = Under.GroundDown;
		const float A = (GroundAt(Feet + D * Reach).GroundDown - Mid) / Reach, B = (Mid - GroundAt(Feet - D * Reach).GroundDown) / Reach;
		if (A * B <= 0.f) return 0.f;
		return FMath::Abs(A) < FMath::Abs(B) ? A : B;
	};
	SlopeX = Along(FVector(1, 0, 0));
	SlopeY = Along(FVector(0, 1, 0));
}

void FWalkModel::Collide(FVector& Feet, float H)
{
	if (!bObstaclesNear || !BallQuery) return;
	for (int32 Round = 0; Round < 3; ++Round)      // a corner has two walls
	{
		bool bAny = false;
		for (const FBall& B : Balls)
		{
			FObstacleHit Hit;
			if (!BallQuery(Feet + Move * H - FVector(0, 0, B.Up), Move, B.R, Hit)) continue;
			if (Hit.Normal.Z > 0.6 && Move.Z < 0.0) { Move.Z = 0.0; bAny = true; }      // head against a ceiling
			FVector N(Hit.Normal.X, Hit.Normal.Y, 0);
			const float L = float(N.Size());
			if (L < 0.25f) continue;
			N = N / L;
			const float Closing = -float(FVector::DotProduct(Move, N));
			if (Closing > 0.f) { Move += N * Closing; bAny = true; }
			if (Hit.Depth > 0.f) { Feet += N * FMath::Min(Hit.Depth, 0.05f); bAny = true; }
		}
		if (!bAny) return;
	}
}

void FWalkModel::SubStepOnce(float H)
{
	SinceImpact += H;
	JumpWish -= H;
	SinceDown = bDown ? 0.f : SinceDown + H;
	const float Yaw = FMath::DegreesToRadians(Walk.HeadingDeg);
	const FVector F(FMath::Cos(Yaw), FMath::Sin(Yaw), 0), R(-FMath::Sin(Yaw), FMath::Cos(Yaw), 0);
	FVector Feet = PosNed + FVector(0, 0, BodyCentre);

	SlopeTimer -= H;
	if (SlopeTimer <= 0.f) { SlopeTimer = 1.f / 60.f; FeelSlope(Feet); }
	const FVector Downhill(SlopeX, SlopeY, 0);
	const float Steep = float(Downhill.Size());
	const bool bSlide = bDown && !bSwimming && Steep > TooSteep;

	// --- where to, how fast
	FVector Want = F * (Walk.Forward * (Walk.Forward < 0.f ? 0.7f : 1.f)) + R * (Walk.Right * 0.85f);
	Want = Want.GetClampedToMaxSize(1.f);
	float Top = Walk.bRun ? (Walk.Forward > 0.f ? RunSpeed : 0.6f * RunSpeed) : WalkSpeed;
	if (bSwimming) Top = Walk.bRun ? 2.4f : 1.5f;
	else
	{
		const float Climb = -float(FVector::DotProduct(Downhill, Want));
		Top *= FMath::Lerp(1.f, 0.4f, FMath::Clamp(WaterDepth / 1.2f, 0.f, 1.f)) * (1.f - 0.5f * Mud) / (1.f + 0.9f * FMath::Max(Climb, 0.f));
	}
	Want = Want * Top;
	float Grip = bSwimming ? 5.f : bDown ? 26.f : 5.f;      // m/s^2
	if (bSlide)
	{
		const FVector D = Downhill / Steep;
		const float Up = -float(FVector::DotProduct(Want, D));
		if (Up > 0.f) Want += D * Up;
		Grip = 2.5f;
		Move += D * (G * Steep / (1.f + Steep * Steep) * H);
		const float Climbing = -float(FVector::DotProduct(Move, D));      // a run-up ends after a step or two
		if (Climbing > 0.f) Move += D * FMath::Min(Climbing, 25.f * H);
	}
	const FVector Level(Move.X, Move.Y, 0);
	const FVector Change = (Want - Level).GetClampedToMaxSize(Grip * H);
	Move += Change;

	// --- up and down
	if (bSwimming)
	{
		const float Off = SwimDepth - WaterDepth;            // + = floats too high
		Move.Z += (Off * 14.f - 5.f * float(Move.Z)) * H;
		if (JumpWish > 0.f && Off > -0.15f) { Move.Z = -3.8f; JumpWish = 0.f; }      // up onto a ledge
	}
	else if (JumpWish > 0.f && SinceDown < 0.1f && !bSlide)
	{
		Move.Z = -JumpSpeed * (1.f - 0.3f * Mud) * (1.f - 0.4f * FMath::Clamp(WaterDepth, 0.f, 1.f));
		JumpWish = 0.f;
		bDown = false;
		SinceDown = 1.f;
	}
	else if (!bDown) Move.Z += G * H;

	Collide(Feet, H);
	const FVector From = Feet;
	Feet += Move * H;

	// --- ground and water
	const FGroundSample Before = Under;
	Under = GroundAt(Feet);
	float Gap = Under.GroundDown - float(Feet.Z);       // + = air below the soles
	if (Gap < -StepUp && Before.GroundDown - float(From.Z) >= -StepUp)
	{
		// a bank higher than a step: it stops the person like a wall
		Feet.X = From.X;
		Feet.Y = From.Y;
		Move.X = Move.Y = 0.0;
		Under = Before;
		Gap = Under.GroundDown - float(Feet.Z);
	}
	WaterDepth = Under.bWater ? FMath::Max(float(Feet.Z) - Under.WaterDown, 0.f) : 0.f;
	if (bDown && !bSwimming)
	{
		if (Gap < StickDown)
		{
			Feet.Z = Under.GroundDown;
			Move.Z = 0.0;
			if (FMath::Abs(Gap) > 0.045f) StepLag = FMath::Clamp(StepLag - Gap, -0.5f, 0.5f);      // the eyes follow a step softly
		}
		else bDown = false;
	}
	else if (Gap <= 0.f)
	{
		Feet.Z = Under.GroundDown;
		if (Move.Z >= 0.0)
		{
			const float Fall = float(Move.Z);
			Move.Z = 0.0;
			if (!bSwimming)
			{
				bDown = true;
				if (Fall > 1.5f) { ++TouchdownCount; LastTouchdownSink = Fall; Dip = FMath::Min(Dip + 0.03f * Fall, 0.3f); }
			}
		}
	}
	bSwimming = WaterDepth > (bSwimming ? SwimFrom - 0.15f : SwimFrom);
	if (bSwimming) bDown = false;

	// --- steps
	const float Speed = float(FVector(Move.X, Move.Y, 0).Size());
	const bool bStepping = (bDown || bSwimming) && Speed > 0.3f;
	if (bStepping)
	{
		const float Stride = bSwimming ? 1.6f : FMath::Lerp(0.6f, 1.4f, FMath::Clamp(Speed / RunSpeed, 0.f, 1.f));
		Phase += Speed * H / Stride;
		if (Phase >= 1.f) { Phase -= 1.f; ++StepCount; StepSpeed = Speed; }
	}
	const float Bob = bStepping && !bSwimming ? FMath::Lerp(0.012f, 0.04f, FMath::Clamp(Speed / RunSpeed, 0.f, 1.f)) : 0.f;
	BobSize += (Bob - BobSize) * FMath::Min(H * 8.f, 1.f);
	StepLag -= StepLag * FMath::Min(H * 11.f, 1.f);
	Dip -= Dip * FMath::Min(H * 7.f, 1.f);

	PosNed = Feet - FVector(0, 0, BodyCentre);
	Attitude = FQuat(FVector(0, 0, 1), Yaw);
	VelBody = Attitude.UnrotateVector(Move);
	SpecificForceBody = FVector(0, 0, -1);
	bOnGround = bDown || bSwimming;

	SafeTimer += H;
	if (bDown && WaterDepth <= 0.f && !bSlide && SafeTimer > 1.f) { SafeTimer = 0.f; SafePos = Feet; }
	if (PosNed.Z > 400.0) { ++RescueCount; ResetOnRunway(FVector(SafePos), Walk.HeadingDeg); }      // lost below the world
}

float FWalkModel::EyeUp() const
{
	return EyeHeight - BodyCentre + BobSize * FMath::Cos(2.f * PI * Phase) - StepLag - Dip;
}

float FWalkModel::EyeRight() const
{
	return 0.5f * BobSize * FMath::Sin(PI * (Phase + float(StepCount & 1)));
}

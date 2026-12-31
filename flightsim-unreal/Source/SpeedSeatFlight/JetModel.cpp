#include "JetModel.h"

const FVector FJetModel::JetNose(3.77f, 0.f, 2.43f);
const FVector FJetModel::JetLeft(-0.41f, -1.93f, 2.20f);
const FVector FJetModel::JetRight(-0.41f, 1.93f, 2.20f);

namespace
{
	const FVector JetInertia(24000.f, 92000.f, 112000.f);   // kg m^2
	constexpr float CLa = 3.6f;             // lift slope with canard, 1/rad
	constexpr float StandPitchDeg = 3.15f;  // the jet stands nose up on its gear

	float JetSmooth(float E0, float E1, float X)
	{
		const float T = FMath::Clamp((X - E0) / (E1 - E0), 0.f, 1.f);
		return T * T * (3.f - 2.f * T);
	}

	const FVector JetCrashPoints[] = {
		FVector(9.1f, 0.f, 0.19f),      // nose
		FVector(4.3f, 0.f, 1.18f),      // intake lip
		FVector(-1.f, 0.f, 1.05f),      // belly
		FVector(-5.65f, -0.47f, 0.62f), FVector(-5.65f, 0.47f, 0.62f),   // nozzles (tail strike)
		FVector(-3.5f, -5.4f, 0.50f), FVector(-3.5f, 5.4f, 0.50f),       // wing-tip pods
		FVector(-6.5f, 0.f, -3.3f),     // fin
		FVector(4.7f, 0.f, -1.33f),     // canopy
	};
}

void FJetModel::ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg)
{
	FFlightModel::ResetOnRunway(PosNedOnGround, HeadingDeg);
	Attitude = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(HeadingDeg)) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(StandPitchDeg));
	PosNed = PosNedOnGround - FVector(0, 0, 2.20f - 0.09f);
	bGearDown = true;
	GearActual = 1.f;
	AirbrakeActual = Spool = Afterburner = 0.f;
	EngineRpm = 60.f;               // per cent, as in Step (the menu shows it before the first step)
	LoadFactor = 1.f;
	for (bool& B : JetTouch) B = true;
}

void FJetModel::ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs)
{
	FFlightModel::ResetAirborne(PosNedCg, HeadingDeg, SpeedMs);
	// start trimmed: angle of attack for level flight at this speed
	const float Q = 0.5f * 1.2f * FMath::Square(FMath::Max(SpeedMs, 60.f)) * JetWingArea;
	const float A = FMath::Clamp(JetMass * G / Q / CLa, 0.f, 0.35f);
	Attitude = Attitude * FQuat(FVector(0, 1, 0), A);
	VelBody = FVector(SpeedMs * FMath::Cos(A), 0.f, SpeedMs * FMath::Sin(A));
	LastVelWorld = VelWorld();
	bGearDown = false;
	bHoldPath = false;
	GearActual = AirbrakeActual = Afterburner = 0.f;
	Spool = 0.4f;
	LoadFactor = 1.f;
	for (bool& B : JetTouch) B = false;
}

void FJetModel::Wheel(int32 I, const FVector& P, float Spring, float Damp, float Steer, FVector& F, FVector& M, bool& bTouch)
{
	const FVector Pw = PosNed + Attitude.RotateVector(P);
	const FGroundSample Gs = GroundQuery ? GroundQuery(Pw) : FGroundSample();
	const float Pen = Pw.Z - Gs.GroundDown;
	if (I == 0) NoseWheelLoadN = 0.f;
	if (Pen <= 0.f || (Gs.bSolid && Pen > 0.6f))   // under the roof of a hangar, not on it (walls: CheckJetObstacles)
	{
		JetTouch[I] = false;
		return;
	}
	bTouch = true;
	FVector Nrm = Gs.Normal.GetSafeNormal();
	if (Nrm.Z > -0.2f) Nrm = FVector(0, 0, -1);
	const FVector Vp = Attitude.RotateVector(VelBody + FVector::CrossProduct(Omega, P));
	const float Close = -FVector::DotProduct(Vp, Nrm);
	if (!bWasOnGround) PendingTouchdownSink = FMath::Max(PendingTouchdownSink, Close);
	// a fighter's gear takes more than the Cessna's: 6 m/s on the mains, 4.5 m/s on the nose wheel
	const bool bBroken = Pen > 0.55f || (!JetTouch[I] && Close > (I == 0 ? 4.5f : 6.f)) || GearActual < 0.95f;
	if (Gs.bWater || bBroken)
	{
		bCrashed = true;
		CrashReason = Gs.bWater ? TEXT("Im Wasser gelandet") : GearActual < 0.95f ? TEXT("Fahrwerk nicht ausgefahren") : TEXT("Harte Landung");
		return;
	}
	JetTouch[I] = true;
	const float N = FMath::Max(Spring * Pen * float(-Nrm.Z) + Damp * Close, 0.f);
	if (I == 0) NoseWheelLoadN = N;
	FVector Fwd = Attitude.RotateVector(FVector(FMath::Cos(Steer), FMath::Sin(Steer), 0.f));
	Fwd = (Fwd - Nrm * FVector::DotProduct(Fwd, Nrm)).GetSafeNormal();
	const FVector Side = FVector::CrossProduct(Fwd, Nrm);
	const float VLong = FVector::DotProduct(Vp, Fwd), VLat = FVector::DotProduct(Vp, Side);
	const float Toe = I == 1 ? Controls.BrakeLeft : I == 2 ? Controls.BrakeRight : 0.f;
	const float Brake = I == 0 ? 0.f : FMath::Clamp(FMath::Max(FMath::Max(Controls.Brake, Toe), Controls.bParkingBrake ? 1.f : 0.f), 0.f, 1.f);
	const float MuLong = (Gs.bRunway ? 0.02f : 0.07f) + 0.6f * Brake;
	const float FLong = -FMath::Clamp(VLong * 40000.f, -MuLong * N, MuLong * N);
	const float FLat = -FMath::Clamp(VLat * 40000.f, -0.75f * N, 0.75f * N);
	const FVector Fb = Attitude.UnrotateVector(Nrm * N + Fwd * FLong + Side * FLat);
	F += Fb;
	M += FVector::CrossProduct(P, Fb);
}

void FJetModel::Forces(FVector& F, FVector& M)
{
	F = M = FVector::ZeroVector;
	const FVector Va = AirVelBody();
	const float V = Va.Size();
	AirspeedMs = V;
	const float Alt = -PosNed.Z;
	const float Rho = 1.225f * FMath::Pow(FMath::Max(1.f - 2.2558e-5f * Alt, 0.5f), 4.2559f);
	const float Sigma = Rho / 1.225f;
	IasMs = V * FMath::Sqrt(Sigma);
	Mach = V / FMath::Sqrt(1.4f * 287.05f * FMath::Max(288.15f - 0.0065f * Alt, 200.f));

	float Alpha = 0.f, Beta = 0.f;
	if (V > 1.f)
	{
		Alpha = FMath::Atan2(Va.Z, Va.X);
		Beta = FMath::Asin(FMath::Clamp(float(Va.Y / V), -1.f, 1.f));
	}
	AlphaDeg = FMath::RadiansToDegrees(Alpha);
	BetaDeg = FMath::RadiansToDegrees(Beta);
	float Hag = 100.f;
	if (GroundQuery)
	{
		const FGroundSample Gs = GroundQuery(PosNed);
		Hag = FMath::Max(Gs.GroundDown - float(PosNed.Z) - 0.5f, 0.3f);
		LastGroundDown = FMath::Min(Gs.GroundDown, 0.f);
	}

	const float Elev = FMath::Clamp(Controls.Elevator, -1.f, 1.f);
	float RudderIn = Controls.Rudder;
	if (Controls.bWheelSteersGround)
	{
		RudderIn += Controls.Aileron * NoseSteerBlend * FMath::Clamp(1.f - FMath::Abs(float(VelBody.X)) / 60.f, 0.15f, 1.f);
	}
	RudderIn = FMath::Clamp(RudderIn, -1.f, 1.f);

	const float Qbar = 0.5f * Rho * V * V;
	const float QS = Qbar * JetWingArea;
	float Roll, Pitch, Heading;
	GetEulerDeg(Roll, Pitch, Heading);
	const FVector Up = Attitude.UnrotateVector(FVector(0, 0, -1));   // world up in body axes
	const float GravN = -Up.Z;                                        // part of gravity along the lift axis: 1 = level, -1 = inverted

	StallWarning = 0.f;
	bStalled = false;
	if (V > 1.f)
	{
		// --- lift, drag ---
		const float AMax = FMath::DegreesToRadians(30.f);
		const float Sep = JetSmooth(AMax, AMax + 0.35f, FMath::Abs(Alpha));
		// on the ground the brake also dumps the lift, so that the weight is on the wheels
		const float Dump = bOnGround ? 1.f - 0.7f * AirbrakeActual : 1.f;
		const float CL = Dump * FMath::Lerp(CLa * FMath::Clamp(Alpha, -AMax, AMax), 1.1f * FMath::Sin(2.f * Alpha), Sep);
		const float GeR = 16.f * Hag / JetSpan;
		const float GroundEffect = GeR * GeR / (1.f + GeR * GeR);
		const float Wave = 0.035f * JetSmooth(0.88f, 1.08f, Mach);
		const float CD = 0.021f + Wave + 0.13f * CL * CL * GroundEffect + 0.022f * GearActual + 0.06f * AirbrakeActual
			+ 0.8f * Sep * FMath::Square(FMath::Sin(Alpha)) + 0.4f * Beta * Beta;
		const float Ca = FMath::Cos(Alpha), Sa = FMath::Sin(Alpha);
		F.X += QS * (-CD * Ca + CL * Sa);
		F.Z += QS * (-CD * Sa - CL * Ca);
		F.Y += QS * -0.9f * Beta;
		// buffet close to the limiter
		StallWarning = bOnGround ? 0.f : JetSmooth(18.f, 25.f, AlphaDeg) * FMath::Clamp(V / 60.f, 0.f, 1.f);

		// --- fly-by-wire ---
		const float Ve = FMath::Max(V, 40.f);
		const float Auth = FMath::Clamp(Qbar / 2500.f, 0.f, 1.f);      // the surfaces need air: full authority from ~125 kt
		const float Glim = G / Ve;
		float PitchAcc;
		if (JetTouch[1] || JetTouch[2])
		{
			// rolling on the mains: the stick turns the nose directly, not further than the tail allows
			const float Lim = 1.f - JetSmooth(11.f, 14.f, Pitch);
			const float QCmd = Elev > 0.f ? Elev * FMath::DegreesToRadians(9.f) * Lim - (Pitch > 14.f ? 0.05f : 0.f) : Elev * FMath::DegreesToRadians(6.f);
			// (the weight in front of the mains has to be lifted first: 0.6 rad/s^2)
			PitchAcc = Elev > 0.03f ? 0.62f * Lim + 8.f * (QCmd - float(Omega.Y)) : Elev < -0.03f ? 3.f * (QCmd - float(Omega.Y)) : -1.5f * float(Omega.Y);
			bHoldPath = false;
		}
		else
		{
			// hands off: carry the weight, in a turn up to 60 deg bank with the extra g the turn needs
			const float CosPhi = FMath::Cos(FMath::DegreesToRadians(Roll)), CosTh = FMath::Cos(FMath::DegreesToRadians(Pitch));
			const float Turn = CosTh / FMath::Max(CosPhi, 0.5f);
			const float Hold = FMath::Lerp(GravN, Turn, JetSmooth(0.40f, 0.55f, CosPhi));
			const float Exp = Elev * (0.45f + 0.55f * FMath::Abs(Elev));   // fine around the middle
			// and keep the climb angle the jet had when the stick came back to the middle
			const FVector Vw = VelWorld();
			const float Gamma = FMath::Asin(FMath::Clamp(float(-Vw.Z / FMath::Max(Vw.Size(), 1.0)), -1.f, 1.f));
			float PathNz = 0.f;
			if (FMath::Abs(Elev) < 0.03f && CosPhi > 0.45f && FMath::Abs(Gamma) < 1.0f && V > 65.f)
			{
				if (!bHoldPath && FMath::Abs(LoadFactor - Hold) < 0.25f) { bHoldPath = true; PathRef = FMath::Abs(Gamma) < 0.015f ? 0.f : Gamma; }
				if (bHoldPath) PathNz = FMath::Clamp((PathRef - Gamma) * Ve / G * 0.9f, -0.6f, 0.6f);
			}
			else bHoldPath = false;
			const float NzCmd = FMath::Clamp(Hold + PathNz + Exp * (Exp > 0.f ? MaxG - 1.f : 1.f - MinG), MinG, MaxG);
			const float ACmd = FMath::Clamp(NzCmd * JetMass * G / FMath::Max(QS, 1.f) / CLa,
				FMath::DegreesToRadians(-9.f), FMath::DegreesToRadians(MaxAlphaDeg));
			const float NzNow = QS * CLa * Alpha / (JetMass * G);
			const float QCmd = FMath::Clamp(2.2f * (ACmd - Alpha) + (NzNow - GravN) * Glim, -0.7f, 0.7f);
			PitchAcc = 6.f * (QCmd - float(Omega.Y));
		}
		PitchAcc = FMath::Clamp(PitchAcc, -3.5f * Auth, 3.5f * Auth);
		const float Ail = Controls.Aileron * (0.4f + 0.6f * FMath::Abs(Controls.Aileron));
		const float RollLimit = FMath::DegreesToRadians(MaxRollRateDeg) * FMath::Clamp(V / 130.f, 0.25f, 1.f) * (1.f - 0.5f * JetSmooth(12.f, 24.f, AlphaDeg));
		float RollAcc = bOnGround ? 1.5f * (0.f - float(Omega.X)) : 5.f * (Ail * RollLimit - float(Omega.X));
		RollAcc = FMath::Clamp(RollAcc, -9.f * Auth, 9.f * Auth);
		// yaw: weathercock stability + damper around the rate of a coordinated turn; rudder = up to 6 deg sideslip
		const float BetaCmd = -RudderIn * FMath::DegreesToRadians(6.f) * FMath::Clamp(150.f / Ve, 0.35f, 1.f);
		const float RCoord = bOnGround ? 0.f : float(-Up.Y) * Glim + float(Omega.X) * FMath::Tan(FMath::Clamp(Alpha, -0.3f, 0.45f));
		float YawAcc = bOnGround ? 0.35f * RudderIn - 0.8f * float(Omega.Z) : 5.f * (Beta - BetaCmd) - 3.f * (float(Omega.Z) - RCoord);
		YawAcc = FMath::Clamp(YawAcc, -1.5f * Auth, 1.5f * Auth);
		// slow: too little air for the surfaces, the nose falls towards the airflow
		const float Fall = bOnGround ? 0.f : (1.f - Auth) * -0.5f * FMath::Sin(Alpha) * FMath::Clamp(V / 15.f, 0.f, 1.f);
		M += FVector(JetInertia.X * RollAcc, JetInertia.Y * (PitchAcc + Fall), JetInertia.Z * YawAcc);
		SurfacePitch = FMath::Clamp(PitchAcc / 3.5f + 0.25f * Elev, -1.f, 1.f);
		SurfaceRoll = FMath::Clamp(RollAcc / 9.f + 0.35f * Ail, -1.f, 1.f);
		SurfaceYaw = RudderIn;
	}

	// --- engines: thrust falls with height, afterburner less than dry ---
	const float Dry = DryThrust * FMath::Pow(Sigma, 0.8f) * (0.05f + 0.95f * FMath::Pow(Spool, 1.6f));
	const float Reheat = (WetThrust - DryThrust) * FMath::Pow(Sigma, 0.7f) * Afterburner;
	F.X += (Dry + Reheat) * PowerLeft;

	// --- gear ---
	bool bTouch = false;
	const float Steer = RudderIn * FMath::DegreesToRadians(35.f) * FMath::Clamp(1.f - V / 35.f, 0.04f, 1.f);
	if (GearActual > 0.5f)
	{
		Wheel(0, JetNose, 230000.f, 26000.f, bOnGround ? Steer : 0.f, F, M, bTouch);
		if (!bCrashed) Wheel(1, JetLeft, 680000.f, 80000.f, 0.f, F, M, bTouch);
		if (!bCrashed) Wheel(2, JetRight, 680000.f, 80000.f, 0.f, F, M, bTouch);
	}
	else
	{
		for (bool& B : JetTouch) B = false;
	}
	bOnGround = bTouch;

	SpecificForceBody = F / (JetMass * G);
	LoadFactor = -SpecificForceBody.Z;
	F += Attitude.UnrotateVector(FVector(0, 0, JetMass * G));
}

void FJetModel::SubStepOnce(float H)
{
	{
		const float Tau = 3.f;
		const float K = FMath::Sqrt(2.f * H / Tau) * GustStrength * (bOnGround ? 0.3f : 0.6f);   // heavy and fast: gusts matter less
		GustNed += (-GustNed * (H / Tau)) + FVector(GustRng.FRandRange(-1.f, 1.f), GustRng.FRandRange(-1.f, 1.f), GustRng.FRandRange(-0.5f, 0.5f)) * K * 1.7f;
	}
	// gear: 5 s of travel; the lever does nothing while the jet stands on its wheels
	if (!bGearDown && bOnGround) bGearDown = true;
	GearActual = FMath::FInterpConstantTo(GearActual, bGearDown ? 1.f : 0.f, H, 1.f / 5.f);
	const float WantBrake = !bOnGround || VelBody.X > 25.f ? FMath::Clamp(Controls.Brake, 0.f, 1.f) : 0.f;
	AirbrakeActual = FMath::FInterpConstantTo(AirbrakeActual, WantBrake, H, 0.8f);
	FlapsActual = 0.f;

	// engines: ~4 s from idle to full dry thrust, the afterburner lights only on a spun-up engine
	const float Thr = FMath::Clamp(Controls.Throttle, 0.f, 1.f);
	const float SpoolT = FMath::Min(Thr / ReheatFrom, 1.f);
	Spool = FMath::FInterpConstantTo(Spool, SpoolT, H, Spool < 0.4f ? 0.22f : 0.45f);
	const float AbT = Spool > 0.95f && Thr > ReheatFrom + 0.01f ? 0.35f + 0.65f * (Thr - ReheatFrom) / (1.f - ReheatFrom) : 0.f;
	Afterburner = FMath::FInterpConstantTo(Afterburner, AbT, H, 1.6f);
	ThrottleActual = Spool * ReheatFrom + Afterburner * (1.f - ReheatFrom);
	EngineRpm = 60.f + 40.f * Spool;     // per cent

	FVector F, M;
	Forces(F, M);
	if (bCrashed) return;
	if (bOnGround && !bWasOnGround)
	{
		if (AirTime >= 0.3f)
		{
			++TouchdownCount;
			LastTouchdownSink = PendingTouchdownSink;
		}
		PendingTouchdownSink = 0.f;
	}
	AirTime = bOnGround ? 0.f : AirTime + H;
	NoseSteerBlend = JetTouch[0] ? FMath::Min(NoseSteerBlend + H / 1.2f, 1.f) : FMath::Max(NoseSteerBlend - H / 0.4f, 0.f);
	bWasOnGround = bOnGround;

	const FVector Accel = F / JetMass - FVector::CrossProduct(Omega, VelBody);
	VelBody += Accel * H;
	const FVector IOmega(JetInertia.X * Omega.X, JetInertia.Y * Omega.Y, JetInertia.Z * Omega.Z);
	// the flight control computer cancels most of the inertial coupling in fast rolls
	const FVector T = M - FVector::CrossProduct(Omega, IOmega) * 0.15f;
	Omega += FVector(T.X / JetInertia.X, T.Y / JetInertia.Y, T.Z / JetInertia.Z) * H;
	if (bOnGround && VelBody.SizeSquared() < 0.02f && Controls.Throttle < 0.05f)
	{
		VelBody *= 0.9f;
	}
	const float W = Omega.Size();
	if (W > 1e-6f)
	{
		Attitude = Attitude * FQuat(Omega / W, W * H);
		Attitude.Normalize();
	}
	PosNed += Attitude.RotateVector(VelBody) * H;
	CheckJetCrash();
	if (!bCrashed) CheckJetObstacles();
}

void FJetModel::CheckJetObstacles()
{
	if (!bObstaclesNear || !ObstacleQuery) return;
	// One step at Mach 1 is 1.4 m. The fuselage is longer than that; the leading edges are swept by 45 degrees and thick enough
	// (Radius) that a palm trunk cannot fit between two steps.
	struct FLine { FVector A, B; float R; };
	static const FLine Lines[] = {
		{ FVector(9.1f, 0.f, 0.2f), FVector(-5.6f, 0.f, 0.5f), 0.6f },                                                        // fuselage
		{ FVector(2.0f, -0.8f, 0.5f), FVector(-3.0f, -5.4f, 0.5f), 0.45f }, { FVector(2.0f, 0.8f, 0.5f), FVector(-3.0f, 5.4f, 0.5f), 0.45f },   // wings
		{ FVector(-3.5f, 0.f, -0.8f), FVector(-6.5f, 0.f, -3.3f), 0.3f },                                                     // fin
	};
	for (const FLine& L : Lines)
	{
		FObstacleHit Hit;
		if (!ObstacleQuery(PosNed + Attitude.RotateVector(L.A), PosNed + Attitude.RotateVector(L.B), PointVelWorld((L.A + L.B) * 0.5f), L.R, Hit) || Hit.MaxImpulse < GivesWay) continue;
		bCrashed = true;
		CrashReason = (Hit.Id >> 63) ? TEXT("Zusammenstoß mit einem Hindernis") : TEXT("Zusammenstoß mit einem Baum");
		return;
	}
}

void FJetModel::CheckJetCrash()
{
	if (!GroundQuery) return;
	for (const FVector& Pb : JetCrashPoints)
	{
		const FVector Pw = PosNed + Attitude.RotateVector(Pb);
		const FGroundSample Gs = GroundQuery(Pw);
		if (Pw.Z > Gs.GroundDown && !(Gs.bSolid && Pw.Z > Gs.GroundDown + 0.6f))
		{
			bCrashed = true;
			CrashReason = Gs.bWater ? TEXT("Ins Wasser gestürzt") : TEXT("Bodenberührung");
			return;
		}
	}
}

#include "FlightModel.h"

// Body NED: x forward, y right, z down (m, relative to the CG).
const FVector FFlightModel::GearNose(1.60f, 0.f, 1.20f);
const FVector FFlightModel::GearLeft(-0.35f, -1.25f, 1.28f);
const FVector FFlightModel::GearRight(-0.35f, 1.25f, 1.28f);
const FVector FFlightModel::TailSkid(-5.00f, 0.f, -0.04f);
const FVector FFlightModel::InertiaDiag(1285.f, 1825.f, 2667.f);

namespace
{
	constexpr float MaxElevator = 0.44f;   // rad (25 deg)
	constexpr float MaxAileron = 0.30f;    // rad
	constexpr float MaxRudder = 0.28f;     // rad
	constexpr float MaxNoseSteer = 0.17f;  // rad (10 deg via rudder pedals)
	constexpr float StaticThrust = 2270.f; // N (Godot / C172S: ~1850 N at Vy, ~1400 N at 124 kt)
	// Soft enough that a normal landing is swallowed (2026-12-28; before: 60000 / 6500). The unloaded main wheels hang 8 cm
	// lower for it, so that the aircraft stands as before. The nose leg stays stiff: the propeller is close to the ground.
	constexpr float GearSpring = 28000.f;
	constexpr float GearDamp = 3900.f;
	constexpr float NoseSpring = 45000.f;
	constexpr float NoseDamp = 4500.f;
	constexpr float GearRebound = 1.9f;        // times the damping when the leg stretches again: no bouncing on
	constexpr float GearDampFrom = 0.08f;      // m of travel until the damper works fully: no blow at the first touch
	constexpr float HardLandingCompression = 0.47f;
	// m/s at contact -> the wheel breaks off. Three times the Godot limits (4.3 / 3.0): Henry wants to land harder (2026-12-24).
	constexpr float MainGearSinkLimit = 12.9f;
	constexpr float NoseGearSinkLimit = 9.0f;
	// Above the sink rate of a normal firm landing the gear gets harder, otherwise it would bottom out and the
	// propeller would hit the ground long before the limits above.
	constexpr float GearBumpFrom = 2.5f;       // m/s
	constexpr float GearBumpDamp = 1.0f;       // extra damping per m/s above that
	constexpr float GearFrictionLoad = 52000.f; // N per wheel: friction does not grow with the bump stop
	constexpr float EngineLag = 0.35f;        // s
	// Yaw against the roll per rad of aileron. The often copied 0.053 turned the nose 12 deg the wrong way at 60 % wheel
	// (Henry, 2026-12-28: exaggerated); JSBSim's c172p has 0.0053. In between, so that the rudder still has a purpose.
	constexpr float AdverseYaw = 0.010f;
	// On the wheels the old value stays: it balances the wheel, which also steers there (crosswind landing, R5-1).
	constexpr float AdverseYawGround = 0.053f;

	float Smooth01(float E0, float E1, float X)
	{
		const float T = FMath::Clamp((X - E0) / (E1 - E0), 0.f, 1.f);
		return T * T * (3.f - 2.f * T);
	}

}

void FFlightModel::ResetOnRunway(const FVector& PosNedOnGround, float HeadingDeg)
{
	Attitude = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(HeadingDeg));
	PosNed = PosNedOnGround - FVector(0, 0, 1.13f);
	VelBody = FVector::ZeroVector;
	Omega = FVector::ZeroVector;
	LastVelWorld = FVector::ZeroVector;
	bCrashed = false;
	CrashReason.Reset();
	ResetDamage();
	bOnGround = true;
	EngineRpm = 800.f;
	ThrottleActual = 0.f;
	bWasOnGround = true;
	for (bool& B : WheelTouching) B = true;
	NoseSteerBlend = 1.f;
	GroundYawBlend = 1.f;
	AirTime = 0.f;
	LastTouchdownSink = PendingTouchdownSink = 0.f;
}

void FFlightModel::ResetAirborne(const FVector& PosNedCg, float HeadingDeg, float SpeedMs)
{
	Attitude = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(HeadingDeg));
	PosNed = PosNedCg;
	VelBody = FVector(SpeedMs, 0, 0);
	Omega = FVector::ZeroVector;
	LastVelWorld = VelWorld();
	bCrashed = false;
	CrashReason.Reset();
	ResetDamage();
	bOnGround = false;
	EngineRpm = 2300.f;
	ThrottleActual = 0.65f;
	bWasOnGround = false;
	AutoRudderAirBlend = 1.f;
	for (bool& B : WheelTouching) B = false;
	NoseSteerBlend = 0.f;
	GroundYawBlend = 0.f;
	AirTime = 10.f;
	LastTouchdownSink = PendingTouchdownSink = 0.f;
}

FVector FFlightModel::AirVelBody() const
{
	// wind is weaker near the ground (log profile), gusts stronger over land and low
	const float Agl = FMath::Max(LastGroundDown - PosNed.Z, 0.f);
	const float Profile = FMath::Clamp(FMath::Loge(FMath::Max(Agl, 0.5f) / 0.05f) / FMath::Loge(300.f / 0.05f), 0.3f, 1.f);
	return VelBody - Attitude.UnrotateVector(WindNed * Profile + GustNed);
}

void FFlightModel::GetEulerDeg(float& RollDeg, float& PitchDeg, float& HeadingDeg) const
{
	const FQuat& Q = Attitude;
	const float Roll = FMath::Atan2(2.f * (Q.W * Q.X + Q.Y * Q.Z), 1.f - 2.f * (Q.X * Q.X + Q.Y * Q.Y));
	const float Pitch = FMath::Asin(FMath::Clamp(2.f * (Q.W * Q.Y - Q.Z * Q.X), -1.f, 1.f));
	float Yaw = FMath::Atan2(2.f * (Q.W * Q.Z + Q.X * Q.Y), 1.f - 2.f * (Q.Y * Q.Y + Q.Z * Q.Z));
	RollDeg = FMath::RadiansToDegrees(Roll);
	PitchDeg = FMath::RadiansToDegrees(Pitch);
	HeadingDeg = FMath::Fmod(FMath::RadiansToDegrees(Yaw) + 360.f, 360.f);
}

void FFlightModel::Step(float Dt)
{
	if (bCrashed)
	{
		return;
	}
	Dt = FMath::Min(Dt, 0.1f);
	if (Dt <= 0.f)
	{
		return;
	}
	// Equal steps that fill the frame exactly. Fixed ones with a rest for the next frame moved the aircraft by one step more
	// or less than the frame was long: 24 % at 60 fps, 45 % at 144 fps, seen as judder of everything close by.
	int32 N = 1;
	while (Dt / N > SubStep * 1.001f) ++N;
	SfAccum = FVector::ZeroVector;
	SfCount = 0;
	for (int32 i = 0; i < N && !bCrashed; ++i)
	{
		SubStepOnce(Dt / N);
		SfAccum += SpecificForceBody;
		++SfCount;
	}
	if (SfCount > 0)
	{
		SpecificForceAvg = SfAccum / float(SfCount);
	}
}

void FFlightModel::GearForce(int32 Wheel, const FVector& Pb, float Spring, float Damp, float SteerRad, bool bBraked,
	FVector& ForceBody, FVector& MomentBody, float& OutLoad, bool& bTouch, bool& bWaterHit)
{
	OutLoad = 0.f;
	if (Wheel < 3 && Damage.IsLost(EAirPart(Wheel)))
	{
		WheelTouching[Wheel] = false;
		return;
	}
	const FVector Pw = PosNed + Attitude.RotateVector(Pb);
	const FGroundSample Gs = GroundQuery ? GroundQuery(Pw) : FGroundSample();
	const float Pen = Pw.Z - Gs.GroundDown; // > 0: below the surface
	if (Pen <= 0.f || (Gs.bSolid && Pen > 0.6f))   // beside a wall, not on it
	{
		WheelTouching[Wheel] = false;
		return;
	}
	bTouch = true;
	if (Gs.bWater)
	{
		// the wheels dig into the water: this is what turns a ditching aircraft over
		bWaterHit = true;
		const FVector Vb = VelBody + FVector::CrossProduct(Omega, Pb);
		const FVector Fd = Vb * (-(60.f + 12.f * FMath::Min(float(Vb.Size()), 60.f)) * FMath::Clamp(Pen / 0.3f, 0.f, 1.f));
		ForceBody += Fd;
		MomentBody += FVector::CrossProduct(Pb, Fd);
		return;
	}
	const FVector Vp = Attitude.RotateVector(VelBody + FVector::CrossProduct(Omega, Pb)); // world
	// Closing speed along the surface normal: rolling down a slope is not a hard landing.
	FVector Nrm = Gs.Normal.GetSafeNormal();
	if (Nrm.Z > -0.2f) Nrm = FVector(0, 0, -1);
	const float Vclose = -FVector::DotProduct(Vp, Nrm);
	const bool bFirstContact = !WheelTouching[Wheel];
	WheelTouching[Wheel] = true;
	if (!bWasOnGround)
	{
		PendingTouchdownSink = FMath::Max(PendingTouchdownSink, Vclose);
	}
	// Too fast onto the ground: the gear breaks (limits above),
	// judged only at the first contact of this wheel; while rolling the compression limit applies.
	const float SinkLimit = (Pb.Y == 0.f) ? NoseGearSinkLimit : MainGearSinkLimit;
	if ((bFirstContact && Vclose > SinkLimit) || Pen > HardLandingCompression)
	{
		WheelTouching[Wheel] = false;
		NoteImpact(Vclose);
		if (Wheel < 3) BreakPart(EAirPart(Wheel));
		else StrikePart(EAirPart::Fuselage, Vclose);
		ContactImpulse(Pb, Nrm, 0.f, 5000.f, 0.4f);   // the breaking leg takes some of the energy
		return;
	}
	Damp *= FMath::Clamp(Pen / GearDampFrom, 0.f, 1.f) * (Vclose < 0.f ? GearRebound : 1.f);
	float N = Spring * Pen * (-Nrm.Z) + Damp * Vclose * (1.f + GearBumpDamp * FMath::Max(Vclose - GearBumpFrom, 0.f));
	N = FMath::Max(N, 0.f);
	OutLoad = N;

	// Wheel heading on the ground plane.
	const FVector WheelFwdBody(FMath::Cos(SteerRad), FMath::Sin(SteerRad), 0.f);
	FVector Fwd = Attitude.RotateVector(WheelFwdBody);
	Fwd = (Fwd - Nrm * FVector::DotProduct(Fwd, Nrm)).GetSafeNormal();
	const FVector Side = FVector::CrossProduct(Fwd, Nrm);
	const float VLong = FVector::DotProduct(Vp, Fwd);
	const float VLat = FVector::DotProduct(Vp, Side);

	// differential (toe) brakes: wheel 1 = left main, 2 = right main
	const float Toe = Wheel == 1 ? Controls.BrakeLeft : (Wheel == 2 ? Controls.BrakeRight : 0.f);
	const float Brake = FMath::Clamp(FMath::Max(FMath::Max(Controls.Brake, Toe), Controls.bParkingBrake ? 1.f : 0.f), 0.f, 1.f);
	const float MuRoll = Gs.bRunway ? 0.02f : 0.07f;   // grass / sand roll harder
	const float MuLong = MuRoll + (bBraked ? 0.55f * Brake : 0.f);
	const float MuLat = 0.8f;
	const float Nf = FMath::Min(N, GearFrictionLoad);
	const float FLong = -FMath::Clamp(VLong * 4000.f, -MuLong * Nf, MuLong * Nf);
	const float FLat = -FMath::Clamp(VLat * 6000.f, -MuLat * Nf, MuLat * Nf);

	const FVector Fw = Nrm * N + Fwd * FLong + Side * FLat;   // Nrm points up (NED -Z)
	const FVector Fb = Attitude.UnrotateVector(Fw);
	ForceBody += Fb;
	MomentBody += FVector::CrossProduct(Pb, Fb);
}

void FFlightModel::ComputeForces(FVector& F, FVector& M, float& OutNoseLoad)
{
	F = FVector::ZeroVector;
	M = FVector::ZeroVector;

	const FVector Va = AirVelBody();
	const float V = Va.Size();
	AirspeedMs = V;
	// ISA density
	const float Rho = 1.225f * FMath::Pow(FMath::Max(1.f - 2.2558e-5f * (-PosNed.Z), 0.5f), 4.2559f);
	IasMs = V * FMath::Sqrt(Rho / 1.225f);
	const float Flap = FlapsActual;
	const float Elev = FMath::Clamp(Controls.Elevator + Controls.Trim * 0.6f, -1.f, 1.f);
	// --- what is left of the airframe (all 1 / 0 on a whole aircraft) ---
	const FAirframeDamage& D = Damage;
	const float DentTL = D.IsLost(EAirPart::TipLeft) ? 0.f : D.Of(EAirPart::TipLeft), DentTR = D.IsLost(EAirPart::TipRight) ? 0.f : D.Of(EAirPart::TipRight);
	const float DentOL = D.IsLost(EAirPart::OuterLeft) ? 0.f : D.Of(EAirPart::OuterLeft), DentOR = D.IsLost(EAirPart::OuterRight) ? 0.f : D.Of(EAirPart::OuterRight);
	// share of the whole lift that is missing on each side, and the same times its arm / span
	const float LossTL = D.IsLost(EAirPart::TipLeft) ? 0.065f : 0.03f * DentTL, LossTR = D.IsLost(EAirPart::TipRight) ? 0.065f : 0.03f * DentTR;
	const float LossOL = (D.IsLost(EAirPart::OuterLeft) ? 0.11f : 0.04f * DentOL) , LossOR = (D.IsLost(EAirPart::OuterRight) ? 0.11f : 0.04f * DentOR);
	const float LossWL = 0.05f * D.Of(EAirPart::WingLeft), LossWR = 0.05f * D.Of(EAirPart::WingRight);
	const float LiftLeft = 1.f - (LossTL + LossTR + LossOL + LossOR + LossWL + LossWR);
	const float LiftRoll = (LossTR - LossTL) * 0.45f + (LossOR - LossOL) * 0.345f + (LossWR - LossWL) * 0.17f;
	const float DragL = 0.010f * (DentTL + DentOL + D.Of(EAirPart::WingLeft)) + (D.IsLost(EAirPart::TipLeft) ? 0.003f : 0.f);
	const float DragR = 0.010f * (DentTR + DentOR + D.Of(EAirPart::WingRight)) + (D.IsLost(EAirPart::TipRight) ? 0.003f : 0.f);
	const float AilL = D.IsLost(EAirPart::TipLeft) ? 0.f : 1.f - 0.5f * DentTL, AilR = D.IsLost(EAirPart::TipRight) ? 0.f : 1.f - 0.5f * DentTR;
	const float StabL = D.IsLost(EAirPart::StabLeft) ? 0.f : 1.f - 0.35f * D.Of(EAirPart::StabLeft);
	const float StabR = D.IsLost(EAirPart::StabRight) ? 0.f : 1.f - 0.35f * D.Of(EAirPart::StabRight);
	const float Tail = 0.5f * (StabL + StabR);
	const float FinLeft = D.IsLost(EAirPart::Fin) ? 0.f : 1.f - 0.35f * D.Of(EAirPart::Fin);
	const float De = Elev * MaxElevator * Tail;
	const float Da = Controls.Aileron * MaxAileron * 0.5f * (AilL + AilR);
	const float DaYaw = Controls.Aileron * MaxAileron * (Controls.Aileron > 0.f ? AilL : AilR);   // adverse yaw comes from the aileron that goes down
	float RudderIn = Controls.Rudder;

	float Alpha = 0.f, Beta = 0.f;
	if (V > 1.f)
	{
		Alpha = FMath::Atan2(Va.Z, Va.X);
		Beta = FMath::Asin(FMath::Clamp(Va.Y / V, -1.f, 1.f));
	}
	// Wheel and rudder are separate controls (Henry, 2026-11-29). Two options couple them:
	//  - bWheelSteersGround: while the nose wheel is on the ground the wheel steers nose wheel + rudder
	//    (after rotation it fades out, the wheel is then aileron only);
	//  - bWheelRudderAir: in the air the rudder coordinates the turn (sideslip, roll rate); fades in over
	//    ~2 s after lift-off. The sideslip term is never used on the ground: there beta is crosswind, and
	//    steering against it would turn into the wind (critic R3-1) or, the other way round, away from it (R4).
	if (Controls.bWheelSteersGround)
	{
		// Full steering at taxi speed, ~25 % at landing speed (rudder and nose wheel are strong there anyway):
		// a wheel held into a crosswind must not become full rudder when the nose wheel comes down (critic R5-1).
		const float SpeedScale = FMath::Clamp(1.f - FMath::Abs(VelBody.X) / 35.f, 0.25f, 1.f);
		RudderIn += Controls.Aileron * NoseSteerBlend * SpeedScale;
	}
	if (Controls.bWheelRudderAir)
	{
		const float Air = FMath::Clamp((V - 5.f) / 20.f, 0.f, 1.f) * AutoRudderAirBlend;
		const float Coord = Beta * 6.f + Omega.X * 0.15f + Controls.Aileron * 0.12f;
		RudderIn += Coord * Air;
	}
	RudderIn = FMath::Clamp(RudderIn, -1.f, 1.f);
	const float Dr = RudderIn * MaxRudder * FinLeft;
	AlphaDeg = FMath::RadiansToDegrees(Alpha);
	BetaDeg = FMath::RadiansToDegrees(Beta);

	// Height of the wing above the ground (ground effect).
	float Hag = 100.f;
	if (GroundQuery)
	{
		const FGroundSample Gs = GroundQuery(PosNed);
		// high wing: 1.07 m above the CG
		Hag = FMath::Max(Gs.GroundDown - PosNed.Z + 1.07f, 0.1f);
		LastGroundDown = FMath::Min(Gs.GroundDown, 0.f);
	}

	if (V > 1.f)
	{
		const float Qbar = 0.5f * Rho * V * V;
		const float Pb = Omega.X * WingSpan / (2.f * V);
		const float Qc = Omega.Y * Chord / (2.f * V);
		const float Rb = Omega.Z * WingSpan / (2.f * V);

		const float StallPos = FMath::DegreesToRadians(16.f - 2.5f * Flap - 2.5f * FMath::Max(FMath::Max(DentTL, DentTR), FMath::Max(DentOL, DentOR)));
		const float StallNeg = FMath::DegreesToRadians(-13.f);
		const float CLa = 5.143f;
		const float CL0 = 0.31f + 0.75f * Flap;   // full flaps: CLmax +0.5 (Vso ~41 kt)
		auto CLlin = [&](float A) { return CL0 + CLa * A; };
		float CL;
		float S = 0.f;
		if (Alpha > StallPos)
		{
			// soft break: lift falls ~0.035 per degree and blends into the flat-plate curve over 15 deg
			S = Smooth01(StallPos, StallPos + FMath::DegreesToRadians(15.f), Alpha);
			const float CLmax = CLlin(StallPos) - 2.f * (Alpha - StallPos);
			CL = FMath::Lerp(CLmax, 0.9f * FMath::Sin(2.f * Alpha), S);
		}
		else if (Alpha < StallNeg)
		{
			S = Smooth01(-StallNeg, -StallNeg + FMath::DegreesToRadians(5.f), -Alpha);
			const float CLmin = CLlin(StallNeg) + 2.f * (StallNeg - Alpha);
			CL = FMath::Lerp(CLmin, 1.0f * FMath::Sin(2.f * Alpha), S);
		}
		else
		{
			CL = CLlin(Alpha);
		}
		// separated flow over the tail: the elevator loses ~40 % of its authority in the stall
		const float DeEff = De * (1.f - 0.4f * S);
		CL += 3.9f * Qc - 0.43f * DeEff * 0.5f;
		CL *= LiftLeft;
		bStalled = S > 0.02f;   // past the critical angle of attack
		StallWarning = Smooth01(StallPos - FMath::DegreesToRadians(5.f), StallPos, Alpha);

		const float GeR = 16.f * Hag / WingSpan;
		const float GroundEffect = (GeR * GeR) / (1.f + GeR * GeR); // 1 = no effect
		const float CD = 0.027f + 0.054f * CL * CL * GroundEffect + 0.07f * Flap
			+ 1.2f * S * FMath::Square(FMath::Sin(Alpha)) + 0.17f * FMath::Abs(Beta)
			+ DragL + DragR + 0.02f * D.Of(EAirPart::Engine) + 0.02f * D.Of(EAirPart::Fuselage);
		const float CY = -0.31f * (0.4f + 0.6f * FinLeft) * Beta + 0.187f * Dr;
		// roll damping breaks down in the stall; sideslip drops a wing (spin entry with rudder)
		// on the wheels the gear carries most of the crosswind roll (no wingtip strike at 15 kt crosswind, critic R3-1)
	const float ClBetaScale = bOnGround ? 0.35f : 1.f;
	const float Cl = -0.089f * ClBetaScale * Beta - 0.47f * (1.f - 1.1f * S) * Pb + 0.096f * Rb + 0.178f * Da * (1.f - 0.5f * S) + 0.0147f * Dr
			- S * (0.6f * Beta + 0.012f)
			+ LiftRoll * CL + 0.01f * (StabL - StabR);
		// Cm_alpha as JSBSim c172 (-1.8 range): full stall needs ~90 % elevator; flaps balloon a little
		// without the tailplane the aircraft is unstable and drops its nose
		const float Cm = -0.015f - 0.05f * (1.f - Tail) + (1.f - 2.7f * Tail) * Alpha - 12.4f * (0.1f + 0.9f * Tail) * Qc + 1.28f * DeEff + 0.04f * Flap
			- 1.2f * S * FMath::Sin(Alpha);
		const float Cn = (0.085f * FinLeft - 0.02f) * Beta - 0.03f * Pb - 0.099f * (0.3f + 0.7f * FinLeft) * Rb - FMath::Lerp(AdverseYaw, AdverseYawGround, GroundYawBlend) * DaYaw + 0.0657f * Dr
			+ (DragR - DragL) * 0.4f;

		const float Ca = FMath::Cos(Alpha), Sa = FMath::Sin(Alpha);
		F.X += Qbar * WingArea * (-CD * Ca + CL * Sa);
		F.Z += Qbar * WingArea * (-CD * Sa - CL * Ca);
		F.Y += Qbar * WingArea * CY;
		M.X += Qbar * WingArea * WingSpan * Cl;
		M.Y += Qbar * WingArea * Chord * Cm;
		M.Z += Qbar * WingArea * WingSpan * Cn;
	}
	else
	{
		bStalled = false;
		StallWarning = 0.f;
	}

	// Engine / propeller.
	const float Thr = Damage.EngineDead() ? 0.f : ThrottleActual;
	const float U = Va.X;
	// power vs throttle travel is not linear (75 % throttle ~ 84 % power); little thrust near idle for taxiing
	// From half throttle on the propeller pulls cleanly, so that 75 % is the cruise of the handbook (before: 108 kt).
	// Below 68 kt, up to half and at full throttle nothing changes: approach, climb and take-off stay as they were.
	const float Cruise = Smooth01(0.5f, 0.75f, Thr) * Smooth01(35.f, 49.f, U);
	const float PowerFrac = FMath::Pow(Thr, FMath::Lerp(0.6f, 0.42f, Cruise)) * FMath::Sqrt(Smooth01(0.f, 0.35f, Thr));
	const float Power = D.EngineDead() ? 0.f : 1.f - EnginePowerLoss * D.Of(EAirPart::Engine);
	const float Thrust = PowerLeft * Power * PowerFrac * FMath::Max(StaticThrust - 14.f * U, 300.f);
	// idle / windmilling propeller is drag, not thrust (glide ~9:1)
	const float Windmill = 0.28f * U * FMath::Abs(U) * (1.f - FMath::Lerp(Thr, 1.f, Cruise) * Power);
	F.X += Thrust - Windmill;
	const float Slow = FMath::Clamp(1.f - V / 50.f, 0.f, 1.f);
	M.Z -= 250.f * Thr * Slow;   // P-factor: yaws left at full power, slow
	M.X -= 120.f * Thr;          // engine torque rolls left

	// Propwash gives the rudder some authority while taxiing.
	if (bOnGround && V < 20.f)
	{
		M.Z += 600.f * Thr * Dr / MaxRudder;
	}
	// propwash over the elevator: some pitch authority at low speed with power
	M.Y += 900.f * Thr * Elev * Slow;

	// Gravity.
	const FVector Gb = Attitude.UnrotateVector(FVector(0, 0, Mass * G));

	// Gear.
	bool bTouch = false, bWater = false;
	float LoadN = 0.f, LoadL = 0.f, LoadR = 0.f, LoadT = 0.f;
	const float Steer = (bOnGround ? RudderIn : 0.f) * MaxNoseSteer
		* FMath::Clamp(1.f - V / 40.f, 0.3f, 1.f);
	GearForce(0, GearNose, NoseSpring, NoseDamp, Steer, false, F, M, LoadN, bTouch, bWater);
	GearForce(1, GearLeft, GearSpring, GearDamp, 0.f, true, F, M, LoadL, bTouch, bWater);
	GearForce(2, GearRight, GearSpring, GearDamp, 0.f, true, F, M, LoadR, bTouch, bWater);
	GearForce(3, TailSkid, GearSpring, GearDamp, 0.f, false, F, M, LoadT, bTouch, bWater);
	OutNoseLoad = LoadN;
	bOnGround = bTouch || bHullContact;

	SpecificForceBody = F / (Mass * G); // everything except gravity
	F += Gb;
}

void FFlightModel::SubStepOnce(float H)
{
	{
		const float Tau = 3.f;
		const float K = FMath::Sqrt(2.f * H / Tau) * GustStrength * (bOnGround ? 0.5f : 1.f);
		GustNed += (-GustNed * (H / Tau)) + FVector(GustRng.FRandRange(-1.f, 1.f), GustRng.FRandRange(-1.f, 1.f), GustRng.FRandRange(-0.5f, 0.5f)) * K * 1.7f;
	}
	// Flaps move at ~1/7 of their travel per second.
	FlapsActual = FMath::FInterpConstantTo(FlapsActual, Controls.Flaps, H, 1.f / 7.f);
	ThrottleActual += (FMath::Clamp(Controls.Throttle, 0.f, 1.f) - ThrottleActual) * FMath::Min(H / EngineLag, 1.f);
	// O-320: ~2350 rpm static full power, ~2700 at full power in level flight, windmilling ~1100 at 68 kt idle
	const float Uf = FMath::Max(VelBody.X, 0.f);
	float TargetRpm = 700.f + ThrottleActual * (1650.f + 5.5f * Uf) + (1.f - ThrottleActual) * 12.f * Uf;
	if (Damage.EngineDead())
	{
		// a bent propeller or a flooded engine stands still, a dead engine windmills
		TargetRpm = Damage.bFlooded || Damage.Of(EAirPart::Propeller) >= 1.f ? 0.f : FMath::Max(Uf - 25.f, 0.f) * 22.f;
	}
	else if (const float Hurt = Damage.Of(EAirPart::Engine); Hurt > 0.f)
	{
		TargetRpm *= 1.f - Hurt * (0.35f + 0.30f * DamageRng.FRand());   // runs rough
	}
	EngineRpm = FMath::FInterpTo(EngineRpm, FMath::Min(TargetRpm, 2750.f), H, 3.f);

	FVector F, M;
	ComputeForces(F, M, NoseWheelLoadN);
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
	AutoRudderAirBlend = bOnGround ? 0.f : FMath::Min(AutoRudderAirBlend + H / 2.f, 1.f);
	// fades in over 1.2 s after the nose wheel touches (no snap at a crosswind landing), out over 0.4 s at rotation
	NoseSteerBlend = WheelTouching[0] ? FMath::Min(NoseSteerBlend + H / 1.2f, 1.f) : FMath::Max(NoseSteerBlend - H / 0.4f, 0.f);
	GroundYawBlend = bOnGround ? FMath::Min(GroundYawBlend + H / 0.3f, 1.f) : FMath::Max(GroundYawBlend - H / 0.4f, 0.f);
	bWasOnGround = bOnGround;
	if (bCrashed)
	{
		return;
	}

	// Rigid body (body frame).
	const FVector Accel = F / Mass - FVector::CrossProduct(Omega, VelBody);
	VelBody += Accel * H;
	const FVector& Inertia = InertiaDiag;
	const FVector IOmega(Inertia.X * Omega.X, Inertia.Y * Omega.Y, Inertia.Z * Omega.Z);
	const FVector Torque = M - FVector::CrossProduct(Omega, IOmega);
	Omega += FVector(Torque.X / Inertia.X, Torque.Y / Inertia.Y, Torque.Z / Inertia.Z) * H;

	// Parked and nearly still: kill tiny drifts so the aircraft really stands.
	if (bOnGround && VelBody.SizeSquared() < 0.01f && ThrottleActual < 0.05f)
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
	HandleContacts(H);
}

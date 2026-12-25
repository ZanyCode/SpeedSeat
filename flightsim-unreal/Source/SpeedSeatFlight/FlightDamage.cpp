// Collisions and damage of the Cessna: what touches what, what breaks, and the impulses that go with it.
// The effect of the damage on lift, drag, stability and power is in FlightModel.cpp (ComputeForces, SubStepOnce).

#include "FlightModel.h"

namespace
{
	// Points of the structure that meet the ground or the water (body NED, m).
	struct FHullPoint { FVector P; EAirPart Part; float Buoyancy; };
	const FHullPoint HullPoints[] = {
		{ FVector(2.36f, 0.f, 0.985f), EAirPart::Propeller, 0.f },     // propeller tip, bottom
		{ FVector(2.60f, 0.f, 0.02f), EAirPart::Engine, 0.f },         // spinner
		{ FVector(2.05f, 0.f, 0.47f), EAirPart::Engine, 2600.f },      // cowling
		{ FVector(0.9f, -0.4f, 0.57f), EAirPart::Fuselage, 4200.f },
		{ FVector(0.9f, 0.4f, 0.57f), EAirPart::Fuselage, 4200.f },
		{ FVector(-1.3f, -0.35f, 0.52f), EAirPart::Fuselage, 3200.f },
		{ FVector(-1.3f, 0.35f, 0.52f), EAirPart::Fuselage, 3200.f },
		{ FVector(-4.9f, 0.f, -0.08f), EAirPart::Fuselage, 900.f },
		{ FVector(0.2f, -0.45f, -1.07f), EAirPart::Fuselage, 0.f },    // cabin roof
		{ FVector(0.2f, 0.45f, -1.07f), EAirPart::Fuselage, 0.f },
		{ FVector(-4.6f, 0.f, -0.42f), EAirPart::Fuselage, 0.f },      // back of the tail cone
		{ FVector(0.55f, -5.5f, -1.07f), EAirPart::TipLeft, 900.f },
		{ FVector(0.55f, 5.5f, -1.07f), EAirPart::TipRight, 900.f },
		{ FVector(-0.5f, -5.5f, -1.07f), EAirPart::TipLeft, 600.f },
		{ FVector(-0.5f, 5.5f, -1.07f), EAirPart::TipRight, 600.f },
		{ FVector(0.55f, -4.35f, -1.07f), EAirPart::OuterLeft, 900.f },
		{ FVector(0.55f, 4.35f, -1.07f), EAirPart::OuterRight, 900.f },
		{ FVector(0.6f, -3.1f, -1.05f), EAirPart::WingLeft, 1200.f },
		{ FVector(0.6f, 3.1f, -1.05f), EAirPart::WingRight, 1200.f },
		{ FVector(-5.0f, -1.72f, -0.28f), EAirPart::StabLeft, 300.f },
		{ FVector(-5.0f, 1.72f, -0.28f), EAirPart::StabRight, 300.f },
		{ FVector(-5.2f, 0.f, -1.55f), EAirPart::Fin, 0.f },
	};

	// The same aircraft as thick lines, against trunks, walls and masts.
	struct FPartLine { EAirPart Part; FVector A, B; float R; };
	const FPartLine PartLines[] = {
		{ EAirPart::Propeller, FVector(2.36f, 0.f, -0.95f), FVector(2.36f, 0.f, 0.95f), 0.03f },
		{ EAirPart::Propeller, FVector(2.36f, -0.95f, 0.f), FVector(2.36f, 0.95f, 0.f), 0.03f },
		{ EAirPart::Engine, FVector(0.9f, 0.f, 0.f), FVector(2.5f, 0.f, 0.f), 0.42f },
		{ EAirPart::Fuselage, FVector(0.9f, 0.f, -0.25f), FVector(-4.6f, 0.f, -0.25f), 0.35f },
		{ EAirPart::TipLeft, FVector(0.5f, -4.4f, -1.2f), FVector(0.45f, -5.55f, -1.24f), 0.1f },
		{ EAirPart::TipRight, FVector(0.5f, 4.4f, -1.2f), FVector(0.45f, 5.55f, -1.24f), 0.1f },
		{ EAirPart::OuterLeft, FVector(0.52f, -3.15f, -1.16f), FVector(0.5f, -4.4f, -1.2f), 0.1f },
		{ EAirPart::OuterRight, FVector(0.52f, 3.15f, -1.16f), FVector(0.5f, 4.4f, -1.2f), 0.1f },
		{ EAirPart::WingLeft, FVector(0.52f, -0.5f, -1.08f), FVector(0.52f, -3.15f, -1.16f), 0.1f },
		{ EAirPart::WingRight, FVector(0.52f, 0.5f, -1.08f), FVector(0.52f, 3.15f, -1.16f), 0.1f },
		{ EAirPart::StabLeft, FVector(-4.65f, -0.1f, -0.3f), FVector(-5.0f, -1.72f, -0.3f), 0.05f },
		{ EAirPart::StabRight, FVector(-4.65f, 0.1f, -0.3f), FVector(-5.0f, 1.72f, -0.3f), 0.05f },
		{ EAirPart::Fin, FVector(-4.6f, 0.f, -0.5f), FVector(-5.1f, 0.f, -1.6f), 0.05f },
		{ EAirPart::GearNose, FVector(1.62f, 0.f, 0.5f), FVector(1.60f, 0.f, 1.1f), 0.08f },
		{ EAirPart::GearLeft, FVector(-0.35f, -0.6f, 0.55f), FVector(-0.35f, -1.25f, 1.1f), 0.08f },
		{ EAirPart::GearRight, FVector(-0.35f, 0.6f, 0.55f), FVector(-0.35f, 1.25f, 1.1f), 0.08f },
	};

	bool Present(const FAirframeDamage& D, EAirPart P)
	{
		return P == EAirPart::Propeller ? D.Of(P) < 1.f : !D.IsLost(P);
	}
}

void FFlightModel::ResetDamage()
{
	Damage = FAirframeDamage();
	ImpulseTaken.Reset();
	HullTouching.Init(false, UE_ARRAY_COUNT(HullPoints));
	bHullContact = false;
	SinceImpact = 1.f;
	FeltImpulse = FVector::ZeroVector;
}

void FFlightModel::SetLevel(EAirPart Part, float Level)
{
	float& L = Damage.Level[int32(Part)];
	Level = FMath::Min(Level, 1.f);
	if (Level <= L) return;
	L = Level;
	++Damage.Changes;
}

void FFlightModel::BreakPart(EAirPart Part)
{
	bool& Lost = Damage.Lost[int32(Part)];
	if (Lost) return;
	Lost = true;
	Damage.Level[int32(Part)] = 1.f;
	++Damage.Changes;
	if (Part == EAirPart::OuterLeft) BreakPart(EAirPart::TipLeft);
	if (Part == EAirPart::OuterRight) BreakPart(EAirPart::TipRight);
}

void FFlightModel::NoteImpact(float Speed)
{
	if (Speed < 1.f || (SinceImpact < 0.35f && Speed <= LastImpactSpeed * 1.5f)) return;
	SinceImpact = 0.f;
	LastImpactSpeed = Speed;
	++ImpactCount;
}

float FFlightModel::StrikePart(EAirPart Part, float V)
{
	// Harder than From m/s does damage, From + Range wrecks the part, more than Break tears it off.
	auto Hurt = [&](float From, float Range, float Break)
	{
		if (V > From) SetLevel(Part, Damage.Of(Part) + (V - From) / Range);
		if (Break > 0.f && (V > Break || Damage.Of(Part) >= 1.f)) BreakPart(Part);
	};
	// Returned: the impulse (N s) the part passes on before it gives way, about 40 kN for 10 to 30 ms on a wing.
	switch (Part)
	{
	case EAirPart::GearNose: case EAirPart::GearLeft: case EAirPart::GearRight:
		Hurt(3.f, 6.f, 6.f);
		return 4000.f;
	case EAirPart::Propeller:
		if (V > 1.f || EngineRpm > 300.f) SetLevel(Part, 1.f);
		return 1500.f;
	case EAirPart::Engine:
		Hurt(3.f, 18.f, 0.f);
		break;
	case EAirPart::Fuselage:
		Hurt(3.f, 25.f, 0.f);
		break;
	case EAirPart::TipLeft: case EAirPart::TipRight:
		Hurt(2.f, 10.f, 11.f);
		return 500.f;
	case EAirPart::OuterLeft: case EAirPart::OuterRight:
		Hurt(2.f, 13.f, 14.f);
		return 1100.f;
	case EAirPart::WingLeft: case EAirPart::WingRight:
		Hurt(3.f, 20.f, 0.f);
		break;
	case EAirPart::StabLeft: case EAirPart::StabRight:
		Hurt(2.f, 10.f, 10.f);
		return 500.f;
	case EAirPart::Fin:
		Hurt(2.f, 10.f, 10.f);
		return 500.f;
	default: break;
	}
	return 1e9f;
}

void FFlightModel::AddImpulse(const FVector& Pb, const FVector& JWorld)
{
	const FVector J = Attitude.UnrotateVector(JWorld);
	VelBody += J / Mass;
	Omega += FVector::CrossProduct(Pb, J) / InertiaDiag;
	FeltImpulse += JWorld;
}

float FFlightModel::ContactImpulse(const FVector& Pb, const FVector& Nrm, float Push, float MaxImpulse, float Mu)
{
	// 1 / effective mass of the point in a direction: the aircraft gives way by moving and by turning
	auto Give = [&](const FVector& DirWorld)
	{
		const FVector Db = Attitude.UnrotateVector(DirWorld);
		const FVector Turn = FVector::CrossProduct(Pb, Db) / InertiaDiag;
		return 1.f / Mass + float(FVector::DotProduct(FVector::CrossProduct(Turn, Pb), Db));
	};
	const FVector V = PointVelWorld(Pb);
	const float Closing = -float(FVector::DotProduct(V, Nrm)) + Push;
	if (Closing <= 0.f) return 0.f;
	const float Jn = FMath::Min(Closing / Give(Nrm), MaxImpulse);
	FVector J = Nrm * Jn;
	const FVector Slide = V - Nrm * FVector::DotProduct(V, Nrm);
	const float Vt = float(Slide.Size());
	if (Vt > 1e-3f)
	{
		const FVector Dir = Slide / Vt;
		J -= Dir * FMath::Min(Vt / Give(Dir), Mu * Jn);
	}
	AddImpulse(Pb, J);
	return Jn;
}

void FFlightModel::HandleContacts(float H)
{
	SinceImpact += H;
	FeltImpulse = FVector::ZeroVector;
	bHullContact = false;
	const int32 Num = UE_ARRAY_COUNT(HullPoints);
	if (HullTouching.Num() != Num) HullTouching.Init(false, Num);

	const bool bLow = GroundQuery && GroundQuery(PosNed).GroundDown - PosNed.Z < 40.f;
	for (int32 i = 0; i < Num; ++i)
	{
		const FHullPoint& Hp = HullPoints[i];
		const bool bWasTouching = HullTouching[i];
		HullTouching[i] = false;
		if (!bLow || !Present(Damage, Hp.Part)) continue;
		const FVector Pw = PosNed + Attitude.RotateVector(Hp.P);
		const FGroundSample Gs = GroundQuery(Pw);
		const float Pen = Pw.Z - Gs.GroundDown;
		if (Pen <= 0.f || (Gs.bSolid && Pen > 0.6f)) continue;   // more than that is the roof of a house beside us
		HullTouching[i] = true;
		bHullContact = true;
		const FVector V = PointVelWorld(Hp.P);
		if (Gs.bWater)
		{
			if (!bWasTouching && V.Z > 4.f)
			{
				NoteImpact(V.Z * 0.7f);
				StrikePart(Hp.Part, V.Z * 0.8f);
			}
			if (Hp.Part == EAirPart::Engine && !Damage.bFlooded)
			{
				Damage.bFlooded = true;
				++Damage.Changes;
			}
			// it floats, deep in the water, and stops within a few lengths
			const float In = FMath::Clamp(Pen / 0.6f, 0.f, 1.f);
			const float Size = 0.3f + Hp.Buoyancy / 3000.f;
			const FVector Flat(V.X, V.Y, 0.f);
			FVector F = Flat * (-(250.f + 4.f * Flat.Size()) * Size * In);
			F.Z = -Hp.Buoyancy * In - V.Z * (250.f + 40.f * FMath::Abs(V.Z)) * Size * In;
			AddImpulse(Hp.P, F * H);
			continue;
		}
		FVector Nrm = Gs.Normal.GetSafeNormal();
		if (Nrm.Z > -0.2f) Nrm = FVector(0, 0, -1);
		const float Closing = -float(FVector::DotProduct(V, Nrm));
		NoteImpact(Closing);
		const float MaxImpulse = StrikePart(Hp.Part, Closing);
		ContactImpulse(Hp.P, Nrm, FMath::Min(FMath::Max(Pen - 0.02f, 0.f) * 6.f, 1.5f), MaxImpulse, Gs.bRunway ? 0.35f : 0.5f);
		// a wing tip that is dragged along the ground wears away
		if ((Hp.Part == EAirPart::TipLeft || Hp.Part == EAirPart::TipRight) && V.SizeSquared() > 64.f && Damage.Of(Hp.Part) < 0.6f)
		{
			SetLevel(Hp.Part, Damage.Of(Hp.Part) + 0.2f * H);
		}
	}

	if (bObstaclesNear) HandleObstacles(H);
	else if (ImpulseTaken.Num() > 0) ImpulseTaken.Reset();

	// A really hard stop also tears off what did not touch anything.
	const float Dv = float(FeltImpulse.Size()) / Mass;
	if (Dv > 12.f)
	{
		for (const EAirPart P : { EAirPart::TipLeft, EAirPart::TipRight, EAirPart::GearNose, EAirPart::GearLeft, EAirPart::GearRight, EAirPart::StabLeft, EAirPart::StabRight, EAirPart::Fin })
		{
			if (DamageRng.FRand() < (Dv - 12.f) / 25.f) BreakPart(P);
		}
		if (Dv > 25.f && DamageRng.FRand() < 0.6f) BreakPart(DamageRng.FRand() < 0.5f ? EAirPart::OuterLeft : EAirPart::OuterRight);
	}
	if (!FeltImpulse.IsZero())
	{
		// what the pilot feels of it stays small here; the jolt itself is the bounded impact cue (ImpactCount)
		SpecificForceBody += (Attitude.UnrotateVector(FeltImpulse) / (Mass * G * H)).GetClampedToMaxSize(1.5f);
	}
	if (Damage.Any()) Omega = Omega.GetClampedToMaxSize(7.f);
	if (bHullContact && VelBody.SizeSquared() < 0.09f && Omega.SizeSquared() < 0.01f)
	{
		VelBody *= 0.9f;   // the wreck comes to rest
		Omega *= 0.9f;
	}
}

void FFlightModel::HandleObstacles(float H)
{
	if (ObstacleQuery)
	{
		for (const FPartLine& L : PartLines)
		{
			if (!Present(Damage, L.Part)) continue;
			FObstacleHit Hit;
			const FVector A = PosNed + Attitude.RotateVector(L.A), B = PosNed + Attitude.RotateVector(L.B);
			if (!ObstacleQuery(A, B, PointVelWorld((L.A + L.B) * 0.5f), L.R, Hit)) continue;
			const float Left = Hit.MaxImpulse - ImpulseTaken.FindRef(Hit.Id);
			if (Left <= 0.f) continue;   // already snapped
			const FVector Pb = Attitude.UnrotateVector(Hit.Point - PosNed);
			const float Closing = -float(FVector::DotProduct(PointVelWorld(Pb), Hit.Normal));
			if (Closing <= 0.05f) continue;
			// light things (a fence, a crate) do less harm than a trunk or a wall
			const float Strength = StrikePart(L.Part, Closing * FMath::Clamp(Hit.MaxImpulse / 6000.f, 0.15f, 1.f));
			const float J = ContactImpulse(Pb, Hit.Normal, 0.f, FMath::Min(Strength, Left), 0.3f);
			ImpulseTaken.FindOrAdd(Hit.Id) += J;
			NoteImpact(J / Mass + Closing * 0.1f);
		}
	}
	if (FoliageQuery)
	{
		struct FLeafPoint { FVector P; EAirPart Part; };
		static const FLeafPoint Points[] = {
			{ FVector(2.f, 0.f, 0.f), EAirPart::Engine }, { FVector(0.4f, -4.9f, -1.2f), EAirPart::TipLeft }, { FVector(0.4f, 4.9f, -1.2f), EAirPart::TipRight },
			{ FVector(0.4f, -2.5f, -1.1f), EAirPart::WingLeft }, { FVector(0.4f, 2.5f, -1.1f), EAirPart::WingRight }, { FVector(-5.f, 0.f, -0.6f), EAirPart::Fin } };
		for (const FLeafPoint& L : Points)
		{
			if (!Present(Damage, L.Part)) continue;
			const float Leaves = FoliageQuery(PosNed + Attitude.RotateVector(L.P));
			if (Leaves <= 0.f) continue;
			const FVector V = PointVelWorld(L.P);
			const float Speed = float(V.Size());
			AddImpulse(L.P, V * (-2.f * Speed * Leaves * H));
			if (Speed > 15.f && L.Part != EAirPart::Engine && Damage.Of(L.Part) < 0.5f)
			{
				SetLevel(L.Part, Damage.Of(L.Part) + 0.12f * Leaves * Speed / 30.f * H);
			}
		}
	}
}

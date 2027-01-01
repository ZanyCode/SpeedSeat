#pragma once

#include "FortCombat.h"
#include "PlayerModel.h"

/** Flies the player's aircraft through the arcade fight, for the tests and for -fortpilot=<how>. Uses the same controls as a player. */
class FFortPilot
{
public:
	enum class EHow : uint8 { Straight, Away, Dodge, Weave, Sneak, Attack, Guns };
	EHow How = EHow::Straight;
	float CruiseHeight = 300.f;
	/** s after the first warning until he reacts */
	float Reaction = 3.f;

	static bool Named(const FString& S, EHow& Out)
	{
		static const TCHAR* Names[] = { TEXT("straight"), TEXT("away"), TEXT("dodge"), TEXT("weave"), TEXT("sneak"), TEXT("attack"), TEXT("guns") };
		for (int32 i = 0; i < UE_ARRAY_COUNT(Names); ++i) if (S == Names[i]) { Out = EHow(i); return true; }
		return false;
	}

	static FVector Pos(const FFlightModel& M) { return FVector(M.PosNed.X, M.PosNed.Y, -M.PosNed.Z); }
	static FVector Flip(const FVector& V) { return FVector(V.X, V.Y, -V.Z); }

	/** What the fight wants to know about an aircraft over open water or flat land. */
	static FFortPlayer Player(const FPlayerModel& M)
	{
		FFortPlayer P;
		P.Pos = Pos(M);
		P.Vel = Flip(M.VelWorld());
		P.Fwd = Flip(M.Attitude.RotateVector(FVector(1, 0, 0)));
		P.Right = Flip(M.Attitude.RotateVector(FVector(0, 1, 0)));
		P.Height = float(P.Pos.Z);
		P.bJet = M.bJet;
		P.bHeli = M.IsHeli();
		P.bTarget = !M.bOnGround && !M.bCrashed && (M.bJet || P.bHeli || M.Craft == ECraft::Cessna);
		return P;
	}

	/** Sets the controls of the aircraft, and the three keys in Keys. */
	void Fly(FPlayerModel& M, const FFortFight& F, float Dt, FFortPlayer& Keys)
	{
		Time += Dt;
		const FVector P = Pos(M), Centre = UFortState::Centre * 0.01;
		if (F.Warning > 0) WarnedFor += Dt;
		float Near = 99.f;
		for (const FFortFight::FRocket& R : F.Rockets) if (!R.IsLost()) Near = FMath::Min(Near, R.TimeToGo);
		FVector To = Centre - P;
		float WantHeight = CruiseHeight, HardBank = 0.f;
		bool bRun = false;

		switch (How)
		{
		case EHow::Straight: case EHow::Sneak:
			if (!bCourse) { bCourse = true; Course = FVector(To.X, To.Y, 0).GetSafeNormal(); }
			To = Course * 1000.0;
			break;
		case EHow::Away:
			if (WarnedFor > Reaction) To = -To;
			break;
		case EHow::Weave:
			if (!bCourse) { bCourse = true; Course = FVector(To.X, To.Y, 0).GetSafeNormal(); }
			To = Course.RotateAngleAxis(18.0 * FMath::Sin(Time * 0.35), FVector::UpVector) * 1000.0;
			break;
		case EHow::Dodge:
			if (Near < 4.f) { if (Side == 0.f) Side = Turns++ % 2 ? -1.f : 1.f; HardBank = 60.f * Side; }
			else Side = 0.f;
			break;
		default:
			To = Attack(M, F, Dt, P, Near, Keys, WantHeight, bRun);
			break;
		}
		if (M.IsHeli()) FlyHeli(M, F, To, WantHeight, Dt);
		else if (M.bJet) FlyJet(M, To, WantHeight, HardBank, bRun, Dt);
		else FlyCessna(M, To, WantHeight, HardBank, Dt);
	}

	int32 Goal = 0;
	bool bOut = false;

private:
	float Time = 0.f, WarnedFor = 0.f, Side = 0.f;
	int32 Turns = 0;
	bool bCourse = false;
	FVector Course = FVector::ZeroVector;

	static float Wrap(float D) { return FRotator::NormalizeAxis(D); }

	FVector Attack(const FPlayerModel& M, const FFortFight& F, float Dt, const FVector& P, float Near, FFortPlayer& Keys, float& Height, bool& bRun)
	{
		auto Alive = [&](int32 Id) { const FFortSite* S = F.Sites.FindByPredicate([Id](const FFortSite& Q) { return Q.Id == Id; }); return S && S->bAlive ? S : nullptr; };
		const FFortSite* S = Alive(Goal);
		const FVector V = Flip(M.VelWorld());
		if (!S)
		{
			float Best = 1e9f;
			for (const FFortSite& C : F.Sites)
			{
				if (!C.bAlive) continue;
				const FVector D = C.Pos * 0.01 - P;
				const float Cost = float(D.Size()) * (1.6f - float(D.GetSafeNormal() | V.GetSafeNormal()));
				if (Cost < Best) { Best = Cost; S = &C; }
			}
			Goal = S ? S->Id : 0;
			bOut = false;
		}
		Keys.bFlares = Near < 3.f && (FlareWait -= Dt) <= 0.f;
		if (Keys.bFlares) FlareWait = 2.f;
		Height = M.IsHeli() ? 150.f : 450.f;
		if (!S) return UFortState::Centre * 0.01 + FVector(0, 9000, 0) - P;      // done: off it goes
		const FVector At = S->Pos * 0.01, To = At + FVector(0, 0, 3.0) - P;
		const float Dist = float(To.Size());
		if (M.IsHeli())      // it need not fly past: FlyHeli keeps the distance
		{
			bOut = false;
			Height = float(At.Z) + 140.f + 12.f * Blind;
			Keys.bFireMissile = F.Arms.Lock >= 1.f && F.Arms.bInRange && (Pause -= Dt) <= 0.f;
			if (Keys.bFireMissile) Pause = 1.f;
			Keys.bCannon = F.Arms.AimSite != 0;
			return To;
		}
		// in until 900 m, then out to 3.5 km and round again
		if (bOut && Dist > 4200.f) bOut = false;
		if (!bOut && (Dist < 900.f || (Dist < 1800.f && float(To.GetSafeNormal() | V.GetSafeNormal()) < 0.8f))) bOut = true;
		if (bOut) { Height = 550.f; const FVector Flat(V.X, V.Y, 0); return Flat.GetSafeNormal() * 1000.0; }
		Height = FMath::Max(300.f, float(At.Z) + 250.f);
		bRun = Dist < 3000.f;
		if (How == EHow::Attack) Keys.bFireMissile = F.Arms.Lock >= 1.f && F.Arms.bInRange && (Pause -= Dt) <= 0.f;
		if (Keys.bFireMissile) Pause = 1.f;
		Keys.bCannon = F.Arms.AimSite != 0;
		return To;
	}
	float FlareWait = 0.f, Pause = 0.f, Blind = 0.f;

	/** Apache: comes to 2 km, turns its nose to the launcher and goes round it slowly; higher as long as something is in the way. */
	void FlyHeli(FPlayerModel& M, const FFortFight& F, const FVector& To, float WantHeight, float Dt)
	{
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		const float Err = Wrap(FMath::RadiansToDegrees(float(FMath::Atan2(To.Y, To.X))) - Heading);
		const float Dist = float(To.Size2D());
		const bool bFight = (How == EHow::Attack || How == EHow::Guns) && Goal != 0;
		float WantSpeed = FMath::Abs(Err) > 60.f ? 20.f : 60.f;
		if (bFight) WantSpeed = FMath::Min(WantSpeed, FMath::Clamp((Dist - 2000.f) * 0.05f, -10.f, 60.f));
		const bool bNearby = bFight && Dist < 2600.f;
		Blind = bNearby && F.Arms.Lock < 0.2f ? FMath::Min(Blind + Dt, 25.f) : FMath::Max(Blind - Dt, 0.f);
		M.Controls.Aileron = FMath::Clamp(Err / 30.f, -0.9f, 0.9f);
		M.Controls.Elevator = FMath::Clamp((float(M.VelBody.X) - WantSpeed) * 0.05f, -0.8f, 0.8f);
		M.Controls.Rudder = bNearby ? 0.7f : 0.f;
		const float Climb = WantHeight + float(M.PosNed.Z);
		M.Controls.Throttle = FMath::Clamp(Climb * 0.05f, 0.f, 1.f);
		M.Controls.Brake = FMath::Clamp(-Climb * 0.03f, 0.f, 0.5f);
		M.Controls.Trim = 0.f;
	}

	void FlyCessna(FPlayerModel& M, const FVector& To, float WantHeight, float HardBank, float Dt)
	{
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		const float Err = Wrap(FMath::RadiansToDegrees(float(FMath::Atan2(To.Y, To.X))) - Heading);
		const float Bank = HardBank != 0.f ? HardBank : FMath::Clamp(Err * 1.2f, -35.f, 35.f);
		M.Controls.Aileron = FMath::Clamp(0.05f * (Bank - Roll) - 0.25f * float(M.Omega.X), -1.f, 1.f);
		const float Vs = -float(M.VelWorld().Z), WantVs = FMath::Clamp((WantHeight + float(M.PosNed.Z)) * 0.08f, -4.f, 4.f), VsErr = WantVs - Vs;
		if (HardBank == 0.f) M.Controls.Trim = FMath::Clamp(M.Controls.Trim + VsErr * 0.02f * Dt, -1.f, 1.f);
		M.Controls.Elevator = HardBank != 0.f ? 0.45f : FMath::Clamp(0.06f * VsErr - 0.8f * float(M.Omega.Y), -1.f, 1.f);
		M.Controls.Throttle = HardBank != 0.f ? 1.f : 0.75f;
		M.Controls.Rudder = 0.f;
		M.Controls.bWheelRudderAir = true;
	}

	static void FlyJet(FPlayerModel& M, const FVector& To, float WantHeight, float HardBank, bool bRun, float)
	{
		float Roll, Pitch, Heading;
		M.GetEulerDeg(Roll, Pitch, Heading);
		const FVector V = Flip(M.VelWorld());
		const float Err = Wrap(FMath::RadiansToDegrees(float(FMath::Atan2(To.Y, To.X))) - (bRun ? Heading : FMath::RadiansToDegrees(float(FMath::Atan2(V.Y, V.X)))));
		const float Bank = HardBank != 0.f ? HardBank * 1.25f : FMath::Clamp(Err * (bRun ? 6.f : 4.f), -68.f, 68.f);
		M.Controls.Aileron = FMath::Clamp(0.03f * (Bank - Roll) - 0.12f * float(M.Omega.X), -1.f, 1.f);
		const float Gamma = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(float(V.Z / FMath::Max(V.Size(), 1.0)), -1.f, 1.f)));
		// on the run the nose goes to the target, else to the height
		const float Now = bRun ? Pitch : Gamma;
		const float Want = bRun ? FMath::RadiansToDegrees(float(FMath::Atan2(To.Z, To.Size2D()))) : FMath::Clamp((WantHeight + float(M.PosNed.Z)) * 0.05f, -10.f, 14.f);
		const float Pull = bRun ? FMath::Clamp(FMath::Abs(Err) * 0.05f, 0.f, 0.6f) * FMath::Abs(FMath::Sin(FMath::DegreesToRadians(Roll))) : FMath::Clamp(FMath::Abs(Err) * 0.03f, 0.f, 0.35f) * FMath::Abs(FMath::Sin(FMath::DegreesToRadians(Roll)));
		const float Level = FMath::Max(FMath::Cos(FMath::DegreesToRadians(Roll)), 0.2f);
		M.Controls.Elevator = HardBank != 0.f ? 0.7f : FMath::Clamp((Want - Now) * (bRun ? 0.09f * Level : 0.05f) + Pull, -0.3f, 0.8f);
		M.Controls.Throttle = FMath::Clamp(0.4f + (195.f - M.IasMs) * 0.02f, 0.f, 0.79f);
		M.Controls.Rudder = M.Controls.Brake = 0.f;
		M.bGearDown = false;
	}
};

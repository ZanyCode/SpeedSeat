#pragma once

#include "PlayerModel.h"

/** What one player sends to the others about 60 times a second. Sent as it is in memory (all PCs are x64). Change Version with every change here. */
#pragma pack(push, 1)
struct FNetState
{
	static constexpr uint32 MagicValue = 0x4E465353;      // "SSFN"
	static constexpr uint16 VersionValue = 3;
	enum EType : uint8 { Hello, State, Bye };
	enum EFlag : uint16 { OnGround = 1, Stalled = 2, Crashed = 4, ParkingBrake = 8, InMenu = 16, Swimming = 32, Horn = 64, HasParked = 128, Flooded = 256, Reverse = 512 };

	// Every version starts with these four, so that a different version can be recognised.
	uint32 Magic = MagicValue;
	uint16 Version = VersionValue;
	uint8 Type = Hello;
	uint64 Id = 0;

	uint32 Seq = 0;
	double Time = 0.0;                 // sender's clock, s
	uint8 Craft = 0;
	uint16 Flags = 0;
	uint16 Jumps = 0;                  // counts up when the player was put somewhere else
	float Pos[3] = {}, Vel[3] = {};    // world NED, m
	float Att[4] = { 0, 0, 0, 1 };     // body -> world (NED)
	float Omega[3] = {};               // body, rad/s
	float Elevator = 0, Aileron = 0, Rudder = 0, Throttle = 0, Trim = 0, Brake = 0;
	float Rpm = 0, ThrottleActual = 0, Flaps = 0, Ias = 0, Alpha = 0, Beta = 0, StallWarning = 0;
	float SurfacePitch = 0, SurfaceRoll = 0, SurfaceYaw = 0, Gear = 1, Airbrake = 0, Spool = 0, Afterburner = 0;      // jet
	float Steer = 0, Slip = 0, Water = 0, WheelDrop[4] = {};                                                          // jeep and radio-controlled car; Apache: HeliPawn.cpp
	uint16 Touchdowns = 0, Impacts = 0;
	float TouchdownSink = 0, ImpactSpeed = 0;
	uint8 Damage[int32(EAirPart::Count)] = {};
	uint16 Lost = 0;
	uint16 DamageChanges = 0;
	// the vehicle the person got out of
	uint8 ParkedCraft = 0;
	float ParkedPos[3] = {}, ParkedAtt[4] = { 0, 0, 0, 1 };

	static constexpr int32 HeadSize = 15;
	bool Has(EFlag F) const { return (Flags & F) != 0; }
	FVector PosNed() const { return FVector(Pos[0], Pos[1], Pos[2]); }
	FVector VelNed() const { return FVector(Vel[0], Vel[1], Vel[2]); }
	FQuat Attitude() const { return FQuat(Att[0], Att[1], Att[2], Att[3]).GetNormalized(); }

	/** The network is not to be trusted: false = drop the packet. */
	bool IsSane() const
	{
		if (Craft > uint8(ECraft::Heli) || ParkedCraft > uint8(ECraft::Heli) || !FMath::IsFinite(Time)) return false;
		auto Ok = [](const float* V, int32 N, float Max) { for (int32 i = 0; i < N; ++i) if (!FMath::IsFinite(V[i]) || FMath::Abs(V[i]) > Max) return false; return true; };
		// copies: the members are not aligned
		FNetState S;
		FMemory::Memcpy(&S, this, sizeof(S));
		auto Copy = [&Ok](const void* From, int32 N, float Max) { float F[24]; FMemory::Memcpy(F, From, N * sizeof(float)); return Ok(F, N, Max); };
		return Copy(S.Pos, 3, 1e5f) && Copy(S.Vel, 3, 2000.f) && Copy(S.Att, 4, 1.1f) && Copy(S.Omega, 3, 100.f) && Copy(&S.Elevator, 6, 2.f) && Copy(&S.Rpm, 7, 1e5f)
			&& Copy(&S.SurfacePitch, 7, 10.f) && Copy(&S.Steer, 7, 1e4f) && Copy(&S.TouchdownSink, 2, 1e3f) && Copy(S.ParkedPos, 3, 1e5f) && Copy(S.ParkedAtt, 4, 1.1f)
			&& S.Att[0] * S.Att[0] + S.Att[1] * S.Att[1] + S.Att[2] * S.Att[2] + S.Att[3] * S.Att[3] > 0.5f;
	}
};
#pragma pack(pop)
static_assert(STRUCT_OFFSET(FNetState, Seq) == FNetState::HeadSize, "the head must stay the same in every version");
static_assert(sizeof(FNetState) < 1200, "has to fit into one packet");

/**
 * Smooth motion from the packets of another player: goes on with the last speed and turn rate up to now, so that both see each
 * other at the same place even side by side at 200 km/h, and blends the small errors away instead of jumping.
 */
class FNetMotion
{
public:
	FNetState Last;
	bool bValid = false;

	/** False = old or doubled packet. */
	bool Push(const FNetState& S, double Now)
	{
		if (bValid && int32(S.Seq - Last.Seq) <= 0) return false;
		// The clocks differ by an unknown amount: the packet with the shortest way tells it best. Creeps up, in case the clocks drift.
		const double Raw = Now - S.Time;
		Offset = !bValid || Raw < Offset ? Raw : Offset + FMath::Min(Raw - Offset, 2e-5);
		FVector P0 = FVector::ZeroVector;
		FQuat Q0 = FQuat::Identity;
		if (bValid) Shown(Now, P0, Q0);
		const bool bJumped = !bValid || S.Jumps != Last.Jumps || S.Craft != Last.Craft;
		Last = S;
		bValid = true;
		FVector P1;
		FQuat Q1;
		Predict(Now, P1, Q1);
		PosErr = P0 - P1;
		AttErr = (Q0 * Q1.Inverse()).GetNormalized();
		if (bJumped || PosErr.Size() > 30.0)
		{
			PosErr = FVector::ZeroVector;
			AttErr = FQuat::Identity;
			bJump = true;
		}
		return true;
	}

	/** Where to draw it. OutJump: it was put somewhere else, do not blur the way there. */
	void Sample(double Now, float Dt, FVector& Pos, FQuat& Att, bool& OutJump)
	{
		const float K = FMath::Exp(-9.f * Dt);
		PosErr *= K;
		AttErr = FQuat::Slerp(FQuat::Identity, AttErr, K);
		Shown(Now, Pos, Att);
		OutJump = bJump;
		bJump = false;
	}

private:
	double Offset = 0.0;
	FVector PosErr = FVector::ZeroVector;
	FQuat AttErr = FQuat::Identity;
	bool bJump = false;

	void Predict(double Now, FVector& Pos, FQuat& Att) const
	{
		const double Age = FMath::Clamp(Now - Offset - Last.Time, 0.0, 0.4);
		Pos = Last.PosNed() + Last.VelNed() * Age;
		const FVector W(Last.Omega[0], Last.Omega[1], Last.Omega[2]);
		const double Rate = W.Size();
		Att = Last.Attitude();
		if (Rate > 1e-4) Att = (Att * FQuat(W / Rate, Rate * FMath::Min(Age, 0.15))).GetNormalized();
	}
	void Shown(double Now, FVector& Pos, FQuat& Att) const
	{
		Predict(Now, Pos, Att);
		Pos += PosErr;
		Att = (AttErr * Att).GetNormalized();
	}
};

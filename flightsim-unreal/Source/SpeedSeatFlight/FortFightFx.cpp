#include "FortFightFx.h"
#include "CessnaPawn.h"
#include "FortEffects.h"
#include "FortPilot.h"
#include "FortSound.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	constexpr float M = 100.f;
	constexpr int32 MostBits = 4200;
	constexpr float Reach = 14000.f * M;                    // nothing of it is drawn farther away
	constexpr float PuffA = 0, PuffB = 8, SprayCell = 24, FoamCell = 26, BallCell = 28, PoolCell = 30, LampCell = 31;      // Tools/make_fort_fx.py
	constexpr float SmokeFor = 420.f;                       // s until the last thread of a disabled launcher is gone
	const FLinearColor White(0.97f, 0.97f, 0.98f), Soot(0.075f, 0.070f, 0.068f), Earth(0.50f, 0.39f, 0.28f);

	float Smooth(float X, float A, float B) { return FMath::SmoothStep(A, B, X); }

	// what flies about when a launcher goes up: crates, pallets, tyres, a cone. Never people.
	const TCHAR* PieceMesh[] = {
		TEXT("/Game/Flight/Fort/Vehicles/SM_FortLorry_Wheel.SM_FortLorry_Wheel"), TEXT("/Game/Flight/Fort/Buildings/Props/crate.crate"), TEXT("/Game/Flight/Fort/Vehicles/SM_FortLorry_Wheel.SM_FortLorry_Wheel"),
		TEXT("/Game/Flight/Fort/Buildings/Props/pallet.pallet"), TEXT("/Game/Flight/Fort/Buildings/Props/crate_open.crate_open"), TEXT("/Game/Flight/Fort/Buildings/Props/barrel_green.barrel_green"),
		TEXT("/Game/Flight/Fort/Vehicles/SM_FortLorry_Wheel.SM_FortLorry_Wheel"), TEXT("/Game/Flight/Fort/Buildings/Props/pallet.pallet"), TEXT("/Game/Flight/Fort/Buildings/cone.cone"), TEXT("/Game/Flight/Fort/Buildings/Props/crate_long.crate_long"),
		TEXT("/Game/Flight/Fort/Buildings/Props/bucket.bucket"), TEXT("/Game/Flight/Fort/Vehicles/SM_FortLorry_Wheel.SM_FortLorry_Wheel") };
}

FFortFightFx::FFortFightFx(UWorld& W) : World(&W)
{
	if (UFortState* S = UFortState::Get(World))
	{
		OnBlast = S->OnBlast.AddLambda([this](const FVector& At, float RadiusM) { if (!bPosed && Bangs.Num() < 12) Bangs.Add({ At, RadiusM }); });
		OnSite = S->OnSiteDestroyed.AddLambda([this](const FFortSite& Site) { if (!bPosed) Fallen.Add(Site); });
		OnRound = S->OnRound.AddLambda([this](const FVector& At, bool bOn) { if (!bPosed && Rounds.Num() < 20) Rounds.Add({ At, bOn }); });
		OnHit = S->OnPlayerHit.AddLambda([this](const FVector& At, bool bDown) { if (!bPosed) Hits.Add({ At, bDown }); });
	}
	Command = IConsoleManager::Get().RegisterConsoleCommand(TEXT("FortPose"), TEXT("Pictures of the arcade fight: FortPose <scene> <seconds>"), FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& A)
	{
		Pose = A.Num() ? A[0].ToLower() : FString();
		PoseT = A.Num() > 1 ? FCString::Atof(*A[1]) : 3.f;
		bPosed = Pose.Len() && Pose != TEXT("off");
		PoseIn = 3;      // the camera is put there first
		Clear();
	}), ECVF_Cheat);
}

FFortFightFx::~FFortFightFx()
{
	if (Command) IConsoleManager::Get().UnregisterConsoleObject(Command);
	if (UFortState* S = UObjectInitialized() && World ? UFortState::Get(World) : nullptr)
	{
		S->OnBlast.Remove(OnBlast);
		S->OnSiteDestroyed.Remove(OnSite);
		S->OnRound.Remove(OnRound);
		S->OnPlayerHit.Remove(OnHit);
	}
}

void FFortFightFx::Clear()
{
	Bits.Reset();
	Tracks.Reset();
	FlareTracks.Reset();
	Flag = FTrack();
	Wrecks.Reset();
	Tracers.Reset();
	Flying.Reset();
	Bangs.Reset();
	Rounds.Reset();
	Fallen.Reset();
	Hits.Reset();
	Shook = -9.0;
	RoundDue = 0.f;
}

/** Up in the air it blows twice as hard as round the houses, so that a trail bends while one watches. */
FVector3f FFortFightFx::Wind(double T) const
{
	const float A = 2.84f + 0.25f * FMath::Sin(float(FMath::Fmod(T * 0.21, 2.0 * PI))), V = 520.f * (1.f + 0.3f * FMath::Sin(float(FMath::Fmod(T * 0.37, 2.0 * PI)) + 0.6f));
	return FVector3f(FMath::Cos(A) * V, FMath::Sin(A) * V, 0.f);
}

FFortFightFx::FBit& FFortFightFx::Add(EBit Kind, double Born, const FVector& At)
{
	FBit& B = Bits.Num() < MostBits ? Bits.AddDefaulted_GetRef() : Bits[Rnd.RandRange(0, MostBits - 1)];
	B = FBit();
	B.Kind = Kind;
	B.Born = Born;
	B.P0 = At;
	B.Turn = R(0.f, 6.28f);
	B.Row = Rnd.FRand() < 0.5f ? PuffA : PuffB;
	B.bMirror = Rnd.FRand() < 0.5f;
	B.Seed = 4.f * Rnd.RandRange(0, 14);
	return B;
}

FFortFightFx::FBit& FFortFightFx::Puff(double Born, const FVector& At, const FVector3f& Vel, float S0, float S1, float Life, const FLinearColor& Tint, float Alpha, float Rise, float WindShare)
{
	FBit& B = Add(EBit::Smoke, Born, At);
	B.V0 = Vel;
	B.Drift = Wind(Born) * (WindShare * R(0.88f, 1.12f)) + FVector3f(R(-20.f, 20.f), R(-20.f, 20.f), Rise * R(0.85f, 1.15f));
	B.S0 = S0 * R(0.85f, 1.2f);
	B.S1 = S1 * R(0.75f, 1.25f);
	B.Life = Life * R(0.85f, 1.15f);
	B.Spin = R(-0.15f, 0.15f);
	const float Shade = R(0.92f, 1.02f);
	B.Tint = FLinearColor(Tint.R * Shade, Tint.G * Shade, Tint.B * Shade);
	B.Alpha = Alpha * R(0.85f, 1.15f);
	return B;
}

void FFortFightFx::Sound(int32 What, const FVector& Where, float Gain)
{
	if (bSilent) return;
	if (UFortSound* S = UFortSound::Get(World)) S->Play(EFortSfx(What), Where, Gain);
}

// ----------------------------------------------------------------- what happens

/** Smoke and fire burst out behind the ramp and roll over the ground to all sides. */
void FFortFightFx::Launch(const FVector& At, const FVector& Dir, bool bPlayer)
{
	if (!bPlayer) return;      // the jet's missile drops off and is gone
	const FVector3f Back = -FVector3f(Dir.GetSafeNormal2D());
	const FVector Ground = At - FVector(0, 0, 250);
	const int32 N = bLow ? 24 : 34;
	for (int32 I = 0; I < N; ++I)
	{
		const float A = R(-1.9f, 1.9f), C = FMath::Cos(A), S = FMath::Sin(A);
		const FVector3f Out(Back.X * C - Back.Y * S, Back.X * S + Back.Y * C, 0.f);
		FBit& B = Puff(Now + 0.25f * Rnd.FRand(), Ground + FVector(Back) * R(100.f, 500.f), Out * R(900.f, 4200.f) * (0.45f + 0.55f * FMath::Max(C, 0.f)) + FVector3f(0, 0, R(50.f, 1500.f)), 220.f, R(850.f, 1600.f), 8.5f, FLinearColor(0.93f, 0.90f, 0.86f), 0.85f, 90.f, 0.5f);
		B.K = 2.2f;
		B.Pow = 0.45f;
		B.Glow = 1.6f;
		B.Cool = 5.f;
	}
	for (int32 I = 0; I < 6; ++I)
	{
		FBit& B = Add(EBit::Fire, Now + 0.03 * I, At + FVector(Back) * 250.0);
		B.V0 = Back * R(1500.f, 3500.f) + Ball() * 400.f;
		B.K = 4.f;
		B.S0 = 120.f; B.S1 = R(260.f, 420.f); B.Life = 0.7f; B.Heat = 1.f; B.Cool = 0.45f; B.Tint = Earth; B.Alpha = 0.8f;
	}
}

/** Fire that boils up, cools down to soot and drifts away. With = goes along with something that flies. */
void FFortFightFx::FireBall(const FVector& At, float Rad, bool bUp, const FVector3f& With)
{
	const float S = Rad * M;
	FBit& F = Add(EBit::Flash, Now, At + FVector(0, 0, bUp ? S * 0.35f : 0.f));
	F.Life = 0.20f;
	F.S0 = S * 1.7f;
	const int32 N = bLow ? 15 : 22;
	for (int32 I = 0; I < N; ++I)
	{
		FVector3f D = Ball();
		if (bUp) D.Z = FMath::Abs(D.Z) * 1.25f;
		const float Far = I < N / 3 ? 0.35f * Rnd.FRand() : FMath::Lerp(0.5f, 1.f, Rnd.FRand());      // a third stays in the middle and holds it together
		FBit& B = Add(EBit::Fire, Now + 0.05f * Rnd.FRand(), At + FVector(D) * (S * 0.10f) + FVector(0, 0, bUp ? S * 0.12f : 0.f));
		B.V0 = D * (S * 2.5f * Far) + With;
		B.K = 3.6f;
		B.Drift = With * 0.05f + Wind(Now) * 0.6f + FVector3f(0, 0, (bUp ? 700.f : 150.f) * R(0.6f, 1.3f) * FMath::Sqrt(Rad / 20.f));
		B.S0 = S * 0.22f;
		B.S1 = S * R(0.56f, 0.80f);
		B.Pow = 0.42f;
		B.Life = R(4.4f, 6.4f);
		B.Heat = FMath::Lerp(1.f, 0.72f, Far);
		B.Cool = FMath::Lerp(R(1.4f, 1.9f), R(0.6f, 1.1f), Far) * FMath::Clamp(FMath::Sqrt(Rad / 14.f), 0.6f, 1.4f);      // s until it is only smoke
		B.Tint = Soot * R(0.9f, 1.8f);
		B.Alpha = 0.95f;
		B.Spin = R(-0.5f, 0.5f);
	}
	const int32 Sparks = bLow ? 26 : 50;
	for (int32 I = 0; I < Sparks; ++I)
	{
		FVector3f D = Ball();
		if (bUp) D.Z = FMath::Abs(D.Z);
		FBit& B = Add(EBit::Spark, Now, At);
		B.V0 = D * (S * R(1.6f, 4.6f)) + With;
		B.K = 1.3f;
		B.Drift = FVector3f(0, 0, -900.f);
		B.S0 = R(6.f, 14.f);
		B.Life = R(0.5f, 1.9f);
	}
}

/** The shock wave of a cartoon: a thin bright ring that races outwards. */
void FFortFightFx::Ring(const FVector& At, float Rad, float Life)
{
	FBit& B = Add(EBit::Ring, Now, At);
	B.S0 = Rad * M * 0.4f;
	B.S1 = Rad * M;
	B.Life = Life;
}

/** Pieces that fly in high arcs, each with a thread of smoke: the picture of a bang in every adventure film. */
void FFortFightFx::Throw(const FVector& At, float Rad, int32 Num)
{
	for (int32 I = 0; I < Num; ++I)
	{
		const float A = 6.283f * (I + R(0.f, 0.7f)) / Num;
		const FVector3f V = FVector3f(FMath::Cos(A) * R(0.5f, 1.f), FMath::Sin(A) * R(0.5f, 1.f), R(1.0f, 2.1f)) * (Rad * M * 1.05f);
		const float Up = R(1.2f, 1.9f);
		for (float T = 0.04f; T < Up; T += bLow ? 0.075f : 0.05f)
		{
			const float U = T / Up;
			FBit& B = Puff(Now + T, At + FVector(V) * T + FVector(0, 0, -520.0 * T * T), V * 0.08f, FMath::Lerp(95.f, 35.f, U), FMath::Lerp(330.f, 150.f, U), 2.6f - 1.2f * U, Soot * 2.4f, 0.85f * (1.f - 0.5f * U), 30.f, 0.5f);
			B.Glow = 2.6f * (1.f - U);
			B.Cool = 3.f;
			const FVector3f Go = V + FVector3f(0, 0, -1040.f * T);
			B.Dir = Go.GetSafeNormal();
			B.Long = Go.Size() * (bLow ? 0.085f : 0.06f);      // no gaps between them
		}
		FBit& Head = Add(EBit::Spark, Now, At);
		Head.V0 = V;
		Head.Drift = FVector3f(0, 0, -520.f * Up);      // about the same arc
		Head.K = 0.08f;
		Head.S0 = 26.f;
		Head.Life = Up;
	}
}

void FFortFightFx::Bang(const FVector& At, float Rad, bool bSite)
{
	if (bSite) Rad *= FMath::Clamp(float(FVector::Dist(At, Eye)) / (900.f * M), 1.f, 2.4f);      // the reward for a shot from 3 km must be seen there
	FireBall(At, Rad, true);
	Ring(At + FVector(0, 0, Rad * 30.0), Rad * 2.3f, 0.65f);
	Throw(At, Rad, bSite ? 8 : 5);
	const float S = Rad * M;
	// dust that rolls outwards over the ground
	const int32 N = bLow ? 14 : 22;
	for (int32 I = 0; I < N; ++I)
	{
		const float A = 6.283f * (I + Rnd.FRand()) / N;
		FBit& B = Puff(Now + 0.08f, At + FVector(0, 0, S * 0.06f), FVector3f(FMath::Cos(A), FMath::Sin(A), R(0.02f, 0.16f)) * (S * R(1.8f, 3.4f)), S * 0.12f, S * R(0.50f, 0.75f), 5.5f, Earth, 0.75f, 60.f, 0.4f);
		B.K = 2.6f;
		B.Pow = 0.45f;
		B.Dir = FVector3f(-FMath::Sin(A), FMath::Cos(A), 0.f);      // a closed wall round it
		B.Long = S * 0.75f;
		B.Glow = 1.8f;
		B.Cool = 4.f;
	}
	if (bSite)      // pieces of the launcher
	{
		for (int32 I = 0; I < int32(UE_ARRAY_COUNT(PieceMesh)); ++I)
		{
			const float A = 6.283f * (I + R(0.f, 0.8f)) / UE_ARRAY_COUNT(PieceMesh);
			FPiece P;
			P.Comp = I;
			P.P0 = At + FVector(FMath::Cos(A) * 250.0, FMath::Sin(A) * 250.0, 200.0);
			P.V0 = FVector(FMath::Cos(A), FMath::Sin(A), 0) * R(500.f, 1500.f) + FVector(0, 0, R(1400.f, 3000.f));
			P.R0 = FRotator(R(-180.f, 180.f), R(-180.f, 180.f), R(-180.f, 180.f));
			P.Spin = FRotator(R(-400.f, 400.f), R(-300.f, 300.f), R(-400.f, 400.f));
			P.Born = Now;
			P.Floor = float(At.Z) - 40.f;
			P.Rest = R(5.f, 8.f);
			P.Scale = R(0.95f, 1.25f);
			Flying.RemoveAll([I](const FPiece& X) { return X.Comp == I; });
			Flying.Add(P);
		}
	}
}

void FFortFightFx::Water(const FVector& At, float Rad)
{
	const FVector On(At.X, At.Y, 0.0);
	const float S = Rad * M;
	const int32 N = bLow ? 9 : 14;
	for (int32 I = 0; I < N; ++I)      // the column: high jets in the middle, a crown round it
	{
		const bool bMid = I < N / 3;
		const float A = 6.283f * I / N * 1.7f, Off = bMid ? 0.10f : 0.34f;
		FBit& B = Add(EBit::Water, Now + 0.05f * Rnd.FRand(), On + FVector(FMath::Cos(A) * S * Off, FMath::Sin(A) * S * Off, 0));
		B.S1 = S * (bMid ? R(1.5f, 2.1f) : R(0.55f, 1.0f));                 // height
		B.S0 = S * (bMid ? 0.55f : 0.55f);                                  // half width
		B.V0 = FVector3f(FMath::Cos(A), FMath::Sin(A), 0) * (bMid ? 0.05f : 0.35f);      // lean
		B.Life = bMid ? R(2.5f, 3.0f) : R(1.7f, 2.3f);
		B.Alpha = 0.92f;
	}
	for (int32 I = 0; I < N; ++I)      // mist that stays for a moment
	{
		if (I % 3)      // spray that rolls outwards on the water hides the foot of the column
		{
			const float A = 6.283f * (I + Rnd.FRand()) / N;
			FBit& B = Puff(Now + R(0.f, 0.15f), On + FVector(FMath::Cos(A) * S * 0.45f, FMath::Sin(A) * S * 0.45f, S * 0.05f), FVector3f(FMath::Cos(A), FMath::Sin(A), 0.12f) * (S * R(0.9f, 1.5f)), S * 0.20f, S * R(0.32f, 0.46f), 2.8f, White, 0.75f, -20.f, 0.5f);
			B.K = 1.8f;
			B.Dir = FVector3f(-FMath::Sin(A), FMath::Cos(A), 0.f);
			B.Long = S * 0.5f;
			continue;
		}
		FBit& B = Puff(Now + R(0.3f, 1.1f), On + FVector(R(-0.4f, 0.4f) * S, R(-0.4f, 0.4f) * S, R(0.2f, 1.5f) * S), FVector3f(0, 0, 300.f), S * 0.2f, S * R(0.4f, 0.65f), 3.4f, White, 0.30f, -160.f, 0.8f);
		B.In = 0.4f;
	}
	for (int32 I = 0; I < 3; ++I)
	{
		FBit& B = Add(EBit::Foam, Now + 0.10 + 0.25 * I, On + FVector(0, 0, 25));
		B.S0 = S * 0.3f;
		B.S1 = S * (1.9f - 0.4f * I);
		B.Life = 7.f - I;
		B.Alpha = 0.95f;
	}
}

/** A rocket that gives up: a small round cloud and a few sparks. */
void FFortFightFx::Pop(const FVector& At, float Rad)
{
	const float S = Rad * M;
	FireBall(At, Rad * 2.2f, false);
	Ring(At, Rad * 6.f, 0.6f);
	for (int32 I = 0; I < 24; ++I)
	{
		FBit& B = Add(EBit::Spark, Now, At);
		B.V0 = Ball() * (S * R(3.f, 7.f));
		B.K = 1.6f;
		B.Drift = FVector3f(0, 0, -700.f);
		B.S0 = R(6.f, 12.f);
		B.Life = R(0.4f, 1.3f);
	}
}

void FFortFightFx::Hit(const FVector& At, const FVector& Vel, bool bDown)
{
	FVector Where = At + Vel * 0.14 + FVector(0, 0, 60);      // it flies along at first and then falls behind, else nobody sees it at this speed
	const bool bOutside = FVector::DistSquared(At, Eye) >= FMath::Square(9.f * M);
	const int32 First = Bits.Num();
	if (FVector::DistSquared(At, Eye) < FMath::Square(9.f * M))      // the eye sits in the middle of it: the flash is seen ahead, to one side
		Where = Eye + (Vel.IsNearlyZero() ? FVector::ForwardVector : Vel.GetSafeNormal()) * 1500.0 + FVector(0, 0, 420);
	FireBall(Where, FMath::Clamp(float(FVector::Dist(Where, Eye)) / M * 0.34f, 3.f, 12.f) * (bDown ? 1.5f : 1.f), false, FVector3f(Vel));      // never the whole picture
	for (int32 I = First; I < Bits.Num(); ++I)      // solid for a moment, then gone: one wants to see again
		if (Bits[I].Kind == EBit::Fire)
		{
			Bits[I].Life = bDown ? R(1.1f, 1.7f) : R(0.55f, 0.95f);
			Bits[I].Cool = Bits[I].Life * R(0.75f, 1.f);
			Bits[I].In = 0.01f;
		}
		else if (Bits[I].Kind == EBit::Flash) { Bits[I].S0 *= 0.42f; Bits[I].Life = 0.12f; Bits[I].Alpha = 0.12f; }      // a spark in the ball, never a white screen
	Ring(Where, bOutside ? float(FVector::Dist(Where, Eye)) / M * 0.7f : 9.f, 0.40f);
	Shook = Now;
	for (int32 I = 0; I < 10; ++I)      // paint and splinters
	{
		FBit& B = Puff(Now, Where, FVector3f(Vel) * 0.95f + Ball() * 1300.f, 40.f, 260.f, 1.6f, Soot * 3.f, 0.5f, -250.f, 1.f);
		B.K = 1.2f;
	}
	if (bOutside) for (int32 I = First; I < Bits.Num(); ++I) Bits[I].Clear = Bits[I].Kind == EBit::Fire ? 0.5f : 0.9f;
}

/** The landmark: thick black smoke over a disabled launcher, thinner from the third minute on. */
void FFortFightFx::Column(FWreck& W, double T)
{
	const float Age = float(T - W.At), Full = 1.f - Smooth(Age, 150.f, 330.f);
	const float Beat = 0.92f + 0.08f * FMath::Sin(float(FMath::Fmod(T * 1.3, 6.2832))) * FMath::Sin(float(FMath::Fmod(T * 0.37 + W.Id, 6.2832)));
	const FLinearColor C = FMath::Lerp(FLinearColor(0.30f, 0.30f, 0.31f), Soot * 1.15f, Full);
	FBit& B = Puff(T, W.Pos + FVector(R(-140.f, 140.f), R(-140.f, 140.f), 200.0), FVector3f(R(-60.f, 60.f), R(-60.f, 60.f), 1250.f), FMath::Lerp(140.f, 330.f, Full), FMath::Lerp(1800.f, 6000.f, Full), 42.f, C, (0.45f + 0.55f * Full) * Beat, 880.f, 0.72f);
	B.Drift = Wind(T) * 0.72f + FVector3f(0, 0, 880.f);      // all rise alike, or it falls into lumps
	B.Dir = B.Drift.GetSafeNormal();
	B.Long = bLow ? 900.f : 700.f;
	B.Cells = 3.f;
	B.Fade = 0.55f;
	B.K = 0.5f;
	B.Pow = 0.85f;
	B.In = 0.3f;
	B.Swing = 0.30f;
	B.Glow = 3.4f * Full;
	B.Cool = 1.2f;
	B.Least = 0.0026f;
}

// ----------------------------------------------------------------- every frame

void FFortFightFx::Read(FScene& S)
{
	const UFortState* St = UFortState::Get(World);
	if (!St) return;
	S.Threats = St->Threats;
	S.Flares = St->Flares;
	S.Sites = St->Sites;
	S.Damage = St->PlayerDamage;
	S.bCannon = St->Arms.bCannonOn;
	if (S.bCannon || S.Damage > 0.f || Hits.Num())
		if (const ACessnaPawn* P = Cast<ACessnaPawn>(UGameplayStatics::GetPlayerPawn(World, 0)))
		{
			const FTransform T = P->GetActorTransform();
			const bool bJet = P->IsJet();
			S.Muzzle = P->IsHeli() ? T.TransformPosition(P->HeliMuzzle()) : T.TransformPosition(FVector(260, 150, 40));
			S.Aim = St->Arms.Aim.IsZero() ? S.Muzzle + (P->IsHeli() ? P->HeliAimDir() : T.GetUnitAxis(EAxis::X)) * 150000.0 : St->Arms.Aim;
			S.Tail = T.TransformPosition(bJet ? FVector(-470, 60, 60) : P->IsHeli() ? FVector(-190, 95, 95) : FVector(215, 45, 5));
			S.TailVel = FFortPilot::Player(P->Model).Vel * 100.0;      // the plane is set to its place every frame, GetVelocity() is always 0
		}
}

/** Everything new since the last frame. */
void FFortFightFx::Step(const FScene& S, float Dt)
{
	// a launcher and the missile that did it are one bang
	for (const FFortSite& Site : Fallen)
	{
		Bangs.RemoveAll([&](const FBang& B) { return FVector::DistSquared(B.Where, Site.Pos) < FMath::Square(45.f * M); });
		Bang(Site.Pos + FVector(0, 0, 150), 34.f, true);
		Sound(int32(EFortSfx::Bang), Site.Pos);
		Wrecks.RemoveAll([&](const FWreck& W) { return W.Id == Site.Id; });
		FWreck& W = Wrecks.AddDefaulted_GetRef();
		W.Id = Site.Id;
		W.Pos = Site.Pos;
		W.At = Now;
		W.bAwake = true;
	}
	Fallen.Reset();
	for (const FBang& B : Bangs)
	{
		const float Rad = FMath::Clamp(B.Radius, 3.f, 40.f);
		FHitResult H;
		const bool bGround = World->LineTraceSingleByObjectType(H, B.Where + FVector(0, 0, 300), B.Where - FVector(0, 0, FMath::Max(Rad * 60.0, 600.0)), FCollisionObjectQueryParams(ECC_WorldStatic)) && H.ImpactPoint.Z > 20.0;
		if (bGround) { Bang(FVector(B.Where.X, B.Where.Y, FMath::Max(B.Where.Z, H.ImpactPoint.Z + 60.0)), Rad, false); Sound(int32(EFortSfx::Bang), B.Where, 0.8f); }
		else if (B.Where.Z < Rad * 60.f) { Water(B.Where, Rad); Sound(int32(EFortSfx::Splash), B.Where); }
		else if (Rad < 9.f) { Pop(B.Where, Rad); Sound(int32(EFortSfx::Pop), B.Where); }
		else { FireBall(B.Where, Rad, false); Sound(int32(EFortSfx::Bang), B.Where, 0.7f); }
	}
	Bangs.Reset();
	for (const TPair<FVector, bool>& H : Hits) { Hit(H.Key, S.TailVel, H.Value); Sound(int32(EFortSfx::Bang), H.Key, 0.8f); }
	Hits.Reset();

	for (const FFortThreat& T : S.Threats)
	{
		FTrack* K = Tracks.Find(T.Id);
		if (!K)
		{
			K = &Tracks.Add(T.Id);
			K->Last = T.Pos;
			K->bPlayer = T.bAtPlayer;
			K->Born = Now;
			Launch(T.Pos, T.Vel.IsNearlyZero() ? FVector::ForwardVector : T.Vel.GetSafeNormal(), T.bAtPlayer);
		}
		K->Seen = Now;
		const double Way = FVector::Dist(K->Last, T.Pos);
		const float Big = T.bAtPlayer ? FFortThreat::Drawn(FVector::Dist(T.Pos, Eye), float(Now - K->Born)) : 1.f;
		if (T.bBurning && Way > 1.0 && Way < 60000.0)
		{
			const FVector Dir = (T.Pos - K->Last) / Way;
			const float Far = FMath::Clamp(float(FVector::Dist(T.Pos, Eye)) / (1500.f * M), 0.f, 1.6f);
			const bool bSmall = !T.bAtPlayer && T.Site == 0;      // rocket of the Apache: many at once, thin trails that are soon gone
			const float Every = (T.bAtPlayer ? 420.f : bSmall ? 900.f : 330.f) * (bLow ? 1.35f : 1.f) * (1.f + 0.7f * Far);
			K->Due += float(Way);
			while (K->Due > Every)
			{
				K->Due -= Every;
				K->Along += Every;
				const double Ago = Dt * K->Due / Way;
				const float Long = Every * 2.3f;
				const FVector At = T.Pos - Dir * (K->Due + (T.bAtPlayer ? 300.0 * Big : 260.0) + Long * 0.8);      // it begins behind the flame
				FBit& B = T.bAtPlayer ? Puff(Now - Ago, At, FVector3f(Dir) * -900.f + Ball() * 160.f, 210.f, 1700.f, 9.6f, White, 0.95f, 40.f, 0.75f + float(FMath::Clamp(T.Pos.Z / 45000.0, 0.0, 1.0)))      // more wind higher up: it bends and drifts
					: Puff(Now - Ago, At, FVector3f(Dir) * -600.f + Ball() * 60.f, bSmall ? 45.f : 80.f, bSmall ? 170.f : 330.f, bSmall ? 1.5f : 4.8f, White, 0.75f, 20.f, 1.f);
				B.Dir = FVector3f(Dir);
				B.Long = Long;
				B.Cells = 3.5f;
				B.Fade = 0.8f;
				B.K = 2.2f;
				B.Pow = 0.55f;
				B.In = 0.02f;
				B.Glow = 2.4f;
				B.Cool = 7.f;
				B.Least = T.bAtPlayer ? 0.0030f : 0.0015f;
				B.Along = K->Along * 0.00011f;
				B.Swing = T.bAtPlayer ? 0.55f : 0.35f;
				B.S1 *= 1.f + 0.25f * Far;
			}
		}
		K->Last = T.Pos;
	}
	for (auto It = Tracks.CreateIterator(); It; ++It) if (Now - It.Value().Seen > 3.0) It.RemoveCurrent();

	for (const FFortFlare& F : S.Flares)
	{
		FTrack& K = FlareTracks.FindOrAdd(F.Id);
		if (K.Seen == 0.0) K.Last = F.Pos;
		const FVector Go = F.Pos - K.Last;
		if (F.Age < 3.5f && FVector::DistSquared(F.Pos, Eye) < FMath::Square(3000.f * M))
			for (K.Due += Dt * (bLow ? 16.f : 26.f); K.Due > 1.f; K.Due -= 1.f)
			{
				const float U = Rnd.FRand();
				FBit& B = Puff(Now - Dt * U, F.Pos - Go * U, FVector3f(F.Vel) * 0.25f + Ball() * 120.f, 32.f, 210.f, 2.3f, White, 0.36f, 60.f, 0.8f);
				B.Glow = 3.f;
				B.Cool = 2.5f;
				if (Rnd.FRand() < 0.6f) continue;
				FBit& P = Add(EBit::Spark, Now - Dt * U, F.Pos - Go * U);
				P.V0 = FVector3f(F.Vel) * 0.5f + Ball() * R(200.f, 1100.f);
				P.Drift = FVector3f(0, 0, -900.f);
				P.S0 = R(3.f, 6.f);
				P.Life = R(0.3f, 0.9f);
			}
		K.Last = F.Pos;
		K.Seen = Now;
	}
	for (auto It = FlareTracks.CreateIterator(); It; ++It) if (Now - It.Value().Seen > 1.0) It.RemoveCurrent();

	// disabled launchers burn
	for (const FFortSite& Site : S.Sites)
	{
		FWreck* W = Wrecks.FindByPredicate([&](const FWreck& X) { return X.Id == Site.Id; });
		if (Site.bAlive && W) Wrecks.RemoveAll([&](const FWreck& X) { return X.Id == Site.Id; });      // set up again
		else if (!Site.bAlive && !W) { FWreck& New = Wrecks.AddDefaulted_GetRef(); New.Id = Site.Id; New.Pos = Site.Pos; New.At = Now - 60.0; }
	}
	for (FWreck& W : Wrecks)
	{
		const float Age = float(Now - W.At);
		if (Age > SmokeFor || FVector::DistSquared(W.Pos, Eye) > FMath::Square(Reach)) { W.bAwake = false; continue; }
		const float Rate = bLow ? 3.6f : 5.f;
		if (!W.bAwake) for (float T = FMath::Min(46.f, Age); T > 0.f; T -= 1.f / Rate) Column(W, Now - T);      // somebody comes near: it has been standing there for a while
		W.bAwake = true;
		for (W.Due += Dt * Rate; W.Due > 1.f; W.Due -= 1.f) Column(W, Now - (W.Due - 1.f) / Rate);
	}

	if (S.bCannon)
	{
		const double Way = FVector::Dist(S.Muzzle, S.Aim);
		for (RoundDue += Dt * 25.f; RoundDue > 1.f; RoundDue -= 1.f)
			if (Tracers.Num() < 60) Tracers.Add({ S.Muzzle, S.Aim + FVector(Ball()) * (Way * 0.004), Now - (RoundDue - 1.f) / 25.0, float(FMath::Clamp(Way / 110000.0, 0.05, 2.5)) });
	}
	else RoundDue = 0.9f;
	Tracers.RemoveAll([this](const FTracer& T) { return Now - T.Born > T.Life; });
	for (const TPair<FVector, bool>& O : Rounds)
	{
		const FVector& At = O.Key;
		const float Dist = float(FVector::Dist(At, Eye));
		if (Dist > 5000.f * M) continue;
		if (At.Z < 60.0 && !O.Value)
		{
			FBit& B = Add(EBit::Water, Now, FVector(At.X, At.Y, 0));
			B.S0 = 75.f;
			B.S1 = R(260.f, 520.f);
			B.Life = R(0.7f, 1.1f);
			B.Alpha = 0.85f;
			B.Least = 0.0016f;
			continue;
		}
		for (int32 I = 0; I < 2; ++I)
		{
			FBit& B = Puff(Now, At, FVector3f(R(-250.f, 250.f), R(-250.f, 250.f), R(300.f, 1100.f)), 40.f, R(170.f, 320.f), 1.9f, O.Value ? FLinearColor(0.40f, 0.36f, 0.32f) : Earth, 0.50f, 60.f, 0.5f);
			B.K = 3.f;
			B.Least = 0.0014f;
			B.Glow = O.Value ? 3.f : 0.f;
			B.Cool = 8.f;
		}
		if (O.Value)
			for (int32 I = 0; I < 5; ++I)
			{
				FBit& B = Add(EBit::Spark, Now, At);
				B.V0 = FVector3f(R(-900.f, 900.f), R(-900.f, 900.f), R(300.f, 1500.f));
				B.Drift = FVector3f(0, 0, -900.f);
				B.S0 = R(4.f, 8.f);
				B.Life = R(0.2f, 0.7f);
			}
	}
	Rounds.Reset();

	if (S.Damage > 0.01f && S.TailVel.SizeSquared() > FMath::Square(1000.0))
	{
		const double Way = Flag.Seen > 0.0 && Now - Flag.Seen < 0.5 ? FVector::Dist(Flag.Last, S.Tail) : 0.0;
		if (Way > 1.0 && Way < 60000.0)
		{
			const FVector Dir = (S.Tail - Flag.Last) / Way;
			const float Every = FMath::Clamp(float(S.TailVel.Size()) * (bLow ? 0.032f : 0.024f), 130.f, bLow ? 480.f : 340.f);      // as dense behind a slow plane
			for (Flag.Due += float(Way); Flag.Due > Every; Flag.Due -= Every)
			{
				FBit& B = Puff(Now - Dt * Flag.Due / Way, S.Tail - Dir * Flag.Due, FVector3f(Dir) * 200.f + Ball() * 90.f, 42.f + 38.f * S.Damage, 260.f + 300.f * S.Damage, 4.2f, FMath::Lerp(FLinearColor(0.20f, 0.19f, 0.19f), Soot * 0.7f, Smooth(S.Damage, 0.1f, 0.6f)), 0.85f + 0.15f * Smooth(S.Damage, 0.f, 0.6f), 40.f, 0.9f);
				B.K = 2.f;
				B.Glow = S.Damage > 0.55f ? 3.4f : 0.f;
				B.Cool = 11.f;
				B.Dir = FVector3f(Dir);
				B.Long = Every * 2.f;
				B.Cells = 4.f;
				B.Clear = 0.4f;      // the camera flies in its wake
				if ((S.Damage > 0.6f || Now - Shook < 1.5) && Rnd.FRand() < 0.5f) { B.Kind = EBit::Fire; B.Heat = 1.f; B.Cool = 0.10f + 0.12f * Rnd.FRand(); B.S0 *= 0.8f; }      // it burns for a moment, after the second hit for longer
			}
		}
		Flag.Last = S.Tail;
		Flag.Seen = Now;
	}
}

void FFortFightFx::Tick(float Dt, const FVector& InEye, const FVector& Base, bool bInLow, TArray<FFortSprite>& Out, TArray<FFortSprite>& Fires, TArray<FLight>& Lights)
{
	Eye = InEye;
	bLow = bInLow;
	FScene S;
	if (bPosed)
	{
		// the whole way to the moment of the picture in one go, then time stands still
		if (PoseIn > 0 && --PoseIn == 0) MakePose();
		if (PoseIn == 0) PoseAt(PoseT, S);
	}
	else
	{
		Now += Dt;
		const UFortState* St = UFortState::Get(World);
		const bool bAny = St && (St->Threats.Num() || St->Flares.Num() || St->PlayerDamage > 0.f || St->Arms.bCannonOn || St->Sites.ContainsByPredicate([](const FFortSite& X) { return !X.bAlive; }));
		if (!bAny && !Busy() && !Bangs.Num() && !Fallen.Num() && !Hits.Num() && !Rounds.Num()) return;
		Read(S);
		Step(S, Dt);
	}
	Draw(S, Base, Out, Fires, Lights);
}

void FFortFightFx::Draw(const FScene& S, const FVector& Base, TArray<FFortSprite>& Out, TArray<FFortSprite>& Fires, TArray<FLight>& Lights)
{
	auto Put = [&](const FVector& At, float Half, float Cell) -> FFortSprite&
	{
		FFortSprite& P = Out.AddDefaulted_GetRef();
		P.Pos = FVector3f(At - Base);
		P.Half = Half;
		P.Cell = P.NextCell = Cell;
		return P;
	};
	auto Shine = [&](const FVector& At, float Half, float Cell, const FLinearColor& C, float Heat, float Shape) -> FFortSprite&      // Shape -1: the atlas, -2: a round spot, -3: glare
	{
		FFortSprite& P = Put(At, Half, Cell);
		P.Tint = FLinearColor(C.R, C.G, C.B, 1.f);
		P.Heat = Heat;
		P.Glow = Shape;
		P.Soft = 30.f;
		return P;
	};

	for (int32 I = Bits.Num() - 1; I >= 0; --I)
	{
		const FBit& B = Bits[I];
		const float T = float(Now - B.Born);
		if (T >= B.Life) { Bits.RemoveAtSwap(I, 1, EAllowShrinking::No); continue; }
		if (T < 0.f) continue;
		const float X = T / B.Life, E = (1.f - FMath::Exp(-B.K * T)) / B.K;
		FVector At = B.P0 + FVector(B.V0 * E + B.Drift * (T - E));
		float Dist = float(FVector::Dist(At, Eye));
		if (Dist > Reach) continue;
		if (B.Kind == EBit::Flash)
		{
			const float F = B.Alpha * FMath::Square(1.f - X), Half = FMath::Max(B.S0 * (0.7f + 0.5f * X), Dist * 0.006f);
			Shine(At, Half, BallCell, FLinearColor(1.f, 0.74f, 0.42f), 1.6f * F, -3.f).Soft = B.S0 * 0.3f;
			Shine(At, Half * 0.50f, BallCell, FLinearColor(1.f, 0.93f, 0.78f), 5.f * F, -2.f).Soft = B.S0 * 0.2f;
			Lights.Add({ At + FVector(0, 0, B.S0 * 0.4f), FLinearColor(1.f, 0.62f, 0.30f), 9000.f * F * FMath::Square(B.S0 / 2500.f), B.S0 * (bLow ? 2.2f : 4.5f) });
			continue;
		}
		if (B.Kind == EBit::Ring)
		{
			const float Half = FMath::Lerp(B.S0, B.S1, 1.f - FMath::Square(1.f - X));
			Shine(At, Half, BallCell, FLinearColor(1.f, 0.80f, 0.55f), 0.42f * FMath::Square(1.f - X), -5.f).Soft = Half * 0.1f;
			continue;
		}
		if (B.Kind == EBit::Spark)
		{
			const float T2 = FMath::Max(T - 0.022f, 0.f), E2 = (1.f - FMath::Exp(-B.K * T2)) / B.K;
			const FVector Way = (At - (B.P0 + FVector(B.V0 * E2 + B.Drift * (T2 - E2)))) * 0.5;
			const float Half = FMath::Max(B.S0, Dist * 0.0009f);
			FFortSprite& P = Shine(At - Way, Half, BallCell, FLinearColor(1.f, FMath::Lerp(0.78f, 0.22f, X), FMath::Lerp(0.42f, 0.03f, X)), 2.6f * (1.f - X * X), -2.f);
			P.Axis = FVector3f(Way) + FVector3f(Way.GetSafeNormal(1e-6, FVector::UpVector)) * Half;
			P.Soft = 4.f;
			continue;
		}
		if (B.Kind == EBit::Water)
		{
			// shoots up, stands for a moment, falls into itself
			const float High = B.S1 * (X < 0.35f ? 1.f - FMath::Square(1.f - X / 0.35f) : 1.f - 0.75f * FMath::Square((X - 0.35f) / 0.65f)) + 20.f, Wide = FMath::Max(B.S0 * (0.75f + 0.8f * X), Dist * B.Least);
			FFortSprite& P = Put(B.P0 + FVector(B.V0 * High) * 0.5 + FVector(0, 0, High * 0.92f), Wide, SprayCell + FMath::Min(X * 1.5f, 1.f));
			P.NextCell = SprayCell + 1.f;
			P.Axis = FVector3f(B.V0.X * High * 0.5f, B.V0.Y * High * 0.5f, High);
			P.Tint = FLinearColor(0.90f, 0.94f, 0.96f, B.Alpha * (1.f - Smooth(X, 0.55f, 1.f)));
			P.Soft = 60.f;
			P.bMirror = B.bMirror;
			continue;
		}
		if (B.Kind == EBit::Foam)
		{
			FFortSprite& P = Put(At, FMath::Lerp(B.S0, B.S1, FMath::Pow(X, 0.45f)), FoamCell);
			P.bFlat = true;
			P.Turn = B.Turn;
			P.Tint = FLinearColor(0.90f, 0.94f, 0.95f, B.Alpha * FMath::Square(1.f - X));
			P.Soft = 1.f;
			P.Glow = 0.25f + B.Seed;
			if (B.S1 < 300.f) continue;
			const FFortSprite Disc = P;
			FFortSprite& Rim = Out.Add_GetRef(Disc);      // and the white ring that runs outwards
			Rim.Half *= 1.35f;
			Rim.Glow = -6.f;
			Rim.Heat = 0.f;
			continue;
		}
		const float Real = B.S0 + (B.S1 - B.S0) * FMath::Pow(X, B.Pow);
		if (B.Swing > 0.f)
		{
			// neighbours swing together: the trail winds as a whole, more and more
			const float A = B.Along > 0.f ? B.Along * 6.2832f : float(FMath::Fmod(B.Born * 0.9, 2.0 * PI)), G = B.Swing * Real * 0.75f * (1.f - FMath::Exp(-0.35f * T));
			At += FVector(FMath::Sin(A + T * 0.25f) + 0.5f * FMath::Sin(A * 2.7f + 1.f), FMath::Cos(A * 1.3f - T * 0.2f) + 0.5f * FMath::Sin(A * 3.1f), 0.8f * FMath::Sin(A * 1.7f + 2.f)) * G;
		}
		const bool bTrail = B.Along > 0.f, bFire = B.Kind == EBit::Fire;
		const float Half = FMath::Max(Real, Dist * B.Least * (bTrail ? 0.55f + 1.3f * X : 1.f));      // a trail widens also when it is far away
		const float Near = Smooth(Dist, Half * 0.8f * B.Clear, (Half * 2.6f + (bTrail ? 3500.f : 400.f)) * B.Clear);      // smoke at the camera must not hide the targets
		FFortSprite& P = Put(At, Half, B.Row + (bFire ? 3.5f : B.Cells) * FMath::Pow(X, 0.8f));
		P.NextCell = FMath::Min(FMath::FloorToFloat(P.Cell) + 1.f, B.Row + 7.f);
		P.Turn = B.Turn + B.Spin * T;
		P.Tint = FLinearColor(B.Tint.R, B.Tint.G, B.Tint.B, B.Alpha * Smooth(T, -0.001f, B.In) * Near * FMath::Pow(1.f - X, bFire ? 0.5f : B.Fade));
		if (!B.Dir.IsZero()) P.Axis = B.Dir * FMath::Max(Half * 1.15f, B.Long);
		P.Glow = FMath::Min(B.Glow * FMath::Exp(-T * B.Cool), 3.4f) + 0.25f + B.Seed + (bFire ? 64.f : 0.f);      // from 64 on: fire inside, P.Heat = how hot (see the material)
		if (bFire) P.Heat = B.Heat * FMath::Max(1.f - T / B.Cool, 0.f);
		P.Soft = FMath::Clamp(Half * B.Soft, 8.f, 400.f);
		P.bMirror = B.bMirror;
	}

	for (const FFortThreat& T : S.Threats)
	{
		const float Dist = float(FVector::Dist(T.Pos, Eye));
		if (!T.bBurning || Dist > Reach) continue;
		const FVector Dir = T.Vel.GetSafeNormal();
		const FTrack* K = Tracks.Find(T.Id);
		const float Z = T.bAtPlayer ? FFortThreat::Drawn(Dist, K ? float(Now - K->Born) : 9.f) : 0.6f, Flick = 0.85f + 0.15f * FMath::Sin(float(FMath::Fmod(Now * 71.0 + T.Id, 6.2832))) * FMath::Sin(float(FMath::Fmod(Now * 43.0, 6.2832)));
		const FVector Tail = T.Pos - Dir * (260.0 * Z);
		const float Long = 330.f * Z * Flick, Wide = 80.f * Z;
		FFortSprite& F = Shine(Tail - Dir * Long, FMath::Max(Wide, Dist * 0.0011f), BallCell, FLinearColor(1.f, 0.50f, 0.14f), 4.f, -2.f);
		F.Axis = FVector3f(-Dir * FMath::Max(Long, Dist * 0.0022f));
		FFortSprite& C = Shine(Tail - Dir * Long * 0.45, FMath::Max(Wide * 0.5f, Dist * 0.0007f), BallCell, FLinearColor(1.f, 0.90f, 0.66f), 7.f, -2.f);
		C.Axis = FVector3f(-Dir * FMath::Max(Long * 0.5f, Dist * 0.0012f));
		Shine(Tail, FMath::Max(420.f * FMath::Min(Z, 2.f), Dist * 0.012f * FMath::Min(Z, 1.5f)), BallCell, FLinearColor(1.f, 0.60f, 0.25f), (1.5f + 1.2f * Smooth(Dist, 30000.f, 120000.f)) * Flick, -3.f).Soft = 100.f;      // a star that is seen coming from afar
		Shine(Tail, Dist * 0.0021f * FMath::Min(Z, 1.5f), BallCell, FLinearColor(1.f, 0.84f, 0.55f), 6.f, -2.f);
	}
	for (const FFortFlare& F : S.Flares)
	{
		const float Dist = float(FVector::Dist(F.Pos, Eye));
		if (Dist > 8000.f * M) continue;
		const float On = Smooth(F.Age, 0.f, 0.08f) * (1.f - Smooth(F.Age, 3.1f, 4.f)) * (0.85f + 0.15f * FMath::Sin(float(FMath::Fmod(Now * 57.0 + F.Id * 2.1, 6.2832))));
		Shine(F.Pos, FMath::Max(300.f, Dist * 0.011f), BallCell, FLinearColor(1.f, 0.52f, 0.16f), 1.9f * On, -3.f).Turn = float(F.Id % 6);
		Shine(F.Pos, FMath::Max(48.f, Dist * 0.0032f), BallCell, FLinearColor(1.f, 0.86f, 0.55f), 11.f * On, -2.f);
		if (Dist < 900.f * M) Shine(F.Pos, FMath::Max(260.f, Dist * 0.016f), LampCell, FLinearColor(1.f, 0.86f, 0.70f), 1.3f * On, -1.f).Turn = float(F.Id % 7);
	}

	for (const FTracer& T : Tracers)
	{
		const double U = (Now - T.Born) / T.Life, Way = FVector::Dist(T.From, T.To);
		const FVector Dir = (T.To - T.From) / FMath::Max(Way, 1.0), At = FMath::Lerp(T.From, T.To, U);
		const float Dist = float(FVector::Dist(At, Eye));
		FFortSprite& P = Shine(At, FMath::Max(5.f, Dist * 0.0017f), BallCell, FLinearColor(1.f, 0.60f, 0.18f), 4.f, -2.f);
		P.Axis = FVector3f(Dir * FMath::Min(500.0, Way * 0.5 * U + 60.0));
		P.Soft = 4.f;
	}
	if (S.bCannon && Tracers.Num())
	{
		const float On = Smooth(FMath::Frac(float(FMath::Fmod(Now * 12.5, 1000.0))), 0.35f, 0.5f);      // the flicker at the wing root
		Shine(S.Muzzle, 40.f, LampCell, FLinearColor(1.f, 0.72f, 0.36f), 0.45f * On, -1.f);
		Shine(S.Muzzle, 14.f, BallCell, FLinearColor(1.f, 0.70f, 0.35f), 0.8f * On, -2.f);
	}

	// flames in the wreck for the first two minutes
	for (const FWreck& W : Wrecks)
	{
		const float Age = float(Now - W.At), On = Smooth(Age, 0.2f, 1.2f) * (1.f - Smooth(Age, 90.f, 140.f)), Dist = float(FVector::Dist(W.Pos, Eye));
		if (On < 0.02f || Dist > 4000.f * M) continue;
		for (int32 I = 0; I < 7; ++I)
		{
			const float Q = FMath::Frac(I * 0.618034f + 0.13f * W.Id), T = float(FMath::Fmod(Now * (14.0 + 8.0 * Q) + Q * 32.0, 32.0)), A = I * 2.39996f, High = (320.f + 330.f * Q * Q) * On;
			FFortSprite& F = Fires.AddDefaulted_GetRef();
			F.Pos = FVector3f(W.Pos - Base) + FVector3f(FMath::Cos(A) * 60.f * I, FMath::Sin(A) * 60.f * I, High + 80.f);
			F.Half = (170.f + 110.f * Q) * On;
			F.Cell = T;
			F.NextCell = float((int32(T) + 1) % 32);
			const FVector3f Lean = Wind(Now) * (0.0006f * High);
			F.Axis = FVector3f(Lean.X, Lean.Y, High);
			F.Heat = 0.85f;
			F.Glow = Q * 7.f + 0.31f;
			F.Soft = 40.f;
			F.bMirror = I % 2 == 1;
		}
		Lights.Add({ W.Pos + FVector(0, 0, 400), FLinearColor(1.f, 0.46f, 0.15f), 900.f * On * (0.85f + 0.15f * FMath::Sin(float(FMath::Fmod(Now * 9.0, 6.2832)))), 3800.f });
	}

	// the pieces: high arcs, two hops, then they lie there for some seconds and sink away
	for (int32 I = Flying.Num() - 1; I >= 0; --I)
	{
		const FPiece& P = Flying[I];
		if (!Holder.IsValid())
		{
			FActorSpawnParameters Sp;
			Sp.ObjectFlags |= RF_Transient;
			AActor* A = World->SpawnActor<AActor>(Sp);
			A->SetRootComponent(NewObject<USceneComponent>(A));
			A->GetRootComponent()->RegisterComponent();
			Holder = A;
			Pieces.Reset();
			for (const TCHAR* Path : PieceMesh)
			{
				UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
				C->SetMobility(EComponentMobility::Movable);
				C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
				C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				C->SetCastShadow(false);
				C->SetVisibility(false);
				C->SetupAttachment(A->GetRootComponent());
				C->RegisterComponent();
				Pieces.Add(C);
			}
		}
		UStaticMeshComponent* C = Pieces.IsValidIndex(P.Comp) ? Pieces[P.Comp].Get() : nullptr;
		const float T = float(Now - P.Born);
		constexpr float G = 1150.f;
		// where it comes down first, with a hop of a third and a ninth of the speed after it
		const float Up = float(P.V0.Z), High = float(P.P0.Z) - P.Floor, T1 = (Up + FMath::Sqrt(Up * Up + 2.f * G * High)) / G, V1 = T1 * G - Up, T2 = 2.f * V1 * 0.33f / G, T3 = 2.f * V1 * 0.11f / G;
		const float End = T1 + T2 + T3 + P.Rest;
		if (!C || T > End) { if (C) C->SetVisibility(false); Flying.RemoveAtSwap(I); continue; }
		const float A1 = FMath::Min(T, T1), A2 = FMath::Clamp(T - T1, 0.f, T2), A3 = FMath::Clamp(T - T1 - T2, 0.f, T3);
		FVector At = P.P0 + FVector(P.V0.X, P.V0.Y, 0) * (A1 + 0.5f * A2 + 0.25f * A3);
		At.Z = T < T1 ? P.P0.Z + Up * T - 0.5f * G * T * T : P.Floor + (T < T1 + T2 ? V1 * 0.33f * A2 - 0.5f * G * A2 * A2 : V1 * 0.11f * A3 - 0.5f * G * A3 * A3) - 90.f * Smooth(T, End - 1.5f, End);
		const float Turned = A1 + 0.5f * A2 + 0.2f * A3;
		C->SetWorldLocationAndRotation(At, (P.R0 + P.Spin * Turned).Quaternion());
		C->SetWorldScale3D(FVector(P.Scale));
		if (!C->IsVisible()) C->SetVisibility(true);
	}
	if (!Flying.Num()) for (const TWeakObjectPtr<UStaticMeshComponent>& C : Pieces) if (C.IsValid() && C->IsVisible()) C->SetVisibility(false);
}

// ----------------------------------------------------------------- pictures

namespace
{
	const FVector Mole(132000.0, 1024000.0, 300.0), West(68000.0, 996000.0, 565.0);

	/** A made-up flight for the pictures: out of the ramp, up in an arc, over to one side. */
	FFortThreat Fly(uint32 Id, const FVector& From, float Yaw, float T, bool bAtPlayer)
	{
		const FRotator Turn(0, Yaw, 0);
		auto At = [&](float X)
		{
			const float V = bAtPlayer ? 15500.f : 30000.f, S = V * (X - 0.45f * (1.f - FMath::Exp(-X / 0.45f))), A = S / 90000.f;
			return From + Turn.RotateVector(FVector(S * 0.86f, 24000.f * FMath::Square(FMath::Sin(A * 0.55f)), 0.52f * S - S * S * 0.0000014f));
		};
		FFortThreat R;
		R.Id = Id;
		R.Pos = At(T);
		R.Vel = (At(T + 0.02f) - At(T)) * 50.0;
		R.bAtPlayer = bAtPlayer;
		return R;
	}
}

/** The scene T seconds after its beginning. */
void FFortFightFx::PoseAt(float T, FScene& S)
{
	const bool bAll = Pose == TEXT("all");
	FFortSite Site;
	Site.Id = 3;
	Site.Pos = Mole;
	const FVector Ramp = Mole + FVector(0, 0, 420);
	if (Pose == TEXT("start")) S.Threats.Add(Fly(1, Ramp, -100.f, T, true));
	if (Pose == TEXT("zwei") || bAll)
	{
		S.Threats.Add(Fly(1, Ramp, -100.f, T, true));
		if (T > 2.f) S.Threats.Add(Fly(2, West + FVector(0, 0, 420), -60.f, T - 2.f, true));
	}
	if (Pose == TEXT("rakete"))
	{
		FFortThreat& X = S.Threats.AddDefaulted_GetRef();
		X.Id = 1;
		X.bAtPlayer = false;
		X.Vel = FVector(30000.0, 900.0, -900.0);
		X.Pos = Eye + FVector(600.0, 500.0, -350.0) + X.Vel * T;
	}

	if (Pose == TEXT("saeule") || bAll)
	{
		Site.Id = bAll ? 1 : 3;
		if (bAll) Site.Pos = FVector(240000.0, 1024000.0, 9250.0);
		Site.bAlive = false;
		S.Sites.Add(Site);
	}
	if (Pose == TEXT("fackeln") || bAll)
		for (int32 I = 0; I < 6; ++I)      // thrown out one after the other, to both sides
		{
			const float A = T - (bAll ? PoseT - 1.8f : 0.f) - 0.18f * I;
			if (A < 0.f || A > 4.f) continue;
			const float E = (1.f - FMath::Exp(-0.8f * A)) / 0.8f, W = I % 2 ? 1.f : -1.f;
			const FVector V(-1500.0, W * (900.0 + 160.0 * I), 350.0), G(900.0, 0, -1700.0);
			FFortFlare F;
			F.Id = I + 1;
			F.Age = A;
			F.Pos = Eye + FRotator(0, 60.f, 0).RotateVector(FVector(8000.0 + 1300.0 * I, 0, 200.0) + V * E + G * (A - E));
			F.Vel = V * FMath::Exp(-0.8f * A) + G * (1.f - FMath::Exp(-0.8f * A));
			S.Flares.Add(F);
		}
	if (Pose == TEXT("kanone"))
	{
		S.bCannon = true;
		S.Muzzle = Eye + FVector(0, 0, -160) + (Mole - Eye).GetSafeNormal2D() * 300.0 + FVector(-(Mole - Eye).GetSafeNormal2D().Y, (Mole - Eye).GetSafeNormal2D().X, 0) * 260.0;
		S.Aim = Mole + FVector(0, 0, 150);
	}
	if (Pose == TEXT("treffer"))
	{
		S.TailVel = FVector(9000, 2600, 200);
		S.Tail = Eye + FVector(6500, -2500, -300) + S.TailVel * (T - PoseT);
		S.Damage = 0.66f;
	}
}

void FFortFightFx::MakePose()
{
	Clear();
	Rnd.Initialize(4711);
	Now = 1000.0;
	bSilent = true;
	const bool bColumn = Pose == TEXT("saeule") || Pose == TEXT("all");
	const float Dt = 1.f / 30.f;
	const int32 N = FMath::Max(FMath::RoundToInt32(PoseT / Dt), 1);
	for (int32 I = 0; I <= N; ++I)
	{
		const float T = PoseT - (N - I) * Dt;
		if (I == 0 && Pose == TEXT("knall")) { FFortSite Site; Site.Id = 3; Site.Pos = Mole; Fallen.Add(Site); }
		if (I == 0 && Pose == TEXT("wasser")) Bangs.Add({ FVector(132000.0, 1010000.0, 0.0), 15.f });
		if (I == 0 && Pose == TEXT("luft")) Bangs.Add({ FVector(132000.0, 1010000.0, 12000.0), 5.f });
		if (Pose == TEXT("kanone") && I % 1 == 0 && T > 0.5f)
		{
			if (I % 3 == 0) Rounds.Add({ Mole + FVector(R(-900.f, 900.f), R(-900.f, 900.f), 60.f), false });
			else if (I % 3 == 1) Rounds.Add({ Mole + FVector(R(-250.f, 250.f), R(-250.f, 250.f), 200.f), true });
			else Rounds.Add({ Mole + FVector(R(-1500.f, 1500.f), -3500.f + R(-900.f, 900.f), -260.f), false });
		}
		FScene S;
		PoseAt(T, S);
		if (Pose == TEXT("treffer") && I == 0) { Hits.Add({ S.Tail, false }); }
		if (bColumn && I == 0 && S.Sites.Num()) { FWreck& W = Wrecks.AddDefaulted_GetRef(); W.Id = S.Sites[0].Id; W.Pos = S.Sites[0].Pos; W.At = Now - 60.0; }
		Step(S, Dt);
		if (I < N) Now += Dt;
	}
	bSilent = false;
}

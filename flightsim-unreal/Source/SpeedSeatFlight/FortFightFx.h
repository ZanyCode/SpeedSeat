#pragma once

#include "CoreMinimal.h"
#include "FortSprites.h"
#include "FortState.h"

/**
 * What one sees of the arcade fight for Isla Tormenta: trails and flames of the rockets, launch clouds, fireballs with flying crates and tyres,
 * the smoke columns that mark a disabled launcher, columns of water, flares, tracers and the smoke flag of a damaged player. Part of UFortEffects: it
 * only fills the lists of sprites that are drawn there in one go. A game: big and easy to read, nothing here is measured from reality.
 *
 * Everything moves by formulas from the moment it was born, so a picture of any moment can be made at once:
 *   FortPose <scene> <seconds> [seed]     start zwei knall wasser luft fackeln kanone treffer saeule all; "FortPose off" goes back to the game
 */
class FFortFightFx
{
public:
	/** Light on the ground round a fire, only seen in the dark. */
	struct FLight { FVector Pos; FLinearColor Color; float Candela, Radius; };

	/** What is going on at the moment: from UFortState and the player's aircraft, or made up by a pose. */
	struct FScene
	{
		TArray<FFortThreat> Threats;
		TArray<FFortFlare> Flares;
		TArray<FFortSite> Sites;
		bool bCannon = false;
		FVector Muzzle = FVector::ZeroVector, Aim = FVector::ZeroVector;
		FVector Tail = FVector::ZeroVector, TailVel = FVector::ZeroVector;      // of the player's aircraft
		float Damage = 0.f;
	};

	explicit FFortFightFx(UWorld& InWorld);
	~FFortFightFx();

	/** Dt = 0 while the game is paused. Base = where the sprites' component is. */
	void Tick(float Dt, const FVector& Eye, const FVector& Base, bool bLow, TArray<FFortSprite>& Out, TArray<FFortSprite>& Fires, TArray<FLight>& Lights);
	void Clear();
	/** False = nothing to do at all this frame. */
	bool Busy() const { return Bits.Num() > 0 || Tracers.Num() > 0 || Wrecks.Num() > 0 || bPosed; }

private:
	enum class EBit : uint8 { Smoke, Fire, Spark, Water, Foam, Flash, Ring };
	struct FBit
	{
		FVector P0 = FVector::ZeroVector;
		FVector3f V0 = FVector3f::ZeroVector, Drift = FVector3f::ZeroVector;
		double Born = 0.0;
		float Life = 1.f, K = 1.5f, S0 = 10.f, S1 = 100.f, Pow = 0.6f, In = 0.05f, Turn = 0.f, Spin = 0.f, Alpha = 1.f, Row = 0.f, Seed = 0.f, Heat = 0.f, Cool = 1.f, Glow = 0.f, Least = 0.f, Swing = 0.f, Along = 0.f, Soft = 0.8f, Fade = 1.25f, Clear = 1.f, Cells = 6.99f, Long = 0.f;
		FVector3f Dir = FVector3f::ZeroVector;     // not zero: stretched along it, at least Long to both sides (cm), so that a trail has no gaps
		FLinearColor Tint = FLinearColor::White;
		EBit Kind = EBit::Smoke;
		bool bMirror = false;
	};
	struct FTrack { FVector Last = FVector::ZeroVector; double Seen = 0.0, Born = 0.0; float Due = 0.f, Along = 0.f; bool bPlayer = false; };
	struct FWreck { int32 Id = 0; FVector Pos = FVector::ZeroVector; double At = 0.0; float Due = 0.f; bool bAwake = false; };
	struct FTracer { FVector From, To; double Born; float Life; };
	struct FPiece { int32 Comp = 0; FVector P0, V0; FRotator R0, Spin; double Born; float Floor, Rest, Scale; };
	struct FBang { FVector Where; float Radius; };

	UWorld* World;
	TWeakObjectPtr<AActor> Holder;
	TArray<TWeakObjectPtr<class UStaticMeshComponent>> Pieces;
	TArray<FPiece> Flying;
	TArray<FBit> Bits;
	TMap<uint32, FTrack> Tracks, FlareTracks;
	FTrack Flag;
	double Shook = -9.0;                       // the last hit
	TArray<FWreck> Wrecks;
	TArray<FTracer> Tracers;
	TArray<FBang> Bangs;                       // arrived since the last frame
	TArray<TPair<FVector, bool>> Rounds;
	TArray<FFortSite> Fallen;
	TArray<TPair<FVector, bool>> Hits;
	double Now = 0.0;
	float RoundDue = 0.f, SkipRound = 0.f;
	FVector Eye = FVector::ZeroVector;
	bool bLow = false, bSilent = false;
	FRandomStream Rnd{ 4711 };
	FDelegateHandle OnBlast, OnSite, OnRound, OnHit;

	// poses for pictures
	bool bPosed = false;
	int32 PoseIn = 0;
	FString Pose;
	float PoseT = 0.f;
	class IConsoleObject* Command = nullptr;

	float R(float A, float B) { return Rnd.FRandRange(A, B); }
	FVector3f Ball() { return FVector3f(Rnd.VRand()); }
	FVector3f Wind(double T) const;
	FBit& Add(EBit Kind, double Born, const FVector& At);
	FBit& Puff(double Born, const FVector& At, const FVector3f& Vel, float S0, float S1, float Life, const FLinearColor& Tint, float Alpha, float Rise, float WindShare);
	void Read(FScene& S);
	void Step(const FScene& S, float Dt);
	void MakePose();
	void PoseAt(float T, FScene& S);
	void Launch(const FVector& At, const FVector& Dir, bool bPlayer);
	void Bang(const FVector& At, float RadiusM, bool bSite);
	void Water(const FVector& At, float RadiusM);
	void Pop(const FVector& At, float RadiusM);
	void FireBall(const FVector& At, float RadiusM, bool bUp, const FVector3f& With = FVector3f::ZeroVector);
	void Throw(const FVector& At, float RadiusM, int32 Num);
	void Hit(const FVector& At, const FVector& Vel, bool bDown);
	void Ring(const FVector& At, float Rad, float Life);
	void Column(FWreck& W, double T);
	void Draw(const FScene& S, const FVector& Base, TArray<FFortSprite>& Out, TArray<FFortSprite>& Fires, TArray<FLight>& Lights);
	void Sound(int32 What, const FVector& Where, float Gain = 1.f);
};

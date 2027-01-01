#pragma once

#include "CoreMinimal.h"
#include "FootRules.h"
#include "FortSprites.h"
#include "Subsystems/WorldSubsystem.h"
#include "FootFight.generated.h"

class ACessnaPawn;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;

/**
 * Puts the arcade fight on foot (FFootRules, Tools/dev/FOOT.md) into the world: reads the player, answers the rules' questions about ground
 * and cover, draws the soldiers, their weapons and what the player holds, and tells UFootState what happened. Sprites: FootFx.cpp, displays: FootHud.cpp.
 *
 *   -footfight       starts at once on foot on the island beside the runway (pictures, tests); -footpilot plays by itself
 *   -footpics=<dir>  a picture every -footevery=<s>, for -footfor=<s>
 */
UCLASS()
class SPEEDSEATFLIGHT_API UFootFight : public UTickableWorldSubsystem
{
	GENERATED_BODY()
	friend class FPlayBot;
public:
	static UFootFight* Get(const UObject* WorldContext);

	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Deinitialize() override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UFootFight, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

	// ---- for the pawn
	/** Turns the mouse's movement into that of the view: slower over an enemy and through the sights; adds the kick of the weapon. */
	void Look(float& Mx, float& My);
	float Fov(float Normal) const;
	/** Movement of the view that is only shown, not aimed with. */
	FRotator Shake() const;
	bool IsOn() const { return Rules.Phase == EFootPhase::Fight || Rules.Phase == EFootPhase::Down; }

	// ---- for the sprites (UFortEffects), after the camera has moved
	void Sprites(float Dt, const FVector& Eye, const FVector& Base, TArray<FFortSprite>& Out);

	// ---- for the displays
	struct FPop { FVector At; int32 Points = 0; float Age = 0.f; bool bHead = false, bOut = false; };
	struct FMark { float Age = 9.f; bool bHead = false, bOut = false; } Mark;
	struct FSting { FVector From; float Age = 0.f; };
	TArray<FPop> Pops;
	TArray<FSting> Stings;
	FString Banner, Under;
	float BannerAge = 99.f, BannerFor = 2.5f, DownFor = 0.f, OutAge = 9.f, ComboAge = 9.f, OnFor = 0.f;
	/** The player is knocked out and has not woken up yet. */
	bool IsDown() const { return Rules.Phase == EFootPhase::Down; }
	const FFootRules& Game() const { return Rules; }
	int32 Wakes = 0;                         // how often the player has woken up beside the aircraft

private:
	/** A figure on the island. */
	struct FShown
	{
		int32 Figure = -1, Instance = -1;
		FTransform Last;
		const TCHAR* Clip = nullptr;
		float Speed = -1.f, Z = 0.f, Jerk = 0.f, DoFor = 0.f;
		bool bHelmet = true, bSeen = false, bRest = false;
	};
	/** A small thing that moves by a formula from the moment it was born. */
	struct FBit
	{
		enum EKind : uint8 { Spark, Dust, Flash, Ring } Kind = Spark;
		FVector P;
		FVector3f V = FVector3f::ZeroVector;
		float Age = 0.f, Life = 0.3f, S0 = 2.f, S1 = 2.f, Fall = 0.f, Brake = 2.f, Bright = 1.f, Turn = 0.f;
		FLinearColor C = FLinearColor::White;
	};
	struct FHelmet { FVector P, V; FRotator R, Spin; float Age = 0.f, Floor = 0.f; int32 Clanks = 0; };

	FFootRules Rules;
	TSharedPtr<struct FFlGround> Ground;
	TMap<int32, FShown> Shown;
	TArray<TArray<int32>> Spare;              // hidden instances of each figure
	TArray<FBit> Bits;
	TArray<FHelmet> Helmets;
	FRandomStream Rnd{ 815 };
	FVector LastFeet = FVector::ZeroVector, Vel = FVector::ZeroVector, WakeNed = FVector::ZeroVector;
	float WakeHeading = 0.f, KickPitch = 0.f, KickYaw = 0.f, KickBack = 0.f, ShakeAge = 9.f, ShakeSize = 0.f, Sway = 0.f, SwayY = 0.f, BobAt = 0.f, Drop = 0.f, ThrowAge = 9.f, Runs = 0.f;
	bool bReady = false, bSlow = false, bHaveFeet = false, bPilot = false, bAtOnce = false, bLand = false;
	float PilotStuck = 0.f;
	double FrameMs = 0.0, GpuMs = 0.0;
	mutable uint64 WayFrame = 0;             // one search for a way in a frame
	/** The weapon is this much nearer and smaller than it looks: the same picture, but it does not reach into walls. */
	static constexpr float HandSize = 0.55f;
	float PilotEnd = 0.f, PilotTime = 0.f, LogIn = 0.f, PicTime = 0.f, PicEvery = 2.f, PicFor = 60.f;
	int32 PicN = 0;
	FString PicDir;
	double Cost = 0.0, CostMost = 0.0;
	int32 CostN = 0;
	FDelegateHandle AfterTick;

	UPROPERTY() TObjectPtr<AActor> Holder;
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Figures;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Hands;      // rifle, blunderbuss, coconut
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Guns;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Loose;     // helmets in the air
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Nuts;

	void Prepare();
	void Connect();
	bool Trace(const FVector& A, const FVector& B, FVector& At, FVector& Normal, FName& What) const;
	bool Stand(FVector& P) const;
	bool Way(const FVector& A, const FVector& B, TArray<FVector>& Out) const;
	bool Wanted(const ACessnaPawn& P) const;
	FFootInput Read(ACessnaPawn& P, float Dt);
	void Pilot(ACessnaPawn& P, float Dt, FFootInput& In);
	void Tell(ACessnaPawn& P);
	void HitFx(const FFootHit& H);
	void Burst(const FVector& At, const FVector3f& Dir, int32 Sparks, int32 Dust, float Speed, const FLinearColor& Hot, const FLinearColor& Cloud, float Size);
	void ShowPeople(float Dt);
	void ShowHands(float Dt);
	void Pictures(float Dt);
	void Say(const TCHAR* Title, const TCHAR* Sub, float Seconds);
	void Sound(const TCHAR* Name, const FVector* Where = nullptr, float Gain = 1.f, float Pitch = 1.f);
	FBit& Bit(FBit::EKind K, const FVector& At, const FVector3f& V, float Life);
	void Free(FShown& S);
};

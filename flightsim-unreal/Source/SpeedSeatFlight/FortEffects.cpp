#include "FortEffects.h"
#include "FootFight.h"
#include "FortFightFx.h"
#include "FlightAudio.h"
#include "FortWake.h"
#include "FlightDayNight.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/Engine.h"
#include "Engine/Level.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMeshActor.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
	const TCHAR* KindNames[] = { TEXT("chimney"), TEXT("kitchen"), TEXT("barbecue"), TEXT("steam"), TEXT("diesel"), TEXT("weld"), TEXT("lamp"), TEXT("flood"), TEXT("red"), TEXT("window"), TEXT("gate") };
	static_assert(UE_ARRAY_COUNT(KindNames) == int32(EFortSource::Num));
	constexpr int32 MaxPuffs = 2600;
	constexpr float M = 100.f;
	constexpr float SmokeReach = 3000.f * M, LampReach = 6500.f * M, NearReach = 1500.f * M;
	// cells of the atlas (Tools/make_fort_fx.py)
	constexpr float PuffA = 0, PuffB = 8, FireCell = 16, SprayCell = 24, SparkCell = 27, BallCell = 28, BeamCell = 29, PoolCell = 30, LampCell = 31;

	constexpr float WakeAge = 40.f;            // s until the last lace of a slow boat has dissolved; faster ones churn it up and lose it sooner (see the material)

	enum class EPuff : uint8 { Smoke, Spray, Spark };

	/** Moves by a formula, not by steps: a column of smoke can be there at once when somebody comes near, and pictures are always the same. */
	struct FPuff
	{
		FVector P0 = FVector::ZeroVector;
		FVector3f V0 = FVector3f::ZeroVector, Drift = FVector3f::ZeroVector;      // cm/s at the start, and once the air has taken it along
		double Born = 0.0;
		float Life = 0.f, K = 1.5f;             // s; how fast the air stops it, 1/s
		float S0 = 10.f, S1 = 100.f, Pow = 0.7f, In = 0.1f;      // half sizes, cm
		float Turn = 0.f, Spin = 0.f, Alpha = 1.f, Glow = 0.f, Row = 0.f, Heat = 0.f, Floor = -1e6f, Thick = 0.8f;      // Floor: sparks bounce off it; Thick: how softly it lies on what it touches, share of its size
		FLinearColor Tint = FLinearColor::White;
		EPuff Kind = EPuff::Smoke;
		bool bMirror = false;
		float Seed = 0.f, Twist = 0.f;          // which part of the noise it shows; how far the stem winds, share of its size

		FVector At(float T) const
		{
			const float E = (1.f - FMath::Exp(-K * T)) / K;
			FVector Out = P0 + FVector(V0 * E + Drift * (T - E));
			if (Out.Z < Floor) { const double Deep = Floor - Out.Z; Out.Z = Floor + 16.0 * FMath::Abs(FMath::Sin(FMath::Sqrt(Deep) * 0.42)) * FMath::Exp(-Deep / 130.0); }      // a few hops, each lower
			return Out;
		}
	};

	struct FSource
	{
		int32 Id = 0;
		EFortSource Kind = EFortSource::Chimney;
		FVector Pos = FVector::ZeroVector, Dir = FVector(0, 0, -1);
		float Size = 1.f, Phase = 0.f, Due = 0.f, Due2 = 0.f;
		bool bAwake = false, bTraced = false;
		FVector Hit = FVector::ZeroVector, HitNormal = FVector::UpVector;      // where a lamp shines to
		float Bright = 0.f;                     // welding and flames at the moment
		TWeakObjectPtr<const AActor> Owner;     // moves with it
		double MirrorAt = 0.0;                  // reflection on the water: when to look again, and how much of it is seen
		float Mirror = 0.f, MirrorTo = 0.f;
		double Welded = -1e9;                   // when somebody last welded there
	};

	struct FMover { FVector Last = FVector::ZeroVector; double Seen = 0.0; float Due = 0.f, Due2 = 0.f; };
	struct FHead { FVector Pos = FVector::ZeroVector, Dir = FVector::ZeroVector; double Seen = 0.0; float Half = 86.f; };      // headlights of a lorry
	struct FTrail
	{
		struct FPoint { FVector2D Pos, Dir; double Time, Along; float Fast; };
		TArray<FPoint> Points;          // the newest last; the very last one is the bow itself
		double Seen = 0.0, Along = 0.0;
		float Beam = 4.f, Length = 15.f;
	};
	constexpr float ConeIn = 1.f, ConeOut = 58.f, HeadOut = 40.f;      // degrees: floodlights, headlights
	struct FGleam { FVector Pos; FLinearColor Color; float Candela, Radius; FVector Dir = FVector::ZeroVector; bool bShadow = false; float Near = 20.f, Out = ConeOut; bool bMap = false; };      // Dir: a cone; bMap: its light on the surroundings is in the map of the lamps

	/** Where a tagged actor points; a floodlight that is only turned, not tilted, shines 16 degrees down like the lamps on the masts. */
	FVector Aim(EFortSource Kind, const AActor* A)
	{
		const FVector F = A->GetActorForwardVector();
		if (Kind == EFortSource::Lamp) return FVector(0, 0, -1);
		return Kind == EFortSource::Flood && F.Z > -0.15 ? FVector(F.X * 0.96, F.Y * 0.96, -0.28) : F;
	}

	float Ramp(float X, float A, float B) { return FMath::SmoothStep(A, B, X); }

	/**
	 * The map of the lamps: every fixed lamp of the base lights the same places all night, so their light is added up once, one value per metre, and M_FortLampMap
	 * reads it for all of them together. A box per lamp cost up to 3.4 ms on Niedrig, because 20 and more boxes lay over the whole picture.
	 * Values: where the light comes from times its strength one metre over the ground (lux), and the height of the ground (metres from MapMid).
	 */
	const FVector MapMid(97500.0, 1120000.0, 2000.0);
	constexpr int32 MapX = 760, MapY = 1340;      // metres = texels

	bool InMap(const FVector& P) { return FMath::Abs(P.X - MapMid.X) < (MapX / 2 - 12) * 100.0 && FMath::Abs(P.Y - MapMid.Y) < (MapY / 2 - 12) * 100.0 && P.Z < 6000.0; }

	const FLinearColor ColdLamp(0.74f, 0.88f, 1.f), WarmLamp(1.f, 0.60f, 0.25f);      // white floodlights against the amber of the street lamps, windows and doors

	/** The lights of one lamp at full strength */
	void LampGleams(EFortSource Kind, const FVector& Pos, const FVector& Dir, float Size, float Bright, TArray<FGleam>& Out)
	{
		const FLinearColor C = Kind == EFortSource::Flood ? ColdLamp : WarmLamp;
		if (Kind == EFortSource::Flood)
		{
			const bool bApron = Pos.X < 81000.0 && Pos.Y > 1000000.0;      // the masts of the apron stand 190 m apart: their light has to meet
			Out.Add({ Pos + Dir * 60.0, C, (bApron ? 26.f : 20.f) * Size * Bright, bApron ? 13500.f : 6200.f, Dir, true, -1.f });
			Out.Add({ Pos + FVector(0, 0, 150), C, (bApron ? 9.f : 5.f) * Size * Bright, bApron ? 13500.f : 7500.f, FVector::ZeroVector, false, -1.f });      // the other heads of the mast: weak and wide, so that the yard between two masts is not black
		}
		else if (Kind == EFortSource::Window) Out.Add({ Pos, C, 30.f * Size * Bright, 1000.f, FVector::ZeroVector, false, 120.f });
		else if (Kind == EFortSource::Gate) Out.Add({ Pos, FLinearColor(1.f, 0.88f, 0.68f), 1100.f * Size * Bright, 4200.f, Dir, false, 450.f, 84.f });
		else Out.Add({ Pos - FVector(0, 0, 20), C, 55.f * Size * Bright, 900.f + 500.f * Size, FVector::ZeroVector, false, 60.f });
	}

	UTexture2D* MakeLampMap(UWorld* World, const TArray<FSource>& Sources, bool bFloods, UTexture2D*& Cold)
	{
		TArray<float> White;                    // how much of the light comes from the floodlights
		White.SetNumZeroed(MapX * MapY);
		TArray<FVector4f> Sum;
		TArray<float> Weight;
		Sum.SetNumZeroed(MapX * MapY);
		Weight.SetNumZeroed(MapX * MapY);
		TArray<FGleam> Lights;
		for (const FSource& S : Sources)
		{
			if ((S.Kind != EFortSource::Flood && S.Kind != EFortSource::Lamp && S.Kind != EFortSource::Window && S.Kind != EFortSource::Gate) || !InMap(S.Pos)) continue;
			FHitResult H;
			const FVector From = S.Pos + (S.Kind == EFortSource::Flood ? S.Dir.GetSafeNormal2D() * 400.0 : FVector::ZeroVector);      // beside the mast, or its own platform counts as the ground
			const bool bGround = World->LineTraceSingleByObjectType(H, From - FVector(0, 0, 25), From - FVector(0, 0, 4000), FCollisionObjectQueryParams(ECC_WorldStatic));
			const float Ground = float((bGround ? H.ImpactPoint.Z : S.Pos.Z - 300.0) - MapMid.Z) * 0.01f;
			Lights.Reset();
			LampGleams(S.Kind, S.Pos, S.Dir, S.Size, S.Kind != EFortSource::Flood ? 1.f : S.Pos.X < 81000.0 ? 1.1f : 0.4f, Lights);      // no shadows in the map: at full strength the masts drown the pools of the small lamps
			for (const FGleam& G : Lights)
			{
				if (G.bShadow && !bFloods) continue;      // from Mittel upwards the cones of the masts are lights of their own
				const FVector3f L((G.Pos - MapMid) * 0.01);
				const float Reach = G.Radius * 0.01f, Up = L.Z - Ground - 1.f;
				const float CosOut = FMath::Cos(FMath::DegreesToRadians(G.Out)), CosIn = FMath::Cos(FMath::DegreesToRadians(ConeIn));
				for (int32 J = FMath::Max(1, FMath::FloorToInt32(L.Y + MapY / 2 - Reach)); J < FMath::Min(MapY - 1, FMath::CeilToInt32(L.Y + MapY / 2 + Reach)); ++J)
					for (int32 I = FMath::Max(1, FMath::FloorToInt32(L.X + MapX / 2 - Reach)); I < FMath::Min(MapX - 1, FMath::CeilToInt32(L.X + MapX / 2 + Reach)); ++I)
					{
						const FVector3f To(L.X - (I + 0.5f - MapX / 2), L.Y - (J + 0.5f - MapY / 2), Up);
						const float D2 = To.SizeSquared(), Q = D2 / (Reach * Reach);
						if (Q >= 1.f) continue;
						const FVector3f Way = To / FMath::Sqrt(FMath::Max(D2, 0.01f));
						const float W = G.Near < 0.f ? 1.f - Q : 1.f - Q * Q;
						float E = G.Candela * W * W / (G.Near < 0.f ? 1.f : D2 + G.Near * G.Near * 1e-4f);
						E *= Ramp(float(FMath::Min(FMath::Min(I, MapX - 1 - I), FMath::Min(J, MapY - 1 - J))), 1.f, 40.f);      // no straight line where the map ends
						if (!G.Dir.IsZero()) E *= FMath::Square(FMath::Clamp((FVector3f::DotProduct(FVector3f(G.Dir), -Way) - CosOut) / (CosIn - CosOut), 0.f, 1.f));
						FVector4f& T = Sum[J * MapX + I];
						T.X += Way.X * E;
						T.Y += Way.Y * E;
						T.Z += Way.Z * E;
						T.W += Ground * (E + 1e-4f);
						Weight[J * MapX + I] += E + 1e-4f;
						if (S.Kind == EFortSource::Flood) White[J * MapX + I] += E;
					}
			}
		}
		UTexture2D* Tex = UTexture2D::CreateTransient(MapX, MapY, PF_FloatRGBA);
		if (!Tex) return nullptr;
		Tex->SRGB = false;
		Tex->Filter = TF_Bilinear;
		Tex->AddressX = Tex->AddressY = TA_Clamp;
		Tex->NeverStream = true;
		FTexture2DMipMap& Mip = Tex->GetPlatformData()->Mips[0];
		FFloat16Color* Data = static_cast<FFloat16Color*>(Mip.BulkData.Lock(LOCK_READ_WRITE));
		for (int32 I = 0; I < Sum.Num(); ++I) Data[I] = FFloat16Color(FLinearColor(Sum[I].X, Sum[I].Y, Sum[I].Z, Weight[I] > 0.f ? Sum[I].W / Weight[I] : 0.f));
		Mip.BulkData.Unlock();
		Tex->UpdateResource();
		Cold = UTexture2D::CreateTransient(MapX, MapY, PF_G8);
		if (!Cold) return nullptr;
		Cold->SRGB = false;
		Cold->Filter = TF_Bilinear;
		Cold->AddressX = Cold->AddressY = TA_Clamp;
		Cold->NeverStream = true;
		FTexture2DMipMap& One = Cold->GetPlatformData()->Mips[0];
		uint8* Share = static_cast<uint8*>(One.BulkData.Lock(LOCK_READ_WRITE));
		for (int32 I = 0; I < Sum.Num(); ++I) Share[I] = uint8(FMath::Clamp(255.f * White[I] / FMath::Max(Weight[I], 1e-3f), 0.f, 255.f));
		One.BulkData.Unlock();
		Cold->UpdateResource();
		return Tex;
	}
}

struct FFortFx
{
	TArray<FPuff> Puffs;
	int32 Next = 0;
	TArray<FSource> Sources;
	TMap<uint32, FMover> Movers;
	TMap<uint32, FTrail> Trails;
	TMap<uint32, FHead> Heads;
	bool bWake = false, bGlow = false, bFire = false, bMapShown = false;
	int32 MapKey = -1;
	TWeakObjectPtr<AActor> TestBoat, TestLorry;
	TUniquePtr<FFortFightFx> Fight;
	float Waiting = -1.f;                       // s of this frame that still have to be shown
	FDelegateHandle AfterTick;
	int32 LastId = 0;
	double Now = 0.0;
	FVector Eye = FVector::ZeroVector;
	FRandomStream Rnd{ 7411 };
	bool bShown = false, bTest = false;
	FDelegateHandle LevelAdded, LevelRemoved;

	float R(float A, float B) { return Rnd.FRandRange(A, B); }

	/** The wind near the ground: comes in slow gusts, the same for all smoke at one moment. m/s to cm/s */
	static FVector3f Wind(double T)
	{
		const float A = 0.28f * FMath::Sin(float(FMath::Fmod(T * 0.21, 2.0 * PI))) + 0.17f * FMath::Sin(float(FMath::Fmod(T * 0.53, 2.0 * PI)) + 1.3f);
		const float V = 230.f * (1.f + 0.35f * FMath::Sin(float(FMath::Fmod(T * 0.37, 2.0 * PI)) + 0.6f));
		const float Dir = 2.84f + A;                 // as the clouds move (build_level.py: CLOUDS)
		return FVector3f(FMath::Cos(Dir) * V, FMath::Sin(Dir) * V, 0.f);
	}

	FPuff& Add(double Born)
	{
		if (Puffs.Num() < MaxPuffs) { Next = 0; FPuff& P = Puffs.AddDefaulted_GetRef(); P.Born = Born; return P; }
		FPuff& P = Puffs[Next];
		Next = (Next + 1) % MaxPuffs;
		P = FPuff();
		P.Born = Born;
		return P;
	}

	FPuff& Smoke(double Born, const FVector& At, const FVector3f& Vel, float Rise, float WindShare, float S0, float S1, float Life, const FLinearColor& Tint, float Alpha)
	{
		FPuff& P = Add(Born);
		P.P0 = At;
		P.V0 = Vel;
		P.Drift = Wind(Born) * (WindShare * R(0.85f, 1.15f)) + FVector3f(R(-14.f, 14.f), R(-14.f, 14.f), Rise * R(0.85f, 1.15f));
		P.S0 = S0 * R(0.85f, 1.15f);
		P.S1 = S1 * R(0.75f, 1.25f);
		P.Life = Life * R(0.8f, 1.2f);
		P.Turn = R(0.f, 6.28f);
		P.Spin = R(-0.18f, 0.18f);
		P.Row = Rnd.FRand() < 0.5f ? PuffA : PuffB;
		P.bMirror = Rnd.FRand() < 0.5f;
		const float Shade = R(0.9f, 1.08f);
		P.Tint = FLinearColor(Tint.R * Shade, Tint.G * Shade, Tint.B * Shade);
		P.Seed = 4.f * Rnd.RandRange(0, 14);
		P.Alpha = Alpha * R(0.75f, 1.15f);
		return P;
	}

	FPuff& Spark(double Born, const FVector& At, const FVector3f& Vel, float Life, float Heat, float Fall = -610.f)
	{
		FPuff& P = Add(Born);
		P.Kind = EPuff::Spark;
		P.P0 = At;
		P.V0 = Vel;
		P.K = 1.6f;
		P.Drift = FVector3f(0, 0, Fall);
		P.S0 = P.S1 = 0.45f;
		P.Thick = 0.35f + 1.5f * FMath::Square(Rnd.FRand());      // length of its streak
		P.Life = Life;
		P.Heat = Heat;
		return P;
	}

	/** Smoke of a fire: a narrow stem that winds, bends with the wind and gets thin as it widens. */
	FPuff& Stem(double Born, const FVector& At, float Up, float Rise, float S0, float S1, float Life, const FLinearColor& Tint, float Alpha)
	{
		FPuff& P = Smoke(Born, At, FVector3f(R(-12.f, 12.f), R(-12.f, 12.f), Up * R(0.9f, 1.1f)), Rise, 0.80f, S0, S1, Life, Tint, Alpha);
		P.K = 0.6f;
		P.Pow = 0.95f;
		P.In = 0.35f;
		P.Twist = 0.55f;
		// thicker and thinner stretches travel up with it, no even stream
		const float Beat = 0.55f + 0.30f * FMath::Sin(float(FMath::Fmod(Born * 3.1, 2.0 * PI))) + 0.30f * FMath::Sin(float(FMath::Fmod(Born * 1.27, 2.0 * PI)) + 2.f);
		P.Alpha *= FMath::Lerp(0.45f, 1.25f, FMath::Clamp(Beat, 0.f, 1.f));
		return P;
	}

	/** What a source sends out at one moment. */
	void Emit(FSource& S, double T)
	{
		const float Z = S.Size;
		const FVector3f Up(0, 0, 1);
		switch (S.Kind)
		{
		case EFortSource::Chimney:
			Stem(T, S.Pos, 230.f, 150.f, 30.f * Z, 270.f * Z, 10.f, FLinearColor(0.42f, 0.43f, 0.45f), 0.40f);
			break;
		case EFortSource::Kitchen:
			Stem(T, S.Pos, 250.f, 150.f, 28.f * Z, 210.f * Z, 8.5f, FLinearColor(0.52f, 0.53f, 0.55f), 0.40f);
			break;
		case EFortSource::Barbecue:
		{
			FPuff& P = Stem(T, S.Pos + FVector(R(-14.f, 14.f) * Z, R(-14.f, 14.f) * Z, R(70.f, 125.f) * Z), 210.f, 130.f, 27.f * Z, 165.f * Z, 7.5f, FLinearColor(0.50f, 0.52f, 0.56f), FMath::Lerp(0.24f, 0.17f, UFortEffects::FireLevel));
			P.Glow = 1.0f;
			P.In = 0.6f;
			break;
		}
		case EFortSource::Steam:
		{
			FPuff& P = Smoke(T, S.Pos, FVector3f(S.Dir) * R(520.f, 760.f) + FVector3f(R(-60.f, 60.f), R(-60.f, 60.f), R(-60.f, 60.f)), 80.f, 0.8f, 5.f * Z, 85.f * Z, 2.1f, FLinearColor(0.80f, 0.81f, 0.83f), 0.17f);
			P.K = 3.2f;
			P.In = 0.05f;
			break;
		}
		case EFortSource::Diesel:
			Stem(T, S.Pos, 330.f, 110.f, 11.f * Z, 95.f * Z, 3.2f, FLinearColor(0.17f, 0.165f, 0.16f), 0.26f).In = 0.08f;
			break;
		case EFortSource::Weld:
			if (S.Bright > 0.f) Smoke(T, S.Pos + FVector(0, 0, 8), Up * R(50.f, 90.f), 50.f, 0.28f, 8.f, 95.f, 5.5f, FLinearColor(0.60f, 0.61f, 0.62f), 0.075f).Glow = 0.f;
			break;
		default: break;
		}
	}

	static float Rate(EFortSource K)      // puffs a second
	{
		switch (K)
		{
		case EFortSource::Chimney: return 9.f;
		case EFortSource::Kitchen: return 12.f;
		case EFortSource::Barbecue: return 12.f;
		case EFortSource::Steam: return 30.f;
		case EFortSource::Diesel: return 18.f;
		case EFortSource::Weld: return 7.f;
		default: return 0.f;
		}
	}

	static float LongestLife(EFortSource K) { return K == EFortSource::Chimney ? 11.f : K == EFortSource::Barbecue || K == EFortSource::Kitchen ? 9.5f : 4.f; }

	/** Welder at work: a few seconds of arc, then he looks at it. */
	float Arc(const FSource& S) const
	{
		if (!bTest && Now - S.Welded > 0.5) return 0.f;
		const double T = Now + S.Phase * 31.0;
		const int32 Slot = int32(T / 1.7);
		const uint32 H = FCrc::MemCrc32(&Slot, 4, uint32(S.Id) * 77u);
		if (H % 10 < 4 && !bTest) return 0.f;
		return FMath::Clamp(0.75f + 0.5f * FMath::Sin(float(FMath::Fmod(T * 97.0, 6.2832))) * FMath::Sin(float(FMath::Fmod(T * 61.0, 6.2832))), 0.15f, 1.2f);
	}
};

// ----------------------------------------------------------------- the calls of the others

UFortEffects* UFortEffects::Get(const UObject* C)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(C, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortEffects>() : nullptr;
}

void UFortEffects::Dust(uint32 Key, const FVector& Rear, const FVector& Vel, float Width)
{
	if (!Fx || FVector::DistSquared(Rear, Fx->Eye) > FMath::Square(NearReach)) return;
	FMover& Mv = Fx->Movers.FindOrAdd(Key ^ 0x1000000u);
	const float Speed = float(Vel.Size2D());
	const float Step = float(FVector::Dist2D(Mv.Last, Rear));
	const bool bJump = Mv.Seen == 0.0 || Step > 1500.f;
	Mv.Last = Rear;
	Mv.Seen = Fx->Now;
	if (bJump || Speed < 120.f) return;
	Mv.Due += Step;
	const float Every = 32.f, Power = FMath::Clamp((Speed - 100.f) / 1100.f, 0.f, 1.f);
	const FVector Ahead = Vel.GetSafeNormal2D(), Side(-Ahead.Y, Ahead.X, 0);
	while (Mv.Due > Every)
	{
		Mv.Due -= Every * Fx->R(0.75f, 1.25f);
		const FVector At = Rear - Ahead * (FMath::Max(Mv.Due, 0.f) + Fx->R(110.f, 230.f)) + Side * (Width * 0.5f * (Fx->Rnd.FRand() < 0.5f ? -1.f : 1.f) + Fx->R(-25.f, 25.f)) + FVector(0, 0, 30);
		const float Big = FMath::Square(Fx->R(0.6f, 1.25f));          // from wisps to billows: no row of equal balls
		FPuff& P = Fx->Smoke(Fx->Now, At, FVector3f(Ahead * Speed * Fx->R(0.f, 0.10f) + Side * Fx->R(-90.f, 90.f) + FVector(0, 0, Fx->R(30.f, 150.f) * (0.4f + 0.6f * Power))), 22.f, 0.7f,
			30.f + 26.f * Power, (190.f + 230.f * Power) * Big, (2.6f + 4.2f * Power) * FMath::Sqrt(Big), FLinearColor(0.50f, 0.385f, 0.275f), (0.07f + 0.17f * Power) / FMath::Sqrt(Big));
		P.K = 1.7f;
		P.In = 0.35f;
		P.Pow = 0.55f;
		P.Life = (2.6f + 4.2f * Power) * Fx->R(0.9f, 1.1f);          // all of one place go together, no single ball stays behind
		P.Thick = 1.1f;
	}
}

void UFortEffects::Headlight(uint32 Key, const FVector& Lamps, const FVector& Ahead, float Half)
{
	if (!Fx || FVector::DistSquared(Lamps, Fx->Eye) > FMath::Square(500.f * M)) return;
	FHead& H = Fx->Heads.FindOrAdd(Key);
	H.Pos = Lamps;
	H.Dir = Ahead.GetSafeNormal2D();
	H.Half = Half;
	H.Seen = Fx->Now;
}

void UFortEffects::Exhaust(uint32 Key, const FVector& Pipe, const FVector& Vel, float Throttle, const FVector& Ahead)
{
	if (!Fx || FVector::DistSquared(Pipe, Fx->Eye) > FMath::Square(400.f * M)) return;
	// a running lorry has its headlights on: they sit 2.9 m before the pipe, 0.86 m to both sides, 1.34 m above the ground (Tools/fort_vehicle_desk/lorry.py)
	const FVector Fore = !Ahead.IsZero() ? Ahead.GetSafeNormal2D() : Vel.SizeSquared2D() > 900.0 ? Vel.GetSafeNormal2D() : Fx->Heads.FindOrAdd(Key).Dir;
	Headlight(Key, Pipe + Fore * 287.0 - FVector(-Fore.Y, Fore.X, 0) * 112.0 - FVector(0, 0, 141), Fore, 86.f);
	FMover& Mv = Fx->Movers.FindOrAdd(Key ^ 0x2000000u);
	const float Dt = Mv.Seen > 0.0 ? float(FMath::Min(Fx->Now - Mv.Seen, 0.2)) : 0.f, Speed = float(Vel.Size());
	const float Rate = FMath::Max(10.f + 12.f * Throttle, FMath::Min(Speed / 22.f, 60.f));      // so close behind each other that it is one thin haze, no row of balls
	Mv.Due += Dt * Rate;
	Mv.Seen = Fx->Now;
	const float Dark = FMath::Clamp(Throttle * 1.2f - 0.2f, 0.f, 1.f), C = FMath::Lerp(0.34f, 0.13f, Dark);
	for (; Mv.Due > 1.f; Mv.Due -= 1.f)
	{
		const float Ago = FMath::Min((Mv.Due - 1.f) / Rate + Fx->R(0.f, 0.6f) / Rate, 0.2f);
		FPuff& P = Fx->Smoke(Fx->Now - Ago, Pipe - Vel * Ago, FVector3f(Vel) * 0.55f + FVector3f(Fx->R(-25.f, 25.f), Fx->R(-25.f, 25.f), 70.f + 130.f * Throttle), 35.f, 0.8f, 9.f, 48.f + 22.f * Dark, 0.8f + 0.6f * Dark,
			FLinearColor(C, C, C * 1.03f), (0.07f + 0.09f * Dark) * (Speed > 200.f ? 0.8f : 1.f));
		P.K = 3.2f;
		P.In = 0.05f;
	}
}

void UFortEffects::Wake(uint32 Key, const FVector& Bow, const FVector& Vel, float Length, float Beam)
{
	if (!Fx || FVector::DistSquared(Bow, Fx->Eye) > FMath::Square(NearReach * 1.6f)) return;
	const float Speed = float(Vel.Size2D());
	const FVector2D At(Bow), Ahead = FVector2D(Vel).GetSafeNormal();
	const float Fast = FMath::Clamp(Speed / 1000.f, 0.f, 1.3f);
	FTrail& T = Fx->Trails.FindOrAdd(Key);
	T.Beam = Beam * 0.01f;
	T.Length = Length * 0.01f;
	if (T.Points.Num() && FVector2D::Distance(T.Points.Last().Pos, At) > 3000.0) T.Points.Reset();
	const bool bNew = !T.Points.Num();
	const float Dt = bNew ? 0.f : float(Fx->Now - T.Seen);
	T.Seen = Fx->Now;
	if (bNew)
	{
		// seen for the first time: it has been under way for a while
		if (Speed < 60.f) return;
		const double Way = Speed * WakeAge;
		T.Along = Way;
		for (int32 I = 0; I <= 100; ++I) T.Points.Add({ At - Ahead * (Way * (1.0 - I / 100.0)), Ahead, Fx->Now - WakeAge * (1.0 - I / 100.0), Way * I / 100.0, Fast });
	}
	FTrail::FPoint& Tip = T.Points.Last();
	T.Along += FVector2D::Distance(Tip.Pos, At);
	Tip = { At, Speed > 30.f ? Ahead : Tip.Dir, Fx->Now, T.Along, Fast };
	if (T.Points.Num() < 2 || T.Along - T.Points[T.Points.Num() - 2].Along > 150.0) { const FTrail::FPoint Copy = Tip; T.Points.Add(Copy); }
	if (Speed < 180.f) return;

	// fine spray where the bow cuts the water: many small ones, one with the hull
	FMover& Mv = Fx->Movers.FindOrAdd(Key ^ 0x3000000u);
	Mv.Seen = Fx->Now;
	Mv.Due += FMath::Min(Dt, 0.1f) * (40.f + 150.f * Fast);
	const FVector Fore(Ahead, 0), Side(-Ahead.Y, Ahead.X, 0);
	while (Mv.Due > 1.f)
	{
		Mv.Due -= 1.f;
		const float W = Fx->Rnd.FRand() < 0.5f ? -1.f : 1.f, Aft = Fx->Rnd.FRand();
		FPuff& P = Fx->Add(Fx->Now);
		P.Kind = EPuff::Spray;
		P.P0 = Bow - Fore * (0.02f + 0.30f * Aft * Aft) * Length + Side * W * Beam * (0.20f + 0.36f * FMath::Min(Aft * 1.6f, 1.f)) + FVector(0, 0, -10);
		P.V0 = FVector3f(Vel * Fx->R(0.35f, 0.7f) + Side * W * Speed * Fx->R(0.25f, 0.6f)) + FVector3f(0, 0, Fx->R(60.f, 420.f) * Fast * (1.f - 0.7f * Aft));      // thrown out and up, falls back
		P.Drift = FVector3f(0, 0, -520.f);
		P.K = 1.8f;
		P.Life = Fx->R(0.45f, 1.1f);
		P.S0 = (9.f + 17.f * Fast) * Fx->R(0.6f, 1.5f);
		P.S1 = P.S0 * Fx->R(1.8f, 2.8f);
		P.Alpha = (0.15f + 0.17f * Fast) * Fx->R(0.6f, 1.2f) * (1.f - 0.6f * Aft);
		P.Row = SprayCell;
		P.Tint = FLinearColor(0.86f, 0.90f, 0.92f);
		P.In = 0.06f;
		P.bMirror = Fx->Rnd.FRand() < 0.5f;
	}
}

float UFortEffects::WeldLevel = 0.f;
float UFortEffects::FireLevel = 1.f;

void UFortEffects::Weld(const FVector& Hand)
{
	if (!Fx) return;
	for (FSource& S : Fx->Sources) if (S.Kind == EFortSource::Weld && FVector::DistSquared(S.Pos, Hand) < FMath::Square(3.f * M)) S.Welded = Fx->Now;
}

int32 UFortEffects::AddSource(EFortSource Kind, const FVector& Where, const FVector& Dir, float Size)
{
	if (!Fx) return 0;
	FSource& S = Fx->Sources.AddDefaulted_GetRef();
	S.Id = ++Fx->LastId;
	S.Kind = Kind;
	S.Pos = Where;
	S.Dir = Dir.GetSafeNormal(1e-6, FVector(0, 0, -1));
	S.Size = FMath::Clamp(Size, 0.2f, 6.f);
	S.Phase = FMath::Frac(S.Id * 0.618f);
	return S.Id;
}

void UFortEffects::RemoveSource(int32 Id)
{
	if (Fx) Fx->Sources.RemoveAll([Id](const FSource& S) { return S.Id == Id; });
}

void UFortEffects::Clear()
{
	if (!Fx) return;
	Fx->Puffs.Reset();
	Fx->Next = 0;
	Fx->Movers.Reset();
	Fx->Trails.Reset();
	Fx->Heads.Reset();
	for (FSource& S : Fx->Sources) S.bAwake = false;
}

// ----------------------------------------------------------------- the level

void UFortEffects::ReadLevel()
{
	if (!Fx) return;
	Fx->Sources.RemoveAll([](const FSource& S) { return S.Owner.IsExplicitlyNull() == false; });
	int32 Found = 0;
	for (const ULevel* L : GetWorld()->GetLevels())
	{
		if (!L || !L->bIsVisible) continue;
		for (const AActor* A : L->Actors)
		{
			if (!A) continue;
			for (const FName& Tag : A->Tags)
			{
				const FString T = Tag.ToString();
				if (T.StartsWith(TEXT("FortRoom:")))
				{
					// the open gates: three of the workshop, the tunnel of the bunker (fort_effects.py: rooms; fort_inside.py: portal)
					TArray<FString> W;
					T.ParseIntoArray(W, TEXT(":"));
					auto Gate = [&](const FVector& Local, const FVector& Out, float Size)
					{
						const FTransform At(A->GetActorRotation(), A->GetActorLocation());
						AddSource(EFortSource::Gate, At.TransformPosition(Local), At.TransformVector(Out), Size);
						Fx->Sources.Last().Owner = A;
					};
					if (W.Num() > 2 && W[1] == TEXT("hall")) for (float Y : { -990.f, 0.f, 990.f }) Gate(FVector(880, Y, -130), FVector(1, 0, -0.12), 0.7f);
					if (W.Num() > 2 && W[1] == TEXT("bunker") && FCString::Atof(*W[2]) > 40.f) Gate(FVector(-5560, 0, 180), FVector(-1, 0, -0.45), 4.5f);
					continue;
				}
				if (!T.StartsWith(TEXT("FortFx:")) && !T.StartsWith(TEXT("FortLight:"))) continue;
				TArray<FString> W;
				T.ParseIntoArray(W, TEXT(":"));
				int32 Kind = T.StartsWith(TEXT("FortLight:")) ? int32(EFortSource::Flood) : INDEX_NONE;
				for (int32 I = 0; Kind == INDEX_NONE && W.Num() > 1 && I < int32(EFortSource::Num); ++I) if (W[1].Equals(KindNames[I], ESearchCase::IgnoreCase)) Kind = I;
				if (Kind == INDEX_NONE) { UE_LOG(LogTemp, Warning, TEXT("FortEffects: %s has the unknown tag %s"), *A->GetName(), *T); continue; }
				const bool bFx = T.StartsWith(TEXT("FortFx:"));
				AddSource(EFortSource(Kind), A->GetActorLocation(), Aim(EFortSource(Kind), A), bFx && W.Num() > 2 ? FCString::Atof(*W[2]) : 1.f);
				Fx->Sources.Last().Owner = A;
				++Found;
			}
		}
	}
	if (Found) UE_LOG(LogTemp, Display, TEXT("FortEffects: %d sources in the level"), Found);
}

void UFortEffects::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	if (FParse::Param(FCommandLine::Get(), TEXT("nofortfx"))) return;      // to measure what all this costs
	Fx = MakeShared<FFortFx>();
	Fx->Fight = MakeUnique<FFortFightFx>(World);
	ReadLevel();
	Fx->LevelAdded = FWorldDelegates::LevelAddedToWorld.AddWeakLambda(this, [this](ULevel*, UWorld* W) { if (W == GetWorld()) ReadLevel(); });
	Fx->LevelRemoved = FWorldDelegates::LevelRemovedFromWorld.AddWeakLambda(this, [this](ULevel*, UWorld* W) { if (W == GetWorld()) ReadLevel(); });
	Fx->AfterTick = FWorldDelegates::OnWorldPostActorTick.AddWeakLambda(this, [this](UWorld* W, ELevelTick, float)
	{
		if (W != GetWorld() || !Fx || Fx->Waiting < 0.f) return;
		const float Dt = Fx->Waiting;
		Fx->Waiting = -1.f;
		Update(Dt);
	});
	Fx->bTest = FParse::Param(FCommandLine::Get(), TEXT("fortfxtest"));
	if (Fx->bTest)
	{
		// one of each beside the runway of the main island (Tools/shots/fort_effects.txt)
		const FVector At(-61000.0, -250000.0, 0.0);
		int32 N = 0;
		for (int32 K = 0; K < int32(EFortSource::Num); ++K)
		{
			FVector P = At + FVector((K % 3) * 900.0, (K / 3) * 900.0, 0);
			FHitResult H;
			if (World.LineTraceSingleByObjectType(H, P + FVector(0, 0, 50000), P - FVector(0, 0, 50000), FCollisionObjectQueryParams(ECC_WorldStatic))) P.Z = H.ImpactPoint.Z;
			const float High[] = { 450.f, 380.f, 12.f, 120.f, 180.f, 90.f, 525.f, 700.f, 600.f, 160.f, 200.f };
			AddSource(EFortSource(K), P + FVector(0, 0, High[K]), K == int32(EFortSource::Flood) ? FVector(1, 0.2, -0.75) : FVector(0, 1, 0.1));
			++N;
		}
		// the things that belong to them, so that the pictures show no fire on bare grass and no lamp in the air
		auto Stand = [&World, At](const TCHAR* Path, int32 K, const FVector& Off)
		{
			FVector P = At + FVector((K % 3) * 900.0, (K / 3) * 900.0, 0) + Off;
			FHitResult H;
			UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (!Mesh || !World.LineTraceSingleByObjectType(H, P + FVector(0, 0, 50000), P - FVector(0, 0, 50000), FCollisionObjectQueryParams(ECC_WorldStatic))) return;
			AStaticMeshActor* A = World.SpawnActor<AStaticMeshActor>(H.ImpactPoint, FRotator::ZeroRotator);
			A->SetMobility(EComponentMobility::Movable);
			A->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		};
		Stand(TEXT("/Game/Flight/Fort/Buildings/campfire.campfire"), int32(EFortSource::Barbecue), FVector::ZeroVector);
		Stand(TEXT("/Game/Flight/Kit/Meshes/lamp_post.lamp_post"), int32(EFortSource::Lamp), FVector(-148.0, 0, 0));
		UE_LOG(LogTemp, Display, TEXT("FortEffects: test with %d sources"), N);
	}
}

void UFortEffects::Deinitialize()
{
	if (Fx)
	{
		FWorldDelegates::LevelAddedToWorld.Remove(Fx->LevelAdded);
		FWorldDelegates::LevelRemovedFromWorld.Remove(Fx->LevelRemoved);
		FWorldDelegates::OnWorldPostActorTick.Remove(Fx->AfterTick);
	}
	Fx.Reset();
	Super::Deinitialize();
}

void UFortEffects::Prepare()
{
	if (Holder) return;
	FActorSpawnParameters Sp;
	Sp.ObjectFlags |= RF_Transient;
	Holder = GetWorld()->SpawnActor<AActor>(Sp);
	Sprites = NewObject<UFortSprites>(Holder);
	Sprites->SetWorldLocation(FVector(150000.0, 1100000.0, 0.0));
	Holder->SetRootComponent(Sprites);
	if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortFx.M_FortFx"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Look = UMaterialInstanceDynamic::Create(Mat, this);
		Sprites->Material = Look;
	}
	else UE_LOG(LogTemp, Warning, TEXT("FortEffects: M_FortFx is missing, no smoke and no lamps"));
	Sprites->RegisterComponent();
	Flames = NewObject<UFortSprites>(Holder);
	Flames->SetupAttachment(Sprites);
	Flames->TranslucencySortPriority = 1;      // before the smoke, which rises behind and above
	Flames->Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortFire.M_FortFire"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (Flames->Material) Flames->RegisterComponent();
	else UE_LOG(LogTemp, Warning, TEXT("FortEffects: M_FortFire is missing, camp fires without flames"));
	Wakes = NewObject<UFortWake>(Holder);
	Wakes->SetupAttachment(Sprites);
	if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortWake.M_FortWake"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		WakeLook = UMaterialInstanceDynamic::Create(Mat, this);
		Wakes->Material = WakeLook;
		Wakes->RegisterComponent();
	}
	else UE_LOG(LogTemp, Warning, TEXT("FortEffects: M_FortWake is missing, boats leave no wake"));
	Glows = NewObject<UFortGlow>(Holder);
	Glows->SetupAttachment(Sprites);
	Glows->Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortGlow.M_FortGlow"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (Glows->Material) Glows->RegisterComponent();
	else UE_LOG(LogTemp, Warning, TEXT("FortEffects: M_FortGlow is missing, lamps light nothing"));
	if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Fort/Effects/M_FortLampMap.M_FortLampMap"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		MapLook = UMaterialInstanceDynamic::Create(Mat, this);
		LampMap = NewObject<UFortGlow>(Holder);
		LampMap->SetupAttachment(Sprites);
		LampMap->Material = MapLook;
		LampMap->RegisterComponent();
	}
	else UE_LOG(LogTemp, Warning, TEXT("FortEffects: M_FortLampMap is missing, every lamp costs a box"));
}

TStatId UFortEffects::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortEffects, STATGROUP_Tickables); }

// ----------------------------------------------------------------- every frame

void UFortEffects::Tick(float Dt)
{
	Super::Tick(Dt);
	if (Fx) Fx->Waiting = Dt;
}

void UFortEffects::Update(float Dt)
{
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Cam) return;
	Fx->Now += Dt;
	const double Now = Fx->Now;
	const FVector Eye = Fx->Eye = Cam->GetCameraLocation();
	const float Lamps = AFlightDayNight::LampFactor;

	if (Fx->bTest)      // a lorry in a circle on the grass, a boat in the bay before the runway
	{
		const double A = Now * 0.42;
		const FVector C(-59500.0, -246500.0, 0), P = C + FVector(FMath::Cos(A), FMath::Sin(A), 0) * 2400.0;
		FHitResult H;
		if (GetWorld()->LineTraceSingleByObjectType(H, P + FVector(0, 0, 50000), P - FVector(0, 0, 50000), FCollisionObjectQueryParams(ECC_WorldStatic)))
		{
			const FVector V = FVector(-FMath::Sin(A), FMath::Cos(A), 0) * 2400.0 * 0.42;
			Dust(1, H.ImpactPoint, V, 200.f);
			const FRotator Yaw(0, V.Rotation().Yaw, 0);
			Exhaust(1, H.ImpactPoint + Yaw.RotateVector(FVector(62, 112, 275)), V, 0.7f);
			if (!Fx->TestLorry.IsValid())
				if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Flight/Fort/Vehicles/SM_FortLorry_Tarp.SM_FortLorry_Tarp"), nullptr, LOAD_NoWarn | LOAD_Quiet))
				{
					AStaticMeshActor* Car = GetWorld()->SpawnActor<AStaticMeshActor>();
					Car->SetMobility(EComponentMobility::Movable);
					Car->GetStaticMeshComponent()->SetStaticMesh(Mesh);
					Car->SetActorEnableCollision(false);
					Fx->TestLorry = Car;
					if (UStaticMesh* Tyre = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Flight/Fort/Vehicles/SM_FortLorry_Wheel.SM_FortLorry_Wheel"), nullptr, LOAD_NoWarn | LOAD_Quiet))
						for (const float X : { 255.f, -135.f, -265.f })
							for (const float Y : { -100.f, 100.f })
							{
								UStaticMeshComponent* W = NewObject<UStaticMeshComponent>(Car);
								W->SetMobility(EComponentMobility::Movable);
								W->SetStaticMesh(Tyre);
								W->SetCollisionEnabled(ECollisionEnabled::NoCollision);
								W->SetupAttachment(Car->GetRootComponent());
								W->SetRelativeLocationAndRotation(FVector(X, Y, 56.0), FRotator(0, Y > 0.f ? 0.0 : 180.0, 0));
								W->RegisterComponent();
							}
				}
			if (AActor* Car = Fx->TestLorry.Get()) Car->SetActorLocationAndRotation(H.ImpactPoint, Yaw);
			Headlight(3, FVector(-59200.0, -247200.0, H.ImpactPoint.Z + 134.0), FVector(1.0, 0.35, 0.0), 86.f);      // one that stands still, for the picture at night
		}
		const double B = Now * 0.2;
		const FVector Mid = FVector(-200000.0, -420000.0, 0) + FVector(FMath::Cos(B), FMath::Sin(B), 0) * 4000.0, Way(-FMath::Sin(B), FMath::Cos(B), 0);
		if (!Fx->TestBoat.IsValid())
			if (UStaticMesh* Hull = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Flight/Fort/Vehicles/SM_FortBoat_Body.SM_FortBoat_Body"), nullptr, LOAD_NoWarn | LOAD_Quiet))
			{
				AStaticMeshActor* Ship = GetWorld()->SpawnActor<AStaticMeshActor>();
				Ship->SetMobility(EComponentMobility::Movable);
				Ship->GetStaticMeshComponent()->SetStaticMesh(Hull);
				Fx->TestBoat = Ship;
			}
		if (AActor* Ship = Fx->TestBoat.Get()) Ship->SetActorLocationAndRotation(Mid, FRotator(2.0, Way.Rotation().Yaw, 0));
		Wake(2, Mid + Way * 930.0, Way * 800.0, 1900.f, 470.f);
	}

	static const IConsoleVariable* Effects = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.EffectsQuality"));
	const int32 Quality = Effects ? Effects->GetInt() : 2, MaxLights = Quality <= 1 ? 0 : Quality == 2 ? 2 : 4;
	const bool bFloodsInMap = MaxLights == 0;
	TArray<FFortSprite> List, Fire;
	TArray<FGleam> Gleams;
	const FVector Base(150000.0, 1100000.0, 0.0);
	auto Put = [&](const FVector& At, float Half, float Cell) -> FFortSprite&
	{
		FFortSprite& S = List.AddDefaulted_GetRef();
		S.Pos = FVector3f(At - Base);
		S.Half = Half;
		S.Cell = Cell;
		S.NextCell = Cell;
		return S;
	};
	auto Shine = [&](const FVector& At, float Half, float Cell, const FLinearColor& C, float Heat) -> FFortSprite&      // light with a colour of its own
	{
		FFortSprite& S = Put(At, Half, Cell);
		S.Tint = FLinearColor(C.R, C.G, C.B, 1.f);
		S.Heat = Heat;
		S.Glow = -1.f;
		return S;
	};

	float Welding = 0.f;
	const float Clock = FlightAudio::GTimeOfDayHours;
	FireLevel = Fx->bTest ? 1.f : FMath::SmoothStep(16.9f, 17.1f, Clock) * (1.f - FMath::SmoothStep(23.4f, 23.7f, Clock));
	for (FSource& S : Fx->Sources)
	{
		if (const AActor* A = S.Kind == EFortSource::Gate ? nullptr : S.Owner.Get()) { S.Pos = A->GetActorLocation(); if (S.Kind != EFortSource::Lamp) S.Dir = Aim(S.Kind, A); }
		const float Dist = float(FVector::Dist(S.Pos, Eye));
		const bool bLamp = S.Kind == EFortSource::Lamp || S.Kind == EFortSource::Flood || S.Kind == EFortSource::Red || S.Kind == EFortSource::Window || S.Kind == EFortSource::Gate;
		if (Dist > (bLamp ? LampReach : SmokeReach) * (S.bAwake ? 1.05f : 1.f)) { S.bAwake = false; continue; }
		S.Bright = S.Kind == EFortSource::Weld ? Fx->Arc(S) : 1.f;
		if (S.Kind == EFortSource::Weld) Welding = FMath::Max(Welding, S.Bright > 0.f ? 1.f : 0.f);
		if (!bLamp)
		{
			const float Rate = S.Kind == EFortSource::Barbecue ? FMath::Lerp(5.f, 12.f, FireLevel) : FFortFx::Rate(S.Kind);
			if (!S.bAwake)
			{
				// somebody comes near: the smoke has been rising for a while already
				const float Back = FFortFx::LongestLife(S.Kind);
				for (float T = Back; T > 0.f; T -= 1.f / Rate) Fx->Emit(S, Now - T);
				S.Due = S.Phase;
			}
			S.Due += Dt * Rate;
			for (; S.Due > 1.f; S.Due -= 1.f) Fx->Emit(S, Now - (S.Due - 1.f) / Rate);
		}
		S.bAwake = true;

		if (S.Kind == EFortSource::Barbecue && FireLevel > 0.5f && Dist < 600.f * M)
		{
			// The simulated fire (Tools/sim_fort_fire.py) as single tongues round the logs: each with a place, height, speed and moment of its own, thin enough to see
			// the others through it. The material eats dark gaps into them, S.Glow = where in its noise each one starts.
			const int32 Tongues = Dist > 90.f * M ? 3 : MaxLights ? 9 : 7;
			for (int32 I = 0; I < Tongues; ++I)
			{
				const float Q = FMath::Frac(I * 0.618034f + 0.13f), Q2 = FMath::Frac(I * 0.381966f + S.Phase);
				const bool bLow = I % 3 == 2;      // short ones at the edge, licking round the logs
				const float T = float(FMath::Fmod(Now * (17.0 + 10.0 * Q) + Q2 * 32.0, 32.0));
				const float Breath = 1.f + 0.16f * FMath::Sin(float(FMath::Fmod(Now * (1.7 + 1.9 * Q2) + I * 2.1, 6.2832)));
				const float High = (bLow ? 34.f + 16.f * Q : 62.f + 48.f * Q * Q) * Breath * S.Size, Half = (bLow ? 30.f : 27.f + 15.f * Q2) * S.Size;
				const float Round = I * 2.39996f + S.Phase * 6.f, Away = (I == 0 ? 4.f : bLow ? 30.f : 17.f) * S.Size;
				FFortSprite& F = Fire.AddDefaulted_GetRef();
				F.Pos = FVector3f(S.Pos - Base) + FVector3f(FMath::Cos(Round) * Away, FMath::Sin(Round) * Away, High - 5.f * S.Size);
				F.Half = Half;
				F.Cell = T;
				F.NextCell = float((int32(T) + 1) % 32);
				const FVector3f Lean = FFortFx::Wind(Now - Q * 0.7) * (0.0009f * High * (0.6f + 0.9f * Q2));
				F.Axis = FVector3f(Lean.X, Lean.Y, High);
				F.Pos += FVector3f(Lean.X, Lean.Y, 0.f);      // the foot stays on the logs
				F.Heat = (bLow ? 0.55f : 0.62f + 0.30f * Q2) * (Tongues == 3 ? 1.5f : 1.f);
				F.Glow = Q * 7.f + 0.31f;
				F.Soft = 8.f;
				F.bMirror = I % 2 == 1;
			}
			const float Pulse = 0.8f + 0.2f * FMath::Sin(float(FMath::Fmod(Now * 2.3 + S.Phase * 5, 6.2832)));
			FFortSprite& Bed = Shine(S.Pos + FVector(0, 0, 3), 50.f * S.Size, PoolCell, FLinearColor(1.f, 0.17f, 0.02f), 1.5f * Pulse);      // glow of the ember bed
			Bed.bFlat = true;
			Bed.Soft = 1.f;
			if (Dist < 80.f * M)
				for (int32 I = 0; I < 40; ++I)      // single coals between the stones and glowing cracks along the logs, each breathing by itself
				{
					const float Round = I * 2.39996f, Far = 42.f * FMath::Sqrt(((I * 7) % 26 + 0.5f) / 26.f);
					FVector At(FMath::Cos(Round) * Far, FMath::Sin(Round) * Far, 2.0 + (I * 11 % 5));
					if (I >= 26)      // the six logs of the model (fort_outside.py: campfire), mirrored by the import
					{
						const float A = PI / 3.f * (I % 6) + 0.3f, U = 0.15f + 0.65f * FMath::Frac(I * 0.381966f);
						const float Away = FMath::Lerp(0.42f, 0.05f, U) * 100.f;
						At = FVector(FMath::Cos(A) * Away, -FMath::Sin(A) * Away, FMath::Lerp(5.f, 34.f, U) - 1.f);
					}
					const float Glim = FMath::Square(0.62f + 0.38f * FMath::Sin(float(FMath::Fmod(Now * (0.9 + (I % 5) * 0.37) + I * 1.7, 6.2832))));
					FFortSprite& C = Shine(S.Pos + At * S.Size, FMath::Max((0.7f + I % 4 * 0.3f) * S.Size, Dist * 0.0007f), BallCell, FLinearColor(1.f, 0.20f + 0.16f * Glim, 0.03f), (I < 26 ? 1.3f : 0.9f) * Glim);
					C.Glow = -2.f;
					C.Soft = 6.f;
				}
			S.Due2 += Dt * 42.f;
			for (; S.Due2 > 1.f; S.Due2 -= 1.f)
				Fx->Spark(Now, S.Pos + FVector(Fx->R(-24.f, 24.f), Fx->R(-24.f, 24.f), 40), FVector3f(Fx->R(-80.f, 80.f), Fx->R(-80.f, 80.f), Fx->R(200.f, 520.f)) + FFortFx::Wind(Now) * 0.3f, Fx->R(0.4f, 2.4f) * Fx->R(0.5f, 1.f), 0.99f, 25.f);
			const float Flick = 0.78f + 0.22f * FMath::Sin(float(FMath::Fmod(Now * 11.0 + S.Phase * 9, 6.2832))) * FMath::Sin(float(FMath::Fmod(Now * 7.3, 6.2832)));
			Gleams.Add({ S.Pos + FVector(0, 0, 130), FLinearColor(1.f, 0.44f, 0.14f), 115.f * S.Size * Flick, 1900.f, FVector::ZeroVector, true });
		}
		if (S.Kind == EFortSource::Weld && S.Bright > 0.f && Dist < 1200.f * M)
		{
			const FLinearColor Blue(0.55f, 0.75f, 1.f);
			Shine(S.Pos, FMath::Max(38.f, Dist * 0.012f), LampCell, Blue, 1.3f * S.Bright);
			Shine(S.Pos, FMath::Max(7.f, Dist * 0.0026f), BallCell, FLinearColor(0.9f, 0.96f, 1.f), 9.f * S.Bright).Glow = -2.f;
			S.Due2 += FMath::Min(Dt, 0.1f) * (Dist < 50.f * M ? (MaxLights ? 260.f : 150.f) : 60.f) * S.Bright;
			for (; S.Due2 > 1.f; S.Due2 -= 1.f)
			{
				const FVector3f Out(S.Dir);
				Fx->Spark(Now, S.Pos, Out * Fx->R(-60.f, 620.f) + FVector3f(Fx->R(-330.f, 330.f), Fx->R(-330.f, 330.f), Fx->R(-120.f, 460.f)), Fx->R(0.12f, 0.45f) + 0.8f * FMath::Square(FMath::Square(Fx->Rnd.FRand())), 5.f).Floor = float(S.Pos.Z) - 108.f;
			}
			FGleam& Arc = Gleams.Add_GetRef({ S.Pos + FVector(0, 0, 95), FLinearColor(0.55f, 0.75f, 1.f), 130.f * S.Bright, MaxLights ? 1000.f : 600.f });
			Arc.Near = 150.f;      // wall and floor rather than only the welder next to it
		}
		if (bLamp)
		{
			if (Lamps < 0.02f) continue;
			if (!S.bTraced && Dist < 2500.f * M)
			{
				S.bTraced = true;
				FHitResult H;
				FCollisionQueryParams Q(SCENE_QUERY_STAT(FortLamp), false, S.Owner.Get());
				const float Long = S.Kind == EFortSource::Flood ? 6000.f : 2500.f;
				if (S.Kind != EFortSource::Red && GetWorld()->LineTraceSingleByObjectType(H, S.Pos + S.Dir * 60.0, S.Pos + S.Dir * Long, FCollisionObjectQueryParams(ECC_WorldStatic), Q)) { S.Hit = H.ImpactPoint; S.HitNormal = H.ImpactNormal; }
				else S.Hit = FVector::ZeroVector;
			}
			const float Fog = FMath::Exp(-Dist / (3800.f * M));
			if (S.Kind == EFortSource::Red)
			{
				const float P = FMath::Square(FMath::Max(0.f, FMath::Sin(float(FMath::Fmod(Now * 2.1 + S.Phase * 0.4, 6.2832)))));
				if (P > 0.02f) Shine(S.Pos, FMath::Max(45.f, Dist * 0.0045f) * S.Size, LampCell, FLinearColor(1.f, 0.05f, 0.03f), 3.2f * P * Lamps * Fog);
				continue;
			}
			const bool bFlood = S.Kind == EFortSource::Flood;
			const FLinearColor C = bFlood ? ColdLamp : WarmLamp;
			const float Facing = bFlood ? FMath::Pow(FMath::Max(0.f, float(FVector::DotProduct(S.Dir, (Eye - S.Pos).GetSafeNormal()))), 6.f) : 0.3f;
			if (bFlood) Shine(S.Pos, FMath::Max((90.f + 160.f * Facing) * S.Size, Dist * 0.0034f), LampCell, C, (1.2f + 5.f * Facing) * Lamps * Fog).Soft = 8.f;
			else if (S.Kind == EFortSource::Lamp)
			{
				// a small bright core and a weak haze round it: one large ball looked like a moon on a post
				const float Big = FMath::Min(S.Size, 1.3f);
				FFortSprite& Halo = Shine(S.Pos, 120.f * Big, LampCell, C, 0.30f * Lamps * Fog);
				Halo.Soft = 8.f;
				Halo.Glow = -3.f;
				Halo.Turn = S.Phase * 6.28f;
				FFortSprite& Head = Shine(S.Pos, FMath::Max(15.f * Big, Dist * 0.0019f), BallCell, C, 0.9f * Lamps * Fog);
				Head.Soft = 8.f;
				Head.Glow = -2.f;
			}
			if ((bFlood || S.Kind == EFortSource::Lamp) && Dist < 1200.f * M && Eye.Z > 30.0 && S.Pos.Z > 50.0 && S.Pos.Z < 4000.0)      // not those up at the bunker: trees and rocks without collision hide them, their streak stood there alone
			{
				// its reflection: a long broken streak towards the eye, where the straight way over the mirrored lamp meets the sea
				const FVector2D To(S.Pos - Eye);
				const double Share = Eye.Z / (Eye.Z + S.Pos.Z), Long = To.Size();
				const FVector On(FVector2D(Eye) + To * Share, 35.0);
				if (Now > S.MirrorAt)
				{
					S.MirrorAt = Now + 0.25 + 0.2 * S.Phase;
					FHitResult H;
					const FCollisionObjectQueryParams Solid(ECC_WorldStatic);
					S.MirrorTo = GetWorld()->LineTraceSingleByObjectType(H, On + FVector(0, 0, 3000), On - FVector(0, 0, 3000), Solid) && H.ImpactPoint.Z > 20.0 ? 0.f : 1.f;
					if (S.MirrorTo > 0.f && GetWorld()->LineTraceSingleByObjectType(H, On, S.Pos - (S.Pos - On).GetSafeNormal() * 150.0, Solid)) S.MirrorTo = 0.f;
					if (S.MirrorTo > 0.f && GetWorld()->LineTraceSingleByObjectType(H, Eye, S.Pos - (S.Pos - Eye).GetSafeNormal() * 150.0, Solid)) S.MirrorTo = 0.f;      // no streak without a lamp that is seen
				}
				S.Mirror = FMath::FInterpConstantTo(S.Mirror, S.MirrorTo, Dt, 2.f);
				if (S.Mirror > 0.01f)
				{
					FFortSprite& W = Shine(On - FVector(To * (0.12 * Share), 0), float(22.0 + 0.006 * Long * Share), BallCell, C, (bFlood ? 0.13f : 0.07f) * Lamps * Fog * S.Mirror);
					W.bFlat = true;
					W.Turn = float(FMath::Atan2(To.Y, To.X));
					W.Axis.X = float(FMath::Min(0.62 * Long * FMath::Min(Share, 1.0 - Share), 7000.0)) + 100.f;
					W.Glow = -4.f;
					W.Soft = 1.f + S.Phase;
				}
			}
			if (Dist < 1800.f * M)
			{
				const float Far = 1.f - Ramp(Dist, 1100.f * M, 1800.f * M);
				const float Way = S.Hit.IsZero() ? 3000.f : float(FVector::Dist(S.Hit, S.Pos));
				const float Air = 1.f - Ramp(Dist, 120.f * M, 260.f * M);      // from afar the light on the ground is enough
				if (bFlood && Air > 0.f)
				{
					const float Half = Way * 0.5f;      // down to the ground, hardly to be seen; the haze round the lamp is what one notices
					{ FFortSprite& Haze = Shine(S.Pos, 520.f, BallCell, C, 0.075f * Lamps * Air); Haze.Soft = 250.f; Haze.Glow = -3.f; Haze.Turn = S.Phase * 6.28f; }      // -3: bright at the lamp and fades to nothing, the picture in the atlas ended in a visible disc
					if (MaxLights > 0)      // a card of 30 m for a hint of light: too dear on Niedrig
					{
						FFortSprite& B = Shine(S.Pos + S.Dir * Half, Half * 0.95f, BeamCell, C, 0.010f * Lamps * Air);
						B.Axis = FVector3f(S.Dir * Half);
						B.Soft = 400.f;
					}
				}
				const bool bMap = MapLook && InMap(S.Pos);
				if (!bMap || Dist < 130.f * M || (bFlood && !bFloodsInMap))      // those in the map only light smoke close by here
				{
					const int32 First = Gleams.Num();
					LampGleams(S.Kind, S.Pos, S.Dir, S.Size, Lamps * Far, Gleams);
					for (int32 K = First; K < Gleams.Num(); ++K) Gleams[K].bMap = bMap && (bFloodsInMap || !Gleams[K].bShadow);
				}
			}
		}
	}

	WeldLevel = FMath::FInterpConstantTo(WeldLevel, Welding, Dt, 12.f);

	const float HeadReach = (MaxLights ? 350.f : 200.f) * M;
	for (auto It = Fx->Heads.CreateIterator(); It; ++It)
	{
		const FHead& H = It.Value();
		if (Now - H.Seen > 0.6) { It.RemoveCurrent(); continue; }
		if (Lamps < 0.02f || H.Dir.IsZero()) continue;
		const float Dist = float(FVector::Dist(H.Pos, Eye));
		if (Dist > 500.f * M) continue;
		if (Dist < HeadReach)      // farther away the two lamps are enough; each cone costs as much as it covers of the picture
		{
			FGleam& G = Gleams.Add_GetRef({ H.Pos, FLinearColor(1.f, 0.86f, 0.62f), 20000.f * Lamps * (1.f - Ramp(Dist, HeadReach * 0.8f, HeadReach)), 4600.f, (H.Dir + FVector(0, 0, -0.13)).GetSafeNormal() });
			G.Out = HeadOut;
			G.Near = 1450.f;      // the ground before the bumper is lit as much as the road 10 m ahead, not burnt out
		}
		const FVector Side(-H.Dir.Y, H.Dir.X, 0);
		const float Facing = FMath::Square(FMath::Max(0.f, float(FVector::DotProduct(H.Dir, (Eye - H.Pos).GetSafeNormal()))));
		for (float W : { -H.Half, H.Half })
		{
			FFortSprite& Halo = Shine(H.Pos + Side * W + H.Dir * 6.0, FMath::Max(16.f + 40.f * Facing, Dist * 0.0022f), LampCell, FLinearColor(1.f, 0.86f, 0.62f), (0.35f + 2.2f * Facing) * Lamps);
			Halo.Soft = 8.f;
			if (!MaxLights || Dist > 160.f * M) continue;
			FFortSprite& Beam = Shine(H.Pos + Side * W + H.Dir * 420.0 - FVector(0, 0, 25), 130.f, BeamCell, FLinearColor(1.f, 0.86f, 0.62f), 0.030f * Lamps);      // the dusty air before the lamps: the cone begins at the glass
			Beam.Axis = FVector3f(H.Dir * 420.0 - FVector(0, 0, 25));
			Beam.Soft = 120.f;
		}
	}
	for (auto It = Fx->Movers.CreateIterator(); It; ++It) if (Now - It.Value().Seen > 4.0) It.RemoveCurrent();

	for (int32 I = Fx->Puffs.Num() - 1; I >= 0; --I)
	{
		const FPuff& P = Fx->Puffs[I];
		const float T = float(Now - P.Born);
		if (T >= P.Life) { Fx->Puffs.RemoveAtSwap(I, 1, EAllowShrinking::No); continue; }
		if (T < 0.f) continue;
		const float X = T / P.Life;
		FVector At = P.At(T);
		const float Half = P.S0 + (P.S1 - P.S0) * FMath::Pow(X, P.Pow);
		const float Dist = float(FVector::Dist(At, Eye));
		const float Near = Ramp(Dist, Half * 0.6f, Half * 2.f + 60.f);         // never a wall in front of the eyes
		if (P.Kind == EPuff::Spark)
		{
			// a thin streak: the way it flew while the picture was taken, some longer, some shorter; white hot at first, then orange
			const bool bWeld = P.Heat > 1.f;
			const FVector Way = (At - P.At(FMath::Max(T - (bWeld ? 0.030f : 0.016f) * P.Thick, 0.f))) * 0.5;
			const float Cool = X * X * (3.f - 2.f * X);
			FFortSprite& S = Shine(At - Way, FMath::Max(P.S0 * (bWeld ? 0.6f : 0.9f), Dist * (bWeld ? 0.0007f : 0.0009f)), BallCell, FLinearColor(1.f, FMath::Lerp(bWeld ? 0.80f : 0.50f, 0.20f, Cool), FMath::Lerp(bWeld ? 0.52f : 0.14f, 0.02f, Cool)), (bWeld ? 1.f : 3.2f) * P.Heat * (1.f - Cool));
			S.Glow = -2.f;      // shape from the shader, not from the atlas
			S.Axis = FVector3f(Way) + FVector3f(Way.GetSafeNormal(1e-6, FVector::UpVector)) * S.Half;
			S.Soft = 2.f;
			continue;
		}
		float A = P.Alpha * Ramp(T, -0.001f, P.In) * Near;
		if (P.Kind == EPuff::Spray)
		{
			FFortSprite& S = Put(At + FVector(0, 0, Half * 0.93f), Half, SprayCell + FMath::Min(X * 1.3f, 1.f));
			S.NextCell = SprayCell + 1.f;
			if (S.Cell >= SprayCell + 1.f) S.NextCell = S.Cell;
			S.Axis = FVector3f(0, 0, Half);
			S.Tint = FLinearColor(P.Tint.R, P.Tint.G, P.Tint.B, A * (1.f - X * X));
			S.Soft = 25.f;
			S.bMirror = P.bMirror;
			continue;
		}
		const float Sway = 0.22f * Half * X;
		At += FVector(FMath::Sin(P.Turn * 3.f + T * 0.8f), FMath::Cos(P.Turn * 5.f + T * 0.7f), 0.6f * FMath::Sin(P.Turn * 7.f + T * 0.6f)) * Sway;
		if (P.Twist > 0.f)
		{
			// neighbours swing together, so the stem winds as a whole; what widens gets thin
			const float Out = P.Twist * (16.f + 0.9f * Half) * (1.f - FMath::Exp(-1.3f * T));
			At += FVector(FMath::Sin(float(FMath::Fmod(P.Born * 3.3, 2.0 * PI)) + T * 0.5f) + 0.6f * FMath::Sin(float(FMath::Fmod(P.Born * 1.7, 2.0 * PI))), FMath::Cos(float(FMath::Fmod(P.Born * 2.9, 2.0 * PI)) - T * 0.4f), 0) * Out;
			A *= FMath::Pow(P.S0 / FMath::Max(Half, P.S0), 0.55f);
		}
		FFortSprite& S = Put(At, Half, P.Row + 6.99f * FMath::Pow(X, 0.8f));
		S.NextCell = FMath::Min(FMath::FloorToFloat(S.Cell) + 1.f, P.Row + 7.f);
		S.Turn = P.Turn + P.Spin * T;
		S.Tint = FLinearColor(P.Tint.R, P.Tint.G, P.Tint.B, A * FMath::Pow(1.f - X, 1.5f));
		S.Glow = P.Glow * FMath::Exp(-T * 2.2f);
		if (Lamps > 0.05f && Dist < 400.f * M)
		{
			// lamps close by light it; negative heat = that light (see the material)
			float Lit = 0.f;
			for (const FGleam& G : Gleams)
			{
				const float D2 = float(FVector::DistSquared(G.Pos, At));
				if (D2 > FMath::Square(G.Radius * 1.3f)) continue;
				const float E = G.Candela * FMath::Square(1.f - D2 / FMath::Square(G.Radius * 1.3f)) / (G.Near < 0.f ? 1.f : 0.6f + D2 * 1e-4f);
				if (G.Color.B < 0.2f) S.Glow += FMath::Min(E * 0.006f, 0.8f); else Lit += E * (G.Dir.IsZero() ? 1.f : FMath::Square(FMath::Max(0.f, float(FVector::DotProduct(G.Dir, (At - G.Pos).GetSafeNormal())) - 0.7f) * 3.3f));
			}
			S.Heat = -FMath::Min(Lit * 0.06f, 0.9f);
		}
		S.Glow = FMath::Min(S.Glow, 3.4f) + 0.25f + P.Seed;
		S.Soft = FMath::Clamp(Half * P.Thick, 8.f, 220.f);
		S.bMirror = P.bMirror;
	}

	// The wave a boat pushes up at its bow, and the churned water behind the screw: soft white water that stays with the hull (the flat band cannot stand up)
	for (const TPair<uint32, FTrail>& Pair : Fx->Trails)
	{
		const FTrail& T = Pair.Value;
		if (Now - T.Seen > 0.3 || !T.Points.Num() || T.Points.Last().Fast < 0.15f) continue;
		const FTrail::FPoint& Tip = T.Points.Last();
		const float Dist = float(FVector::Dist(FVector(Tip.Pos, 0), Eye));
		if (Dist > 700.f * M) continue;
		const float Fast = FMath::Min(Tip.Fast, 1.1f), Long = T.Length * 100.f, Beam = T.Beam * 100.f, Fade = 1.f - Ramp(Dist, 450.f * M, 700.f * M);
		const FVector Fore(Tip.Dir, 0), Side(-Tip.Dir.Y, Tip.Dir.X, 0);
		for (int32 I = 0; I < 26; ++I)
		{
			const bool bStern = I >= 20;
			const float W = I % 2 ? 1.f : -1.f, K = bStern ? 0.f : (I / 2) / 9.f;
			const float Beat = FMath::Sin(float(FMath::Fmod(Now * (3.1 + (I % 5) * 0.6) + I * 1.9, 6.2832)));
			const float Half = (bStern ? 95.f : FMath::Lerp(105.f, 60.f, K)) * (0.55f + 0.5f * Fast) * (1.f + 0.14f * Beat);
			const float Rise = (bStern ? 26.f : FMath::Lerp(92.f, 24.f, FMath::Sqrt(K))) * (0.35f + 0.75f * Fast) * (1.f + 0.20f * Beat);
			const FVector At = bStern ? FVector(Tip.Pos, 0) - Fore * (Long * 1.01 + (I - 20) / 2 * 70.0) + Side * (W * Beam * 0.2)
				: FVector(Tip.Pos, 0) - Fore * (Long * 0.46 * K - 25.0) + Side * (W * (Beam * 0.5 * FMath::Min(K * 2.6f + 0.05f, 1.f) + 25.0 + 60.0 * K));
			FFortSprite& S = Put(At + FVector(0, 0, Rise * 0.55), Half, SprayCell + 0.35f + 0.30f * Beat);
			S.NextCell = SprayCell + 1.f;
			S.Axis = FVector3f(Side * (W * Rise * 0.35)) + FVector3f(0, 0, Rise);
			S.Tint = FLinearColor(0.86f, 0.90f, 0.92f, (bStern ? 0.42f : FMath::Lerp(0.62f, 0.16f, K)) * FMath::Min(Fast * 1.4f, 1.f) * Fade);
			S.Soft = 20.f;
			S.bMirror = I % 4 < 2;
		}
	}

	TArray<FFortWakeLine> Lines;
	for (auto It = Fx->Trails.CreateIterator(); It; ++It)
	{
		FTrail& T = It.Value();
		int32 Old = 0;
		while (Old < T.Points.Num() - 1 && Now - T.Points[Old + 1].Time > WakeAge) ++Old;
		if (Old) T.Points.RemoveAt(0, Old, EAllowShrinking::No);
		if (Now - T.Seen > WakeAge || T.Points.Num() < 2) { if (Now - T.Seen > 1.0) It.RemoveCurrent(); continue; }
		FFortWakeLine& L = Lines.AddDefaulted_GetRef();
		L.Beam = T.Beam;
		L.Length = T.Length;
		auto Point = [&](const FTrail::FPoint& P, double Plus)
		{
			L.Points.Add({ FVector2f(P.Pos + P.Dir * Plus * 100.0 - FVector2D(Base)), FVector2f(P.Dir), float((T.Along - P.Along) * 0.01 - Plus), float(FMath::Max(Now - P.Time, 0.0)), P.Fast });
		};
		Point(T.Points.Last(), 6.0);      // before the bow, for the water that is seen past it
		for (int32 I = T.Points.Num() - 1; I >= 0; --I) Point(T.Points[I], 0.0);
	}
	{
		TArray<FFortFightFx::FLight> Flashes;
		Fx->Fight->Tick(Dt, Eye, Base, bFloodsInMap, List, Fire, Flashes);
		if (UFootFight* Foot = GetWorld()->GetSubsystem<UFootFight>()) Foot->Sprites(Dt, Eye, Base, List);
		for (const FFortFightFx::FLight& L : Flashes) Gleams.Add_GetRef({ L.Pos, L.Color, L.Candela * Lamps, L.Radius }).Near = 600.f;
	}
	if (Lamps < 0.05f) Gleams.Reset();
	const bool bAny = List.Num() > 0 || Fire.Num() > 0 || Lines.Num() > 0 || Gleams.Num() > 0;
	if (bAny) Prepare();
	if (Sprites && (bAny || Fx->bShown))
	{
		if (Look)
		{
			// light of the moment, the same course of the sun as AFlightDayNight
			const float Day = (AFlightDayNight::Hour - 12.0545f) / 12.f * PI;
			const float Elev = 90.f - FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(0.94f * FMath::Cos(Day) + 0.0266f, -1.f, 1.f)));
			const float Az = PI + FMath::Atan2(FMath::Sin(Day), 0.35f * FMath::Cos(Day) + 0.1f), E = FMath::DegreesToRadians(Elev);
			const FVector Sun(FMath::Cos(E) * FMath::Cos(Az), FMath::Cos(E) * FMath::Sin(Az), FMath::Sin(E));
			const float Up = Ramp(Elev, -2.f, 7.f), High = Ramp(Elev, 0.f, 20.f), Dusk = Ramp(Elev, -13.f, 4.f);
			const FLinearColor SunC = FMath::Lerp(FLinearColor(1.f, 0.40f, 0.13f), FLinearColor(1.f, 0.96f, 0.90f), High) * (3.1f * Up * FMath::Lerp(0.45f, 1.f, High));
			const FLinearColor SkyC = FMath::Lerp(FLinearColor(0.35f, 0.42f, 0.62f), FLinearColor(0.62f, 0.85f, 1.18f), High) * FMath::Lerp(0.14f, 1.f, Dusk * FMath::Lerp(0.42f, 1.f, High));
			Look->SetVectorParameterValue(TEXT("SunDir"), FLinearColor(Sun));
			Look->SetVectorParameterValue(TEXT("SunCol"), SunC);
			Look->SetVectorParameterValue(TEXT("SkyCol"), SkyC);
			if (WakeLook)
			{
				WakeLook->SetVectorParameterValue(TEXT("SunDir"), FLinearColor(Sun));
				WakeLook->SetVectorParameterValue(TEXT("SunCol"), SunC);
				WakeLook->SetVectorParameterValue(TEXT("SkyCol"), SkyC);
			}
			Look->SetScalarParameterValue(TEXT("Fire"), FMath::Lerp(3.4f, 6.f, High * Up));      // the eye is wider open in the dark
		}
		Sprites->Show(MoveTemp(List));
		if (Flames && (Fire.Num() || Fx->bFire)) { Fx->bFire = Fire.Num() > 0; Flames->Show(MoveTemp(Fire)); }
		if (Wakes && (Lines.Num() || Fx->bWake)) { Fx->bWake = Lines.Num() > 0; Wakes->Show(MoveTemp(Lines)); }
		Fx->bShown = bAny;
	}

	// Light on the surroundings. All lamps through M_FortGlow; from Hoch upwards the nearest ones are real lights with shadows, and the two change over with the distance.
	if (!Glows) return;
	if (LampMap)
	{
		const double Out = FMath::Max3(FMath::Abs(Eye.X - MapMid.X) - MapX * 50.0, FMath::Abs(Eye.Y - MapMid.Y) - MapY * 50.0, 0.0);
		const float Strength = Lamps < 0.05f ? 0.f : Lamps * (1.f - Ramp(float(Out), 1100.f * M, 1800.f * M));
		if (Strength > 0.f)
		{
			const int32 Key = Fx->Sources.Num() * 2 + (bFloodsInMap ? 1 : 0);
			if (Fx->MapKey != Key)
			{
				Fx->MapKey = Key;
				UTexture2D* Cold = nullptr;
				LampTexture = MakeLampMap(GetWorld(), Fx->Sources, bFloodsInMap, Cold);
				ColdTexture = Cold;
				MapLook->SetTextureParameterValue(TEXT("Lamps"), LampTexture);
				MapLook->SetTextureParameterValue(TEXT("Cold"), ColdTexture);
			}
		}
		if (Strength > 0.f || Fx->bMapShown)
		{
			TArray<FFortGlow> One;
			if (Strength > 0.f)
			{
				FFortGlow& S = One.AddDefaulted_GetRef();
				S.Pos = FVector3f(MapMid - Base);
				S.Dir = FVector3f(0, 0, 0);
				S.Color = FLinearColor::White;
				S.Candela = Strength * (bFloodsInMap ? 1.7f : 2.6f);
				S.Radius = MapY * 50.f;
			}
			Fx->bMapShown = One.Num() > 0;
			LampMap->Show(MoveTemp(One));
		}
	}
	Gleams.RemoveAll([](const FGleam& G) { return G.bMap; });
	Gleams.Sort([&](const FGleam& A, const FGleam& B) { return FVector::DistSquared(A.Pos, Eye) < FVector::DistSquared(B.Pos, Eye); });
	TArray<FFortGlow> Shown;
	int32 NumPoint = 0, NumSpot = 0;
	for (const FGleam& G : Gleams)
	{
		const float Dist = float(FVector::Dist(G.Pos, Eye));
		const bool bCone = !G.Dir.IsZero();
		float Real = 0.f;
		if (G.bShadow && NumPoint + NumSpot < MaxLights && (Real = 1.f - Ramp(Dist, 70.f * M, 110.f * M)) > 0.f)
		{
			UPointLightComponent* L = nullptr;
			const int32 N = bCone ? NumSpot++ : NumPoint++;
			if (bCone ? Spots.IsValidIndex(N) : Lights.IsValidIndex(N)) L = bCone ? static_cast<UPointLightComponent*>(Spots[N]) : Lights[N].Get();
			else
			{
				if (bCone) { USpotLightComponent* New = NewObject<USpotLightComponent>(Holder); New->SetInnerConeAngle(ConeIn); New->SetOuterConeAngle(ConeOut); Spots.Add(New); L = New; }
				else { L = NewObject<UPointLightComponent>(Holder); Lights.Add(L); }
				L->SetMobility(EComponentMobility::Movable);
				L->IntensityUnits = ELightUnits::Candelas;
				L->SetCastShadows(true);
				L->SetSourceRadius(bCone ? 15.f : 12.f);
				if (bCone) { L->SetUseInverseSquaredFalloff(false); L->SetLightFalloffExponent(2.f); }      // lux, as M_FortGlow does it
				L->SetAffectGlobalIllumination(false);
				L->SetupAttachment(Sprites);
				L->SetUsingAbsoluteLocation(true);
				L->SetUsingAbsoluteRotation(true);
				L->RegisterComponent();
			}
			if (!L->GetComponentLocation().Equals(G.Pos, 1.0) || (bCone && !L->GetComponentRotation().Vector().Equals(G.Dir, 0.002))) L->SetWorldLocationAndRotation(G.Pos, bCone ? G.Dir.Rotation() : FRotator::ZeroRotator);
			L->SetAttenuationRadius(G.Radius);
			L->SetLightColor(G.Color);
			L->SetIntensity(G.Candela * Real);
			if (!L->IsVisible()) L->SetVisibility(true);
		}
		if (Real > 0.99f || Shown.Num() >= 110) continue;
		FFortGlow& S = Shown.AddDefaulted_GetRef();
		S.Pos = FVector3f(G.Pos - Base);
		S.Dir = FVector3f(G.Dir);
		S.Color = G.Color;
		S.Candela = G.Candela * (1.f - Real);
		S.Radius = G.Radius;
		S.Near = G.Near;
		if (bCone) { S.CosIn = FMath::Cos(FMath::DegreesToRadians(ConeIn)); S.CosOut = FMath::Cos(FMath::DegreesToRadians(G.Out)); }
	}
	for (int32 I = NumPoint; I < Lights.Num(); ++I) if (Lights[I]->IsVisible()) Lights[I]->SetVisibility(false);
	for (int32 I = NumSpot; I < Spots.Num(); ++I) if (Spots[I]->IsVisible()) Spots[I]->SetVisibility(false);
	if (Shown.Num() || Fx->bGlow) { Fx->bGlow = Shown.Num() > 0; Glows->Show(MoveTemp(Shown)); }
}

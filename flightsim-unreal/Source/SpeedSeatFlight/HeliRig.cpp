#include "HeliRig.h"
#include "CanvasPen.h"
#include "FlightMap.h"
#include "FortState.h"
#include "HeliAim.h"
#include "HeliModel.h"
#include "HudText.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

const FVector UHeliRig::Eye(302.f, 0.f, 56.f);

namespace
{
	enum EHeliPart { HAirframe, HGlass, HRadome, HStabilator, HTurret, HBarrel, HSight, HWheelL, HWheelR, HWheelT, HCockpit, HScreens, HStick, HCollective, HPilotRear, HPilotFront, HPilotLap, HHandStick, HHandLever,
		HTailRotor, HTailBlur, HHub, HBlur, HBlade0, HMissile0 = HBlade0 + 4, NumHeliParts = HMissile0 + 8 };
	// places from Tools/build_apache.py (apache_parts.json), cm, UE axes: the left side is at negative Y
	struct FHeliPart { const TCHAR* Name; FVector Loc; };
	const FVector HeliMastAt(0, 0, 205), HeliGunAt(295, 0, -106), HeliGunPivot(2, 0, -32);
	const FHeliPart HeliParts[HHub] = {
		{ TEXT("Airframe"), FVector(0, 0, 0) }, { TEXT("Glass"), FVector(0, 0, 0) }, { TEXT("Radome"), HeliMastAt }, { TEXT("Stabilator"), FVector(-915, 0, 12) },
		{ TEXT("GunTurret"), HeliGunAt }, { TEXT("GunBarrel"), HeliGunAt + HeliGunPivot }, { TEXT("Sight"), FVector(480, 0, -28) },
		{ TEXT("MainWheel"), FVector(105, -102, -162) }, { TEXT("MainWheel"), FVector(105, 102, -162) }, { TEXT("TailWheel"), FVector(-945, 0, -128) },
		{ TEXT("Cockpit"), FVector(0, 0, 0) }, { TEXT("Screens"), FVector(0, 0, 0) }, { TEXT("Stick"), FVector(320, 0, -42) }, { TEXT("Collective"), FVector(278, -31, -28) },
		{ TEXT("PilotRear"), FVector(0, 0, 0) }, { TEXT("PilotFront"), FVector(0, 0, 0) },
		{ TEXT("PilotLap"), FVector(0, 0, 0) }, { TEXT("HandStick"), FVector(320, 0, -42) }, { TEXT("HandLever"), FVector(278, -31, -28) },      // what the player sees of himself
		{ TEXT("TailRotor"), FVector(-895, -72, 162) }, { TEXT("TailBlur"), FVector(-895, -72, 162) },
	};
	// left and right in turn, outer ones first: the last of the list leaves last
	const FVector HeliMissileAt[8] = { FVector(-12, -181, -121.5), FVector(-12, 181, -121.5), FVector(-12, -143, -121.5), FVector(-12, 143, -121.5),
		FVector(-12, -181, -87.5), FVector(-12, 181, -87.5), FVector(-12, -143, -87.5), FVector(-12, 143, -87.5) };
	constexpr float BarrelCm = 147.f, WheelRadius = 0.33f;
	constexpr float BlurFrom = 0.55f;          // share of the flying speed from which on the blades are only a shimmer
	constexpr int32 NumHeliPuffs = 120;
	constexpr float HScreenPx = 512.f;

	const FLinearColor HGreen(0.06f, 0.82f, 0.16f), HCyan(0.06f, 0.55f, 0.80f), HWhite(0.75f, 0.78f, 0.80f), HYellow(0.86f, 0.62f, 0.06f), HRed(0.9f, 0.05f, 0.03f), HEdge(0.10f, 0.13f, 0.145f), HDark(0.0015f, 0.003f, 0.004f);

	float HeliFade(float X, float A, float B) { return FMath::SmoothStep(A, B, X); }

	struct FHeliText { FString S; float X, Y, Px; FLinearColor Col; float Align; };
	FCanvasPen HPen;                // game thread only, emptied by every picture
	TArray<FHeliText> HTexts;
	void HText(const FString& S, float X, float Y, float Px, const FLinearColor& Col, float Align = 0.f) { HTexts.Add({ S, X, Y, Px, Col, Align }); }
	void HPoly(const TArray<FVector2D>& P, const FLinearColor& Col) { for (int32 i = 1; i + 1 < P.Num(); ++i) HPen.Tri(P[0], P[i], P[i + 1], Col); }
	void HeliArc(const FVector2D& O, float R, float A0, float A1, const FLinearColor& Col, float W)
	{
		const int32 N = FMath::Max(2, FMath::CeilToInt32(FMath::Abs(A1 - A0) / 10.f));
		FVector2D Last = FVector2D::ZeroVector;
		for (int32 i = 0; i <= N; ++i)
		{
			const float A = FMath::DegreesToRadians(FMath::Lerp(A0, A1, float(i) / N));      // 0 = up, clockwise
			const FVector2D P = O + FVector2D(FMath::Sin(A), -FMath::Cos(A)) * R;
			if (i) HPen.Line(Last, P, Col, W);
			Last = P;
		}
	}
}

UHeliRig::UHeliRig()
{
	PrimaryComponentTick.bCanEverTick = false;
}

FVector UHeliRig::Muzzle(float Yaw, float Pitch)
{
	const FQuat Turn = FRotator(0.f, Yaw, 0.f).Quaternion();
	return HeliGunAt + Turn.RotateVector(HeliGunPivot) + FRotator(Pitch, Yaw, 0.f).Vector() * BarrelCm;
}

void UHeliRig::Build()
{
	AActor* Owner = GetOwner();
	auto Load = [](const TCHAR* Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Apache/SM_Apache_%s.SM_Apache_%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	};
	auto Scene = [&](const TCHAR* Name, USceneComponent* At)
	{
		USceneComponent* C = NewObject<USceneComponent>(Owner, Name);
		C->SetupAttachment(At);
		C->RegisterComponent();
		return C;
	};
	Mast = Scene(TEXT("Heli_Mast"), this);
	Mast->SetRelativeLocation(HeliMastAt);
	Rotor = Scene(TEXT("Heli_Rotor"), Mast);
	for (int32 i = 0; i < NumHeliParts; ++i)
	{
		const TCHAR* Name = i < HHub ? HeliParts[i].Name : i == HHub ? TEXT("Hub") : i == HBlur ? TEXT("RotorBlur") : i < HMissile0 ? TEXT("Blade") : TEXT("Missile");
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner, *FString::Printf(TEXT("Heli_%d_%s"), i, Name));
		C->SetupAttachment(i == HBlur ? Mast.Get() : i == HHub || (i >= HBlade0 && i < HMissile0) ? Rotor.Get() : this);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetStaticMesh(Load(Name));
		if (i < HHub) C->SetRelativeLocation(HeliParts[i].Loc);
		if (i == HWheelR) C->SetRelativeRotation(FRotator(0.f, 180.f, 0.f));
		if (i >= HMissile0) C->SetRelativeLocation(HeliMissileAt[i - HMissile0]);
		if (i == HBlur || i == HTailBlur || i == HGlass || i == HScreens)
		{
			C->SetCastShadow(false);
			C->bAffectDynamicIndirectLighting = false;
			C->bAffectDistanceFieldLighting = false;
		}
		C->RegisterComponent();
		Parts.Add(C);
	}
	bOwnShape = Parts[HAirframe]->GetStaticMesh() != nullptr;
	if (!bOwnShape)
	{
		UE_LOG(LogTemp, Warning, TEXT("Apache: /Game/Flight/Apache is not imported (Tools/build_apache.py, SSF_ONLY=apache), showing boxes"));
		auto Box = [&](int32 Part, const TCHAR* Shape, const FVector& Loc, const FVector& Scale)
		{
			Parts[Part]->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Shape, nullptr, LOAD_NoWarn | LOAD_Quiet));
			Parts[Part]->SetRelativeLocation(Loc);
			Parts[Part]->SetRelativeScale3D(Scale);
		};
		Box(HAirframe, TEXT("/Engine/BasicShapes/Sphere.Sphere"), FVector(60, 0, 0), FVector(9.5f, 1.5f, 2.2f));
		Box(HStabilator, TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(-600, 0, 40), FVector(7.f, 0.5f, 0.6f));
		Box(HHub, TEXT("/Engine/BasicShapes/Cube.Cube"), FVector::ZeroVector, FVector(14.6f, 0.5f, 0.05f));
	}
	if (const int32 Idx = Parts[HScreens]->GetMaterialIndex(TEXT("M_ApacheScreen")); Idx != INDEX_NONE)
	{
		ScreenMat = Parts[HScreens]->CreateDynamicMaterialInstance(Idx);
		Screen = UKismetRenderingLibrary::CreateRenderTarget2D(Owner, int32(HScreenPx) * 2, int32(HScreenPx), RTF_RGBA8_SRGB, FLinearColor::Black);
		if (ScreenMat && Screen) ScreenMat->SetTextureParameterValue(TEXT("Screen"), Screen);
	}
	CockpitFill = NewObject<UPointLightComponent>(Owner, TEXT("Heli_CockpitFill"));
	CockpitFill->SetupAttachment(this);
	CockpitFill->SetRelativeLocation(FVector(316.f, 0.f, 56.f));
	CockpitFill->SetCastShadows(false);
	CockpitFill->SetLightColor(FLinearColor(1.f, 0.97f, 0.92f));
	CockpitFill->SetAttenuationRadius(190.f);
	CockpitFill->SetVisibility(false);
	CockpitFill->RegisterComponent();
	Lamp = NewObject<USpotLightComponent>(Owner, TEXT("Heli_Lamp"));
	Lamp->SetupAttachment(this);
	Lamp->SetRelativeLocationAndRotation(FVector(250.f, 0.f, -115.f), FRotator(-35.f, 0.f, 0.f));
	Lamp->SetIntensityUnits(ELightUnits::Candelas);
	Lamp->SetInnerConeAngle(12.f);
	Lamp->SetOuterConeAngle(30.f);
	Lamp->SetAttenuationRadius(12000.f);
	Lamp->SetLightColor(FLinearColor(1.f, 0.95f, 0.86f));
	Lamp->SetCastShadows(false);
	Lamp->SetVisibility(false);
	Lamp->RegisterComponent();

	// dust: the jeep's picture, each puff a card turned to the camera
	WindMesh = NewObject<UProceduralMeshComponent>(Owner, TEXT("Heli_Wind"));
	WindMesh->SetupAttachment(this);
	WindMesh->SetUsingAbsoluteLocation(true);
	WindMesh->SetUsingAbsoluteRotation(true);
	WindMesh->SetUsingAbsoluteScale(true);
	WindMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WindMesh->SetGenerateOverlapEvents(false);
	WindMesh->SetCastShadow(false);
	WindMesh->bAffectDynamicIndirectLighting = false;
	WindMesh->bAffectDistanceFieldLighting = false;
	WindMesh->RegisterComponent();
	TArray<int32> Tris;
	for (int32 V = 0; V < NumHeliPuffs * 4; V += 4) Tris.Append({ V, V + 1, V + 2, V, V + 2, V + 3 });
	TArray<FVector> P, N;
	TArray<FVector2D> Uv;
	TArray<FLinearColor> C;
	P.SetNumZeroed(NumHeliPuffs * 4);
	N.Init(FVector::UpVector, NumHeliPuffs * 4);
	Uv.SetNumZeroed(NumHeliPuffs * 4);
	C.Init(FLinearColor(0, 0, 0, 0), NumHeliPuffs * 4);
	WindMesh->CreateMeshSection_LinearColor(0, P, Tris, N, Uv, C, TArray<FProcMeshTangent>(), false, false);
	if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/Jeep/Car/M_JeepDust.M_JeepDust"), nullptr, LOAD_NoWarn | LOAD_Quiet)) WindMesh->SetMaterial(0, Mat);
	else bWindLook = false;
	WindMesh->SetTranslucentSortPriority(2);
	Puffs.SetNum(NumHeliPuffs);
}

void UHeliRig::SetShown(bool bShow)
{
	if (bShow && Parts.Num() == 0) Build();
	bShown = bShow;
	TArray<UTexture*> Used;
	for (UStaticMeshComponent* C : Parts)
	{
		C->SetHiddenInGame(!bShow);
		if (bShow) C->GetUsedTextures(Used, EMaterialQualityLevel::High);
	}
	// the player sits in it at once: its two pictures are read now, so that they are sharp in the first frame (as in the Eurofighter)
	for (UTexture* T : TSet<UTexture*>(Used))
	{
		if (UTexture2D* T2 = Cast<UTexture2D>(T); T2 && T2->GetName().StartsWith(TEXT("T_Apache")))
		{
#if WITH_EDITOR
			T2->BlockOnAnyAsyncBuild();
#endif
			T2->SetForceMipLevelsToBeResident(20.f);
			T2->WaitForStreaming();
		}
	}
	if (WindMesh) WindMesh->SetHiddenInGame(!bShow);
	if (!bShow && CockpitFill) { CockpitFill->SetVisibility(false); Lamp->SetVisibility(false); }
	for (FPuff& P : Puffs) P.Life = 0.f;
}

void UHeliRig::Animate(float Dt, const FHeliModel& M, const FHeliAim& Aim, bool bCockpitView, float NightFactor, int32 MissilesLeft)
{
	if (!bShown || Parts.Num() == 0) return;
	const float K = FMath::Clamp(Dt * 10.f, 0.f, 1.f);

	// ---- main rotor: anticlockwise seen from above. Fast blades are a disc with a slow shimmer, as a camera sees them
	Turning = M.bCrashed ? Turning * FMath::Exp(-2.5f * Dt) : M.RotorSpeed;      // the wreck's rotor runs out
	Spin = FMath::Fmod(Spin + Turning * FHeliModel::RotorRate * Dt, 2.f * PI);
	BlurSpin = FMath::Fmod(BlurSpin + Turning * 2.3f * Dt, 2.f * PI);
	Cone += ((Turning > 0.3f ? M.Coning : 0.f) - Cone) * K;
	Mast->SetRelativeRotation(FRotator(-FMath::RadiansToDegrees(M.DiscPitch), 0.f, FMath::RadiansToDegrees(M.DiscRoll)));
	Rotor->SetRelativeRotation(FRotator(0.f, -FMath::RadiansToDegrees(Spin), 0.f));
	const bool bBlur = bOwnShape && Turning > BlurFrom;
	const float Flap = -2.5f + 6.f * Cone;      // hang down when they stand, bend up when they carry
	for (int32 i = 0; i < 4; ++i)
	{
		UStaticMeshComponent* B = Parts[HBlade0 + i];
		// not SetVisibility(false): their shadow goes on turning under the disc, with its slow shimmer. At the real speed a blade throws it on the
		// fuselage for one picture in three, and the instrument panel flashed to half its brightness; inside the cockpit there is none
		B->SetCastShadow(!(bBlur && bCockpitView));
		B->SetRenderInMainPass(!bBlur);
		B->SetRenderInDepthPass(!bBlur);
		B->SetRelativeRotation(FRotator(0.f, 90.f * i + (bBlur ? FMath::RadiansToDegrees(Spin - BlurSpin) : 0.f), 0.f).Quaternion() * FRotator(Flap, 0.f, 0.f).Quaternion());
	}
	Parts[HBlur]->SetVisibility(bBlur);
	Parts[HBlur]->SetRelativeRotation(FRotator(0.f, -FMath::RadiansToDegrees(BlurSpin), 0.f));
	Parts[HBlur]->SetRelativeScale3D(FVector(1.f, 1.f, FMath::Clamp(0.4f + 1.2f * Cone, 0.3f, 2.f)));

	// ---- tail rotor
	TailSpeed += ((M.bTailLost ? 0.12f : Turning) - TailSpeed) * FMath::Clamp(Dt * 2.f, 0.f, 1.f);
	TailSpin = FMath::Fmod(TailSpin + TailSpeed * FHeliModel::RotorRate * FHeliModel::TailGear * Dt, 2.f * PI);
	const bool bTailBlur = bOwnShape && TailSpeed > 0.35f;
	Parts[HTailRotor]->SetVisibility(!bTailBlur);
	Parts[HTailBlur]->SetVisibility(bTailBlur);
	Parts[HTailRotor]->SetRelativeRotation(FQuat(FVector(0, 1, 0), TailSpin));
	Parts[HTailBlur]->SetRelativeRotation(FQuat(FVector(0, 1, 0), BlurSpin * 1.7f));

	// ---- what moves with the flight
	const float V = float(M.VelBody.X);
	Tail += (FMath::GetMappedRangeValueClamped(FVector2f(8.f, 45.f), FVector2f(24.f, -3.f), V) - Tail) * FMath::Clamp(Dt * 3.f, 0.f, 1.f);
	if (bOwnShape) Parts[HStabilator]->SetRelativeRotation(FRotator(Tail, 0.f, 0.f));
	if (M.bOnGround) WheelSpin = FMath::Fmod(WheelSpin + V * Dt / WheelRadius, 2.f * PI * 20.f);
	const FQuat Roll(FVector(0, 1, 0), WheelSpin);
	Parts[HWheelL]->SetRelativeRotation(Roll);
	Parts[HWheelR]->SetRelativeRotation(Roll * FRotator(0.f, 180.f, 0.f).Quaternion());
	Parts[HWheelT]->SetRelativeRotation(FQuat(FVector(0, 1, 0), WheelSpin * 1.6f));

	// ---- gun and sight
	float Yaw, Pitch;
	Aim.Turret(M.Attitude, Yaw, Pitch);
	Parts[HTurret]->SetRelativeRotation(FRotator(0.f, Yaw, 0.f));
	Parts[HBarrel]->SetRelativeLocationAndRotation(HeliGunAt + FRotator(0.f, Yaw, 0.f).RotateVector(HeliGunPivot), FRotator(Pitch, Yaw, 0.f));
	Parts[HSight]->SetRelativeRotation(FRotator(0.f, FMath::Clamp(Yaw, -90.f, 90.f), 0.f));
	for (int32 i = 0; i < 8; ++i) Parts[HMissile0 + i]->SetVisibility(8 - i <= MissilesLeft);

	// ---- cockpit
	StickX += (M.SurfacePitch - StickX) * K;
	StickY += (M.SurfaceRoll - StickY) * K;
	Lever += (M.Torque - Lever) * K;
	Parts[HStick]->SetRelativeRotation(FRotator(StickX * -10.f, 0.f, StickY * 10.f));
	Parts[HCollective]->SetRelativeRotation(FRotator(Lever * 14.f, 0.f, 0.f));
	Parts[HHandStick]->SetRelativeRotation(Parts[HStick]->GetRelativeRotation());
	Parts[HHandLever]->SetRelativeRotation(Parts[HCollective]->GetRelativeRotation());
	Parts[HPilotFront]->SetVisibility(!bCockpitView);
	for (int32 i : { int32(HPilotLap), int32(HHandStick), int32(HHandLever) }) Parts[i]->SetVisibility(bCockpitView);
	CockpitFill->SetVisibility(bCockpitView);
	CockpitFill->SetIntensity(FMath::Lerp(220.f, 2.5f, NightFactor));
	const bool bLit = NightFactor > 0.25f && !M.bCrashed;
	if (Lamp->IsVisible() != bLit) Lamp->SetVisibility(bLit);
	if (bLit) Lamp->SetIntensity(22000.f * NightFactor);
	if (bCockpitView && ScreenMat)
	{
		ScreenMat->SetScalarParameterValue(TEXT("Brightness"), FMath::Lerp(2.2f, 0.35f, NightFactor));
		if ((ScreenTimer -= Dt) <= 0.f)
		{
			ScreenTimer = FMath::Max(ScreenTimer + 1.f / 18.f, 0.f);
			DrawScreens(M);
		}
	}
	UpdateWind(Dt, M, NightFactor);
}

/** Left: how it flies. Right: the map with what the weapons see. */
void UHeliRig::DrawScreens(const FHeliModel& M)
{
	if (!Screen) return;
	float RollDeg, PitchDeg, Heading;
	M.GetEulerDeg(RollDeg, PitchDeg, Heading);
	const float Hdg = FMath::Fmod(Heading + 360.f, 360.f);
	const FVector Vel = M.VelWorld();
	const float Kmh = float(Vel.Size2D()) * 3.6f, Climb = -float(Vel.Z);
	const FGroundSample G = M.GroundQuery ? M.GroundQuery(M.PosNed) : FGroundSample();
	const float High = FMath::Max(0.f, float(G.GroundDown - M.PosNed.Z) - FHeliModel::HeliStand);
	const UFortState* Fort = UFortState::Get(this);

	UCanvas* C = nullptr;
	FVector2D Size;
	FDrawToRenderTargetContext Ctx;
	UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(this, Screen, C, Size, Ctx);
	if (!C) return;
	HTexts.Reset();

	// ---- right half first: what sticks out of the map is covered by the left one
	{
		const FFlightMap& Map = FFlightMap::Get();
		const float Range = Kmh > 120.f ? 2500.f : 1200.f;      // m from the centre to the edge
		const FVector2D O(HScreenPx * 1.5f, 268.f);
		FFlightMap::FView V;
		V.Min = FVector2D(HScreenPx, 0.f);
		V.Max = FVector2D(HScreenPx * 2.f, HScreenPx);
		V.Mid = O;
		V.N = M.PosNed.X;
		V.E = M.PosNed.Y;
		V.MPerPx = Range / 256.0;
		V.TurnDeg = Hdg;      // the nose points up
		HPen.Box(HScreenPx, 0, HScreenPx, HScreenPx, HDark);
		HPen.Flush(C);
		Map.DrawGround(C, V, 0.f, 1.f, 0.85f);
		Map.AddLines(HPen, V, 1.5f);
		for (const FFlightMap::FRunway& R : Map.Runways) Map.AddRunway(HPen, V, R, FLinearColor::White, 5.f);
		const FLinearColor Ring(0.42f, 0.50f, 0.52f);
		HeliArc(O, 100.f, 0.f, 360.f, Ring, 1.5f);
		HeliArc(O, 200.f, 0.f, 360.f, Ring, 2.f);
		auto Inside = [&](const FVector2D& P) { return P.X > HScreenPx + 14.f && P.X < HScreenPx * 2.f - 14.f && P.Y > 56.f && P.Y < 430.f; };
		if (Fort)
		{
			for (const FFortSite& S : Fort->Sites)
			{
				const FVector2D P = V.At(S.Pos.X * 0.01, S.Pos.Y * 0.01);
				if (!S.bAlive || !Fort->bHostile || !Inside(P)) continue;
				HPoly({ P + FVector2D(0, -11), P + FVector2D(10, 8), P + FVector2D(-10, 8) }, S.Id == Fort->Arms.Target ? HYellow : HRed);
			}
			if (!Fort->Arms.Aim.IsZero())
			{
				const FVector2D P = V.At(Fort->Arms.Aim.X * 0.01, Fort->Arms.Aim.Y * 0.01);
				if (Inside(P)) { HPen.Line(O, P, HGreen, 1.5f); HeliArc(P, 9.f, 0.f, 360.f, HGreen, 2.5f); }
			}
		}
		for (int32 k = 0; k < 4; ++k)
		{
			const double A = FMath::DegreesToRadians(k * 90.0 - Hdg);
			HText(k == 0 ? TEXT("N") : k == 1 ? TEXT("O") : k == 2 ? TEXT("S") : TEXT("W"), float(O.X + FMath::Sin(A) * 176.0), float(O.Y - FMath::Cos(A) * 176.0), 27.f, k ? HWhite : HYellow, 0.5f);
		}
		HPoly({ O + FVector2D(0, -20), O + FVector2D(13, 16), O + FVector2D(0, 7), O + FVector2D(-13, 16) }, HYellow);
		HPen.Box(HScreenPx, 0, HScreenPx, 46, HDark);
		HText(FString::Printf(TEXT("KURS %03d"), FMath::RoundToInt32(Hdg) % 360), HScreenPx + 12.f, 23.f, 30.f, HGreen);
		HText(FString::Printf(TEXT("%.1f KM"), Range * 0.001f), HScreenPx * 2.f - 12.f, 23.f, 30.f, HCyan, 1.f);
		HPen.Box(HScreenPx, 436, HScreenPx, 76, HDark);
		const FFortArms A = Fort ? Fort->Arms : FFortArms();
		const TCHAR* Names[4] = { TEXT("LENK"), TEXT("RAK"), TEXT("KANONE"), TEXT("FACKEL") };
		const int32 Load[4] = { A.Missiles, A.Rockets, A.Rounds, A.Flares };
		for (int32 k = 0; k < 4; ++k)
		{
			const float X = HScreenPx + 64.f + k * 128.f;
			HText(Names[k], X, 456.f, 21.f, HCyan, 0.5f);
			HText(A.bShown ? FString::FromInt(Load[k]) : FString(TEXT("-")), X, 489.f, 32.f, A.bShown && Load[k] == 0 ? HRed : HGreen, 0.5f);
		}
	}

	// ---- left half: horizon over the whole picture, speed, height, climb
	{
		const float PxDeg = 6.4f;
		const FVector2D P(256.f, 250.f);
		const float A = FMath::DegreesToRadians(-RollDeg);
		const FVector2D Right(FMath::Cos(A), FMath::Sin(A)), Down(-FMath::Sin(A), FMath::Cos(A));
		const FVector2D Hz = P + Down * FMath::Clamp(PitchDeg * PxDeg, -420.f, 420.f);
		// clipped at the edge of the display by hand: the halves of the plane as convex shapes
		auto Half = [&](const FVector2D& N, const FLinearColor& Col)
		{
			const FVector2D Q[4] = { FVector2D(0, 0), FVector2D(HScreenPx, 0), FVector2D(HScreenPx, HScreenPx), FVector2D(0, HScreenPx) };
			TArray<FVector2D> Out;
			for (int32 i = 0; i < 4; ++i)
			{
				const FVector2D& X = Q[i], & Y = Q[(i + 1) % 4];
				const double Dx = FVector2D::DotProduct(X - Hz, N), Dy = FVector2D::DotProduct(Y - Hz, N);
				if (Dx >= 0.0) Out.Add(X);
				if ((Dx >= 0.0) != (Dy >= 0.0)) Out.Add(X + (Y - X) * (Dx / (Dx - Dy)));
			}
			HPoly(Out, Col);
		};
		Half(-Down, FLinearColor(0.010f, 0.075f, 0.23f));
		Half(Down, FLinearColor(0.040f, 0.030f, 0.018f));
		HPen.Line(Hz - Right * 150.f, Hz + Right * 150.f, HWhite, 3.f);
		for (int32 D = -60; D <= 60; D += 10)
		{
			const float Y = (PitchDeg - D) * PxDeg;
			if (D == 0 || FMath::Abs(Y) > 128.f) continue;
			HPen.Line(P + Down * Y - Right * 46.f, P + Down * Y + Right * 46.f, HWhite, 2.f);
			const FVector2D T = P + Down * Y + Right * 68.f;
			HText(FString::FromInt(FMath::Abs(D)), float(T.X), float(T.Y), 21.f, HWhite, 0.5f);
		}
		HPen.Line(P + FVector2D(-92, 0), P + FVector2D(-34, 0), HYellow, 6.f);
		HPen.Line(P + FVector2D(34, 0), P + FVector2D(92, 0), HYellow, 6.f);
		HPen.Box(float(P.X) - 4.f, float(P.Y) - 4.f, 8.f, 8.f, HYellow);
		// where it drifts: a line from the middle, as in the real one
		const FVector2D Drift(FMath::Clamp(float(M.VelBody.Y) * 8.f, -110.f, 110.f), FMath::Clamp(float(-M.VelBody.X) * 8.f, -110.f, 110.f));
		if (Kmh < 60.f && Drift.Size() > 4.0) { HPen.Line(P, P + Drift, HGreen, 3.f); HPen.Disk(P + Drift, 6.f, HGreen); }
		auto Value = [&](float X, const TCHAR* Name, const FString& S, const FLinearColor& Col)
		{
			HPen.Box(X, 196, 112, 108, HEdge);
			HPen.Box(X + 2, 198, 108, 104, FLinearColor(0.f, 0.f, 0.f));
			HText(Name, X + 56.f, 218.f, 21.f, HCyan, 0.5f);
			HText(S, X + 56.f, 264.f, 46.f, Col, 0.5f);
		};
		Value(4.f, TEXT("KM/H"), FString::Printf(TEXT("%.0f"), Kmh), HGreen);
		Value(396.f, TEXT("METER"), FString::Printf(TEXT("%.0f"), High), High < 15.f && !M.bHeliLanded ? HYellow : HGreen);
		HPen.Box(0, 0, HScreenPx, 46, HDark);
		HText(M.bHeliLanded ? TEXT("GELANDET") : M.bTerrainHelp ? TEXT("GELÄNDE") : Kmh < 12.f ? TEXT("SCHWEBT") : TEXT("FLUG"), 12.f, 23.f, 28.f, M.bTerrainHelp ? HYellow : HGreen);
		HText(FString::Printf(TEXT("%03d"), FMath::RoundToInt32(Hdg) % 360), 256.f, 23.f, 34.f, HWhite, 0.5f);
		HText(FString::Printf(TEXT("%+.0f M/S"), Climb), 500.f, 23.f, 28.f, HWhite, 1.f);
		HPen.Box(0, 436, HScreenPx, 76, HDark);
		auto Bar = [&](float Y, const TCHAR* Name, float Part, const FLinearColor& Col)
		{
			HText(Name, 12.f, Y, 23.f, HWhite);
			HPen.Box(150, Y - 10.f, 270, 20, HEdge);
			HPen.Box(152, Y - 8.f, 266.f * FMath::Clamp(Part, 0.f, 1.f), 16, Col);
			HText(FString::Printf(TEXT("%.0f"), Part * 100.f), 500.f, Y, 25.f, HGreen, 1.f);
		};
		Bar(456.f, TEXT("ROTOR %"), M.RotorSpeed, M.RotorSpeed < 0.8f && !M.bHeliLanded ? HRed : HGreen);
		Bar(490.f, TEXT("LAST %"), M.Torque, M.Torque > 0.95f ? HYellow : HGreen);
		if (M.bTailLost)
		{
			HPen.Box(96, 96, 320, 64, HRed);
			HText(TEXT("HECKROTOR"), 256.f, 128.f, 46.f, FLinearColor::White, 0.5f);
		}
	}
	HPen.Flush(C);
	for (const FHeliText& T : HTexts) HudText::Draw(C, T.S, T.X, T.Y, T.Px * 0.95f, T.Col, HudText::EWeight::SemiBold, T.Align);
	HTexts.Reset();
	UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, Ctx);
}

/** The air it pushes down runs out over the ground in a ring and takes dust, grass or spray with it. */
void UHeliRig::UpdateWind(float Dt, const FHeliModel& M, float NightFactor)
{
	if (!WindMesh) return;
	WindMesh->SetVisibility(Dt > 0.f && bWindLook);      // parked: no cloud stays in the air
	if (Dt <= 0.f) return;
	const FVector At = GetComponentLocation();
	if ((LookTime -= Dt) <= 0.f)
	{
		LookTime = 0.12f;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(HeliWind), false, GetOwner());
		const bool bHit = GetWorld()->LineTraceSingleByObjectType(Hit, At, At - FVector(0, 0, 4000), FCollisionObjectQueryParams(ECC_WorldStatic), Q);
		GroundZ = bHit ? float(Hit.ImpactPoint.Z) : -1e6f;
		const UPrimitiveComponent* C = bHit ? Hit.GetComponent() : nullptr;
		GroundKind = !C ? 0 : C->ComponentHasTag(TEXT("JeepCourse")) ? 2 : C->GetClass()->GetName().Contains(TEXT("Landscape")) ? 1 : 0;
		if (GroundZ < 0.f && At.Z < 4000.0) { GroundZ = 0.f; GroundKind = 3; }
	}
	const float High = float(At.Z) - GroundZ, Power = FMath::Square(FMath::Clamp(Turning, 0.f, 1.f)) * (0.35f + 0.9f * FMath::Clamp(M.Torque, 0.f, 1.f)) * (1.f - HeliFade(High, 700.f, 2600.f)) * (1.f - 0.7f * HeliFade(float(M.VelBody.Size()), 8.f, 30.f));
	if (Power > 0.05f)
	{
		PuffDue += Dt * 55.f * FMath::Min(Power, 1.f);
		for (; PuffDue >= 1.f; PuffDue -= 1.f)
		{
			FPuff& P = Puffs[NextPuff];
			NextPuff = (NextPuff + 1) % NumHeliPuffs;
			const float A = Rnd.FRandRange(0.f, 2.f * PI), R = Rnd.FRandRange(350.f, 800.f);
			const FVector Out(FMath::Cos(A), FMath::Sin(A), 0.0);
			const bool bWater = GroundKind == 3;
			P.Pos = FVector(At.X, At.Y, GroundZ) + Out * R + FVector(0, 0, bWater ? 20.f : 35.f);
			P.Vel = Out * Rnd.FRandRange(900.f, 1500.f) * FMath::Min(Power + 0.3f, 1.f) + FVector(0, 0, Rnd.FRandRange(40.f, 190.f));
			P.Tint = (bWater ? FLinearColor(0.80f, 0.86f, 0.88f) : GroundKind == 2 ? FLinearColor(0.56f, 0.34f, 0.22f) : GroundKind == 1 ? FLinearColor(0.47f, 0.42f, 0.30f) : FLinearColor(0.48f, 0.46f, 0.42f)) * (Rnd.FRandRange(0.88f, 1.08f) * FMath::Lerp(1.f, 0.25f, NightFactor));
			P.Size = Rnd.FRandRange(90.f, 170.f);
			P.Age = 0.f;
			P.Life = Rnd.FRandRange(1.1f, 2.1f);
			P.Alpha = (GroundKind == 0 ? 0.18f : bWater ? 0.42f : 0.38f) * FMath::Min(Power, 1.f) * Rnd.FRandRange(0.6f, 1.f);
			P.Turn = Rnd.FRandRange(0.f, 2.f * PI);
			P.Cell = Rnd.RandRange(0, 2);
		}
	}
	else PuffDue = 0.f;

	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Cam) return;
	bool bAny = false;
	for (FPuff& P : Puffs) { P.Age += Dt; if (P.Age >= P.Life) P.Life = 0.f; else bAny = true; }
	if (!bAny && !bWindShown) return;
	bWindShown = bAny;
	const FRotationMatrix R(Cam->GetCameraRotation());
	const FVector Right = R.GetUnitAxis(EAxis::Y), Up = R.GetUnitAxis(EAxis::Z), Ahead = R.GetUnitAxis(EAxis::X), Viewer = Cam->GetCameraLocation();
	TArray<FVector> Pos, Nrm;
	TArray<FVector2D> Uv;
	TArray<FLinearColor> Col;
	Pos.Reserve(NumHeliPuffs * 4); Nrm.Reserve(NumHeliPuffs * 4); Uv.Reserve(NumHeliPuffs * 4); Col.Reserve(NumHeliPuffs * 4);
	for (FPuff& P : Puffs)
	{
		if (P.Life <= 0.f)
		{
			for (int32 k = 0; k < 4; ++k) { Pos.Add(At); Nrm.Add(FVector::UpVector); Uv.Add(FVector2D::ZeroVector); Col.Add(FLinearColor(0, 0, 0, 0)); }
			continue;
		}
		const float X = P.Age / P.Life;
		P.Vel = FMath::VInterpTo(P.Vel, FVector(40, 25, 60), Dt, 1.3f);
		P.Pos += P.Vel * Dt;
		const float S = P.Size * (1.f + 2.6f * FMath::Pow(X, 0.7f));
		// in front of the eyes it would be a wall
		const float Near = HeliFade(float(FVector::Dist(P.Pos, Viewer)), S + 60.f, S * 2.f + 500.f);
		const FLinearColor C(P.Tint.R, P.Tint.G, P.Tint.B, P.Alpha * HeliFade(P.Age, -0.01f, 0.18f) * FMath::Pow(1.f - X, 1.4f) * Near);
		const float Turn = P.Turn + 0.5f * P.Age;
		const FVector Ax = (Right * FMath::Cos(Turn) + Up * FMath::Sin(Turn)) * S, Ay = (Up * FMath::Cos(Turn) - Right * FMath::Sin(Turn)) * S;
		const FVector Q = P.Pos + FVector(0, 0, S * 0.3f), Bulge = Ahead * (-S * 0.7f);
		const FVector2D U((P.Cell % 2) * 0.5f, (P.Cell / 2) * 0.5f);
		Pos.Append({ Q - Ax - Ay, Q + Ax - Ay, Q + Ax + Ay, Q - Ax + Ay });
		for (const FVector& B : { Bulge - Ax - Ay, Bulge + Ax - Ay, Bulge + Ax + Ay, Bulge - Ax + Ay }) Nrm.Add(B.GetSafeNormal());
		Uv.Append({ U + FVector2D(0.004, 0.496), U + FVector2D(0.496, 0.496), U + FVector2D(0.496, 0.004), U + FVector2D(0.004, 0.004) });
		Col.Append({ C, C, C, C });
	}
	WindMesh->UpdateMeshSection_LinearColor(0, Pos, Nrm, Uv, Col, TArray<FProcMeshTangent>(), false);
}

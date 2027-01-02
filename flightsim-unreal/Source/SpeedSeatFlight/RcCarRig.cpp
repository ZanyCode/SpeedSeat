#include "RcCarRig.h"
#include "RcCarModel.h"
#include "FlightObstacles.h"
#include "FortLevel.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"
#include "Rendering/MotionVectorSimulation.h"

const FVector URcCarRig::Eye(-4.5f, 0.f, 10.5f);

namespace
{
	enum ECarMesh { CBody, CWheel, CArm, CShock, CAntenna, NumCarMeshes };
	const TCHAR* const CarMeshNames[NumCarMeshes] = { TEXT("Body"), TEXT("Wheel"), TEXT("Arm"), TEXT("Shock"), TEXT("Antenna") };
	enum ECarPart { PBody, PAntenna, PWheel0, PArm0 = PWheel0 + 4, PShock0 = PArm0 + 4, NumCarParts = PShock0 + 4 };
	int32 CarMeshOf(int32 Part) { return Part == PBody ? CBody : Part == PAntenna ? CAntenna : Part < PArm0 ? CWheel : Part < PShock0 ? CArm : CShock; }
	// positions from Tools/build_rccar.py (cm, UE axes; the left side is at negative Y)
	const FVector AntennaAt(-5.2f, -3.4f, 2.0f), LampAt(18.5f, 0.f, -1.9f);
	constexpr float HingeY = 2.6f, HingeZ = -3.4f, ShockX = 17.f, ShockY = 4.6f, ShockZ = 3.4f, ShockFootX = 16.2f, ShockFootAlong = 0.6f;
	constexpr float JeepScale = 0.42f / 3.9f;
	constexpr int32 NumCarPuffs = 110;

	float FadeIn(float X, float A, float B) { return FMath::SmoothStep(A, B, X); }

	UProceduralMeshComponent* MakeCard(USceneComponent* At, const TCHAR* Name, const TCHAR* Material, int32 NumQuads)
	{
		UProceduralMeshComponent* M = NewObject<UProceduralMeshComponent>(At->GetOwner(), Name);
		M->SetupAttachment(At);
		M->SetUsingAbsoluteLocation(true);
		M->SetUsingAbsoluteRotation(true);
		M->SetUsingAbsoluteScale(true);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->SetGenerateOverlapEvents(false);
		M->SetCastShadow(false);
		M->bAffectDynamicIndirectLighting = false;
		M->bAffectDistanceFieldLighting = false;
		M->RegisterComponent();
		TArray<int32> Tris;
		for (int32 V = 0; V < NumQuads * 4; V += 4) Tris.Append({ V, V + 1, V + 2, V, V + 2, V + 3 });
		TArray<FVector> P, N;
		TArray<FVector2D> Uv;
		TArray<FLinearColor> C;
		P.SetNumZeroed(NumQuads * 4);
		N.Init(FVector::UpVector, NumQuads * 4);
		Uv.SetNumZeroed(NumQuads * 4);
		C.Init(FLinearColor(0, 0, 0, 0), NumQuads * 4);
		M->CreateMeshSection_LinearColor(0, P, Tris, N, Uv, C, TArray<FProcMeshTangent>(), false, false);
		const FString Path = FString::Printf(TEXT("/Game/Flight/Jeep/Car/%s.%s"), Material, Material);      // the jeep's do for the small car too
		if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet)) M->SetMaterial(0, Mat);
		else M->SetVisibility(false);
		return M;
	}
}

URcCarRig::URcCarRig()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void URcCarRig::Build()
{
	auto Load = [](const FString& Path) { return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet); };
	for (const TCHAR* N : CarMeshNames) Meshes.Add(Load(FString::Printf(TEXT("/Game/Flight/RcCar/SM_RcCar_%s.SM_RcCar_%s"), N, N)));
	bOwnShape = Meshes[CBody] && Meshes[CWheel];
	if (!bOwnShape)
	{
		UE_LOG(LogTemp, Warning, TEXT("Radio-controlled car: /Game/Flight/RcCar is not imported (SSF_ONLY=rccar), showing a small jeep"));
		for (TObjectPtr<UStaticMesh>& S : Meshes) S = nullptr;
		Meshes[CBody] = Load(TEXT("/Game/Flight/Jeep/Car/SM_Jeep_Body.SM_Jeep_Body"));
		Meshes[CWheel] = Load(TEXT("/Game/Flight/Jeep/Car/SM_Jeep_Wheel.SM_Jeep_Wheel"));
	}
	AActor* Owner = GetOwner();
	for (int32 i = 0; i < NumCarParts; ++i)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner, *FString::Printf(TEXT("RcCar_%d"), i));
		C->SetupAttachment(this);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetStaticMesh(Meshes[CarMeshOf(i)]);
		C->bAffectDynamicIndirectLighting = false;
		C->bAffectDistanceFieldLighting = false;
		if (!bOwnShape) C->SetRelativeScale3D(FVector(JeepScale));
		C->SetLightingChannels(true, false, true);      // the third one: RoomLight
		C->RegisterComponent();
		Parts.Add(C);
	}
	Parts[PAntenna]->SetRelativeLocation(AntennaAt);
	Lamp = NewObject<USpotLightComponent>(Owner, TEXT("RcCarLamp"));
	Lamp->SetupAttachment(this);
	Lamp->SetRelativeLocationAndRotation(LampAt, FRotator(-3.f, 0.f, 0.f));
	Lamp->SetIntensityUnits(ELightUnits::Candelas);
	Lamp->SetInnerConeAngle(14.f);
	Lamp->SetOuterConeAngle(38.f);
	Lamp->SetAttenuationRadius(1400.f);
	Lamp->SetLightColor(FLinearColor(0.93f, 0.97f, 1.f));
	Lamp->SetCastShadows(false);
	Lamp->SetVisibility(false);
	Lamp->RegisterComponent();
	// the lamps in the rooms under the military island are painted into their walls and light nothing else: this one is for the car alone
	RoomLight = NewObject<UPointLightComponent>(Owner, TEXT("RcCarRoomLight"));
	RoomLight->SetupAttachment(this);
	RoomLight->SetUsingAbsoluteLocation(true);
	RoomLight->SetIntensityUnits(ELightUnits::Candelas);
	RoomLight->SetAttenuationRadius(400.f);
	RoomLight->SetSourceRadius(25.f);
	RoomLight->SetSpecularScale(0.6f);
	RoomLight->SetLightColor(FLinearColor(1.f, 0.90f, 0.74f));
	RoomLight->SetCastShadows(false);
	RoomLight->SetLightingChannels(false, false, true);
	RoomLight->SetVisibility(false);
	RoomLight->RegisterComponent();
	DustMesh = MakeCard(this, TEXT("RcCarDust"), TEXT("M_JeepDust"), NumCarPuffs);
	DustMesh->SetTranslucentSortPriority(2);
	ShadeMesh = MakeCard(this, TEXT("RcCarShade"), TEXT("M_JeepShade"), 1);
	ShadeMesh->SetTranslucentSortPriority(-1);
	Puffs.SetNum(NumCarPuffs);
	if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.MotionVectorSimulation"))) V->Set(1, ECVF_SetByCode);      // for the wheels, like the jeep's
}

void URcCarRig::SetShown(bool bShow)
{
	if (bShow && Parts.Num() == 0) Build();
	for (UStaticMeshComponent* C : Parts) C->SetHiddenInGame(!bShow);
	if (DustMesh) DustMesh->SetHiddenInGame(!bShow);
	if (ShadeMesh) ShadeMesh->SetHiddenInGame(!bShow);
	if (!bShow && Lamp) Lamp->SetVisibility(false);
	if (!bShow && RoomLight) RoomLight->SetVisibility(false);
	for (FPuff& P : Puffs) P.Life = 0.f;
	Whip = WhipVel = FVector2D::ZeroVector;
}

void URcCarRig::Animate(float Dt, const FRcCarModel& M, float NightFactor)
{
	if (Parts.Num() == 0) return;
	const float X = FRcCarModel::CarAxleX * 100.f, Y = FRcCarModel::CarTrackY * 100.f, Reach = Y - HingeY;
	for (int32 I = 0; I < 4; ++I)
	{
		// 0 front left, 1 front right, 2 rear left, 3 rear right; the outer side of wheel and arm points to the left
		const float Fwd = I < 2 ? 1.f : -1.f, Out = I % 2 ? 1.f : -1.f, Z = -(FRcCarModel::CarHubTop + M.WheelDrop[I]) * 100.f;
		const FQuat Side = FRotator(0.f, I % 2 ? 180.f : 0.f, 0.f).Quaternion();
		const FQuat Steer = FRotator(0.f, I < 2 ? M.SteerDeg : 0.f, 0.f).Quaternion(), Spin(FVector(0, 1, 0), M.WheelSpin[I]);
		UStaticMeshComponent* W = Parts[PWheel0 + I];
		const FTransform Before = W->GetComponentTransform();
		W->SetRelativeLocationAndRotation(FVector(Fwd * X, Out * Y, Z), Steer * Spin * Side);
		// told that it only moved along with the car, the renderer finds the round outline of the turning wheel again (JeepRig.cpp)
		if (FMath::Abs(M.VelBody.X) > 1.f && FVector::DistSquared(Before.GetLocation(), W->GetComponentLocation()) < FMath::Square(200.f))
			FMotionVectorSimulation::Get().SetPreviousTransform(W, FTransform(W->GetComponentQuat(), Before.GetLocation(), Before.GetScale3D()));
		if (!bOwnShape) continue;

		const float Rise = FMath::Asin(FMath::Clamp((Z - HingeZ) / Reach, -0.9f, 0.9f));
		const FVector Hinge(Fwd * X, Out * HingeY, HingeZ);
		Parts[PArm0 + I]->SetRelativeLocationAndRotation(Hinge, Side * FQuat(FVector(1, 0, 0), -Rise));
		const FVector Foot = Hinge + FVector(Fwd * (ShockFootX - X), Out * (Reach * ShockFootAlong * FMath::Cos(Rise) - 0.4f * FMath::Sin(Rise)), Reach * ShockFootAlong * FMath::Sin(Rise) + 0.4f * FMath::Cos(Rise));
		const FVector Up = FVector(Fwd * ShockX, Out * ShockY, ShockZ) - Foot;
		Parts[PShock0 + I]->SetRelativeTransform(FTransform(FRotationMatrix::MakeFromZX(Up, FVector::ForwardVector).ToQuat(), Foot, FVector(1.f, 1.f, FMath::Max(Up.Size(), 2.0) * 0.01)));
	}

	// the antenna: a soft spring that every bump and every change of speed sets swinging
	const FVector V = M.VelBody;
	if (Dt > 0.f)
	{
		const FVector Force = ((V - LastVel) / Dt + FVector::CrossProduct(M.Omega, V)).GetClampedToMaxSize(60.0);
		const FVector2D Push(Force.X + 0.35 * Force.Z, Force.Y);
		const int32 Steps = FMath::CeilToInt32(FMath::Min(Dt, 0.1f) * 120.f);
		const float H = FMath::Min(Dt, 0.1f) / Steps;
		for (int32 i = 0; i < Steps; ++i)
		{
			WhipVel += (Push * 850.0 - Whip * 360.0 - WhipVel * 5.0) * H;
			Whip += WhipVel * H;
		}
		if (Whip.SizeSquared() > 55.0 * 55.0) { Whip = Whip.GetSafeNormal() * 55.0; WhipVel *= 0.5; }
	}
	LastVel = V;
	Parts[PAntenna]->SetRelativeRotation(FRotator(8.f + Whip.X, 0.f, -Whip.Y));

	const bool bLit = NightFactor > 0.15f;
	if (Lamp->IsVisible() != bLit) Lamp->SetVisibility(bLit);
	if (bLit) Lamp->SetIntensity(70.f * NightFactor);
	LightIndoors(Dt);
	WriteShade(M);
	UpdateDust(Dt, M);
}

void URcCarRig::LightIndoors(float Dt)
{
	const FVector At = GetComponentLocation();
	if ((RoofTime -= Dt) <= 0.f)
	{
		RoofTime = 0.2f;
		bRoof = false;
		if (UFortLevel::IsNear(At))
		{
			// a room has a roof in every direction, a bridge or a parked lorry has not
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RcCarRoof), false, GetOwner());
			FHitResult Hit;
			bRoof = true;
			for (const FVector& D : { FVector(0, 0, 1), FVector(0.5, 0.3, 1), FVector(-0.5, 0.3, 1), FVector(0, -0.6, 1) })
				bRoof = bRoof && GetWorld()->LineTraceSingleByObjectType(Hit, At + FVector(0, 0, 8), At + D * 2500.0, FFlightObstacles::Solid(), Q);
		}
	}
	static float Full = 3.8f;      // cd
	static const bool bParam = FParse::Value(FCommandLine::Get(), TEXT("carroomlight="), Full);   // for tests
	(void)bParam;
	Indoors = FMath::FInterpConstantTo(Indoors, bRoof ? 1.f : 0.f, Dt, 1.6f);
	const bool bOn = Indoors > 0.f;
	if (RoomLight->IsVisible() != bOn) RoomLight->SetVisibility(bOn);
	if (!bOn) return;
	RoomLight->SetWorldLocation(At + FVector(25, -35, 120));
	RoomLight->SetIntensity(Full * Indoors);
}

void URcCarRig::WriteShade(const FRcCarModel& M)
{
	const FTransform T = GetComponentTransform();
	const float X = FRcCarModel::CarAxleX * 100.f, Y = FRcCarModel::CarTrackY * 100.f;
	FVector Foot[4];
	float Down = 0.f;
	for (int32 W = 0; W < 4; ++W)
	{
		Foot[W] = T.TransformPosition(FVector(W < 2 ? X : -X, W % 2 ? Y : -Y, -(FRcCarModel::CarHubTop + M.WheelDrop[W] + FRcCarModel::CarWheelR) * 100.f));
		if (M.WheelDown[W]) Down += 0.25f;
	}
	static const auto* Quality = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.ShadowQuality"));
	// the shadow map of Niedrig is far too coarse for a car of this size: there the card paints it, as for the jeep
	const bool bLow = Quality && Quality->GetInt() <= 0, bPaint = bLow && Down >= 0.5f && M.WaterDepth <= 0.f;
	if (bCastsShadow == bPaint)
	{
		bCastsShadow = !bPaint;
		for (UStaticMeshComponent* C : Parts) C->SetCastShadow(bCastsShadow);
	}
	const float Strength = M.WaterDepth > 0.f ? 0.f : Down * (bLow ? 1.f : GroundKind == 1 ? 0.4f : 0.9f);
	const FVector2D Ahead = FVector2D(T.GetUnitAxis(EAxis::X)).GetSafeNormal();
	const FVector Mid = (Foot[0] + Foot[1] + Foot[2] + Foot[3]) * 0.25, Along = (Foot[0] + Foot[1] - Foot[2] - Foot[3]) / (4.0 * X), Across = (Foot[1] + Foot[3] - Foot[0] - Foot[2]) / (4.0 * Y);
	const FVector Up = FVector::CrossProduct(Along, Across).GetSafeNormal() * 0.5;
	// the material knows the jeep in metres: half wheelbase 1.22, half track 0.78
	const FVector2D Size = bPaint ? FVector2D(3.6, 2.8) : FVector2D(2.4, 1.5), ToCm(X / 1.22, Y / 0.78);
	TArray<FVector> Pos, Nrm;
	TArray<FVector2D> Uv, Heading;
	TArray<FLinearColor> Col;
	for (const FVector2D& Corner : { FVector2D(1, -1), FVector2D(1, 1), FVector2D(-1, 1), FVector2D(-1, -1) })
	{
		const FVector2D C = Corner * Size;
		Pos.Add(Mid + Along * (C.X * ToCm.X) + Across * (C.Y * ToCm.Y) + Up);
		Uv.Add(C);
		Heading.Add(Ahead);
		Col.Add(FLinearColor(bPaint ? 1.f : 0.f, bLow ? 1.f : 0.3f, 1.f, Strength));
	}
	ShadeMesh->UpdateMeshSection_LinearColor(0, Pos, Nrm, Uv, Heading, TArray<FVector2D>(), TArray<FVector2D>(), Col, TArray<FProcMeshTangent>(), false);
}

void URcCarRig::UpdateDust(float Dt, const FRcCarModel& M)
{
	if (Dt <= 0.f) return;
	const FTransform T = GetComponentTransform();
	const FVector At = T.GetLocation();
	if (FVector::DistSquared(At, LastAt) > FMath::Square(FMath::Max(100.0, 5000.0 * Dt))) for (FPuff& P : Puffs) P.Life = 0.f;      // put somewhere else
	LastAt = At;
	const FVector Vel = T.TransformVectorNoScale(FVector(M.VelBody.X, M.VelBody.Y, -M.VelBody.Z)) * 100.0;
	const float Speed = float(Vel.Size()) * 0.01f, Slip = FMath::Clamp(M.SlipAmount, 0.f, 1.f);
	if ((LookTime -= Dt) <= 0.f)
	{
		LookTime = 0.15f;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RcCarGround), false, GetOwner());
		const bool bHit = GetWorld()->LineTraceSingleByObjectType(Hit, At, At - FVector(0, 0, 60), FCollisionObjectQueryParams(ECC_WorldStatic), Q);
		const UPrimitiveComponent* C = Hit.GetComponent();
		GroundKind = !bHit || !C ? 0 : C->ComponentHasTag(TEXT("JeepCourse")) ? 2 : C->GetClass()->GetName().Contains(TEXT("Landscape")) ? 1 : 0;
	}
	const bool bRear = M.WheelDown[2] || M.WheelDown[3];
	if (bRear && GroundKind > 0 && M.WaterDepth <= 0.f && Speed > 1.f)
	{
		Way += (Speed + Slip * 6.f) * Dt;
		const FVector Back = -Vel.GetSafeNormal();
		for (constexpr float Every = 0.16f; Way > Every; Way -= Every)
		{
			const int32 W = Rnd.RandRange(2, 3);
			if (!M.WheelDown[W]) continue;
			const float Power = FMath::Clamp(FadeIn(Speed, 1.f, 9.f) * 0.7f + Slip * 0.7f, 0.f, 1.2f);
			const FVector Foot = T.TransformPosition(FVector(-FRcCarModel::CarAxleX * 100.f, (W == 3 ? 1.f : -1.f) * FRcCarModel::CarTrackY * 100.f, -(FRcCarModel::CarHubTop + M.WheelDrop[W] + FRcCarModel::CarWheelR) * 100.f));
			FPuff& P = Puffs[NextPuff];
			NextPuff = (NextPuff + 1) % NumCarPuffs;
			// now and then a crumb that flies off, otherwise a small cloud
			const bool bGrit = Rnd.FRand() < 0.3f * Power;
			P.Pos = Foot + Back * Rnd.FRandRange(3.f, 10.f) + FVector(0, 0, 1);
			P.Vel = Vel * Rnd.FRandRange(0.1f, 0.35f) + FVector(Rnd.FRandRange(-25.f, 25.f), Rnd.FRandRange(-25.f, 25.f), bGrit ? Rnd.FRandRange(90.f, 200.f) : Rnd.FRandRange(12.f, 45.f));
			P.Tint = (bGrit ? FLinearColor(0.24f, 0.16f, 0.10f) : GroundKind == 2 ? FLinearColor(0.56f, 0.315f, 0.205f) : FLinearColor(0.46f, 0.39f, 0.27f)) * Rnd.FRandRange(0.88f, 1.08f);
			P.Size = bGrit ? 2.6f : Rnd.FRandRange(3.f, 5.5f) * (0.7f + 0.5f * Power);
			P.Age = 0.f;
			P.Life = bGrit ? Rnd.FRandRange(0.3f, 0.5f) : Rnd.FRandRange(0.7f, 1.4f);
			P.Alpha = bGrit ? 1.f : (GroundKind == 2 ? 1.f : 0.55f) * Power * Rnd.FRandRange(0.6f, 1.f);
			P.Turn = Rnd.FRandRange(0.f, 2.f * PI);
			P.Cell = bGrit ? 3 : Rnd.RandRange(0, 2);
		}
	}
	else Way = 0.f;

	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Cam) return;
	const FRotationMatrix R(Cam->GetCameraRotation());
	const FVector Right = R.GetUnitAxis(EAxis::Y), High = R.GetUnitAxis(EAxis::Z), Viewer = Cam->GetCameraLocation();
	bool bAny = false;
	for (FPuff& P : Puffs) { P.Age += Dt; if (P.Age >= P.Life) P.Life = 0.f; else bAny = true; }
	if (!bAny && !bDustShown) return;
	bDustShown = bAny;
	TArray<FVector> Pos, Nrm;
	TArray<FVector2D> Uv;
	TArray<FLinearColor> Col;
	Pos.Reserve(NumCarPuffs * 4); Nrm.Reserve(NumCarPuffs * 4); Uv.Reserve(NumCarPuffs * 4); Col.Reserve(NumCarPuffs * 4);
	for (FPuff& P : Puffs)
	{
		if (P.Life <= 0.f)
		{
			for (int32 K = 0; K < 4; ++K) { Pos.Add(At); Nrm.Add(FVector::UpVector); Uv.Add(FVector2D::ZeroVector); Col.Add(FLinearColor(0, 0, 0, 0)); }
			continue;
		}
		const bool bGrit = P.Cell == 3;
		const float X = P.Age / P.Life;
		if (bGrit) P.Vel.Z -= 981.f * Dt;
		else P.Vel = FMath::VInterpTo(P.Vel, FVector(30, 18, 8), Dt, 4.f);
		P.Pos += P.Vel * Dt;
		const float Size = P.Size * (bGrit ? 1.f : 1.f + 3.2f * FMath::Pow(X, 0.72f));
		const float Near = FadeIn(float(FVector::Dist(P.Pos, Viewer)), Size + 8.f, Size * 2.f + 45.f);
		const FLinearColor C(P.Tint.R, P.Tint.G, P.Tint.B, P.Alpha * FadeIn(P.Age, -0.01f, 0.05f) * FMath::Pow(1.f - X, 1.3f) * Near);
		const float Turn = P.Turn + (bGrit ? 9.f : 0.5f) * P.Age;
		const FVector Ax = (Right * FMath::Cos(Turn) + High * FMath::Sin(Turn)) * Size, Ay = (High * FMath::Cos(Turn) - Right * FMath::Sin(Turn)) * Size;
		const FVector Q = P.Pos + FVector(0, 0, bGrit ? 0.f : Size * 0.35f), Bulge = -R.GetUnitAxis(EAxis::X) * Size * 0.7f;
		const FVector2D U(P.Cell % 2 * 0.5f, P.Cell / 2 * 0.5f);
		Pos.Append({ Q - Ax - Ay, Q + Ax - Ay, Q + Ax + Ay, Q - Ax + Ay });
		for (const FVector& B : { Bulge - Ax - Ay, Bulge + Ax - Ay, Bulge + Ax + Ay, Bulge - Ax + Ay }) Nrm.Add(B.GetSafeNormal());
		Uv.Append({ U + FVector2D(0.004, 0.496), U + FVector2D(0.496, 0.496), U + FVector2D(0.496, 0.004), U + FVector2D(0.004, 0.004) });
		Col.Append({ C, C, C, C });
	}
	DustMesh->UpdateMeshSection_LinearColor(0, Pos, Nrm, Uv, Col, TArray<FProcMeshTangent>(), false);
}

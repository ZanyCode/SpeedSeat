#include "JeepRig.h"
#include "JeepModel.h"
#include "JeepSound.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "HAL/IConsoleManager.h"
#include "Rendering/MotionVectorSimulation.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

const FVector UJeepRig::Eye(-20.f, -32.f, 84.f);

namespace
{
	enum EMesh { MBody, MGlass, MLamps, MWheel, MAxle, MSpring, MSteering, MNeedle, MLegs, MDriver, MHand, MForearm, MUpperArm, MWatch, MBand, NumMeshes };
	const TCHAR* const MeshNames[NumMeshes] = { TEXT("Body"), TEXT("Glass"), TEXT("Lamps"), TEXT("Wheel"), TEXT("Axle"), TEXT("Spring"), TEXT("Steering"), TEXT("Needle"), TEXT("Legs"), TEXT("Driver"), TEXT("Hand"), TEXT("Forearm"), TEXT("UpperArm"), TEXT("Watch"), TEXT("Band") };
	enum EPart { Body, Glass, Lamps, Driver, Steering, NeedleSpeed, NeedleRpm, Spare, Wheel0, AxleFront = Wheel0 + 4, AxleRear, Spring0, Arm0 = Spring0 + 4, Wrist0 = Arm0 + 6, Legs = Wrist0 + 2, NumParts };      // Arm0: left hand, forearm, upper arm, then the right ones; Wrist0: watch left, plaited band right
	int32 MeshOf(int32 Part)
	{
		if (Part == Legs) return MLegs;
		if (Part >= Wrist0) return MWatch + Part - Wrist0;
		if (Part >= Arm0) return MHand + (Part - Arm0) % 3;
		if (Part >= Spring0) return MSpring;
		if (Part >= AxleFront) return MAxle;
		if (Part >= Spare) return MWheel;
		static const int32 First[] = { MBody, MGlass, MLamps, MDriver, MSteering, MNeedle, MNeedle };
		return First[Part];
	}
	// positions from Tools/build_jeep.py (cm, UE axes)
	const FVector SteeringAt(17.f, -32.f, 50.f), SpeedAt(33.4f, -40.f, 48.5f), RpmAt(33.4f, -24.f, 48.5f), SpareAt(-190.f, 0.f, 22.f);
	constexpr float SteeringTilt = -24.f;
	constexpr float SteeringTurn = 216.f;    // like the real wheel at full lock (40 % of the T150's travel)
	constexpr float LeanAt = -25.f;          // cm; the body leans around this height
	constexpr float SpringY = 50.f, SpringTop = 25.f;
	constexpr float RimRadius = 18.5f, HoldDeg = 82.f, SlipDeg = 52.f;      // hands: angle from the top of the wheel, how far they go along with it
	const FVector ShoulderLeft(-34.50f, -52.09f, 63.50f);                          // left
	const FVector Hip(-35.f, -32.f, 18.f);                                     // the driver turns and leans around it
	constexpr float UpperArmLength = 27.29f, ForearmLength = 25.87f;
	constexpr float BehindFov = 100.f;       // the still pictures T_Jeep_RearIn and T_Jeep_RearOut were taken with it too
}

UJeepRig::UJeepRig()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UJeepRig::Build()
{
	// only now: a flight without the jeep does not carry its models and textures
	for (int32 i = 0; i < NumMeshes; ++i)
	{
		// the driver is made like the people of the village (Tools/build_crew.py)
		const TCHAR* N = MeshNames[i];
		const FString Path = i >= MDriver ? FString::Printf(TEXT("/Game/Flight/People/Crew/SM_Crew_%s.SM_Crew_%s"), N, N) : FString::Printf(TEXT("/Game/Flight/Jeep/Car/SM_Jeep_%s.SM_Jeep_%s"), N, N);
		Meshes.Add(LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
	AActor* Owner = GetOwner();
	Sprung = NewObject<USceneComponent>(Owner, TEXT("JeepSprung"));
	Sprung->SetupAttachment(this);
	Sprung->SetRelativeLocation(FVector(0.f, 0.f, LeanAt));
	Sprung->RegisterComponent();
	for (int32 i = 0; i < NumParts; ++i)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner, *FString::Printf(TEXT("Jeep_%d"), i));
		const bool bOnWheels = i >= Wheel0 && i < Arm0;
		C->SetupAttachment(bOnWheels ? this : Sprung.Get());
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetStaticMesh(Meshes[MeshOf(i)]);
		// not in the distance fields and the scene of Lumen: there the car is one solid block that keeps all light of the sky from the ground below, a pitch black shadow
		C->bAffectDynamicIndirectLighting = false;
		C->bAffectDistanceFieldLighting = false;
		if (i == Lamps || i == Glass)
		{
			C->SetCastShadow(false);
		}
		if (!bOnWheels) C->SetRelativeLocation(FVector(0.f, 0.f, -LeanAt));
		// the mirrored arm parts need their mirrored size from the start: the renderer keeps the winding of the first draw
		if (i == Arm0 || i == Arm0 + 4 || i == Arm0 + 5 || i == Wrist0 + 1) C->SetRelativeScale3D(FVector(1.f, -1.f, 1.f));
		C->RegisterComponent();
		Parts.Add(C);
	}
	const FVector Down(0.f, 0.f, LeanAt);
	Parts[Steering]->SetRelativeLocation(SteeringAt - Down);
	Parts[NeedleSpeed]->SetRelativeLocation(SpeedAt - Down);
	Parts[NeedleRpm]->SetRelativeLocation(RpmAt - Down);
	Parts[Spare]->SetRelativeLocationAndRotation(SpareAt - Down, FRotator(0.f, -90.f, 0.f));
	for (int32 i = 0; i < Parts[Body]->GetNumMaterials(); ++i)
	{
		const UMaterialInterface* Mat = Parts[Body]->GetMaterial(i);
		if (Mat && Mat->GetName().StartsWith(TEXT("M_JeepMirror"))) Mirror = Parts[Body]->CreateDynamicMaterialInstance(i);
	}
	Parts[Glass]->CreateDynamicMaterialInstance(0);
	BuildTrail();
	if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.MotionVectorSimulation"))) V->Set(1, ECVF_SetByCode);      // for the wheels, see Animate
	for (int32 i = 0; i < 2; ++i)
	{
		USpotLightComponent* L = NewObject<USpotLightComponent>(Owner, *FString::Printf(TEXT("JeepBeam_%d"), i));
		L->SetupAttachment(Sprung);
		L->SetRelativeLocationAndRotation(FVector(172.f, i ? 38.5f : -38.5f, 24.f - LeanAt), FRotator(-4.f, i ? 3.f : -3.f, 0.f));
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetInnerConeAngle(12.f);
		L->SetOuterConeAngle(34.f);
		L->SetAttenuationRadius(9000.f);
		L->SetLightColor(FLinearColor(1.f, 0.93f, 0.80f));
		L->SetCastShadows(i == 0);
		L->SetVisibility(false);
		L->RegisterComponent();
		Beams.Add(L);
	}
	Below = NewObject<UPointLightComponent>(Owner, TEXT("JeepBelow"));
	Below->SetupAttachment(this);
	Below->SetRelativeLocation(FVector(0.f, 0.f, -28.f));
	Below->SetIntensityUnits(ELightUnits::Candelas);
	Below->SetAttenuationRadius(230.f);
	Below->SetSourceRadius(60.f);
	Below->SetSpecularScale(0.f);
	Below->SetLightColor(FLinearColor(0.95f, 0.92f, 0.95f));
	Below->SetCastShadows(false);
	Below->SetVisibility(false);
	Below->RegisterComponent();
	Sound = NewObject<UJeepSynth>(Owner, TEXT("JeepSound"));
	Sound->SetupAttachment(this);
	Sound->RegisterComponent();
}

void UJeepRig::UpdateMirrors(bool bCockpitView)
{
	static const auto* Quality = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.ReflectionQuality"));
	// dust and wiper arcs on the windscreen: to be seen on Hoch, a hint of them below
	if (UMaterialInstanceDynamic* Pane = Cast<UMaterialInstanceDynamic>(Parts[Glass]->GetMaterial(0))) Pane->SetScalarParameterValue(TEXT("Film"), Quality && Quality->GetInt() >= 2 ? 1.5f : 0.8f);
	if (!Mirror) return;
	const bool bLive = bCockpitView && Quality && Quality->GetInt() >= 2;
	if (bLive && Behind.Num() == 0)
	{
		for (int32 I = 0; I < 2; ++I)
		{
			UTextureRenderTarget2D* Picture = NewObject<UTextureRenderTarget2D>(this);
			Picture->ClearColor = FLinearColor::Black;
			Picture->AddressX = Picture->AddressY = TA_Clamp;
			Picture->InitCustomFormat(I ? 384 : 512, I ? 216 : 288, PF_FloatRGBA, true);
			USceneCaptureComponent2D* C = NewObject<USceneCaptureComponent2D>(GetOwner());
			C->SetupAttachment(Sprung);
			C->SetRelativeLocationAndRotation((I ? FVector(-235.f, -30.f, 75.f) : FVector(21.f, 0.f, 97.f)) - FVector(0.f, 0.f, LeanAt), FRotator(0.f, 180.f, 0.f));
			C->FOVAngle = BehindFov;
			C->TextureTarget = Picture;
			C->CaptureSource = SCS_SceneColorHDRNoAlpha;
			C->bCaptureEveryFrame = C->bCaptureOnMovement = false;
			C->bAlwaysPersistRenderingState = false;
			C->LODDistanceFactor = 2.f;
			C->MaxViewDistanceOverride = 120000.f;
			// a picture of a few centimetres: sun, sky and surfaces are enough
			C->ShowFlags.SetLumenGlobalIllumination(false);
			C->ShowFlags.SetLumenReflections(false);
			C->ShowFlags.SetScreenSpaceReflections(false);
			C->ShowFlags.SetAmbientOcclusion(false);
			C->ShowFlags.SetContactShadows(false);
			C->ShowFlags.SetVolumetricFog(false);
			C->ShowFlags.SetMotionBlur(false);
			C->ShowFlags.SetBloom(false);
			if (DustMesh) C->HideComponent(DustMesh);          // a wall of dust in every mirror
			C->RegisterComponent();
			Behind.Add(C);
			Mirror->SetTextureParameterValue(I ? TEXT("RearOut") : TEXT("RearIn"), Picture);
		}
	}
	if (Behind.Num()) Mirror->SetScalarParameterValue(TEXT("Live"), bLive ? 1.f : 0.f);
	if (!bLive) return;
	Behind[NextBehind]->CaptureSceneDeferred();
	NextBehind = 1 - NextBehind;
}

void UJeepRig::SetShown(bool bShow)
{
	if (bShow && Parts.Num() == 0) Build();
	for (UStaticMeshComponent* C : Parts) C->SetHiddenInGame(!bShow);
	if (DustMesh) DustMesh->SetHiddenInGame(!bShow);
	if (PrintMesh) PrintMesh->SetHiddenInGame(!bShow);
	if (ShadeMesh) ShadeMesh->SetHiddenInGame(!bShow);
	if (Puffs.Num()) ClearTrail();
	if (!bShow) for (USpotLightComponent* L : Beams) L->SetVisibility(false);
	if (!bShow && Below) Below->SetVisibility(false);
	if (Sound)
	{
		if (bShow) Sound->Start();
		else Sound->Stop();
	}
}

void UJeepRig::PoseArms(float TurnDeg, bool bSeen)
{
	// the hands go along with the rim, then it slips through them; both arms are worked out as the left one, the right one is the mirror picture
	const float Along = SlipDeg * FMath::Tanh(TurnDeg / SlipDeg);
	const float Tilt = FMath::DegreesToRadians(-SteeringTilt);
	const FVector Axis(FMath::Cos(Tilt), 0.f, -FMath::Sin(Tilt)), High(FMath::Sin(Tilt), 0.f, FMath::Cos(Tilt));
	// he looks where he steers and leans into the curve; the shoulders go along
	const FQuat Body = bSeen ? FRotator(0.f, 5.f * FMath::Tanh(TurnDeg / 60.f), 2.5f * FMath::Tanh(TurnDeg / 90.f)).Quaternion() : FQuat::Identity;
	Parts[Driver]->SetRelativeLocationAndRotation(Hip - Body.RotateVector(Hip) - FVector(0.f, 0.f, LeanAt), Body);
	for (int32 S = 0; S < 2; ++S)
	{
		FVector At = ShoulderLeft;
		if (S) At.Y = 2.f * SteeringAt.Y - At.Y;
		At = Hip + Body.RotateVector(At - Hip);
		if (S) At.Y = 2.f * SteeringAt.Y - At.Y;          // worked out as the left one below
		const FVector Shoulder = At;
		const float A = FMath::DegreesToRadians(HoldDeg + (S ? Along : -Along));
		const FVector Out = FVector(0, -1, 0) * FMath::Sin(A) + High * FMath::Cos(A);
		const FVector Rim = FVector(0, 1, 0) * FMath::Cos(A) + High * FMath::Sin(A);       // towards the top
		// axes of the mesh: X into the dash, Y along the rim, Z away from the hub; the mesh is a right hand
		const FQuat Hand = FMatrix(Axis, Rim, Out, FVector::ZeroVector).ToQuat();
		const FVector Grip = SteeringAt + Out * RimRadius, Wrist = Grip + Hand.RotateVector(FVector(-7.55f, -2.02f, 1.06f));
		const FVector D = Wrist - Shoulder, Dir = D.GetSafeNormal();
		const float L = FMath::Min(float(D.Size()), UpperArmLength + ForearmLength - 0.2f);
		const float Cos = FMath::Clamp((FMath::Square(UpperArmLength) + L * L - FMath::Square(ForearmLength)) / (2.f * UpperArmLength * L), -1.f, 1.f);
		const FVector Pole(-30.f, -50.f, -100.f);
		const FVector Elbow = Shoulder + Dir * UpperArmLength * Cos + (Pole - Dir * (Pole | Dir)).GetSafeNormal() * UpperArmLength * FMath::Sqrt(1.f - Cos * Cos);
		const FQuat Fore = FRotationMatrix::MakeFromXZ(Wrist - Elbow, FVector::UpVector).ToQuat(), Upper = FRotationMatrix::MakeFromXZ(Elbow - Shoulder, FVector::UpVector).ToQuat();
		auto Put = [this, S](int32 Part, FVector To, FQuat Q, bool bFlip)
		{
			if (S)
			{
				To.Y = 2.f * SteeringAt.Y - To.Y;
				Q = FQuat(-Q.X, Q.Y, -Q.Z, Q.W);
			}
			Parts[Part]->SetRelativeTransform(FTransform(Q, To - FVector(0.f, 0.f, LeanAt), FVector(1.f, bFlip ? -1.f : 1.f, 1.f)));
		};
		Put(Arm0 + S * 3, Grip, Hand, S == 0);
		Put(Arm0 + S * 3 + 1, Wrist, Fore, S == 1);
		Put(Wrist0 + S, Wrist, Fore, S == 1);
		Put(Arm0 + S * 3 + 2, Shoulder, Upper, S == 1);
	}
}

void UJeepRig::Animate(float Dt, const FJeepModel& M, bool bCockpitView, float NightFactor)
{
	if (Parts.Num() == 0) return;
	const float X = FJeepModel::AxleX * 100.f, Y = FJeepModel::TrackY * 100.f;
	float Z[4];
	for (int32 I = 0; I < 4; ++I)
	{
		// 0 front left, 1 front right, 2 rear left, 3 rear right; the outer side of the mesh points to the left
		Z[I] = -(FJeepModel::HubTop + M.WheelDrop[I]) * 100.f;
		const FQuat Steer = FRotator(0.f, I < 2 ? M.SteerDeg : 0.f, 0.f).Quaternion();
		const FQuat Spin(FVector(0, 1, 0), M.WheelSpin[I]);          // +angle about +Y (UE): the top moves forward
		const FQuat Side = FRotator(0.f, I % 2 ? 180.f : 0.f, 0.f).Quaternion();
		// the renderer looks for last frame's picture of a turning wheel where its rubber was: never the same place twice, so rim and tyre stay jagged.
		// Told that the wheel only moved along with the car, it finds their round outline again and the holes run into each other, as they do for the eye
		UStaticMeshComponent* C = Parts[Wheel0 + I];
		const FTransform Before = C->GetComponentTransform();
		C->SetRelativeLocationAndRotation(FVector(I < 2 ? X : -X, I % 2 ? Y : -Y, Z[I]), Steer * Spin * Side);
		if (FMath::Abs(M.VelBody.X) > 2.f && FVector::DistSquared(Before.GetLocation(), C->GetComponentLocation()) < FMath::Square(500.f))
			FMotionVectorSimulation::Get().SetPreviousTransform(C, FTransform(C->GetComponentQuat(), Before.GetLocation(), Before.GetScale3D()));
	}
	for (int32 A = 0; A < 2; ++A)
	{
		const float L = Z[A * 2], R = Z[A * 2 + 1], Mid = (L + R) * 0.5f, Ax = A ? -X : X;
		Parts[AxleFront + A]->SetRelativeLocationAndRotation(FVector(Ax, 0.f, Mid), FRotator(0.f, A ? 180.f : 0.f, (A ? -1.f : 1.f) * FMath::RadiansToDegrees(FMath::Atan2(L - R, 2.f * Y))));      // the control arms reach towards the middle of the car
		for (int32 S = 0; S < 2; ++S)
		{
			const float Sy = S ? SpringY : -SpringY, Foot = Mid + (S ? R - L : L - R) * 0.5f * SpringY / Y;
			Parts[Spring0 + A * 2 + S]->SetRelativeLocation(FVector(Ax, Sy, Foot));
			Parts[Spring0 + A * 2 + S]->SetRelativeScale3D(FVector(1.f, 1.f, FMath::Max(SpringTop - Foot, 5.f) / 100.f));
		}
	}
	const float Turn = FMath::Clamp(M.Controls.Aileron, -1.f, 1.f) * SteeringTurn;
	PoseArms(Turn, !bCockpitView);
	UpdateTrail(Dt, M);
	// the springs give way: squat, dive and lean on top of what the driving model does; the eye in the car stays where it is
	const FVector V = M.VelBody;
	const FVector Force = Dt > 0.f ? (V - LastVel) / Dt + FVector::CrossProduct(M.Omega, V) : FVector::ZeroVector;
	LastVel = V;
	const FVector2D Goal = bCockpitView ? FVector2D::ZeroVector : FVector2D(FMath::Clamp(Force.X * 0.42, -3.2, 3.2), FMath::Clamp(Force.Y * 0.50, -4.5, 4.5));
	if (bCockpitView) Lean = Goal;
	else if (Dt > 0.f) Lean = FMath::Vector2DInterpTo(Lean, Goal, Dt, 5.f);
	Sprung->SetRelativeRotation(FRotator(Lean.X, 0.f, -Lean.Y));
	UpdateMirrors(bCockpitView);
	if (Parts[Steering]->ForcedLodModel != (bCockpitView ? 1 : 0)) Parts[Steering]->SetForcedLodModel(bCockpitView ? 1 : 0);      // 40 cm in front of the eye
	Parts[Steering]->SetRelativeRotation(FRotator(SteeringTilt, 0.f, 0.f).Quaternion() * FRotator(0.f, 0.f, Turn).Quaternion());
	Parts[NeedleSpeed]->SetRelativeRotation(FRotator(0.f, 0.f, -120.f + 240.f * FMath::Clamp(FMath::Abs(M.SpeedKmh()) / 160.f, 0.f, 1.f)));
	Parts[NeedleRpm]->SetRelativeRotation(FRotator(0.f, 0.f, -120.f + 240.f * FMath::Clamp(M.EngineRpm / 6000.f, 0.f, 1.f)));
	Parts[Driver]->SetHiddenInGame(bCockpitView);
	Parts[Legs]->SetHiddenInGame(!bCockpitView);
	static const bool bNoHands = FParse::Param(FCommandLine::Get(), TEXT("ohnehaende"));      // the wheel turns by itself in the cockpit view
	if (bNoHands) for (int32 I = Arm0; I < Legs; ++I) Parts[I]->SetHiddenInGame(bCockpitView);
	const bool bBeams = NightFactor > 0.15f;
	if (Below)
	{
		// blades that turn away from the open side stay black under the car, beside ground that is only shaded; not on Niedrig, there the shade is painted
		static const auto* Quality = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.ShadowQuality"));
		const bool bGrass = GroundKind[0] == 1 && !bBeams && Quality && Quality->GetInt() > 0;
		if (Below->IsVisible() != bGrass) Below->SetVisibility(bGrass);
		if (bGrass) Below->SetIntensity(1.f - NightFactor);
	}
	for (USpotLightComponent* L : Beams)
	{
		if (L->IsVisible() != bBeams) L->SetVisibility(bBeams);
		if (bBeams) L->SetIntensity(900.f * NightFactor);
	}
}

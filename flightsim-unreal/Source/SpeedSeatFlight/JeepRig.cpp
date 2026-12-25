#include "JeepRig.h"
#include "JeepModel.h"
#include "JeepSound.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

const FVector UJeepRig::Eye(-20.f, -32.f, 84.f);

namespace
{
	enum EMesh { MBody, MGlass, MLamps, MWheel, MAxle, MSpring, MSteering, MNeedle, MDriver, NumMeshes };
	const TCHAR* const MeshNames[NumMeshes] = { TEXT("Body"), TEXT("Glass"), TEXT("Lamps"), TEXT("Wheel"), TEXT("Axle"), TEXT("Spring"), TEXT("Steering"), TEXT("Needle"), TEXT("Driver") };
	enum EPart { Body, Glass, Lamps, Driver, Steering, NeedleSpeed, NeedleRpm, Spare, Wheel0, AxleFront = Wheel0 + 4, AxleRear, Spring0, NumParts = Spring0 + 4 };
	int32 MeshOf(int32 Part)
	{
		if (Part >= Spring0) return MSpring;
		if (Part >= AxleFront) return MAxle;
		if (Part >= Spare) return MWheel;
		static const int32 First[] = { MBody, MGlass, MLamps, MDriver, MSteering, MNeedle, MNeedle };
		return First[Part];
	}
	// positions from Tools/build_jeep.py (cm, UE axes)
	const FVector SteeringAt(17.f, -32.f, 50.f), SpeedAt(33.2f, -40.f, 48.5f), RpmAt(33.2f, -24.f, 48.5f), SpareAt(-190.f, 0.f, 22.f);
	constexpr float SteeringTilt = -24.f;
	constexpr float SteeringTurn = 216.f;    // like the real wheel at full lock (40 % of the T150's travel)
	constexpr float SpringY = 50.f, SpringTop = 12.f;
}

UJeepRig::UJeepRig()
{
	PrimaryComponentTick.bCanEverTick = false;
	for (const TCHAR* N : MeshNames)
	{
		const FString Path = FString::Printf(TEXT("/Game/Flight/Jeep/SM_Jeep_%s.SM_Jeep_%s"), N, N);
		Meshes.Add(LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
}

void UJeepRig::Build()
{
	AActor* Owner = GetOwner();
	for (int32 i = 0; i < NumParts; ++i)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner, *FString::Printf(TEXT("Jeep_%d"), i));
		C->SetupAttachment(this);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetStaticMesh(Meshes[MeshOf(i)]);
		if (i == Lamps || i == Glass)
		{
			C->bAffectDynamicIndirectLighting = false;
			C->bAffectDistanceFieldLighting = false;
			C->SetCastShadow(false);
		}
		C->RegisterComponent();
		Parts.Add(C);
	}
	Parts[Steering]->SetRelativeLocation(SteeringAt);
	Parts[NeedleSpeed]->SetRelativeLocation(SpeedAt);
	Parts[NeedleRpm]->SetRelativeLocation(RpmAt);
	Parts[Spare]->SetRelativeLocationAndRotation(SpareAt, FRotator(0.f, -90.f, 0.f));
	for (int32 i = 0; i < 2; ++i)
	{
		USpotLightComponent* L = NewObject<USpotLightComponent>(Owner, *FString::Printf(TEXT("JeepBeam_%d"), i));
		L->SetupAttachment(this);
		L->SetRelativeLocationAndRotation(FVector(172.f, i ? 38.5f : -38.5f, 24.f), FRotator(-4.f, i ? 3.f : -3.f, 0.f));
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
	Sound = NewObject<UJeepSynth>(Owner, TEXT("JeepSound"));
	Sound->SetupAttachment(this);
	Sound->RegisterComponent();
}

void UJeepRig::SetShown(bool bShow)
{
	if (bShow && Parts.Num() == 0) Build();
	for (UStaticMeshComponent* C : Parts) C->SetHiddenInGame(!bShow);
	if (!bShow) for (USpotLightComponent* L : Beams) L->SetVisibility(false);
	if (Sound)
	{
		if (bShow) Sound->Start();
		else Sound->Stop();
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
		Parts[Wheel0 + I]->SetRelativeLocationAndRotation(FVector(I < 2 ? X : -X, I % 2 ? Y : -Y, Z[I]), Steer * Spin * Side);
	}
	for (int32 A = 0; A < 2; ++A)
	{
		const float L = Z[A * 2], R = Z[A * 2 + 1], Mid = (L + R) * 0.5f, Ax = A ? -X : X;
		Parts[AxleFront + A]->SetRelativeLocationAndRotation(FVector(Ax, 0.f, Mid), FRotator(0.f, 0.f, FMath::RadiansToDegrees(FMath::Atan2(L - R, 2.f * Y))));
		for (int32 S = 0; S < 2; ++S)
		{
			const float Sy = S ? SpringY : -SpringY, Foot = Mid + (S ? R - L : L - R) * 0.5f * SpringY / Y;
			Parts[Spring0 + A * 2 + S]->SetRelativeLocation(FVector(Ax, Sy, Foot));
			Parts[Spring0 + A * 2 + S]->SetRelativeScale3D(FVector(1.f, 1.f, FMath::Max(SpringTop - Foot, 5.f) / 100.f));
		}
	}
	Parts[Steering]->SetRelativeRotation(FRotator(SteeringTilt, 0.f, 0.f).Quaternion() * FRotator(0.f, 0.f, FMath::Clamp(M.Controls.Aileron, -1.f, 1.f) * SteeringTurn).Quaternion());
	Parts[NeedleSpeed]->SetRelativeRotation(FRotator(0.f, 0.f, -120.f + 240.f * FMath::Clamp(FMath::Abs(M.SpeedKmh()) / 160.f, 0.f, 1.f)));
	Parts[NeedleRpm]->SetRelativeRotation(FRotator(0.f, 0.f, -120.f + 240.f * FMath::Clamp(M.EngineRpm / 6000.f, 0.f, 1.f)));
	Parts[Driver]->SetHiddenInGame(bCockpitView);
	const bool bBeams = NightFactor > 0.15f;
	for (USpotLightComponent* L : Beams)
	{
		if (L->IsVisible() != bBeams) L->SetVisibility(bBeams);
		if (bBeams) L->SetIntensity(900.f * NightFactor);
	}
}

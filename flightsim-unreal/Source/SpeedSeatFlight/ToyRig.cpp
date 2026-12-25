#include "ToyRig.h"
#include "FlightModel.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

const FVector UToyRig::Eye(3.2f, 0.f, 4.6f);

namespace
{
	enum EPart { Airframe, Propeller, PropDisc, AileronL, AileronR, Elevator, Rudder, NumParts };
	// hinge positions from Tools/out/modelplane/parts.json and Tools/out/cessna/parts.json (cm, UE axes)
	struct FPartDef { const TCHAR* Name; FVector Loc, CessnaLoc; };
	const FPartDef Defs[NumParts] = {
		{ TEXT("Airframe"), FVector(0, 0, 0), FVector(0, 0, 0) },
		{ TEXT("Propeller"), FVector(8.85, 0, 0), FVector(236, 0, 0) },
		{ TEXT("PropDisc"), FVector(8.85, 0, 0), FVector(236, 0, 0) },
		{ TEXT("AileronL"), FVector(-1.256, -9.25, 3.277), FVector(-40.59, -417.5, 118.91) },
		{ TEXT("AileronR"), FVector(-1.256, 9.25, 3.277), FVector(-40.59, 417.5, 118.91) },
		{ TEXT("Elevator"), FVector(-13.12, 0, 0.85), FVector(-533, 0, 30) },
		{ TEXT("Rudder"), FVector(-13.235, 0, 0.85), FVector(-516.1, 0, 36) },
	};
	constexpr float CessnaScale = 30.f / 1100.f;
}

UToyRig::UToyRig()
{
	PrimaryComponentTick.bCanEverTick = false;
	for (const TCHAR* Set : { TEXT("/Game/Flight/ModelPlane/SM_Model_"), TEXT("/Game/Flight/Cessna/SM_Cessna_") })
	{
		Meshes.Reset();
		for (const FPartDef& D : Defs)
		{
			const FString Path = FString::Printf(TEXT("%s%s.%s%s"), Set, D.Name, Set + FString(Set).Find(TEXT("SM_")), D.Name);
			Meshes.Add(LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
		}
		if (Meshes[Airframe]) break;
	}
}

void UToyRig::SetShown(bool bShow)
{
	if (bShow && Parts.Num() == 0)
	{
		const bool bCessna = Meshes[Airframe] && Meshes[Airframe]->GetName().StartsWith(TEXT("SM_Cessna"));
		if (bCessna) UE_LOG(LogTemp, Warning, TEXT("Model plane: /Game/Flight/ModelPlane is not imported (SSF_ONLY=modelplane), showing a small Cessna"));
		for (int32 i = 0; i < NumParts; ++i)
		{
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(GetOwner(), *FString::Printf(TEXT("Toy_%s"), Defs[i].Name));
			C->SetupAttachment(this);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetGenerateOverlapEvents(false);
			C->SetRelativeLocation(bCessna ? Defs[i].CessnaLoc * CessnaScale : Defs[i].Loc);
			if (bCessna) C->SetRelativeScale3D(FVector(CessnaScale));
			C->SetStaticMesh(Meshes[i]);
			if (i == PropDisc) C->SetCastShadow(false);
			C->RegisterComponent();
			Parts.Add(C);
		}
	}
	for (UStaticMeshComponent* C : Parts) C->SetHiddenInGame(!bShow);
}

void UToyRig::Animate(float Dt, const FFlightModel& M, bool bOnboard)
{
	if (Parts.Num() != NumParts) return;
	Pitch = FMath::FInterpConstantTo(Pitch, FMath::Clamp(M.Controls.Elevator, -1.f, 1.f), Dt, 7.f);
	Roll = FMath::FInterpConstantTo(Roll, FMath::Clamp(M.Controls.Aileron, -1.f, 1.f), Dt, 7.f);
	Yaw = FMath::FInterpConstantTo(Yaw, FMath::Clamp(M.Controls.Rudder, -1.f, 1.f), Dt, 7.f);
	auto Turn = [this](int32 I, const FVector& Axis, float Deg) { Parts[I]->SetRelativeRotation(FQuat(Axis, FMath::DegreesToRadians(Deg))); };
	// +angle about +Y raises the trailing edge, +angle about +Z moves it to the left
	Turn(AileronL, FVector(0, 1, 0), -Roll * 24.f);
	Turn(AileronR, FVector(0, 1, 0), Roll * 24.f);
	Turn(Elevator, FVector(0, 1, 0), Pitch * 24.f);
	Turn(Rudder, FVector(0, 0, 1), -Yaw * 26.f);
	PropAngle = FMath::Fmod(PropAngle + M.EngineRpm * 6.f * Dt, 360.f);
	Turn(Propeller, FVector(1, 0, 0), PropAngle);
	const bool bFast = M.EngineRpm > 1200.f;
	Parts[Propeller]->SetVisibility(!bFast);
	Parts[PropDisc]->SetVisibility(bFast && !bOnboard);
}

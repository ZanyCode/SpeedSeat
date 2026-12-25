#include "CessnaDamage.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

namespace
{
	const TCHAR* PieceNames[] = { TEXT("GearNose"), TEXT("GearL"), TEXT("GearR"), TEXT("WingTipL"), TEXT("WingTipR"), TEXT("WingMidL"), TEXT("WingMidR"), TEXT("StabL"), TEXT("StabR"), TEXT("Fin") };
	const EAirPart PieceParts[] = { EAirPart::GearNose, EAirPart::GearLeft, EAirPart::GearRight, EAirPart::TipLeft, EAirPart::TipRight,
		EAirPart::OuterLeft, EAirPart::OuterRight, EAirPart::StabLeft, EAirPart::StabRight, EAirPart::Fin };
	// middle of each piece (cm, airframe axes) and the axis it lies flat on
	const FVector PieceMiddle[] = { FVector(150, 0, -95), FVector(-45, -115, -90), FVector(-45, 115, -90), FVector(10, -500, 121), FVector(10, 500, 121),
		FVector(10, -378, 117), FVector(10, 378, 117), FVector(-490, -90, 30), FVector(-490, 90, 30), FVector(-490, 0, 95) };
	const FVector PieceFlat[] = { FVector(0, 1, 0), FVector(0, 1, 0), FVector(0, 1, 0), FVector(0, 0, 1), FVector(0, 0, 1),
		FVector(0, 0, 1), FVector(0, 0, 1), FVector(0, 0, 1), FVector(0, 0, 1), FVector(0, 1, 0) };
	const FVector ElevatorHinge(-533, 0, 30);
	constexpr float RestHeight = 14.f;   // cm above the ground
}

UCessnaDamageRig::UCessnaDamageRig() {}

UStaticMeshComponent* UCessnaDamageRig::AddPart(AActor* Owner, const TCHAR* Name, USceneComponent* Parent, const FVector& Loc)
{
	UStaticMeshComponent* C = Owner->CreateDefaultSubobject<UStaticMeshComponent>(FName(*FString::Printf(TEXT("Damage_%s"), Name)));
	C->SetupAttachment(Parent);
	C->SetRelativeLocation(Loc);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	const FString Path = FString::Printf(TEXT("/Game/Flight/Cessna/SM_CessnaD_%s.SM_CessnaD_%s"), Name, Name);
	if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet)) C->SetStaticMesh(M);
	C->SetVisibility(false);
	Parts.Add(Name, C);
	return C;
}

USceneComponent* UCessnaDamageRig::HomeOf(int32 Piece) const
{
	return Piece == TipL ? Pivots[OuterL] : Piece == TipR ? Pivots[OuterR] : Airframe;
}

void UCessnaDamageRig::Build(AActor* Owner, UStaticMeshComponent* InAirframe, UStaticMeshComponent* InElevator, UStaticMeshComponent* InLights, UStaticMeshComponent* InPropeller,
	UStaticMeshComponent* AileronL, UStaticMeshComponent* AileronR, UStaticMeshComponent* Rudder)
{
	Airframe = InAirframe;
	Elevator = InElevator;
	Lights = InLights;
	Propeller = InPropeller;
	for (int32 i = 0; i < NumPieces; ++i) Pivots[i] = Owner->CreateDefaultSubobject<USceneComponent>(FName(*FString::Printf(TEXT("Pivot_%s"), PieceNames[i])));
	for (int32 i = 0; i < NumPieces; ++i)
	{
		Pivots[i]->SetupAttachment(HomeOf(i));
		AddPart(Owner, PieceNames[i], Pivots[i]);
	}
	AddPart(Owner, TEXT("Body"), Airframe);
	AddPart(Owner, TEXT("BodyDent"), Airframe);
	AddPart(Owner, TEXT("WingTipDentL"), Pivots[TipL]);
	AddPart(Owner, TEXT("WingTipDentR"), Pivots[TipR]);
	AddPart(Owner, TEXT("WingMidDentL"), Pivots[OuterL]);
	AddPart(Owner, TEXT("WingMidDentR"), Pivots[OuterR]);
	AddPart(Owner, TEXT("ElevatorL"), Pivots[StabL], ElevatorHinge);
	AddPart(Owner, TEXT("ElevatorR"), Pivots[StabR], ElevatorHinge);
	const TPair<const TCHAR*, USceneComponent*> Lamps[] = { { TEXT("LightsBody"), Airframe }, { TEXT("LightsTipL"), Pivots[TipL] },
		{ TEXT("LightsTipR"), Pivots[TipR] }, { TEXT("LightsFin"), Pivots[Fin] } };
	for (const auto& L : Lamps)
	{
		UStaticMeshComponent* C = AddPart(Owner, L.Key, L.Value);
		C->bAffectDynamicIndirectLighting = false;   // like the whole lamp mesh (CessnaPawn)
		C->bAffectDistanceFieldLighting = false;
		C->SetCastShadow(false);
	}
	PropellerBent = AddPart(Owner, TEXT("PropellerBent"), Airframe, FVector(236, 0, 0));
	// these leave with the piece they hang on; the pivots sit at the airframe's origin, so their places stay the same
	AileronL->SetupAttachment(Pivots[TipL]);
	AileronR->SetupAttachment(Pivots[TipR]);
	Rudder->SetupAttachment(Pivots[Fin]);
}

void UCessnaDamageRig::ShowPart(const TCHAR* Name, bool bOn)
{
	if (UStaticMeshComponent* C = Parts.FindRef(Name)) if (C->IsVisible() != bOn) C->SetVisibility(bOn);
}

void UCessnaDamageRig::Bend(int32 Piece, float SpanCm, float Up, float Back)
{
	// about the cut line: up = roll, back = yaw, for the left (-1) and the right wing (+1)
	const float S = SpanCm > 0.f ? 1.f : -1.f;
	const FVector P(0.f, SpanCm, 118.f);
	const FQuat Q = FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(Up * S)) * FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(Back * S));
	Pivots[Piece]->SetRelativeLocationAndRotation(P - Q.RotateVector(P), Q);
}

void UCessnaDamageRig::Release(int32 Piece, const FVector& VelUe, const FVector& OmegaUe)
{
	FDebris& B = Debris[Piece];
	USceneComponent* C = Pivots[Piece];
	C->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	B.bLoose = true;
	B.bRest = false;
	B.Rot = C->GetComponentQuat();
	B.Pos = C->GetComponentTransform().TransformPosition(PieceMiddle[Piece]);
	const FVector Out = (B.Pos - Airframe->GetComponentLocation()).GetSafeNormal();
	B.Vel = VelUe * 0.85f + FVector::CrossProduct(OmegaUe, B.Pos - Airframe->GetComponentLocation()) + Out * FMath::FRandRange(150.f, 350.f) + FVector(0, 0, FMath::FRandRange(100.f, 300.f));
	B.Spin = OmegaUe + FMath::VRand() * FMath::FRandRange(2.f, 6.f);
}

void UCessnaDamageRig::Fly(int32 Piece, float Dt, const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground)
{
	FDebris& B = Debris[Piece];
	if (!B.bLoose || B.bRest) return;
	B.Vel.Z -= 981.f * Dt;
	B.Vel *= FMath::Exp(-0.35f * Dt);
	B.Pos += B.Vel * Dt;
	if (const float W = float(B.Spin.Size()); W > 1e-3f) B.Rot = FQuat(B.Spin / W, W * Dt) * B.Rot;
	const FGroundSample G = Ground(FVector(B.Pos.X, B.Pos.Y, -B.Pos.Z) * 0.01f);
	const float Floor = -G.GroundDown * 100.f + (G.bWater ? 0.f : RestHeight);
	if (B.Pos.Z < Floor)
	{
		B.Pos.Z = Floor;
		B.Vel.Z = G.bWater ? 0.f : FMath::Abs(B.Vel.Z) * 0.3f;
		const float Slide = FMath::Exp((G.bWater ? -2.5f : -4.f) * Dt);
		B.Vel.X *= Slide;
		B.Vel.Y *= Slide;
		B.Spin *= Slide;
		// tips over onto its flat side
		const FVector Flat = B.Rot.RotateVector(PieceFlat[Piece]);
		const FVector Up = FVector(G.Normal.X, G.Normal.Y, -G.Normal.Z).GetSafeNormal() * (Flat.Z < 0.f ? -1.f : 1.f);
		B.Rot = FQuat::Slerp(B.Rot, FQuat::FindBetweenNormals(Flat, Up) * B.Rot, FMath::Min(Dt * 5.f, 1.f)).GetNormalized();
		if (B.Vel.SizeSquared() < 400.f && B.Spin.SizeSquared() < 0.02f && FMath::Abs(FVector::DotProduct(Flat, Up)) > 0.995f) B.bRest = true;
	}
	Pivots[Piece]->SetWorldLocationAndRotation(B.Pos - B.Rot.RotateVector(PieceMiddle[Piece]), B.Rot);
}

void UCessnaDamageRig::Update(float Dt, const FAirframeDamage& D, const FVector& VelUe, const FVector& OmegaUe, float ElevatorDeg,
	const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground)
{
	if (!D.Any() || !Parts.FindRef(TEXT("Body"))->GetStaticMesh()) return;
	if (!bShown)
	{
		bShown = true;
		for (UStaticMeshComponent* C : { Airframe, Elevator, Lights }) C->SetVisibility(false);
		for (const TCHAR* N : { TEXT("ElevatorL"), TEXT("ElevatorR"), TEXT("LightsBody"), TEXT("LightsTipL"), TEXT("LightsTipR"), TEXT("LightsFin") }) ShowPart(N, true);
		for (const int32 P : { GearNose, GearL, GearR, StabL, StabR, Fin }) ShowPart(PieceNames[P], true);
	}
	const bool bNose = D.Of(EAirPart::Engine) > 0.3f;
	ShowPart(TEXT("Body"), !bNose);
	ShowPart(TEXT("BodyDent"), bNose);
	bPropBent = D.Of(EAirPart::Propeller) >= 1.f;
	const TCHAR* Whole[] = { TEXT("WingTipL"), TEXT("WingTipR"), TEXT("WingMidL"), TEXT("WingMidR") };
	const TCHAR* Dented[] = { TEXT("WingTipDentL"), TEXT("WingTipDentR"), TEXT("WingMidDentL"), TEXT("WingMidDentR") };
	for (int32 i = 0; i < 4; ++i)
	{
		const int32 Piece = TipL + i;
		const float L = D.Of(PieceParts[Piece]);
		ShowPart(Whole[i], L <= 0.2f);
		ShowPart(Dented[i], L > 0.2f);
		if (!Debris[Piece].bLoose) Bend(Piece, (i % 2 ? 1.f : -1.f) * (i < 2 ? 440.f : 315.f), L * (i < 2 ? 14.f : 7.f), L * (i < 2 ? 6.f : 4.f));
	}
	for (const TCHAR* N : { TEXT("ElevatorL"), TEXT("ElevatorR") }) Parts[N]->SetRelativeRotation(FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(ElevatorDeg)));
	// from the outside in, so that a tip that breaks together with its wing flies on its own
	for (int32 i = 0; i < NumPieces; ++i)
	{
		if (!Debris[i].bLoose && D.IsLost(PieceParts[i])) Release(i, VelUe, OmegaUe);
		Fly(i, Dt, Ground);
	}
}

void UCessnaDamageRig::Repair()
{
	if (!bShown) return;
	bShown = bPropBent = false;
	for (auto& P : Parts) P.Value->SetVisibility(false);
	for (UStaticMeshComponent* C : { Airframe, Elevator, Lights, Propeller }) C->SetVisibility(true);
	for (int32 i = 0; i < NumPieces; ++i)
	{
		if (Debris[i].bLoose) Pivots[i]->AttachToComponent(HomeOf(i), FAttachmentTransformRules::KeepRelativeTransform);
		Debris[i] = FDebris();
		Pivots[i]->SetRelativeTransform(FTransform::Identity, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

#include "ToyRig.h"
#include "FlightModel.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "HAL/IConsoleManager.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Misc/Paths.h"

const FVector UToyRig::Eye(-1.f, 0.f, 5.3f);      // taped on the wing: nose, strap and propeller are in the picture

namespace
{
	enum EPart { Airframe, Propeller, PropDisc, AileronL, AileronR, Elevator, Rudder, WingPieceL, WingPieceR, TailPiece, FinPiece, GearPiece, NumParts };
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
		{ TEXT("WingL"), FVector::ZeroVector, FVector::ZeroVector },
		{ TEXT("WingR"), FVector::ZeroVector, FVector::ZeroVector },
		{ TEXT("Tail"), FVector::ZeroVector, FVector::ZeroVector },
		{ TEXT("Fin"), FVector::ZeroVector, FVector::ZeroVector },
		{ TEXT("Gear"), FVector::ZeroVector, FVector::ZeroVector },
	};
	// the piece (UToyRig::EPiece) each part leaves with; -1 = stays
	const int32 PieceOf[NumParts] = { -1, 5, 5, 0, 1, 2, 3, 0, 1, 2, 3, 4 };
	const EAirPart PieceParts[] = { EAirPart::TipLeft, EAirPart::TipRight, EAirPart::StabLeft, EAirPart::Fin, EAirPart::GearLeft, EAirPart::Propeller };
	// middle of each piece (cm) and the axis it lies flat on
	const FVector PieceMiddle[] = { FVector(0.2, -10.2, 3.1), FVector(0.2, 10.2, 3.1), FVector(-12.6, 0, 0.85), FVector(-13, 0, 3.2), FVector(3.4, 0, -4), FVector(8.85, 0, 0) };
	const FVector PieceFlat[] = { FVector(0, 0, 1), FVector(0, 0, 1), FVector(0, 0, 1), FVector(0, 1, 0), FVector(1, 0, 0), FVector(1, 0, 0) };
	constexpr float CessnaScale = 30.f / 1100.f;
	// ground around the plane: squares of 20 cm in a ring buffer
	constexpr float CellSize = 20.f;
	const FIntPoint NoCell(MAX_int32, MAX_int32);
	/** What grows and lies there: scanned plants of the island at the size a 30 cm plane meets. */
	struct FLitter { const TCHAR* Path; float Share, Small, Big, Sink; bool bStands; };
	const FLitter Litters[] = {
		{ TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_vlkhcbxia_H"), 0.62f, 0.25f, 0.62f, 0.4f, true },
		{ TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_vlkhcbxia_G"), 0.62f, 0.25f, 0.60f, 0.4f, true },
		{ TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_uddmcgbia_C"), 0.45f, 0.35f, 0.75f, 0.4f, true },
		{ TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_uddmcgbia_G"), 0.90f, 0.60f, 1.20f, -0.80f, false },
		{ TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_uddmcgbia_E"), 0.90f, 0.70f, 1.40f, -0.80f, false },
		{ TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_rbtpO_B"), 0.13f, 0.16f, 0.30f, -0.4f, false },
		{ TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_Pebble"), 0.40f, 0.012f, 0.036f, 0.3f, false },
	};
	constexpr float SitDeg = 12.2f;                       // until the tail skid touches the ground
	const FVector Axle(3.4, 0, -4.05);
}

UToyRig::UToyRig()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UToyRig::LoadMeshes()
{
	for (const TCHAR* Set : { TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_"), TEXT("/Game/Flight/Cessna/SM_Cessna_") })
	{
		Meshes.Reset();
		for (const FPartDef& D : Defs)
		{
			const FString Path = FString::Printf(TEXT("%s%s.%s%s"), Set, D.Name, Set + FString(Set).Find(TEXT("SM_")), D.Name);
			Meshes.Add(LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
		}
		// the airframe without what can come off; the older import only has the whole one
		UStaticMesh* Body = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_Body.SM_Model_Body"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (Body && Meshes[WingPieceL] && Meshes[WingPieceR] && Meshes[TailPiece] && Meshes[FinPiece] && Meshes[GearPiece]) Meshes[Airframe] = Body;
		else for (int32 i = WingPieceL; i < NumParts; ++i) Meshes[i] = nullptr;
		if (Meshes[Airframe]) break;
	}
}

void UToyRig::SetShown(bool bShow)
{
	if (bShow && Parts.Num() == 0)
	{
		LoadMeshes();      // only now: a flight without it does not carry its models and textures
		const bool bCessna = Meshes[Airframe] && Meshes[Airframe]->GetName().StartsWith(TEXT("SM_Cessna"));
		if (bCessna) UE_LOG(LogTemp, Warning, TEXT("Model plane: /Game/Flight/ModelPlane/Kit is not imported (SSF_ONLY=modelplane), showing a small Cessna"));
		for (int32 i = 0; i < NumPieces; ++i)
		{
			USceneComponent* P = NewObject<USceneComponent>(GetOwner(), *FString::Printf(TEXT("ToyPivot_%d"), i));
			P->SetupAttachment(this);
			P->RegisterComponent();
			Pivots.Add(P);
		}
		for (int32 i = 0; i < NumParts; ++i)
		{
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(GetOwner(), *FString::Printf(TEXT("Toy_%s"), Defs[i].Name));
			C->SetupAttachment(PieceOf[i] < 0 ? static_cast<USceneComponent*>(this) : Pivots[PieceOf[i]].Get());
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
	for (UInstancedStaticMeshComponent* C : Litter) C->SetHiddenInGame(!bShow);
	for (FIntPoint& C : Cells) C = NoCell;
}

void UToyRig::Surround(float Dt, float Speed, const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground)
{
	if (Parts.Num() != NumParts || Dt <= 0.f) return;
	const FVector At = GetOwner()->GetActorLocation();
	auto Below = [&Ground](const FVector& P) { return Ground(FVector(P.X, P.Y, -P.Z) * 0.01f); };
	const float Above = float(At.Z) + Below(At).GroundDown * 100.f;                    // cm
	Sit = FMath::FInterpConstantTo(Sit, Above < 9.f && Speed < 2.5f ? 1.f : 0.f, Dt, 3.f);
	const FQuat Q(FVector(0, 1, 0), FMath::DegreesToRadians(-SitDeg * FMath::SmoothStep(0.f, 1.f, Sit)));
	SetRelativeTransform(FTransform(Q, Axle - Q.RotateVector(Axle)));

	static const auto* Quality = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.FoliageQuality"));
	const bool bLow = Quality && Quality->GetInt() <= 0;
	const int32 Radius = bLow ? 8 : 18, Side = 2 * Radius;
	if (Litter.Num() && Cells.Num() != Side * Side)
	{
		for (UInstancedStaticMeshComponent* C : Litter) C->DestroyComponent();
		Litter.Reset();
		Cells.Reset();
	}
	if (Litter.Num() == 0)
	{
		TArray<FTransform> None;
		None.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Side * Side);
		for (const FLitter& L : Litters)
		{
			const FString Path = FString::Printf(TEXT("%s.%s"), L.Path, *FPaths::GetBaseFilename(L.Path));
			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(GetOwner());
			C->SetupAttachment(GetOwner()->GetRootComponent());
			C->SetUsingAbsoluteLocation(true);
			C->SetUsingAbsoluteRotation(true);
			C->SetUsingAbsoluteScale(true);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetGenerateOverlapEvents(false);
			C->bAffectDistanceFieldLighting = false;
			C->bAffectDynamicIndirectLighting = false;
			C->SetCastShadow(!bLow);
			UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
			C->SetStaticMesh(Mesh);
			if (Mesh && Mesh->GetNumLODs() > 2) C->SetForcedLodModel(FMath::Min(bLow ? 3 : 2, Mesh->GetNumLODs() - 1));      // the last one is a picture card
			C->RegisterComponent();
			C->AddInstances(None, false, true);
			Litter.Add(C);
		}
		Cells.Init(NoCell, Side * Side);
		Bands.Init(0, Side * Side);
	}
	const bool bNear = Above < 300.f;
	for (UInstancedStaticMeshComponent* C : Litter) if (C->IsVisible() != bNear) C->SetVisibility(bNear);
	if (!bNear) return;
	// the squares that have come into reach replace those left behind, a few in each frame; towards the rim there is less and less
	const FIntPoint Mid(FMath::FloorToInt32(At.X / CellSize), FMath::FloorToInt32(At.Y / CellSize));
	int32 Left = 48;
	bool bMoved = false;
	auto Wrap = [Side, Radius](int32 Slot, int32 M) { const int32 Low = M - Radius; return Low + (((Slot - Low) % Side) + Side) % Side; };
	for (int32 K = 0; K < Cells.Num() && Left > 0; ++K)
	{
		NextCell = (NextCell + 1) % Cells.Num();
		const FIntPoint Cell(Wrap(NextCell % Side, Mid.X), Wrap(NextCell / Side, Mid.Y));
		const float Far = FVector2D((Cell.X + 0.5f) * CellSize - At.X, (Cell.Y + 0.5f) * CellSize - At.Y).Size();
		const uint8 Band = uint8(FMath::Min(Far / 25.f, 250.f));
		if (Cells[NextCell] == Cell && Bands[NextCell] == Band) continue;
		Cells[NextCell] = Cell;
		Bands[NextCell] = Band;
		--Left;
		bMoved = true;
		const float Rim = 1.f - FMath::SmoothStep(0.30f, 0.98f, Far / (Radius * CellSize));
		const float Low = FMath::Lerp(0.45f, 1.f, FMath::SmoothStep(14.f, 45.f, Far));             // trodden down where the plane stands
		FRandomStream Dice(int32(HashCombineFast(GetTypeHash(Cell.X), GetTypeHash(Cell.Y))));
		for (int32 I = 0; I < Litter.Num(); ++I)
		{
			const FLitter& L = Litters[I];
			const float Px = Dice.FRand(), Py = Dice.FRand(), Heading = Dice.FRandRange(0.f, 2.f * PI), Size = Dice.FRand(), Chance = Dice.FRand();
			FTransform T(FQuat::Identity, At, FVector::ZeroVector);
			const float Room = L.Share * Rim - Chance;
			if (Room > 0.f)
			{
				const FVector P((Cell.X + Px) * CellSize, (Cell.Y + Py) * CellSize, At.Z);
				const FGroundSample G = Below(P);                                                  // each piece on its own spot of the ground
				if (!G.bWater && !G.bRunway && !G.bSolid)
				{
					const FVector Up = FVector(G.Normal.X, G.Normal.Y, -G.Normal.Z).GetSafeNormal();
					const float S = FMath::Lerp(L.Small, L.Big, Size) * (L.bStands ? Low : 1.f) * FMath::Min(1.f, 0.35f + Room * 6.f);
					T = FTransform(FQuat::FindBetweenNormals(FVector::UpVector, Up) * FQuat(FVector::UpVector, Heading), FVector(P.X, P.Y, -G.GroundDown * 100.f) - Up * L.Sink, FVector(S));
				}
			}
			Litter[I]->UpdateInstanceTransform(NextCell, T, true, false, true);
		}
	}
	if (bMoved) for (UInstancedStaticMeshComponent* C : Litter) C->MarkRenderStateDirty();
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
	DiscAngle = FMath::Fmod(DiscAngle + 90.f * Dt, 360.f);      // two smeared blades, as the shutter of a camera shows them
	Turn(PropDisc, FVector(1, 0, 0), DiscAngle);
	// seen from the camera on the wing the shadow map is too coarse for the rubber bands a few centimetres away
	if (const APlayerController* Player = GetWorld()->GetFirstPlayerController(); Player && Player->PlayerCameraManager)
	{
		const bool bOnBoard = FVector::DistSquared(Player->PlayerCameraManager->GetCameraLocation(), Parts[Airframe]->GetComponentLocation()) < FMath::Square(12.f);
		if (Parts[Airframe]->CastShadow == bOnBoard) Parts[Airframe]->SetCastShadow(!bOnBoard);
	}
	const bool bFast = M.EngineRpm > 1200.f;
	Parts[Propeller]->SetVisibility(!bFast);
	Parts[PropDisc]->SetVisibility(bFast);
}

void UToyRig::UpdateDamage(float Dt, const FAirframeDamage& D, const FVector& VelUe, const FVector& OmegaUe, const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground)
{
	if (!D.Any() || Parts.Num() != NumParts) return;
	bTouched = true;
	if (D.IsLost(EAirPart::Propeller))
	{
		Parts[Propeller]->SetVisibility(true);
		Parts[PropDisc]->SetVisibility(false);
	}
	const FVector Centre = GetComponentLocation();
	for (int32 i = 0; i < NumPieces; ++i)
	{
		USceneComponent* C = Pivots[i];
		FDebris& B = Debris[i];
		const bool bWhole = i != Prop && !Parts[WingPieceL]->GetStaticMesh();      // older import: the airframe is one piece
		if (!B.bLoose && !D.IsLost(PieceParts[i]))
		{
			if (i > WingR || bWhole) continue;
			// a bent wing: up and back about the cut
			const float Side = i == WingL ? -1.f : 1.f, Bent = D.Of(PieceParts[i]);
			const FVector Cut(0, 5.45 * Side, 2.7);
			const FQuat Q = FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(16.f * Bent * Side)) * FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(8.f * Bent * Side));
			C->SetRelativeLocationAndRotation(Cut - Q.RotateVector(Cut), Q);
			continue;
		}
		if (bWhole) continue;
		if (!B.bLoose)
		{
			C->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
			B.bLoose = true;
			B.Rot = C->GetComponentQuat();
			B.Pos = C->GetComponentTransform().TransformPosition(PieceMiddle[i]);
			const FVector Arm = B.Pos - Centre;
			B.Vel = VelUe * 0.8 + FVector::CrossProduct(OmegaUe, Arm) + Arm.GetSafeNormal() * FMath::FRandRange(60.f, 180.f) + FVector(0, 0, FMath::FRandRange(40.f, 160.f));
			B.Spin = OmegaUe + FMath::VRand() * FMath::FRandRange(5.f, 14.f);
		}
		if (B.bRest) continue;
		B.Vel.Z -= 981.f * Dt;
		B.Vel *= FMath::Exp(-(i == Prop || i == Gear ? 0.3f : 1.6f) * Dt);         // foam flutters down
		B.Pos += B.Vel * Dt;
		if (const float W = float(B.Spin.Size()); W > 1e-3f) B.Rot = FQuat(B.Spin / W, W * Dt) * B.Rot;
		const FGroundSample G = Ground(FVector(B.Pos.X, B.Pos.Y, -B.Pos.Z) * 0.01f);
		const float Floor = -G.GroundDown * 100.f + (G.bWater ? 0.f : 0.7f);
		if (B.Pos.Z < Floor)
		{
			B.Pos.Z = Floor;
			B.Vel.Z = G.bWater ? 0.f : FMath::Abs(B.Vel.Z) * 0.35f;
			const float Slide = FMath::Exp(-5.f * Dt);
			B.Vel.X *= Slide;
			B.Vel.Y *= Slide;
			B.Spin *= Slide;
			const FVector Flat = B.Rot.RotateVector(PieceFlat[i]);
			const FVector Up = FVector(G.Normal.X, G.Normal.Y, -G.Normal.Z).GetSafeNormal() * (Flat.Z < 0.f ? -1.f : 1.f);
			B.Rot = FQuat::Slerp(B.Rot, FQuat::FindBetweenNormals(Flat, Up) * B.Rot, FMath::Min(Dt * 8.f, 1.f)).GetNormalized();
			if (B.Vel.SizeSquared() < 400.f && B.Spin.SizeSquared() < 0.05f && FMath::Abs(FVector::DotProduct(Flat, Up)) > 0.995f) B.bRest = true;
		}
		C->SetWorldLocationAndRotation(B.Pos - B.Rot.RotateVector(PieceMiddle[i]), B.Rot);
	}
}

void UToyRig::Repair()
{
	if (!bTouched) return;
	bTouched = false;
	for (int32 i = 0; i < Pivots.Num(); ++i)
	{
		if (Debris[i].bLoose) Pivots[i]->AttachToComponent(this, FAttachmentTransformRules::KeepRelativeTransform);
		Debris[i] = FDebris();
		Pivots[i]->SetRelativeTransform(FTransform::Identity, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

#include "ToyRig.h"
#include "FlightModel.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "HAL/IConsoleManager.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"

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
	constexpr float HalfTrack = 4.55f, WheelR = 1.15f;
	constexpr float CardStep = 30.f;                      // cm between the points of the card on the ground
	constexpr int32 CardSide = 13;
	constexpr float GrassUp = 30.f;                       // cm: where the blades of the meadow close to a surface
	constexpr float EarthRadius = 300.f, EarthUp = 0.35f; // cm; the wheels sink that deep into the loose earth
	const TCHAR* const TurfNames[] = { TEXT("Turf"), TEXT("TurfB"), TEXT("TurfLow"), TEXT("Clover"), TEXT("Crumbs"), TEXT("Bits"), TEXT("Grit"), TEXT("TurfTall") };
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
	if (Card) Card->SetHiddenInGame(!bShow);
	if (Earth) Earth->SetHiddenInGame(!bShow);
	for (UInstancedStaticMeshComponent* C : Turf) C->SetHiddenInGame(!bShow);
	CardAt = NoCell;
}

void UToyRig::Surround(float Dt, float Speed, const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground)
{
	if (Parts.Num() != NumParts || Dt <= 0.f) return;
	const FVector At = GetOwner()->GetActorLocation();
	auto Below = [&Ground](const FVector& P) { return Ground(FVector(P.X, P.Y, -P.Z) * 0.01f); };
	const float Above = float(At.Z) + Below(At).GroundDown * 100.f;                    // cm
	Sit = FMath::FInterpConstantTo(Sit, Above < 9.f && Speed < 2.5f ? 1.f : 0.f, Dt, 3.f);
	const FQuat Q(FVector(0, 1, 0), FMath::DegreesToRadians(-SitDeg * FMath::SmoothStep(0.f, 1.f, Sit)));
	// standing, each wheel rests on the ground below it: the driving model only knows the middle
	float WantBank = 0.f, WantRise = 0.f;
	if (Above < 9.f && Speed < 2.5f)
	{
		const FTransform Body(GetOwner()->GetActorQuat(), At);
		float Gap[2];
		for (int32 I = 0; I < 2; ++I)
		{
			const FVector Foot = Body.TransformPosition(FVector(Axle.X, I ? HalfTrack : -HalfTrack, Axle.Z - WheelR));
			Gap[I] = float(Foot.Z) + Below(Foot).GroundDown * 100.f;
		}
		WantBank = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Gap[0] - Gap[1], 2.f * HalfTrack)), -20.f, 20.f);
		WantRise = FMath::Clamp(0.15f - 0.5f * (Gap[0] + Gap[1]), -2.f, 2.f);
	}
	Bank = FMath::FInterpTo(Bank, WantBank, Dt, 12.f);
	Rise = FMath::FInterpTo(Rise, WantRise, Dt, 12.f);
	const FVector Foot(Axle.X, 0, Axle.Z - WheelR);
	const FQuat Lean(FVector(1, 0, 0), FMath::DegreesToRadians(Bank));
	SetRelativeTransform(FTransform(Q, Axle - Q.RotateVector(Axle)) * FTransform(Lean, Foot - Lean.RotateVector(Foot) + FVector(0, 0, Rise)));
	static const auto* Quality = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.FoliageQuality"));
	const bool bLow = Quality && Quality->GetInt() <= 0;
	if (Above < 9.f && Speed < 0.3f && (FVector::DistSquared2D(At, EarthAt) > FMath::Square(400.f) || bEarthLow != bLow))
	{
		bEarthLow = bLow;
		LayGround(At, Below);
	}
	LayCard(Above, At, Below);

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
		None.Init(FTransform(FQuat::Identity, At - FVector(0, 0, 5000), FVector(0.001)), Side * Side);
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
			FTransform T(FQuat::Identity, At - FVector(0, 0, 5000), FVector(0.001));      // not used: deep in the ground, never of size 0 (drawn as a line across the ground)
			const bool bInWay = (I == Litter.Num() - 1 && Far < 50.f) || ((I == 3 || I == 4) && Far < 75.f);      // no stones where the propeller turns, no sticks through the tail
			const FVector P((Cell.X + Px) * CellSize, (Cell.Y + Py) * CellSize, At.Z);
			const bool bOwnEarth = FVector::DistSquared2D(P, EarthAt) < FMath::Square(L.bStands ? 130.f : 0.93f * EarthRadius);      // LayGround has its own
			const float Room = bInWay || bOwnEarth ? -1.f : L.Share * Rim - Chance;
			if (Room > 0.f)
			{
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

void UToyRig::LayCard(float Above, const FVector& At, const TFunctionRef<FGroundSample(const FVector& Ue)>& Below)
{
	// In flight the shadow map cuts the small shadow into black splinters, one on each blade of the meadow: there one soft shadow in the shape of
	// the plane lies on the tips of the grass, with the card moved to where the sun throws it
	const bool bHigh = Above > (bCardHigh ? 38.f : 48.f);
	if (bHigh != bCardHigh) { bCardHigh = bHigh; CardAt = FIntPoint(MAX_int32, MAX_int32); }
	const float Near = 1.f - FMath::SmoothStep(420.f, 620.f, Above);
	FVector Centre = At;
	if (bHigh)
	{
		static const TWeakObjectPtr<UMaterialParameterCollection> Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Flight/MPC_Flight.MPC_Flight"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		const FLinearColor Sun = Mpc.IsValid() ? UKismetMaterialLibrary::GetVectorParameterValue(this, Mpc.Get(), TEXT("SunDir")) : FLinearColor(0, 0, 1);
		Centre -= FVector(Sun.R, Sun.G, 0.f) / FMath::Max(Sun.B, 0.25f) * Above;
	}
	// The real shadow is as sharp as that of the straw beside it; only the few coarse shadow maps of Niedrig need the painted one
	static const auto* Quality = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.ShadowQuality"));
	const bool bPaint = Quality && Quality->GetInt() <= 0;
	const bool bOwn = (bPaint || bHigh) && Near > 0.5f && CardLook;
	// seen from the camera on the wing the shadow map is too coarse for the rubber bands a few centimetres away
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const bool bOnBoard = Player && Player->PlayerCameraManager && FVector::DistSquared(Player->PlayerCameraManager->GetCameraLocation(), Parts[Airframe]->GetComponentLocation()) < FMath::Square(12.f);
	for (int32 I = 0; I < NumParts; ++I)
	{
		const bool bCast = I != PropDisc && !bOwn && !(bPaint && bOnBoard && I == Airframe);
		if (bool(Parts[I]->CastShadow) != bCast) Parts[I]->SetCastShadow(bCast);
	}
	if (!Card)
	{
		Card = NewObject<UProceduralMeshComponent>(GetOwner(), TEXT("ToyCard"));
		Card->SetupAttachment(GetOwner()->GetRootComponent());
		Card->SetUsingAbsoluteLocation(true);
		Card->SetUsingAbsoluteRotation(true);
		Card->SetUsingAbsoluteScale(true);
		Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Card->SetGenerateOverlapEvents(false);
		Card->SetCastShadow(false);
		Card->bAffectDynamicIndirectLighting = false;
		Card->bAffectDistanceFieldLighting = false;
		Card->RegisterComponent();
		if (UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/ModelPlane/Kit/MI_MpCard.MI_MpCard"), nullptr, LOAD_NoWarn | LOAD_Quiet)) CardLook = UMaterialInstanceDynamic::Create(Look, this);
	}
	Card->SetVisibility(Near > 0.f && CardLook != nullptr);
	if (Near <= 0.f || !CardLook) return;
	const FIntPoint Mid(FMath::RoundToInt32(Centre.X / CardStep), FMath::RoundToInt32(Centre.Y / CardStep));
	if (Mid != CardAt)
	{
		CardAt = Mid;
		TArray<FVector> Pos, Nrm;
		TArray<FVector2D> Uv;
		TArray<FLinearColor> Col;
		TArray<int32> Tris;
		constexpr int32 Half = CardSide / 2;
		for (int32 Y = 0; Y < CardSide; ++Y)
		{
			for (int32 X = 0; X < CardSide; ++X)
			{
				const FVector P((Mid.X + X - Half) * CardStep, (Mid.Y + Y - Half) * CardStep, At.Z);
				const FGroundSample G = Below(P);
				const bool bEarth = !G.bWater && !G.bRunway && !G.bSolid;
				const float Rim = 1.f - FMath::SmoothStep(0.35f, 0.97f, float(FVector2D(X - Half, Y - Half).Size()) / Half);
				const float Own = 1.f - FMath::SmoothStep(0.80f, 1.f, float(FVector::Dist2D(P, EarthAt)) / EarthRadius);
				Pos.Add(FVector(P.X, P.Y, -G.GroundDown * 100.f + 0.15f + (Own > 0.f ? EarthUp : 0.f) + (bHigh && bEarth ? GrassUp : 0.f)));
				Nrm.Add(FVector::UpVector);
				Uv.Add(FVector2D(X, Y));
				Col.Add(FLinearColor(bEarth && !bHigh ? Rim * (1.f - Own) : 0.f, G.bWater ? 0.f : 1.f, 0.f, 1.f));      // red: grain, green: shadow
				if (X + 1 < CardSide && Y + 1 < CardSide)
				{
					const int32 V = Y * CardSide + X;
					Tris.Append({ V, V + CardSide, V + 1, V + 1, V + CardSide, V + CardSide + 1 });
				}
			}
		}
		Card->CreateMeshSection_LinearColor(0, Pos, Tris, Nrm, Uv, Col, TArray<FProcMeshTangent>(), false, false);
		Card->SetMaterial(0, CardLook);
	}
	const FVector Nose = Parts[Airframe]->GetForwardVector();
	CardLook->SetVectorParameterValue(TEXT("Place"), FLinearColor(At.X, At.Y, FMath::Max(Above - (bHigh ? GrassUp : 0.f), 0.f) + 2.f, Near));
	CardLook->SetVectorParameterValue(TEXT("Nose"), FLinearColor(Nose.X, Nose.Y, bPaint || bHigh ? 1.f : 0.f, bHigh ? 4.f : 1.f));
}

void UToyRig::LayGround(const FVector& At, const TFunctionRef<FGroundSample(const FVector& Ue)>& Below)
{
	EarthAt = At;
	CardAt = NoCell;
	for (FIntPoint& C : Cells) C = NoCell;
	auto Loose = [this](UPrimitiveComponent* C)
	{
		C->SetupAttachment(GetOwner()->GetRootComponent());
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetUsingAbsoluteScale(true);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->bAffectDynamicIndirectLighting = false;
		C->bAffectDistanceFieldLighting = false;
	};
	if (!Earth)
	{
		Earth = NewObject<UProceduralMeshComponent>(GetOwner(), TEXT("ToyEarth"));
		Loose(Earth);
		Earth->SetCastShadow(false);
		Earth->RegisterComponent();
	}
	UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Flight/ModelPlane/Kit/MI_MpGround.MI_MpGround"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Earth->SetVisibility(Look != nullptr);
	if (Look)
	{
		constexpr float Step = 25.f;
		constexpr int32 Half = int32(EarthRadius / Step), Side = 2 * Half + 1;
		TArray<FVector> Pos, Nrm;
		TArray<FVector2D> Uv;
		TArray<FLinearColor> Col;
		TArray<int32> Tris;
		for (int32 Y = 0; Y < Side; ++Y)
		{
			for (int32 X = 0; X < Side; ++X)
			{
				const FVector P(At.X + (X - Half) * Step, At.Y + (Y - Half) * Step, At.Z);
				const FGroundSample G = Below(P);
				const float Far = float(FVector2D(X - Half, Y - Half).Size()) / Half;
				Pos.Add(FVector(P.X, P.Y, -G.GroundDown * 100.f + EarthUp));
				Nrm.Add(FVector(G.Normal.X, G.Normal.Y, -G.Normal.Z).GetSafeNormal());
				Uv.Add(FVector2D(X, Y));
				Col.Add(FLinearColor(1, 1, 1, G.bWater || G.bRunway || G.bSolid ? 0.f : 1.f - FMath::SmoothStep(0.55f, 1.f, Far)));
				if (X + 1 < Side && Y + 1 < Side)
				{
					const int32 V = Y * Side + X;
					Tris.Append({ V, V + Side, V + 1, V + 1, V + Side, V + Side + 1 });
				}
			}
		}
		Earth->CreateMeshSection_LinearColor(0, Pos, Tris, Nrm, Uv, Col, TArray<FProcMeshTangent>(), false, false);
		Earth->SetMaterial(0, Look);
	}
	for (UInstancedStaticMeshComponent* C : Turf) C->DestroyComponent();
	Turf.Reset();
	constexpr int32 Kinds = UE_ARRAY_COUNT(TurfNames);
	TArray<FTransform> Put[Kinds];
	FRandomStream Dice(41);
	const float Reach = bEarthLow ? 150.f : 330.f;
	const FVector Tail = At - GetOwner()->GetActorForwardVector().GetSafeNormal2D() * 12.5f;      // lies on the grass and presses it down
	const int32 Cells2 = FMath::CeilToInt32(Reach / CellSize);
	for (int32 Y = -Cells2; Y <= Cells2; ++Y)
	{
		for (int32 X = -Cells2; X <= Cells2; ++X)
		{
			const FVector P = At + FVector((X + Dice.FRandRange(-0.25f, 0.25f)) * CellSize, (Y + Dice.FRandRange(-0.25f, 0.25f)) * CellSize, 0);
			const float Far = float(FVector::Dist2D(P, At));
			const float Bald = FMath::PerlinNoise2D(FVector2D(P) / 47.f) + 0.5f * FMath::PerlinNoise2D(FVector2D(P) / 19.f);      // earth shows between the lawn
			const float Chance = Dice.FRand(), Turn = Dice.FRandRange(0.f, 2.f * PI), Size = Dice.FRandRange(0.85f, 1.2f);
			const bool bClover = Dice.FRand() < 0.20f, bCrumbs = Dice.FRand() < (Bald < -0.05f ? 0.85f : 0.25f), bBits = Dice.FRand() < 0.16f, bSecond = Dice.FRand() < 0.5f;
			const FVector2D Aside(Dice.FRandRange(-8.f, 8.f), Dice.FRandRange(-8.f, 8.f));
			if (Far > Reach) continue;
			const FGroundSample G = Below(P);
			if (G.bWater || G.bRunway || G.bSolid) continue;
			const FVector Up = FVector(G.Normal.X, G.Normal.Y, -G.Normal.Z).GetSafeNormal();
			const FQuat Q = FQuat::FindBetweenNormals(FVector::UpVector, Up) * FQuat(FVector::UpVector, Turn);
			auto Lay = [&](int32 Kind, FVector2D Off, float Wide, float High)
			{
				const FVector Side(Off.X, Off.Y, -(Up.X * Off.X + Up.Y * Off.Y) / FMath::Max(Up.Z, 0.3));
				Put[Kind].Add(FTransform(Q, FVector(P.X, P.Y, -G.GroundDown * 100.f + EarthUp) + Side, FVector(Wide, Wide, High)));
			};
			const float Rim = 1.f - FMath::SmoothStep(0.62f, 1.f, Far / Reach);
			const float Trodden = FMath::Lerp(0.55f, 1.f, FMath::SmoothStep(12.f, 38.f, Far)) * FMath::Lerp(0.20f, 1.f, FMath::SmoothStep(13.f, 27.f, float(FVector::Dist2D(P, Tail))));
			// up to the tall grass of the meadow, which was cut short here and grows up between 1.1 and 2.5 m (ACessnaPawn::UpdateGrass)
			if (Far > 62.f && (!bEarthLow || bSecond) && Bald > -0.45f)
			{
				const float Up1 = FMath::SmoothStep(60.f, bEarthLow ? 170.f : 250.f, Far + 34.f * Bald);
				Lay(7, Aside, Size * FMath::Lerp(0.8f, 1.15f, Up1), Size * FMath::Lerp(0.30f, 1.5f, Up1));
			}
			if (Bald > -0.34f && Chance < 0.25f + 0.75f * Rim) Lay(Far > (bEarthLow ? 40.f : 115.f) ? 2 : bSecond ? 1 : 0, FVector2D::ZeroVector, Size, Size * Trodden * FMath::GetMappedRangeValueClamped(FVector2f(-0.22f, 0.25f), FVector2f(0.55f, 1.f), Bald));
			if (!bEarthLow && Far > 14.f && Far < 100.f && Bald > -0.12f) Lay(bSecond ? 0 : 1, Aside, Size, Size * Trodden * 0.85f);      // dense where the plane is seen from close by
			if (bClover && Far > 30.f && (!bEarthLow || Far < 90.f)) Lay(3, Aside, Size, Size * Trodden);
			if (!bEarthLow && Far < 190.f)
			{
				if (bCrumbs) Lay(4, FVector2D::ZeroVector, Size, Size);
				if (Far < 95.f) Lay(6, FVector2D::ZeroVector, Size, 1.f);
				if (bBits && Far > 20.f) Lay(5, Aside, Size, Size);
			}
		}
	}
	for (int32 K = 0; K < Kinds; ++K)
	{
		const FString Path = FString::Printf(TEXT("/Game/Flight/ModelPlane/Kit/SM_Model_%s.SM_Model_%s"), TurfNames[K], TurfNames[K]);
		UStaticMesh* Mesh = Put[K].Num() ? LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet) : nullptr;
		if (!Mesh) continue;
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(GetOwner());
		Loose(C);
		C->SetCastShadow(!bEarthLow);
		C->SetStaticMesh(Mesh);
		C->SetCullDistances(2500, 4000);
		C->RegisterComponent();
		C->AddInstances(Put[K], false, true);
		Turf.Add(C);
	}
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

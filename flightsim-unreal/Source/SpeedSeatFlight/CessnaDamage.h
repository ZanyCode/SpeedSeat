#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "FlightModel.h"
#include "CessnaDamage.generated.h"

class UStaticMeshComponent;

/**
 * Shows the damage of the Cessna: at the first damage the whole airframe is swapped for the parts from
 * Tools/build_cessna_damage.py; dented parts change shape, broken ones fall off, bounce and stay where they land.
 * Without those meshes (Content/Python/import_cessna_damage.py not run yet) the aircraft just keeps its whole model.
 */
UCLASS()
class SPEEDSEATFLIGHT_API UCessnaDamageRig : public USceneComponent
{
	GENERATED_BODY()
public:
	UCessnaDamageRig();

	/** The moving parts that leave with a broken piece; called from the pawn's constructor. */
	void Build(AActor* Owner, UStaticMeshComponent* InAirframe, UStaticMeshComponent* InElevator, UStaticMeshComponent* InLights, UStaticMeshComponent* InPropeller,
		UStaticMeshComponent* AileronL, UStaticMeshComponent* AileronR, UStaticMeshComponent* Rudder);
	/** Every frame. VelUe / OmegaUe: motion of the aircraft (cm/s, rad/s, UE world axes). Ground: height query in the model's frame. */
	void Update(float Dt, const FAirframeDamage& D, const FVector& VelUe, const FVector& OmegaUe, float ElevatorDeg,
		const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground);
	/** Puts everything back together. */
	void Repair();
	/** The propeller to turn: the whole or the bent one. */
	UStaticMeshComponent* PropellerNow() const { return bShown && bPropBent && PropellerBent->GetStaticMesh() ? PropellerBent : Propeller; }

private:
	enum EPiece { GearNose, GearL, GearR, TipL, TipR, OuterL, OuterR, StabL, StabR, Fin, NumPieces };
	// plain pointers: all of these are components of the same actor, set in its constructor
	USceneComponent* Pivots[NumPieces] = {};   // one per piece, all at the airframe's origin
	TMap<FName, UStaticMeshComponent*> Parts;
	UStaticMeshComponent* Airframe = nullptr;
	UStaticMeshComponent* Elevator = nullptr;
	UStaticMeshComponent* Lights = nullptr;
	UStaticMeshComponent* Propeller = nullptr;
	UStaticMeshComponent* PropellerBent = nullptr;
	bool bShown = false, bPropBent = false;

	struct FDebris { bool bLoose = false, bRest = false; FVector Pos, Vel, Spin; FQuat Rot; };
	FDebris Debris[NumPieces];
	UStaticMeshComponent* AddPart(AActor* Owner, const TCHAR* Name, USceneComponent* Parent, const FVector& Loc = FVector::ZeroVector);
	void ShowPart(const TCHAR* Name, bool bOn);
	void Release(int32 Piece, const FVector& VelUe, const FVector& OmegaUe);
	void Fly(int32 Piece, float Dt, const TFunctionRef<FGroundSample(const FVector& Ned)>& Ground);
	void Bend(int32 Piece, float SpanCm, float Up, float Back);
	USceneComponent* HomeOf(int32 Piece) const;
};

// The way from the beach onto the jetty of the harbour. Its deck begins a good metre above the sand, higher than anybody can jump: one more
// piece of the jetty, added when the game starts, leads from there down into the sand. An instance more of what stands there already:
// same wood, same collision, no draw call.
#include "FlightLife.h"
#include "FlightObstacles.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "UObject/UObjectIterator.h"

void AFlightLife::AddJettyRamp()
{
	constexpr double Half = 500.0, Deck = 140.0;      // tools/build_props.py: pier()
	struct FPiece { UInstancedStaticMeshComponent* C; int32 Index; FTransform T; };
	TArray<FPiece> Pieces;
	FVector Head = FVector::ZeroVector;
	bool bHead = false;
	for (TObjectIterator<UInstancedStaticMeshComponent> It; It; ++It)
	{
		if (It->GetWorld() != GetWorld() || !It->GetStaticMesh()) continue;
		const FString Name = It->GetStaticMesh()->GetName();
		if (Name != TEXT("pier") && Name != TEXT("pier_head")) continue;
		for (int32 i = 0; i < It->GetInstanceCount(); ++i)
		{
			FTransform T;
			if (!It->GetInstanceTransform(i, T, true)) continue;
			if (Name == TEXT("pier")) Pieces.Add({ *It, i, T });
			else { Head = T.GetLocation(); bHead = true; }
		}
	}
	if (!bHead || Pieces.IsEmpty()) return;
	Pieces.Sort([&](const FPiece& A, const FPiece& B) { return FVector::DistSquared2D(A.T.GetLocation(), Head) > FVector::DistSquared2D(B.T.GetLocation(), Head); });
	const FPiece& Last = Pieces[0];      // at the beach
	const FVector Land = (Last.T.GetLocation() - Head).GetSafeNormal2D();
	const FVector Top = Last.T.GetLocation() + Land * Half + FVector(0, 0, Deck - 1.0);
	FHitResult Hit;
	const FVector Foot = Top + Land * 2.0 * Half;
	if (!GetWorld()->LineTraceSingleByObjectType(Hit, Foot + FVector(0, 0, 1000), Foot - FVector(0, 0, 1000), FFlightObstacles::Solid(), FCollisionQueryParams(SCENE_QUERY_STAT(JettyRamp), true))) return;
	const FVector Along = (Hit.ImpactPoint + FVector(0, 0, 4) - Top).GetSafeNormal();
	UE_LOG(LogTemp, Display, TEXT("Jetty: deck %.2f m, sand %.2f m (%s), slope %.1f degrees"), Top.Z / 100.0, Hit.ImpactPoint.Z / 100.0, *GetNameSafe(Hit.GetComponent()), FMath::RadiansToDegrees(FMath::Asin(Along.Z)));
	if (FMath::Abs(Along.Z) > 0.3) return;
	const FMatrix M = FRotationMatrix::MakeFromXZ(Along, FVector::UpVector);
	const int32 New = Last.C->AddInstance(FTransform(M.ToQuat(), Top + Along * Half - M.GetUnitAxis(EAxis::Z) * Deck, Last.T.GetScale3D()), true);
	const int32 N = Last.C->NumCustomDataFloats;
	if (New >= 0 && N > 0 && Last.C->PerInstanceSMCustomData.Num() >= (Last.Index + 1) * N)
	{
		const TArray<float> Look(&Last.C->PerInstanceSMCustomData[Last.Index * N], N);
		Last.C->SetCustomData(New, Look, true);
	}
}

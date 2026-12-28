// What the jeep leaves behind: dust and flying grit from the wheels, tyre prints that fade. Both are cheap: two small meshes
// written by the CPU, one draw call each, no particle system.
#include "JeepRig.h"
#include "JeepCourse.h"
#include "JeepModel.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

namespace
{
	constexpr int32 NumPuffs = 560;
	constexpr int32 NumPrints = 180;          // points of each of the two prints
	constexpr float PrintStep = 38.f;         // cm between them
	constexpr float PrintHalf = 14.5f;        // half width, cm
	constexpr float PrintLength = 50.f;       // cm of ground one picture of the tyre covers

	float Fade(float X, float A, float B) { return FMath::SmoothStep(A, B, X); }

	/** Untouched slots are drawn as nothing: all corners in one point. */
	void Quads(int32 Num, TArray<int32>& Tris)
	{
		for (int32 I = 0; I < Num; ++I)
		{
			const int32 V = I * 4;
			Tris.Append({ V, V + 1, V + 2, V, V + 2, V + 3 });
		}
	}

	UProceduralMeshComponent* MakeMesh(USceneComponent* At, const TCHAR* Name, const TCHAR* Material, int32 Verts, const TArray<int32>& Tris)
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
		TArray<FVector> P, N;
		TArray<FVector2D> Uv;
		TArray<FLinearColor> C;
		P.SetNumZeroed(Verts); N.Init(FVector::UpVector, Verts); Uv.SetNumZeroed(Verts); C.Init(FLinearColor(0, 0, 0, 0), Verts);
		M->CreateMeshSection_LinearColor(0, P, Tris, N, Uv, C, TArray<FProcMeshTangent>(), false, false);
		const FString Path = FString::Printf(TEXT("/Game/Flight/Jeep/Car/%s.%s"), Material, Material);
		if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet)) M->SetMaterial(0, Mat);
		else M->SetVisibility(false);
		return M;
	}
}

void UJeepRig::BuildTrail()
{
	TArray<int32> Tris;
	Quads(NumPuffs, Tris);
	DustMesh = MakeMesh(this, TEXT("JeepDust"), TEXT("M_JeepDust"), NumPuffs * 4, Tris);
	DustMesh->SetTranslucentSortPriority(2);
	Tris.Reset();
	for (int32 W = 0; W < 2; ++W)
	{
		for (int32 I = 0; I + 1 < NumPrints; ++I)
		{
			const int32 A = (W * NumPrints + I) * 2;
			Tris.Append({ A, A + 1, A + 2, A + 1, A + 3, A + 2 });
		}
	}
	PrintMesh = MakeMesh(this, TEXT("JeepPrints"), TEXT("M_JeepTyreTrack"), NumPrints * 4, Tris);
	ShadeMesh = MakeMesh(this, TEXT("JeepShade"), TEXT("M_JeepShade"), 4, { 0, 1, 2, 0, 2, 3 });
	ShadeMesh->SetTranslucentSortPriority(-1);          // under the dust and over the prints
	Puffs.SetNum(NumPuffs);
}

void UJeepRig::WriteShade(const FJeepModel& M)
{
	// one card through the four points where the tyres stand; the material knows where body and tyres are (metres in the UV)
	const FTransform T = GetComponentTransform();
	const float X = FJeepModel::AxleX * 100.f, Y = FJeepModel::TrackY * 100.f;
	FVector Foot[4];
	float Down = 0.f;
	for (int32 W = 0; W < 4; ++W)
	{
		Foot[W] = T.TransformPosition(FVector(W < 2 ? X : -X, W % 2 ? Y : -Y, -(FJeepModel::HubTop + M.WheelDrop[W] + FJeepModel::WheelR) * 100.f));
		if (M.WheelDown[W]) Down += 0.25f;
	}
	static const auto* Quality = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.ShadowQuality"));
	// the coarse shadow map of Niedrig tears the car's shadow into loose spots: there the card paints it, as long as the car stands on its wheels
	const bool bLow = Quality && Quality->GetInt() <= 0, bPaint = bLow && Down >= 0.5f && M.WaterDepth <= 0.f;
	for (UStaticMeshComponent* C : Parts)
	{
		if (!C) continue;
		if (bPaint && C->CastShadow) { C->SetCastShadow(false); Unshaded.Add(C); }
	}
	if (!bPaint && Unshaded.Num())
	{
		for (UStaticMeshComponent* C : Unshaded) if (C) C->SetCastShadow(true);
		Unshaded.Reset();
	}
	const float Strength = (M.WaterDepth > 0.f ? 0.f : Down) * (bLow ? 1.f : FMath::Min(GroundKind[0], GroundKind[1]) == 1 ? 0.f : 0.9f);      // in grass it only blackened the gaps between the blades
	const FVector2D Ahead = FVector2D(T.GetUnitAxis(EAxis::X)).GetSafeNormal();
	const FVector Mid = (Foot[0] + Foot[1] + Foot[2] + Foot[3]) * 0.25, Along = (Foot[0] + Foot[1] - Foot[2] - Foot[3]) / (4.0 * X), Across = (Foot[1] + Foot[3] - Foot[0] - Foot[2]) / (4.0 * Y);
	// on the course the ground one sees rises above the one the wheels roll on: the card lies over the highest shoulder, or light patches with hard edges show through
	float Seen = 0.f;
	if (FMath::Max(GroundKind[0], GroundKind[1]) == 2)
	{
		for (int32 I = -2; I <= 2; ++I) for (int32 K = -2; K <= 2; ++K) Seen = FMath::Max(Seen, AJeepCourse::SeenAbove(Mid + (Along * (I * 1.1) + Across * (K * 0.6)) * 100.0));
	}
	const FVector Up = FVector::CrossProduct(Along, Across).GetSafeNormal() * (1.2 + FMath::Min(Seen, 9.f));
	TArray<FVector> Pos, Nrm;
	TArray<FVector2D> Uv, Heading;
	TArray<FLinearColor> Col;
	const FVector2D Size = bPaint ? FVector2D(3.6, 2.8) : FVector2D(2.4, 1.5);
	for (const FVector2D& Corner : { FVector2D(1, -1), FVector2D(1, 1), FVector2D(-1, 1), FVector2D(-1, -1) })
	{
		const FVector2D C = Corner * Size;
		Pos.Add(Mid + (Along * C.X + Across * C.Y) * 100.0 + Up);
		Uv.Add(C);
		Heading.Add(Ahead);
		Col.Add(FLinearColor(bPaint ? 1.f : 0.f, bLow ? 1.f : 0.15f, 1.f, Strength));      // with a real shadow only the contact of the tyres
	}
	ShadeMesh->UpdateMeshSection_LinearColor(0, Pos, Nrm, Uv, Heading, TArray<FVector2D>(), TArray<FVector2D>(), Col, TArray<FProcMeshTangent>(), false);
}

void UJeepRig::ClearTrail()
{
	for (FPuff& P : Puffs) P.Life = 0.f;
	for (TArray<FPrint>& P : Prints) P.Reset();
	bTrailMoved = true;
}

void UJeepRig::Puff(const FVector& At, const FVector& Vel, const FLinearColor& Tint, float Size, float Life, float Alpha, bool bGrit)
{
	FPuff& P = Puffs[NextPuff];
	NextPuff = (NextPuff + 1) % NumPuffs;
	P.Pos = At;
	P.Vel = Vel;
	P.Tint = Tint;
	P.Size = Size;
	P.Age = 0.f;
	P.Life = Life;
	P.Alpha = Alpha;
	P.Turn = Rnd.FRandRange(0.f, 2.f * PI);
	P.Cell = bGrit ? 3 : Rnd.RandRange(0, 2);
}

void UJeepRig::UpdateTrail(float Dt, const FJeepModel& M)
{
	if (ShadeMesh) WriteShade(M);
	if (!DustMesh || !PrintMesh || Dt <= 0.f) return;
	const FTransform T = GetComponentTransform();
	const FVector Up = T.GetUnitAxis(EAxis::Z);
	const FVector Moved = T.GetLocation() - LastAt;
	LastAt = T.GetLocation();
	// put somewhere else (start, rescue, next picture): nothing connects the two places
	if (Moved.SizeSquared() > FMath::Square(FMath::Max(300.0, 9000.0 * Dt))) { ClearTrail(); return; }
	const FVector Vel = T.TransformVectorNoScale(FVector(M.VelBody.X, M.VelBody.Y, -M.VelBody.Z)) * 100.0;
	// drawn again without a step of the car (review pictures): no time has passed for the dust either
	if (Moved.IsNearlyZero(0.01) && Vel.SizeSquared() > 1e4) Dt = 0.f;
	const float Speed = float(Vel.Size()) * 0.01f;                   // m/s
	const float Slip = FMath::Clamp(M.SlipAmount, 0.f, 1.f);

	for (int32 W = 0; W < 4; ++W)
	{
		const FVector Hub(W < 2 ? FJeepModel::AxleX * 100.f : -FJeepModel::AxleX * 100.f, W % 2 ? FJeepModel::TrackY * 100.f : -FJeepModel::TrackY * 100.f,
			-(FJeepModel::HubTop + M.WheelDrop[W]) * 100.f);
		const FVector Foot = T.TransformPosition(Hub - FVector(0, 0, FJeepModel::WheelR * 100.f));
		const bool bDown = M.WheelDown[W] && M.WaterDepth <= 0.f;
		if (W >= 2) Print(W - 2, Foot, Up, bDown);
		// what the wheel stands on: known from the last look at the ground
		// in the air for a moment: the count goes on, a wheel that hops over the ground must still throw dust
		if (!bDown || GroundKind[W / 2] == 0 || Speed < 1.2f) continue;
		const bool bEarth = GroundKind[W / 2] == 2;
		Travelled[W] += (Speed + Slip * 5.f) * Dt;
		const float Every = W < 2 ? 2.4f : 0.36f;                        // so close that the clouds run into one another
		if (Travelled[W] < Every) continue;
		Travelled[W] = FMath::Fmod(Travelled[W], Every) - Every * Rnd.FRandRange(0.f, 0.45f);      // never in even steps
		const float Power = FMath::Clamp(Fade(Speed, 1.f, 11.f) + Slip * 0.45f, 0.f, 1.2f);
		const float Out = W % 2 ? 1.f : -1.f;
		const FVector Side = T.GetUnitAxis(EAxis::Y) * Out;
		const FVector Drift = Vel * Rnd.FRandRange(0.10f, 0.30f) + Side * Rnd.FRandRange(10.f, 70.f) + FVector(Rnd.FRandRange(-30.f, 30.f), Rnd.FRandRange(-30.f, 30.f), Rnd.FRandRange(50.f, 130.f) * (0.4f + 0.6f * Power));
		const FLinearColor Tint = bEarth ? FLinearColor(0.56f, 0.315f, 0.205f) : FLinearColor(0.46f, 0.39f, 0.27f);
		const float Shade = Rnd.FRandRange(0.88f, 1.08f);
		// begins well behind the tyre, low, and grows on the way: tyres and shadow stay clear, two plumes with little between them
		Puff(Foot - Vel.GetSafeNormal() * (W < 2 ? Rnd.FRandRange(40.f, 80.f) : Rnd.FRandRange(65.f, 115.f)) + FVector(0, 0, 2), Drift * FVector(0.45, 0.6, 0.9), Tint * Shade, (17.f + 17.f * Power) * Rnd.FRandRange(0.8f, 1.35f), Rnd.FRandRange(2.8f, 5.2f), (bEarth ? 1.0f : 0.20f) * Rnd.FRandRange(0.6f, 1.1f) * Power * (W < 2 ? 0.10f + 0.5f * Slip : 1.f), false);
		// the wake of the car draws dust in between the two wheels: thin, so that the shadow shows through
		if (bEarth && W >= 2 && Rnd.FRand() < 0.4f) Puff(Foot - Vel.GetSafeNormal() * Rnd.FRandRange(190.f, 330.f) - Side * Rnd.FRandRange(25.f, 80.f) + FVector(0, 0, Rnd.FRandRange(6.f, 22.f)), Drift * FVector(0.9, 0.9, 0.6), Tint * Shade * 0.95f, (24.f + 18.f * Power) * Rnd.FRandRange(0.8f, 1.3f), Rnd.FRandRange(1.8f, 3.4f), 0.20f * Rnd.FRandRange(0.6f, 1.1f) * Power, false);
		// what the tyre tears off: short and thick
		if (bEarth && W >= 2 && Rnd.FRand() < 0.6f) Puff(Foot - Vel.GetSafeNormal() * Rnd.FRandRange(60.f, 105.f) + FVector(0, 0, 6), Drift * FVector(1.3, 1.3, 0.9), Tint * Shade * 0.86f, (9.f + 9.f * Power) * Rnd.FRandRange(0.8f, 1.3f), Rnd.FRandRange(0.5f, 0.95f), 0.80f * Power, false);
		for (int32 K = 0; bEarth && K < (W < 2 ? 1 : 2); ++K)
		{
			if (Rnd.FRand() < 0.16f * Power)      // a clod, bigger and darker than the grit
				Puff(Foot + FVector(0, 0, 10), Vel * Rnd.FRandRange(0.30f, 0.60f) + Side * Rnd.FRandRange(-10.f, 90.f) + FVector(0, 0, Rnd.FRandRange(220.f, 380.f)), FLinearColor(0.21f, 0.115f, 0.070f), 30.f, Rnd.FRandRange(0.55f, 0.80f), 1.f, true);
			if (Rnd.FRand() > 0.55f * Power + Slip * 0.5f) continue;
			const FVector Throw = Vel * Rnd.FRandRange(0.40f, 0.80f) + Side * Rnd.FRandRange(-20.f, 110.f) + FVector(0, 0, Rnd.FRandRange(160.f, 340.f));
			Puff(Foot + FVector(0, 0, 8), Throw, FLinearColor(0.27f, 0.175f, 0.115f), 17.f, Rnd.FRandRange(0.45f, 0.75f), 1.f, true);
		}
	}

	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Cam) return;
	const FRotationMatrix R(Cam->GetCameraRotation());
	const FVector Right = R.GetUnitAxis(EAxis::Y), High = R.GetUnitAxis(EAxis::Z), Viewer = Cam->GetCameraLocation();
	TArray<FVector> Pos, Nrm;
	TArray<FVector2D> Uv;
	TArray<FLinearColor> Col;
	Pos.Reserve(NumPuffs * 4); Nrm.Reserve(NumPuffs * 4); Uv.Reserve(NumPuffs * 4); Col.Reserve(NumPuffs * 4);
	bool bAny = false;
	for (FPuff& P : Puffs)
	{
		P.Age += Dt;
		if (P.Age >= P.Life)
		{
			P.Life = 0.f;
			for (int32 K = 0; K < 4; ++K) { Pos.Add(LastAt); Nrm.Add(FVector::UpVector); Uv.Add(FVector2D::ZeroVector); Col.Add(FLinearColor(0, 0, 0, 0)); }
			continue;
		}
		bAny = true;
		const bool bGrit = P.Cell == 3;
		const float X = P.Age / P.Life;
		if (bGrit) P.Vel.Z -= 981.f * Dt;
		else
		{
			// the air stops it at once, the light wind carries it on
			P.Vel = FMath::VInterpTo(P.Vel, FVector(35, 20, 14), Dt, 2.4f);
		}
		P.Pos += P.Vel * Dt;
		const float Size = bGrit ? P.Size * (1.f + 1.6f * X) : P.Size * (1.f + 4.8f * FMath::Pow(X, 0.72f));
		const float Near = Fade(float(FVector::Dist(P.Pos, Viewer)), Size * 0.7f, Size * 2.0f + 60.f);      // never a wall in front of the eyes
		const float A = P.Alpha * Fade(P.Age, bGrit ? -0.02f : 0.f, bGrit ? 0.03f : 0.10f) * FMath::Pow(1.f - X, 1.4f) * Near;
		const float Turn = P.Turn + (bGrit ? 5.f : 0.35f) * P.Age;
		const FVector Ax = (Right * FMath::Cos(Turn) + High * FMath::Sin(Turn)) * Size, Ay = (High * FMath::Cos(Turn) - Right * FMath::Sin(Turn)) * Size;
		const FVector At = P.Pos + FVector(0, 0, bGrit ? 0.f : Size * 0.35f);
		const FVector2D C(P.Cell % 2 * 0.5f, P.Cell / 2 * 0.5f);
		Pos.Append({ At - Ax - Ay, At + Ax - Ay, At + Ax + Ay, At - Ax + Ay });
		// normals of a ball, for the side in the sun
		const FVector Bulge = -R.GetUnitAxis(EAxis::X) * Size * 0.7f;
		for (const FVector& Q : { Bulge - Ax - Ay, Bulge + Ax - Ay, Bulge + Ax + Ay, Bulge - Ax + Ay }) Nrm.Add(Q.GetSafeNormal());
		Uv.Append({ C + FVector2D(0.004, 0.496), C + FVector2D(0.496, 0.496), C + FVector2D(0.496, 0.004), C + FVector2D(0.004, 0.004) });
		const FLinearColor Tinted(P.Tint.R, P.Tint.G, P.Tint.B, A);
		Col.Append({ Tinted, Tinted, Tinted, Tinted });
	}
	if (bAny || bDustShown) DustMesh->UpdateMeshSection_LinearColor(0, Pos, Nrm, Uv, Col, TArray<FProcMeshTangent>(), false);
	bDustShown = bAny;
	if (bTrailMoved) WritePrints();
}

void UJeepRig::Print(int32 Side, const FVector& Foot, const FVector& Up, bool bDown)
{
	TArray<FPrint>& P = Prints[Side];
	if (!bDown)
	{
		if (P.Num() && P.Last().Alpha > 0.f) { P.Last().Alpha = 0.f; bTrailMoved = true; }      // in the air: the print ends here
		return;
	}
	if (P.Num() && FVector::DistSquared2D(P.Last().At, Foot) < FMath::Square(PrintStep)) return;
	// one look at the ground for each new point: height, slope and kind
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(JeepPrint), false, GetOwner());
	const bool bHit = GetWorld()->LineTraceSingleByObjectType(Hit, Foot + Up * 60.f, Foot - Up * 60.f, FCollisionObjectQueryParams(ECC_WorldStatic), Q);
	const UPrimitiveComponent* C = Hit.GetComponent();
	const bool bCourse = C && C->ComponentHasTag(TEXT("JeepCourse"));
	const bool bLand = C && C->GetClass()->GetName().Contains(TEXT("Landscape"));
	GroundKind[1] = !bHit ? 0 : bCourse ? 2 : bLand ? 1 : 0;           // 0 hard, 1 grass, 2 earth
	GroundKind[0] = GroundKind[1];
	FPrint N;
	N.At = bHit ? FVector(Hit.ImpactPoint) + Hit.ImpactNormal * 1.6f : Foot;
	if (bCourse) N.At.Z += AJeepCourse::SeenAbove(N.At);              // the ruts one sees are not in the ground the wheels roll on
	const FVector Along = P.Num() ? (N.At - P.Last().At).GetSafeNormal() : GetForwardVector();
	N.Across = FVector::CrossProduct(bHit ? FVector(Hit.ImpactNormal) : Up, Along).GetSafeNormal() * PrintHalf;
	N.Alpha = GroundKind[1] == 2 ? 1.f : GroundKind[1] == 1 ? 0.5f : 0.f;
	N.V = P.Num() ? P.Last().V + float(FVector::Dist(N.At, P.Last().At)) / PrintLength : 0.f;
	if (P.Num() && P.Last().Alpha <= 0.f) P.Last().At = N.At;         // starts again after a jump
	if (P.Num() >= NumPrints) P.RemoveAt(0, 1, EAllowShrinking::No);
	P.Add(N);
	bTrailMoved = true;
}

void UJeepRig::WritePrints()
{
	bTrailMoved = false;
	TArray<FVector> Pos, Nrm;
	TArray<FVector2D> Uv;
	TArray<FLinearColor> Col;
	Pos.Reserve(NumPrints * 4); Uv.Reserve(NumPrints * 4); Col.Reserve(NumPrints * 4);
	for (const TArray<FPrint>& P : Prints)
	{
		// the newest point is the last one; unused slots collapse in front of the oldest
		const int32 Unused = NumPrints - P.Num();
		for (int32 I = 0; I < NumPrints; ++I)
		{
			if (P.Num() == 0) { Pos.Append({ LastAt, LastAt }); Uv.Append({ FVector2D::ZeroVector, FVector2D::ZeroVector }); Col.Append({ FLinearColor(0, 0, 0, 0), FLinearColor(0, 0, 0, 0) }); continue; }
			const FPrint& Q = P[FMath::Max(I - Unused, 0)];
			// comes up over the first metres behind the wheel: in the shadow of the car a full print was a black ribbed strip with a cut-off end
			const float Old = I < Unused ? 0.f : Fade(float(I) / NumPrints, 0.02f, 0.45f) * Fade(float(NumPrints - 1 - I), 0.f, 11.f) * 0.85f;
			const FVector A = I < Unused ? FVector::ZeroVector : Q.Across;
			Pos.Append({ Q.At - A, Q.At + A });
			Uv.Append({ FVector2D(0, Q.V), FVector2D(1, Q.V) });
			const FLinearColor C(1, 1, 1, Q.Alpha * Old);
			Col.Append({ C, C });
		}
	}
	PrintMesh->UpdateMeshSection_LinearColor(0, Pos, Nrm, Uv, Col, TArray<FProcMeshTangent>(), false);
}

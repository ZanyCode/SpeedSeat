#include "FlightLife.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Camera/PlayerCameraManager.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	UStaticMesh* LoadLife(const TCHAR* Path)
	{
		return LoadObject<UStaticMesh>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
}

AFlightLife::AFlightLife()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

UStaticMeshComponent* AFlightLife::AddPart(UStaticMesh* M, bool bShadow)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(bShadow);
	C->SetupAttachment(RootComponent);
	C->RegisterComponent();
	Parts.Add(C);
	return C;
}

void AFlightLife::BeginPlay()
{
	Super::BeginPlay();
	AddJettyRamp();
	UStaticMesh* BoatMeshes[] = { LoadLife(TEXT("/Game/Flight/Kit/Meshes/boat_yacht.boat_yacht")), LoadLife(TEXT("/Game/Flight/Kit/Meshes/boat_fishing.boat_fishing")),
		LoadLife(TEXT("/Game/Flight/Kit/Meshes/boat_dinghy.boat_dinghy")) };
	UStaticMesh* Wake = LoadLife(TEXT("/Game/Flight/Life/wake.wake"));
	UStaticMesh* GullB = LoadLife(TEXT("/Game/Flight/Life/bird_gull_body.bird_gull_body"));
	UStaticMesh* GullW = LoadLife(TEXT("/Game/Flight/Life/bird_gull_wing.bird_gull_wing"));
	UStaticMesh* FrigB = LoadLife(TEXT("/Game/Flight/Life/bird_frigate_body.bird_frigate_body"));
	UStaticMesh* FrigW = LoadLife(TEXT("/Game/Flight/Life/bird_frigate_wing.bird_frigate_wing"));
	UStaticMesh* Dolph = LoadLife(TEXT("/Game/Flight/Life/dolphin.dolphin"));

	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		for (const FName& T : It->Tags)
		{
			TArray<FString> P;
			T.ToString().ParseIntoArray(P, TEXT(":"));
			if (P.Num() < 3) continue;
			const FVector C = It->GetActorLocation();
			const int32 N = FCString::Atoi(*P[1]);
			const float Radius = FCString::Atof(*P[2]) * 100.f;
			if (P[0] == TEXT("LifeBoats"))
			{
				for (int32 i = 0; i < N; ++i)
				{
					FBoat B;
					UStaticMesh* M = BoatMeshes[Rng.RandRange(0, 2)];
					if (!M) continue;
					B.Hull = AddPart(M);
					// the Cessna can hit them; only its own object traces see this
					B.Hull->SetCollisionResponseToAllChannels(ECR_Ignore);
					B.Hull->SetCollisionObjectType(ECC_WorldDynamic);
					B.Hull->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
					if (Wake) B.Wake = AddPart(Wake, false);
					B.C = C + FVector(Rng.FRandRange(-0.3f, 0.3f), Rng.FRandRange(-0.3f, 0.3f), 0.f) * Radius;
					B.R = Radius * Rng.FRandRange(0.5f, 1.f);
					B.Speed = Rng.FRandRange(300.f, 700.f);
					B.Phase = Rng.FRandRange(0.f, 2.f * PI);
					B.Ecc = Rng.FRandRange(0.45f, 0.9f);
					B.Dir = Rng.FRand() < 0.5f ? -1.f : 1.f;
					Boats.Add(B);
				}
			}
			else if (P[0] == TEXT("LifeBirds") && P.Num() >= 5)
			{
				const bool bFrig = P[4] == TEXT("frigate");
				UStaticMesh* Body = bFrig ? FrigB : GullB;
				UStaticMesh* Wing = bFrig ? FrigW : GullW;
				if (!Body || !Wing) continue;
				for (int32 i = 0; i < N; ++i)
				{
					FBird Bd;
					Bd.Body = AddPart(Body);
					Bd.WingL = AddPart(Wing);
					Bd.WingR = AddPart(Wing);
					Bd.WingR->SetRelativeScale3D(FVector(1.f, -1.f, 1.f));
					Bd.bBig = bFrig;
					Bd.C = C;
					Bd.R = Radius * Rng.FRandRange(0.4f, 1.f);
					Bd.H = FCString::Atof(*P[3]) * 100.f * Rng.FRandRange(0.7f, 1.3f);
					Bd.Speed = Rng.FRandRange(700.f, 1100.f) * (bFrig ? 0.8f : 1.f);
					Bd.Phase = Rng.FRandRange(0.f, 2.f * PI);
					Bd.FlapRate = bFrig ? Rng.FRandRange(1.2f, 1.8f) : Rng.FRandRange(2.5f, 4.f);
					Bd.Dir = (i % 3 == 0) ? -1.f : 1.f;
					Birds.Add(Bd);
				}
			}
			else if (P[0] == TEXT("LifeDolphins") && Dolph)
			{
				for (int32 i = 0; i < N; ++i)
				{
					FDolphin D;
					D.Body = AddPart(Dolph);
					D.C = C + FVector(Rng.FRandRange(-1.f, 1.f), Rng.FRandRange(-1.f, 1.f), 0.f) * Radius;
					D.Period = Rng.FRandRange(6.f, 14.f);
					D.Phase = Rng.FRandRange(0.f, D.Period);
					D.Heading = Rng.FRandRange(0.f, 360.f);
					Dolphins.Add(D);
				}
			}
		}
	}
	UE_LOG(LogTemp, Display, TEXT("Life: %d boats, %d birds, %d dolphins"), Boats.Num(), Birds.Num(), Dolphins.Num());
}

void AFlightLife::Tick(float Dt)
{
	Super::Tick(Dt);
	Time += Dt;
	FVector Plane = FVector(1e12f);
	if (const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0)) Plane = P->GetActorLocation();

	// What nobody can see does not move: every moved part costs the game thread, the render thread and an upload to the
	// graphics card, and together they were 2 ms per frame on Niedrig (trace of 2026-12-27).
	FVector Eye = Plane;
	if (const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0)) Eye = Cam->GetCameraLocation();
	++Frame;

	for (int32 i = 0; i < Boats.Num(); ++i)
	{
		FBoat& B = Boats[i];
		// ellipse loop, speed along the path roughly constant
		B.Phase += B.Dir * B.Speed / FMath::Max(B.R, 1000.f) * Dt;
		const FVector Pos = B.C + FVector(FMath::Cos(B.Phase) * B.R, FMath::Sin(B.Phase) * B.R * B.Ecc, 20.f + 15.f * FMath::Sin(Time * 1.3f + B.Phase * 7.f));
		// beyond 3 km every eighth frame: less than a fifth of a pixel per step
		if (FVector::DistSquared(Pos, Eye) > FMath::Square(300000.0) && (Frame + i) % 8 != 0 && Frame > 1) continue;
		const FVector Tan = FVector(-FMath::Sin(B.Phase) * B.R, FMath::Cos(B.Phase) * B.R * B.Ecc, 0.f) * B.Dir;
		const FRotator Rot(1.5f * FMath::Sin(Time * 1.1f + B.Phase * 3.f), Tan.Rotation().Yaw, 2.f * FMath::Sin(Time * 0.8f + B.Phase * 5.f));
		B.Hull->SetWorldLocationAndRotation(Pos, Rot);
		if (B.Wake) B.Wake->SetWorldLocationAndRotation(FVector(Pos.X, Pos.Y, 5.f), FRotator(0.f, Rot.Yaw, 0.f));
	}

	for (FBird& Bd : Birds)
	{
		const float Ang = Bd.Phase + Bd.Dir * Time * Bd.Speed / FMath::Max(Bd.R, 1000.f);
		FVector Want = Bd.C + FVector(FMath::Cos(Ang) * Bd.R, FMath::Sin(Ang) * Bd.R, Bd.H + 600.f * FMath::Sin(Time * 0.3f + Bd.Phase));
		// react to the aircraft: flee outwards and up for a few seconds
		if (Bd.Scatter <= 0.f && FVector::Dist(Bd.Pos, Plane) < 12000.f)
		{
			Bd.Scatter = 6.f;
			Bd.ScatterDir = (Bd.Pos - Plane).GetSafeNormal2D() + FVector(0, 0, 0.5f);
		}
		FVector Vel;
		if (Bd.Scatter > 0.f)
		{
			Bd.Scatter -= Dt;
			Vel = Bd.ScatterDir.GetSafeNormal() * Bd.Speed * 1.8f;
			Bd.Pos += Vel * Dt;
		}
		else
		{
			const FVector To = Want - Bd.Pos;
			Vel = To.GetClampedToMaxSize(Bd.Speed * 1.5f);
			if (Bd.Pos.IsZero()) { Bd.Pos = Want; Vel = FVector(1, 0, 0); }
			Bd.Pos += Vel * Dt;
		}
		const FRotator Rot(0.f, Vel.Rotation().Yaw, Bd.Dir * 18.f);
		// a gull (1.3 m) is a pixel wide at 1.2 km, a frigatebird (2.3 m) at 2 km
		const double Range = (Bd.bBig ? 200000.0 : 120000.0) * (Bd.bShown ? 1.05 : 1.0);
		const bool bShow = FVector::DistSquared(Bd.Pos, Eye) < FMath::Square(Range);
		if (bShow != Bd.bShown)
		{
			Bd.bShown = bShow;
			for (UStaticMeshComponent* C : { Bd.Body, Bd.WingL, Bd.WingR }) C->SetVisibility(bShow);
		}
		if (!bShow) continue;
		Bd.Body->SetWorldLocationAndRotation(Bd.Pos, Rot);
		// flapping, with gliding pauses
		const float Glide = FMath::Sin(Time * 0.4f + Bd.Phase) > 0.3f && Bd.Scatter <= 0.f ? 0.15f : 1.f;
		const float Flap = 35.f * Glide * FMath::Sin(Time * Bd.FlapRate * 2.f * PI + Bd.Phase) + 5.f;
		Bd.WingL->SetWorldLocationAndRotation(Bd.Pos, Rot.Quaternion() * FRotator(0.f, 0.f, -Flap).Quaternion());
		Bd.WingR->SetWorldLocationAndRotation(Bd.Pos, Rot.Quaternion() * FRotator(0.f, 0.f, Flap).Quaternion());
	}

	for (FDolphin& D : Dolphins)
	{
		const float T = FMath::Fmod(Time + D.Phase, D.Period);
		const float JumpT = 1.6f;
		if (T < JumpT * 3.f)
		{
			// three leaps in a row
			const int32 K = int32(T / JumpT);
			const float U = (T - K * JumpT) / JumpT;
			const FVector Fwd = FRotator(0.f, D.Heading, 0.f).Vector();
			const FVector Pos = D.C + Fwd * (K + U) * 800.f + FVector(0, 0, FMath::Sin(U * PI) * 220.f - 60.f);
			D.Body->SetVisibility(Pos.Z > -40.f);
			D.Body->SetWorldLocationAndRotation(Pos, FRotator(FMath::Lerp(40.f, -40.f, U), D.Heading, 0.f));
		}
		else
		{
			D.Body->SetVisibility(false);
			if (T < JumpT * 3.f + Dt * 2.f) D.Heading = FMath::Fmod(D.Heading + Rng.FRandRange(60.f, 200.f), 360.f);
		}
	}
}

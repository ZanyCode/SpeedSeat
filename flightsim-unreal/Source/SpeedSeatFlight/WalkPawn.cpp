// The person on foot: keys and mouse, ground under the feet, start in the village, getting out of and back into the vehicle.
#include "CessnaPawn.h"
#include "FootFight.h"
#include "CessnaDamage.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "EurofighterRig.h"
#include "FlightDayNight.h"
#include "IslandScatter.h"
#include "JeepRig.h"
#include "JeepSound.h"
#include "RcCarRig.h"
#include "HeliRig.h"
#include "ToyRig.h"
#include "WalkSound.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "GameFramework/PlayerController.h"

namespace
{
	// the plaza of the village (Tools/out/village_layout.json) and the way to the bay
	const FVector Plaza(-2228.0, -1298.0, 0.0);
	constexpr float PlazaHeading = -68.f;
	constexpr float ThinWood = 0.09f;       // m: roots and twigs thinner than this give way to a person
	constexpr float DoorReach = 2.2f;       // m from the vehicle's hull

	/** Hull of a parked vehicle as seen from above: a line with a radius (body x, m). */
	struct FHull { float Back, Front, R; };
	FHull HullOf(ECraft C)
	{
		return C == ECraft::Jeep ? FHull{ -1.1f, 1.1f, 0.85f } : C == ECraft::Jet ? FHull{ -6.5f, 6.5f, 1.1f } : C == ECraft::Heli ? FHull{ -8.5f, 4.4f, 0.8f } : FHull{ -5.2f, 1.6f, 0.6f };
	}

	/** Horizontal vector from the hull's centre line to P. */
	FVector FromHull(const FPlayerModel& M, const FVector& P)
	{
		const FHull H = HullOf(M.Craft);
		FVector A = M.PosNed + M.Attitude.RotateVector(FVector(H.Back, 0, 0)), B = M.PosNed + M.Attitude.RotateVector(FVector(H.Front, 0, 0));
		A.Z = B.Z = P.Z;
		return P - FMath::ClosestPointOnSegment(P, A, B);
	}
}

FGroundSample ACessnaPawn::QueryWalkGround(const FVector& WorldNed) const
{
	// What is right below the point: floors, piers, roofs and the terrain, down to the sea bed.
	FGroundSample S;
	const FVector P = NedToUe(WorldNed);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(WalkGround), true, this);
	for (const TWeakObjectPtr<AActor>& O : Oceans) if (O.IsValid()) Params.AddIgnoredActor(O.Get());
	const FCollisionObjectQueryParams Types = FFlightObstacles::Solid();
	auto IsLand = [](const FHitResult& H) { const UPrimitiveComponent* C = H.GetComponent(); return C && C->GetClass()->GetName().Contains(TEXT("Landscape")); };
	FHitResult Hit;
	bool bHit = GetWorld()->LineTraceSingleByObjectType(Hit, P + FVector(0, 0, 5.f), FVector(P.X, P.Y, FMath::Min(P.Z, double(SeaLevel)) - 100000.f), Types, Params);
	if (!bHit)
	{
		// under the terrain (a steep bank): the terrain above counts
		TArray<FHitResult> Above;
		GetWorld()->LineTraceMultiByObjectType(Above, FVector(P.X, P.Y, P.Z + 60000.f), P, Types, Params);
		for (const FHitResult& H : Above) if (IsLand(H)) { Hit = H; bHit = true; }
	}
	if (!bHit)
	{
		S.GroundDown = 1e5f;
		S.bWater = true;
		S.WaterDown = -SeaLevel * 0.01f;
		return S;
	}
	const UPrimitiveComponent* C = Hit.GetComponent();
	S.bRunway = (C && C->ComponentHasTag(TEXT("Runway"))) || (Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("Runway")));
	S.bLoose = C && C->ComponentHasTag(TEXT("JeepCourse"));
	S.bSolid = !S.bRunway && !IsLand(Hit);
	S.Normal = FVector(Hit.ImpactNormal.X, Hit.ImpactNormal.Y, -Hit.ImpactNormal.Z);
	S.GroundDown = -float(Hit.ImpactPoint.Z) * 0.01f;
	float Surface = SeaLevel;
	for (const FWalkLake& L : Lakes)
	{
		const double X = (P.X - L.Centre.X) / L.Size.X, Y = (P.Y - L.Centre.Y) / L.Size.Y;
		if (X * X + Y * Y < 1.0 && Hit.ImpactPoint.Z < L.Centre.Z && P.Z < L.Centre.Z + 500.0) Surface = FMath::Max(Surface, float(L.Centre.Z));
	}
	S.bWater = Hit.ImpactPoint.Z < Surface;
	S.WaterDown = -Surface * 0.01f;
	return S;
}

void ACessnaPawn::FindLakes()
{
	if (Lakes.Num() > 0) return;
	// the crater lake and the pools of the waterfall lie above the sea
	for (const TWeakObjectPtr<AActor>& O : Oceans)
	{
		if (!O.IsValid()) continue;
		FVector Centre, Size;
		O->GetActorBounds(false, Centre, Size);
		if (Centre.Z > SeaLevel + 50.f && Size.X > 1.0 && Size.Y > 1.0) Lakes.Add({ FVector(Centre.X, Centre.Y, Centre.Z + Size.Z), Size });
	}
}

float ACessnaPawn::StandHeight() const
{
	return Model.IsWalker() ? FWalkModel::BodyCentre : Model.IsJeep() ? FJeepModel::RestHeight : Model.IsToy() ? FToyModel::WheelHeight : Model.IsRcCar() ? FRcCarModel::CarRest : Model.bJet ? 2.11f : Model.IsHeli() ? FHeliModel::HeliStand : 1.13f;
}

void ACessnaPawn::FindVillageStart(FVector& Start, float& Heading)
{
	FindLakes();
	// if the village is not there (any more), the start of the runway
	Start = UeToNed(RunwayStartUe);
	Heading = RunwayHeadingDeg;
	bool bFound = false;
	Obstacles.GatherSmall(GetWorld(), this, FVector(Plaza.X, Plaza.Y, 0.0), 40.f);
	for (int32 Ring = 0; Ring < 9 && !bFound; ++Ring)
	{
		for (int32 k = 0; k < (Ring ? 12 : 1) && !bFound; ++k)
		{
			const float A = 2.f * PI * k / 12.f;
			FVector P = Plaza + FVector(FMath::Cos(A), FMath::Sin(A), 0) * (3.f * Ring);
			P.Z = -80.0;
			const FGroundSample G = QueryWalkGround(P);
			if (G.bWater || G.bSolid || G.Normal.Z > -0.96) continue;
			if (FreeStart(P, 0.f, 0.f, 1.5f) != P) continue;      // another player stands there
			P.Z = G.GroundDown;
			FObstacleHit Hit;
			if (Obstacles.QueryBall(P - FVector(0, 0, 1.1), FVector(0, 0, 0), 0.7f, Hit)) continue;
			Start = P;
			Heading = PlazaHeading;
			bFound = true;
		}
	}
	if (!bFound) Start.Z = QueryWalkGround(Start - FVector(0, 0, 1.0)).GroundDown;
	UE_LOG(LogTemp, Display, TEXT("%s: start %s m, %s"), CraftInfo(Model.Craft).Key, *Start.ToCompactString(), bFound ? TEXT("village") : TEXT("runway"));
}

void ACessnaPawn::ResetWalk()
{
	FVector Start;
	float Heading;
	FindVillageStart(Start, Heading);
	Model.ResetOnRunway(Start, Heading);
}

void ACessnaPawn::WalkEye(FVector& Eye, FRotator& Look) const
{
	Look = FRotator(-LookPitch, Model.Walk.HeadingDeg, 0);
	Eye = GetActorLocation() + FRotator(0, Look.Yaw, 0).RotateVector(FVector(0, Model.EyeRight() * 100.f, 0)) + FVector(0, 0, Model.EyeUp() * 100.f);
}

void ACessnaPawn::StandAt(const FVector& FeetNed, float HeadingDeg)
{
	if (!Model.IsWalker()) return;
	LookYaw = LookPitch = 0.f;
	Model.ResetOnRunway(FeetNed, HeadingDeg);
	SyncTransform();
}

void ACessnaPawn::TurnWalk(float Yaw, float Pitch)
{
	Model.Walk.HeadingDeg = FRotator::NormalizeAxis(Model.Walk.HeadingDeg + Yaw);
	LookPitch = FMath::Clamp(LookPitch - Pitch, -85.f, 85.f);
}

void ACessnaPawn::DriveWalk(float Dt)
{
	auto Key = [this](FName Plus, FName Minus) { return (Input.IsHeld(Plus) ? 1.f : 0.f) - (Input.IsHeld(Minus) ? 1.f : 0.f); };
	Model.Walk.Forward = NetCheckTime > 8.f && NetCheck.Contains(TEXT("walk")) ? 1.f : Key("pitch_down", "pitch_up");
	Model.Walk.Right = Key("roll_right", "roll_left");
	Model.Walk.bRun = Input.IsHeld("throttle_up");
	if (!PilotWalk.IsZero()) { Model.Walk.Forward = float(PilotWalk.X); Model.Walk.Right = float(PilotWalk.Y); Model.Walk.bRun = true; }
	if (const UFootFight* Foot = UFootFight::Get(this))
	{
		if (Foot->IsOn() && Foot->Game().Player.Aim > 0.5f) Model.Walk.bRun = false;
		if (Foot->IsDown()) Model.Walk.Forward = Model.Walk.Right = 0.f;
	}
	Model.Walk.HeadingDeg = FRotator::NormalizeAxis(Model.Walk.HeadingDeg + Key("yaw_right", "yaw_left") * 110.f * Dt);      // without a mouse
	if (bLandCheck && PilotWalk.IsZero()) { Model.Walk.Forward = (CheckStep == 3 && !(UFootFight::Get(this) && UFootFight::Get(this)->IsOn())) || CheckStep == 4 ? 1.f : 0.f; Model.Walk.Right = LandStuck > 0.f ? 1.f : 0.f; Model.Walk.bRun = true; }
	if (Input.WasPressed("jump")) Model.Jump();

	// what the feet are on
	const FVector Feet = Model.PosNed + FVector(0, 0, FWalkModel::BodyCentre);
	if (!Scatter.IsValid()) for (TActorIterator<AIslandScatter> It(GetWorld()); It; ++It) { Scatter = *It; break; }
	float Zone[2][4] = {};
	if (const AIslandScatter* Sc = Scatter.Get())
	{
		const FVector U = NedToUe(Feet);
		float Sum = 0.f;
		for (int32 m = 0; m < 2; ++m) for (int32 c = 0; c < 4; ++c) Sum += Zone[m][c] = Sc->SampleZone(m, c, U);
		if (Sum > 7.9f) FMemory::Memzero(Zone);      // zone maps not loaded
		if (Sc->InKeepOut(U)) Zone[1][0] = 0.f;      // the beach of the harbour lies in the zone of the mangroves, but is kept clear of them: sand, no swamp
	}
	const FGroundSample G = QueryWalkGround(Feet - FVector(0, 0, FWalkModel::StepUp));
	const float Up = -float(Feet.Z);
	EWalkGround On = EWalkGround::Grass;
	if (G.bSolid || G.bRunway)
	{
		On = G.bLoose ? EWalkGround::Sand : EWalkGround::Stone;
		if (G.bSolid)
		{
			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(WalkSurface), true, this);
			const FVector U = NedToUe(Feet);
			if (GetWorld()->LineTraceSingleByObjectType(Hit, U + FVector(0, 0, 40), U - FVector(0, 0, 60), FFlightObstacles::Solid(), Params))
			{
				const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(Hit.GetComponent());
				const FString Name = C && C->GetStaticMesh() ? C->GetStaticMesh()->GetName().ToLower() : FString();
				for (const TCHAR* Wood : { TEXT("pier"), TEXT("boat"), TEXT("ship"), TEXT("galleon"), TEXT("deck"), TEXT("hut"), TEXT("bar"), TEXT("jetty") })
					if (Name.Contains(Wood)) On = EWalkGround::Wood;
			}
		}
	}
	else
	{
		struct FKind { float Share; EWalkGround Ground; };
		const FKind Kinds[] = {
			{ Zone[1][0], EWalkGround::Mud }, { Zone[0][0], EWalkGround::Sand }, { Zone[1][3], EWalkGround::Stone },
			{ FMath::Max3(Zone[0][1], Zone[0][2], Zone[0][3]), EWalkGround::Leaves }, { FMath::Max(Zone[1][1], Zone[1][2]), EWalkGround::Grass } };
		float Most = 0.25f;
		if (Up < 3.f) On = EWalkGround::Sand;       // outside the zones low land is beach
		for (const FKind& K : Kinds) if (K.Share > Most) { Most = K.Share; On = K.Ground; }
	}
	WalkGround = uint8(On);
	const float Swamp = On == EWalkGround::Mud && Up < 2.f ? FMath::Clamp((Zone[1][0] - 0.25f) / 0.4f, 0.f, 1.f) : 0.f;
	Model.Mud = FMath::FInterpTo(Model.Mud, Swamp, Dt, 3.f);

	Obstacles.GatherSmall(GetWorld(), this, Model.PosNed, 2.f + float(Model.VelBody.Size()) * Dt);
	Model.bObstaclesNear = Obstacles.AnySmallNear() || Parked.IsValid();
}

bool ACessnaPawn::HitBall(const FVector& P, const FVector& V, float R, FObstacleHit& Hit) const
{
	if (Obstacles.QueryBall(P, V, R, Hit, Model.IsWalker() ? ThinWood : 0.f)) return true;
	if (!(Model.IsWalker() || Model.IsModel()) || !Parked || FMath::Abs(P.Z - Parked->PosNed.Z) > 1.6) return false;
	// the parked vehicle belongs to this pawn, the traces do not see it
	const FVector D = FromHull(*Parked, P);
	const float L = float(D.Size()), Touch = HullOf(Parked->Craft).R + R;
	if (L >= Touch || L < 1e-3f) return false;
	Hit.Normal = D / L;
	Hit.Point = P - Hit.Normal * R;
	Hit.Depth = Touch - L;
	return true;
}

USceneComponent* ACessnaPawn::RigOf(ECraft C) const
{
	if (C == ECraft::Jeep) return Jeep;
	if (C == ECraft::Jet) return Eurofighter;
	if (C == ECraft::Heli) return Apache;
	return Airframe;
}

bool ACessnaPawn::CanGetIn() const
{
	if (!Model.IsWalker() || !Parked) return false;
	return FromHull(*Parked, Model.PosNed).Size() < HullOf(Parked->Craft).R + DoorReach && FMath::Abs(Model.PosNed.Z - Parked->PosNed.Z) < 3.0;
}

bool ACessnaPawn::CanGetOut() const
{
	if (Model.IsModel()) return !bAutopilot && !bDemo && !bTour && Model.VelBody.Size() < 1.5 && (Model.bOnGround || Model.WreckTime > 0.f);      // also on a roof or as a wreck in a tree
	return !Model.IsWalker() && !bAutopilot && !bDemo && !bTour && !bJeepCheck && Model.VelBody.Size() < 1.5 && AltitudeAglM < 2.f && (!Model.IsHeli() || Model.bHeliLanded);
}

void ACessnaPawn::GetOut()
{
	if (!CanGetOut()) return;
	if (Model.IsModel()) { LeaveToy(); return; }
	float Roll, Pitch, Heading;
	Model.GetEulerDeg(Roll, Pitch, Heading);
	const FQuat Yaw(FVector(0, 0, 1), FMath::DegreesToRadians(Heading));
	const float Side = HullOf(Model.Craft).R + 0.6f, Back = Model.bJet ? 9.f : Model.IsJeep() ? 3.f : Model.IsHeli() ? 11.f : 7.f;
	const float DoorX = Model.IsHeli() ? 2.6f : 0.f;      // in front of its wings
	Obstacles.GatherSmall(GetWorld(), this, Model.PosNed, Back + 2.f);
	for (const FVector& Door : { FVector(DoorX, -Side, 0), FVector(DoorX, Side, 0), FVector(DoorX - 1.5, -Side - 1.0, 0), FVector(DoorX - 1.5, Side + 1.0, 0), FVector(-Back, 0, 0) })
	{
		FVector P = Model.PosNed + Yaw.RotateVector(Door);
		const FGroundSample G = QueryWalkGround(P - FVector(0, 0, 0.5));
		FObstacleHit Hit;
		if (FMath::Abs(G.GroundDown - P.Z) > 3.5 && !G.bWater) continue;
		P.Z = G.bWater ? FMath::Min(G.GroundDown, G.WaterDown + 1.4f) : G.GroundDown;
		if (Obstacles.QueryBall(P - FVector(0, 0, 1.0), FVector(0, 0, 0), 0.35f, Hit, ThinWood)) continue;

		// the vehicle stays where it is, with the state of its model, until somebody gets in again
		Model.Controls.Throttle = 0.f;
		Model.EngineRpm = 0.f;
		Model.RotorSpeed = Model.Torque = 0.f;
		CameraBeforeWalk = CameraMode;
		CameraMode = EFlightCamera::Cockpit;      // without the driver
		AnimateParts(0.f);
		if (CockpitFill) CockpitFill->SetVisibility(false);
		if (Model.IsJeep() && Jeep->Sound)
		{
			FAircraftSoundParams Quiet;
			Quiet.Fade = 0.f;
			Jeep->Sound->SetParams(Quiet, FJeepSoundParams());
		}
		Parked = MakeUnique<FPlayerModel>(Model);
		USceneComponent* Rig = RigOf(Model.Craft);
		ParkedRest = Rig->GetRelativeTransform();
		Rig->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
		Model.SetCraft(ECraft::Walker);
		ApplyCraftModes();
		LookYaw = LookPitch = 0.f;
		Model.ResetOnRunway(P, Heading);
		Model.Controls = FFlightControls();
		SyncTransform();
		return;
	}
}

void ACessnaPawn::GetIn()
{
	if (!CanGetIn()) return;
	USceneComponent* Rig = RigOf(Parked->Craft);
	Rig->AttachToComponent(Root, FAttachmentTransformRules::KeepRelativeTransform);
	Rig->SetRelativeTransform(ParkedRest);
	Model = *Parked;
	Parked.Reset();
	CameraMode = CameraBeforeWalk;
	ApplyCraftModes();
	Input.ResetForRespawn();
	Shifter.Reset();
	LookYaw = LookPitch = 0.f;
	bChaseInit = false;
	SyncTransform();
	// the rig came back by itself: no motion blur across the island
	Rig->SetRelativeTransform(ParkedRest, false, nullptr, ETeleportType::TeleportPhysics);
	// after a hard landing somebody has mended it meanwhile, so that one can always fly off again; not in the water
	if ((Model.Damage.Any() || (Model.IsHeli() && Model.bTailLost)) && !Model.IsJeep())
	{
		const FGroundSample G = QueryGround(Model.PosNed - FVector(0, 0, 1.0));
		if (G.bWater) return;
		float Roll, Pitch, Heading;
		Model.GetEulerDeg(Roll, Pitch, Heading);
		DamageRig->Repair();
		Model.ResetOnRunway(FVector(Model.PosNed.X, Model.PosNed.Y, G.GroundDown), Heading);
		SyncTransform();
		Notice = Model.IsHeli() ? TEXT("Dein Hubschrauber ist wieder heil") : TEXT("Dein Flugzeug ist wieder heil");
		NoticeLeft = 5.f;
	}
}

void ACessnaPawn::LaunchToy()
{
	if (!Model.IsWalker()) return;
	ToyFootNed = Model.PosNed;
	ToyFootHeading = Model.Walk.HeadingDeg;
	bToyFromFoot = true;
	CameraMode = ToyCamera;      // CameraBeforeWalk still belongs to the parked vehicle, which stays where it is
	Model.SetCraft(ECraft::Toy);
	Model.bSwimming = false;
	Toy->SetShown(true);
	ApplyCraftModes();
	ThrowToy();
}

bool ACessnaPawn::FindCarPlace(FVector& P) const
{
	// one step in front of the feet, else around them; not over an edge, not in the water, not inside something
	const FVector Feet = ToyFootNed + FVector(0, 0, FWalkModel::BodyCentre);
	for (int32 k = 0; k < 25; ++k)
	{
		const float A = FMath::DegreesToRadians(ToyFootHeading + 45.f * ((k + 1) / 2) * (k % 2 ? 1.f : -1.f)), D = k < 8 ? 0.9f : k < 16 ? 1.5f : k < 24 ? 0.5f : 0.f;
		P = Feet + FVector(FMath::Cos(A), FMath::Sin(A), 0) * D;
		const FGroundSample G = QueryWalkGround(P - FVector(0, 0, 0.6));
		if (FMath::Abs(G.GroundDown - Feet.Z) > 0.7 || (G.bWater && G.GroundDown > G.WaterDown + 0.05f) || G.Normal.Z > -0.75) continue;
		P.Z = G.GroundDown;
		FObstacleHit Hit;
		if (!HitBall(P - FVector(0, 0, 0.30), FVector(0, 0, 0), 0.22f, Hit)) return true;
	}
	return false;
}

void ACessnaPawn::LaunchCar()
{
	if (!Model.IsWalker()) return;
	FindLakes();
	ToyFootNed = Model.PosNed;
	ToyFootHeading = Model.Walk.HeadingDeg;
	Obstacles.GatherSmall(GetWorld(), this, Model.PosNed, 3.f);
	FVector P;
	if (Model.bSwimming || !FindCarPlace(P))
	{
		Notice = TEXT("Hier ist kein fester Platz für das Auto");
		NoticeLeft = 3.f;
		return;
	}
	bToyFromFoot = true;
	CameraMode = ToyCamera;
	Model.SetCraft(ECraft::RcCar);
	RcCar->SetShown(true);
	ApplyCraftModes();
	PutCar();
}

void ACessnaPawn::PutCar()
{
	LookYaw = LookPitch = 0.f;
	Shifter.Reset();
	Obstacles.GatherSmall(GetWorld(), this, ToyFootNed, 3.f);
	FVector P;
	if (!FindCarPlace(P)) P = ToyFootNed + FVector(0, 0, FWalkModel::BodyCentre);
	Model.ResetOnRunway(P, ToyFootHeading);
	Model.Controls = FFlightControls();
	Input.ResetForRespawn();
	bFreshStart = false;
	CrashTimer = 0.f;
	bChaseInit = false;
	PrevVelWorld = FVector::ZeroVector;
	SyncTransform();
	UE_LOG(LogTemp, Display, TEXT("Radio-controlled car: put down at %s m, heading %.0f"), *P.ToCompactString(), ToyFootHeading);
}

void ACessnaPawn::ThrowToy()
{
	FindLakes();
	Toy->Repair();
	LookYaw = LookPitch = 0.f;
	Shifter.Reset();
	// out of the hand in front of the shoulder; a swimmer holds it above the water
	constexpr float Hand = 1.5f, Room = 8.f, Step = 0.3f;
	const FGroundSample Here = QueryGround(ToyFootNed);
	FVector From = ToyFootNed - FVector(0, 0, Hand - FWalkModel::BodyCentre);
	From.Z = FMath::Min(From.Z, double(Here.GroundDown) - 1.2);
	// where the person looks, else the nearest direction with room for the first second
	Obstacles.GatherSmall(GetWorld(), this, From, Room + 1.f);
	auto IsClear = [&](float Heading)
	{
		const FVector Dir = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(Heading)).RotateVector(FVector(1, 0, 0));
		for (float D = 0.f; D <= Room; D += Step)
		{
			FObstacleHit Hit;
			const FVector P = From + Dir * D;
			if (HitBall(P, Dir, 0.3f, Hit) || QueryGround(P).GroundDown < P.Z + 0.4) return false;
		}
		return true;
	};
	bool bThrown = false;
	float Heading = ToyFootHeading;
	for (int32 k = 0; k < 12 && !bThrown; ++k)
	{
		Heading = ToyFootHeading + 30.f * ((k + 1) / 2) * (k % 2 ? 1.f : -1.f);
		bThrown = IsClear(Heading);
	}
	Input.ResetForRespawn();
	if (bThrown)
	{
		Model.ThrowToy(From, Heading);
		Input.SetKeyThrottle(FPlayerModel::ToyThrowThrottle);
	}
	else
	{
		// no room anywhere: it stands at the feet
		Heading = ToyFootHeading;
		Model.ResetOnRunway(FVector(ToyFootNed.X, ToyFootNed.Y, Here.GroundDown), Heading);
		Model.Controls = FFlightControls();
	}
	bFreshStart = false;
	CrashTimer = 0.f;
	bChaseInit = false;
	PrevVelWorld = Model.VelWorld();
	SyncTransform();
	UE_LOG(LogTemp, Display, TEXT("Model plane: from the person at %s m, heading %.0f, %s"), *ToyFootNed.ToCompactString(), Heading, bThrown ? TEXT("thrown") : TEXT("on the ground"));
}

void ACessnaPawn::LeaveToy()
{
	if (!Model.IsModel()) return;
	float Roll, Pitch, Heading;
	Model.GetEulerDeg(Roll, Pitch, Heading);
	const FVector At = Model.PosNed;
	// next to it if a person does not fit there (under a bush, against a wall)
	FVector Feet = At;
	Feet.Z = QueryWalkGround(At - FVector(0, 0, 0.5)).GroundDown;
	Obstacles.GatherSmall(GetWorld(), this, Feet, 6.f);
	bool bFound = false;
	for (int32 k = 0; k < 25 && !bFound; ++k)
	{
		const float A = 2.f * PI * k / 8.f, D = 0.7f * ((k + 7) / 8);
		FVector P = At + FVector(FMath::Cos(A), FMath::Sin(A), 0) * D;
		const FGroundSample G = QueryWalkGround(P - FVector(0, 0, 0.5));
		P.Z = G.bWater ? FMath::Min(G.GroundDown, G.WaterDown + 1.4f) : G.GroundDown;
		if (k == 0) Feet = P;
		else if (FMath::Abs(P.Z - Feet.Z) > 1.5) continue;      // not over an edge
		FObstacleHit Hit;
		if (Obstacles.QueryBall(P - FVector(0, 0, 1.0), FVector(0, 0, 0), 0.35f, Hit, ThinWood)) continue;
		Feet = P;
		bFound = true;
	}
	ToyCamera = CameraMode;
	CameraMode = EFlightCamera::Cockpit;
	Toy->Repair();
	Toy->SetShown(false);
	RcCar->SetShown(false);
	bToyFromFoot = false;
	Model.SetCraft(ECraft::Walker);
	ApplyCraftModes();
	LookYaw = LookPitch = 0.f;
	Model.ResetOnRunway(Feet, Heading);
	Model.Controls = FFlightControls();
	Input.ResetForRespawn();
	SyncTransform();
	UE_LOG(LogTemp, Display, TEXT("On foot: from the model at %s m"), *At.ToCompactString());
}

/** -aircraft=zufuss -toycheck: throws the model plane at different places, lands it and goes on from there; logged, with pictures, then it quits. */
void ACessnaPawn::UpdateToyCheck(float Dt)
{
	const float Before = CheckTime;
	CheckTime += Dt;
	auto At = [&](float T) { return Before < T && CheckTime >= T; };
	auto Picture = [](const TCHAR* What, int32 Step)
	{
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FString::Printf(TEXT("toycheck_%d_%s.png"), Step, What)), true, false);
	};
	static const TCHAR* const Names[] = { TEXT("village"), TEXT("wood"), TEXT("sea"), TEXT("lake"), TEXT("mountain") };
	if (CheckStep < 0)
	{
		if (CheckTime < 6.f) return;
		FindLakes();
		FindToyStart();
		CheckStep = 0;
		CheckTime = 0.f;
		return;
	}
	// off the village's beach: the first deep water that goes on for a while
	auto OpenSea = [&]()
	{
		const FVector Village(-2228.0, -1298.0, -1500.0), Out(0.375, -0.927, 0.0);
		int32 Deep = 0;
		for (float D = 60.f; D < 3000.f; D += 20.f)
		{
			const FGroundSample G = QueryWalkGround(Village + Out * D);
			Deep = G.bWater && G.GroundDown > G.WaterDown + 2.f ? Deep + 1 : 0;
			if (Deep == 4) return Village + Out * (D - 40.f);
		}
		UE_LOG(LogTemp, Warning, TEXT("ToyCheck sea: no deep water found"));
		return Village;
	};
	if (At(0.1f) && CheckStep > 0)
	{
		FVector P = CheckStep == 1 ? ToyStart : CheckStep == 2 ? OpenSea() : CheckStep == 3 && Lakes.Num() > 0 ? UeToNed(Lakes[0].Centre) : FVector(1500.0, 300.0, 0.0);
		P.Z = CheckStep == 1 ? P.Z - 1.0 : CheckStep == 3 ? P.Z - 1.0 : -1500.0;
		const FGroundSample G = QueryWalkGround(P);
		P.Z = G.bWater ? FMath::Min(G.GroundDown, G.WaterDown + 1.4f) : G.GroundDown;
		Model.ResetOnRunway(P, 40.f);
		SyncTransform();
	}
	if (At(2.5f)) Picture(TEXT("before"), CheckStep);
	if (At(3.f)) { ToyFootNed = Model.PosNed; LaunchToy(); }
	if (At(5.f))
	{
		Picture(TEXT("flying"), CheckStep);
		UE_LOG(LogTemp, Display, TEXT("ToyCheck %s: 2 s after the start %.1f m away, %.1f m above ground, %.1f m/s, model plane %d, wreck %d"), Names[CheckStep], FVector::Dist(Model.PosNed, ToyFootNed), AltitudeAglM, Model.VelBody.Size(), IsToy(), Model.IsWreck());
	}
	if (CheckTime > 6.f && Model.IsToy()) { Input.SetKeyThrottle(0.f); if (CanGetOut()) { CheckLanded = Model.PosNed; GetOut(); CheckTime = 40.f; return; } }
	if (At(39.f)) { UE_LOG(LogTemp, Display, TEXT("ToyCheck %s: not landed, out in the air"), Names[CheckStep]); CheckLanded = Model.PosNed; LeaveToy(); }
	if (At(42.f))
	{
		Picture(TEXT("after"), CheckStep);
		UE_LOG(LogTemp, Display, TEXT("ToyCheck %s: on foot %d, %.1f m from the model plane, %.1f m from the start, swimming %d, parked %d"), Names[CheckStep], IsWalker(), FVector::Dist2D(Model.PosNed, CheckLanded), FVector::Dist2D(Model.PosNed, ToyFootNed), Model.bSwimming, Parked.IsValid());
		CheckTime = 0.f;
		if (++CheckStep < int32(UE_ARRAY_COUNT(Names))) return;
		if (APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->ConsoleCommand(TEXT("quit"));
		bToyCheck = false;
	}
}

/** -aircraft=zufuss -rccheck: puts the car down in the village, on the meadow and at the beach, drives a little course each time and goes on on foot; logged, with pictures, then it quits. */
void ACessnaPawn::UpdateCarCheck(float Dt)
{
	const float Before = CheckTime;
	CheckTime += Dt;
	auto At = [&](float T) { return Before < T && CheckTime >= T; };
	auto Picture = [](const TCHAR* What, int32 Step)
	{
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FString::Printf(TEXT("rccheck_%d_%s.png"), Step, What)), true, false);
	};
	static const TCHAR* const Names[] = { TEXT("village"), TEXT("meadow"), TEXT("runway"), TEXT("sea") };
	if (CheckStep < 0)
	{
		if (CheckTime < 6.f) return;
		FindLakes();
		FindToyStart();
		CheckStep = 0;
		CheckTime = 0.f;
		return;
	}
	if (At(0.1f) && CheckStep > 0)
	{
		FVector P = CheckStep == 1 ? ToyStart : CheckStep == 2 ? UeToNed(RunwayStartUe) : FVector(-2228.0, -1298.0, 0.0);
		if (CheckStep == 3)
		{
			// the last dry step before the bay
			const FVector Out(0.375, -0.927, 0.0);
			for (float D = 0.f; D < 600.f; D += 2.f) { const FGroundSample G = QueryWalkGround(FVector(-2228.0, -1298.0, -80.0) + Out * D); if (G.bWater) break; P = FVector(-2228.0, -1298.0, 0.0) + Out * D; }
		}
		P.Z = CheckStep == 3 ? -80.0 : P.Z - 1.0;
		P.Z = QueryWalkGround(P).GroundDown;
		Model.ResetOnRunway(P, CheckStep == 1 ? ToyStartHeading : CheckStep == 2 ? RunwayHeadingDeg : CheckStep == 3 ? -68.f : 40.f);
		SyncTransform();
	}
	if (At(3.f)) { LaunchCar(); CheckFast = 0.f; }
	if (At(4.f)) Picture(TEXT("standing"), CheckStep);
	if (Model.IsRcCar() && CheckTime > 4.5f)
	{
		// off, a curve, a slide with the handbrake, braking
		const float T = CheckTime;
		Model.bReverse = false;
		Model.Controls.Throttle = T < 9.f ? 0.7f : 0.f;
		Model.Controls.Brake = T > 10.f ? 1.f : 0.f;
		Model.Controls.Aileron = T > 6.5f && T < 7.5f ? 0.6f : T > 8.6f && T < 10.f ? 1.f : 0.f;
		Model.Controls.bParkingBrake = T > 8.8f && T < 10.f;
		CheckFast = FMath::Max(CheckFast, float(Model.VelBody.Size()));
	}
	if (At(7.2f)) Picture(TEXT("driving"), CheckStep);
	if (At(9.3f)) Picture(TEXT("handbrake"), CheckStep);
	if (At(13.f))
	{
		Picture(TEXT("stopped"), CheckStep);
		float Roll, Pitch, Heading;
		Model.GetEulerDeg(Roll, Pitch, Heading);
		UE_LOG(LogTemp, Display, TEXT("CarCheck %s: car %d, %.1f m away, up to %.1f m/s, %.2f m above ground, roll %.0f pitch %.0f, impacts %d, rescues %d, can get out %d"), Names[CheckStep], IsRcCar(),
			FVector::Dist2D(Model.PosNed, ToyFootNed), CheckFast, AltitudeAglM, Roll, Pitch, Model.ImpactCount, Model.RescueCount, CanGetOut());
		CheckLanded = Model.PosNed;
	}
	if (At(13.5f)) { if (CanGetOut()) GetOut(); else if (Model.IsRcCar()) LeaveToy(); }
	if (At(15.f))
	{
		Picture(TEXT("after"), CheckStep);
		UE_LOG(LogTemp, Display, TEXT("CarCheck %s: on foot %d, %.1f m from the car"), Names[CheckStep], IsWalker(), FVector::Dist2D(Model.PosNed, CheckLanded));
		CheckTime = 0.f;
		if (++CheckStep < int32(UE_ARRAY_COUNT(Names))) return;
		if (APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->ConsoleCommand(TEXT("quit"));
		bCarCheck = false;
	}
}

void ACessnaPawn::ForgetParked()
{
	if (!Parked) return;
	USceneComponent* Rig = RigOf(Parked->Craft);
	Rig->AttachToComponent(Root, FAttachmentTransformRules::KeepRelativeTransform);
	Rig->SetRelativeTransform(ParkedRest, false, nullptr, ETeleportType::TeleportPhysics);
	Parked.Reset();
}

void ACessnaPawn::UpdateWalkSound(float Fade, float Volume)
{
	if (!Model.IsWalker() && !WalkSynth) return;
	if (!WalkSynth)
	{
		WalkSynth = NewObject<UWalkSynth>(this, TEXT("WalkSound"));
		WalkSynth->SetupAttachment(Root);
		WalkSynth->RegisterComponent();
		WalkSynth->Start();
	}
	FWalkSoundParams S;
	S.StepCount = Model.StepCount;
	S.LandCount = Model.TouchdownCount;
	S.StepSpeed = Model.StepSpeed;
	S.LandSink = Model.LastTouchdownSink;
	S.Ground = EWalkGround(WalkGround);
	S.Water = FMath::Clamp(Model.WaterDepth / 0.6f, 0.f, 1.f);
	S.bSwimming = Model.bSwimming;
	S.Fade = Model.IsWalker() ? Fade : 0.f;
	S.Volume = Volume;
	WalkSynth->SetParams(S);
}

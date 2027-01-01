// Another player of the home network (FlightNet.h): the same pawn, moved by the packets instead of a flight model.
#include "CessnaPawn.h"
#include "CessnaDamage.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "EurofighterRig.h"
#include "FlightAudio.h"
#include "JeepRig.h"
#include "JeepSound.h"
#include "RcCarRig.h"
#include "ToyRig.h"
#include "Camera/CameraTypes.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
	void Put(float (&Out)[3], const FVector& V) { for (int32 i = 0; i < 3; ++i) Out[i] = float(V[i]); }
	void Put(float (&Out)[4], const FQuat& Q) { Out[0] = float(Q.X); Out[1] = float(Q.Y); Out[2] = float(Q.Z); Out[3] = float(Q.W); }
}

void ACessnaPawn::FillNetState(FNetState& S) const
{
	const FPlayerModel& M = Model;
	auto Flag = [&S](bool b, FNetState::EFlag F) { if (b) S.Flags |= F; };
	S.Craft = uint8(M.Craft);
	S.Jumps = NetJumps;
	Flag(M.bOnGround, FNetState::OnGround);
	Flag(M.bStalled, FNetState::Stalled);
	Flag(M.bCrashed, FNetState::Crashed);
	Flag(M.Controls.bParkingBrake, FNetState::ParkingBrake);
	Flag(bMenuOpen, FNetState::InMenu);
	Flag(M.bSwimming, FNetState::Swimming);
	Flag(M.IsJeep() && Input.IsHeld("flaps_down"), FNetState::Horn);
	Flag(M.Damage.bFlooded, FNetState::Flooded);
	Flag(M.bReverse, FNetState::Reverse);
	Put(S.Pos, M.PosNed);
	Put(S.Att, M.Attitude);
	if (!bMenuOpen)      // the menu stops the flight
	{
		Put(S.Vel, M.VelWorld());
		if (!M.IsWalker()) Put(S.Omega, M.Omega);
	}
	S.Elevator = M.Controls.Elevator; S.Aileron = M.Controls.Aileron; S.Rudder = M.Controls.Rudder;
	S.Throttle = M.Controls.Throttle; S.Trim = M.Controls.Trim; S.Brake = M.Controls.Brake;
	S.Rpm = M.EngineRpm; S.ThrottleActual = M.ThrottleActual; S.Flaps = M.FlapsActual; S.Ias = M.IasMs;
	S.Alpha = M.AlphaDeg; S.Beta = M.BetaDeg; S.StallWarning = M.StallWarning;
	S.SurfacePitch = M.SurfacePitch; S.SurfaceRoll = M.SurfaceRoll; S.SurfaceYaw = M.SurfaceYaw;
	S.Gear = M.GearActual; S.Airbrake = M.AirbrakeActual; S.Spool = M.Spool; S.Afterburner = M.Afterburner;
	S.Steer = M.SteerDeg; S.Slip = M.SlipAmount; S.Water = M.WaterDepth;
	for (int32 i = 0; i < 4; ++i) S.WheelDrop[i] = M.WheelDrop[i];
	if (M.IsHeli()) FillHeliState(S);
	S.Touchdowns = uint16(M.TouchdownCount); S.TouchdownSink = M.LastTouchdownSink;
	S.Impacts = uint16(M.ImpactCount); S.ImpactSpeed = M.LastImpactSpeed;
	for (int32 i = 0; i < int32(EAirPart::Count); ++i)
	{
		S.Damage[i] = uint8(FMath::RoundToInt32(FMath::Clamp(M.Damage.Level[i], 0.f, 1.f) * 255.f));
		if (M.Damage.Lost[i]) S.Lost |= uint16(1u << i);
	}
	S.DamageChanges = uint16(M.Damage.Changes);
	if (Parked)
	{
		S.Flags |= FNetState::HasParked;
		S.ParkedCraft = uint8(Parked->Craft);
		Put(S.ParkedPos, Parked->PosNed);
		Put(S.ParkedAtt, Parked->Attitude);
	}
}

ACessnaPawn* ACessnaPawn::SpawnRemote(ACessnaPawn& Local)
{
	ACessnaPawn* P = Local.GetWorld()->SpawnActorDeferred<ACessnaPawn>(ACessnaPawn::StaticClass(), Local.GetActorTransform(), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!P) return nullptr;
	P->bRemote = true;
	P->AutoPossessPlayer = EAutoReceiveInput::Disabled;
	P->AutoPossessAI = EAutoPossessAI::Disabled;
	P->SeaLevel = Local.SeaLevel;
	P->FinishSpawning(Local.GetActorTransform());
	return P;
}

void ACessnaPawn::StartRemote()
{
	SetActorTickEnabled(false);      // FFlightNet moves it
	for (TActorIterator<AActor> It(GetWorld()); It; ++It) if (It->ActorHasTag(TEXT("Ocean"))) Oceans.Add(*It);
	CameraMode = EFlightCamera::Chase;      // as seen from outside
	AircraftSound->Start();
}

void ACessnaPawn::LoadPerson()
{
	for (const TCHAR* N : { TEXT(""), TEXT("_w0"), TEXT("_w1"), TEXT("_w2"), TEXT("_w3"), TEXT("_w4"), TEXT("_w5"), TEXT("_w6"), TEXT("_w7") })
		PersonMeshes.Add(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Kit/Meshes/person_player%s.person_player%s"), N, N), nullptr, LOAD_NoWarn | LOAD_Quiet));
}

void ACessnaPawn::ShowRemoteCraft(const FNetState& S)
{
	const ECraft Craft = ECraft(S.Craft);
	auto IsBig = [](ECraft C) { return C != ECraft::Walker && C != ECraft::Toy && C != ECraft::RcCar; };      // what a person gets out of
	const bool bParked = !IsBig(Craft) && S.Has(FNetState::HasParked) && IsBig(ECraft(S.ParkedCraft));
	const FVector ParkedPos(S.ParkedPos[0], S.ParkedPos[1], S.ParkedPos[2]);
	const bool bSameParked = bParked == Parked.IsValid() && (!bParked || (Parked->Craft == ECraft(S.ParkedCraft) && FVector::DistSquared(Parked->PosNed, ParkedPos) < 1.0));
	if (bRemoteShown && Craft == Model.Craft && bSameParked) return;
	bRemoteShown = true;

	SetCraft(bParked ? ECraft(S.ParkedCraft) : Craft, false);      // also takes back what was parked
	if (bParked)
	{
		Model.PosNed = ParkedPos;
		Model.Attitude = FQuat(S.ParkedAtt[0], S.ParkedAtt[1], S.ParkedAtt[2], S.ParkedAtt[3]).GetNormalized();
		Model.EngineRpm = 0.f;
		Model.Spool = Model.Afterburner = 0.f;
		Model.GearActual = 1.f;
		Model.RotorSpeed = Model.Torque = 0.f;
		for (float& D : Model.WheelDrop) D = 0.2f;
		CameraMode = EFlightCamera::Cockpit;      // without the driver
		SyncTransform();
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
		Model.SetCraft(Craft);      // on foot, or with one of the small models from there
		Toy->SetShown(Craft == ECraft::Toy);
		RcCar->SetShown(Craft == ECraft::RcCar);
	}
	CameraMode = EFlightCamera::Chase;

	if (Model.IsWalker() && !Person)
	{
		LoadPerson();
		Person = NewObject<UStaticMeshComponent>(this, TEXT("Person"));
		Person->SetupAttachment(Root);
		Person->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Person->SetGenerateOverlapEvents(false);
		Person->SetStaticMesh(PersonMeshes[0]);
		Person->SetRelativeLocation(FVector(0, 0, -100.f * FWalkModel::BodyCentre));
		Person->RegisterComponent();
	}
	if (Person) Person->SetHiddenInGame(!Model.IsWalker());
}

void ACessnaPawn::ShowRemote(const FNetState& S, const FVector& Pos, const FQuat& Att, bool bJump, float Dt, const ACessnaPawn& Local)
{
	ShowRemoteCraft(S);
	FPlayerModel& M = Model;
	M.PosNed = Pos;
	M.Attitude = Att;
	M.VelBody = Att.UnrotateVector(S.VelNed());
	M.Omega = FVector(S.Omega[0], S.Omega[1], S.Omega[2]);
	M.bOnGround = S.Has(FNetState::OnGround);
	M.bStalled = S.Has(FNetState::Stalled);
	M.bCrashed = S.Has(FNetState::Crashed);
	M.bSwimming = S.Has(FNetState::Swimming);
	M.bReverse = S.Has(FNetState::Reverse);
	M.Controls.bParkingBrake = S.Has(FNetState::ParkingBrake);
	M.Controls.Elevator = S.Elevator; M.Controls.Aileron = S.Aileron; M.Controls.Rudder = S.Rudder;
	M.Controls.Throttle = S.Throttle; M.Controls.Trim = S.Trim; M.Controls.Brake = S.Brake;
	M.EngineRpm = S.Rpm; M.ThrottleActual = S.ThrottleActual; M.FlapsActual = S.Flaps; M.IasMs = S.Ias;
	M.AlphaDeg = S.Alpha; M.BetaDeg = S.Beta; M.StallWarning = S.StallWarning;
	M.SurfacePitch = S.SurfacePitch; M.SurfaceRoll = S.SurfaceRoll; M.SurfaceYaw = S.SurfaceYaw;
	M.GearActual = S.Gear; M.AirbrakeActual = S.Airbrake; M.Spool = S.Spool; M.Afterburner = S.Afterburner;
	M.SteerDeg = S.Steer; M.SlipAmount = S.Slip; M.WaterDepth = S.Water;
	for (int32 i = 0; i < 4; ++i)
	{
		M.WheelDrop[i] = S.WheelDrop[i];
		M.WheelDown[i] = M.bOnGround;
		M.WheelSpin[i] = FMath::Fmod(M.WheelSpin[i] + float(M.VelBody.X) / (M.IsRcCar() ? FRcCarModel::CarWheelR : FJeepModel::WheelR) * Dt, 2.f * PI);
	}
	if (M.IsHeli()) ShowHeliState(S);
	M.TouchdownCount = S.Touchdowns; M.LastTouchdownSink = S.TouchdownSink;
	M.ImpactCount = S.Impacts; M.LastImpactSpeed = S.ImpactSpeed;

	// damage: the pieces fall on every PC by themselves, so they do not lie at exactly the same place
	if (S.DamageChanges < M.Damage.Changes)
	{
		if (!Parked) DamageRig->Repair();
		Toy->Repair();
	}
	for (int32 i = 0; i < int32(EAirPart::Count); ++i)
	{
		M.Damage.Level[i] = S.Damage[i] / 255.f;
		M.Damage.Lost[i] = (S.Lost & (1u << i)) != 0;
	}
	M.Damage.Changes = S.DamageChanges;
	M.Damage.bFlooded = S.Has(FNetState::Flooded);
	VerticalSpeedMs = -S.Vel[2];

	SyncTransform(bJump);
	AnimateParts(Dt);
	if (M.IsWalker() && Person)
	{
		const float Speed = float(FVector2D(S.Vel[0], S.Vel[1]).Size());
		// eight pictures of a walk (gait() in Tools/people_figures.py), one round = two steps
		constexpr float Stride = 1.6f;
		const int32 Pictures = PersonMeshes.Num() - 1;
		PersonWay = Speed > 0.3f ? FMath::Fmod(PersonWay + Speed * Dt, Stride) : 0.f;
		const int32 Picture = Speed > 0.3f && Pictures > 0 ? 1 + FMath::Min(int32(PersonWay / Stride * Pictures), Pictures - 1) : 0;
		if (UStaticMesh* Mesh = PersonMeshes[Picture]) if (Person->GetStaticMesh() != Mesh) Person->SetStaticMesh(Mesh);
		Person->SetRelativeRotation(FRotator(M.bSwimming ? -70.f : 0.f, 0.f, 0.f));
	}

	// quiet while either of the two is in the menu; muffled by the own cockpit
	bMenuOpen = Local.bMenuOpen || S.Has(FNetState::InMenu);
	RemoteVolume = Local.InCockpitView() && !Local.Model.IsWalker() ? 0.35f : 1.f;
	bRemoteHorn = S.Has(FNetState::Horn);
	UpdateSound(Dt);
}

FVector ACessnaPawn::FreeStart(const FVector& Ned, float HeadingDeg, float Ahead, float Aside) const
{
	if (!Net) return Ned;
	const FVector Step = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(HeadingDeg)).RotateVector(FVector(Ahead, Aside, 0));
	const double Room = 0.7 * Step.Size();
	for (int32 k = 0; k < 8; ++k)
	{
		const FVector P = Ned + Step * k;
		if (!Net->GetPeers().ContainsByPredicate([&](const FFlightNet::FPeer& O) { return O.Motion.bValid && FVector::Dist2D(O.Motion.Last.PosNed(), P) < Room; })) return P;
	}
	return Ned;
}

void ACessnaPawn::LeaveSharedStart()
{
	// Both games started at once and did not know of each other yet: one of the two standing inside each other moves on.
	if (!bFreshStart) return;
	if (FVector::Dist2D(Model.PosNed, FreshStartNed) > 0.6 || Model.VelBody.Size() > 1.0) { bFreshStart = false; return; }
	const double Near = Model.IsModel() ? 0.6 : Model.IsWalker() ? 0.7 : Model.IsJeep() ? 4.0 : 12.0;
	for (const FFlightNet::FPeer& O : Net->GetPeers())
	{
		if (!O.Motion.bValid || O.Id > Net->GetId() || O.Motion.Last.VelNed().Size() > 1.0) continue;
		if (FVector::Dist2D(O.Motion.Last.PosNed(), Model.PosNed) > Near || FMath::Abs(O.Motion.Last.Pos[2] - Model.PosNed.Z) > 5.0) continue;
		UE_LOG(LogTemp, Display, TEXT("FlightNet: start place is shared, moving on"));
		ResetToRunway();
		return;
	}
}

// ---- -netcheck=<look|out|break|walk,...>: test runs with two games on one PC, logged once a second, a picture every 6 s ----

void ACessnaPawn::UpdateNetCheck(float Dt)
{
	if (NetCheck.IsEmpty() || Net->GetPeers().Num() == 0) return;
	const float Before = NetCheckTime;
	NetCheckTime += Dt;
	auto At = [&](float T) { return Before < T && NetCheckTime >= T; };
	if (At(8.f) && NetCheck.Contains(TEXT("out"))) { GetOut(); UE_LOG(LogTemp, Display, TEXT("NetCheck: out, on foot %d"), IsWalker() ? 1 : 0); }
	if (At(14.f) && NetCheck.Contains(TEXT("break"))) { Model.StrikePart(EAirPart::OuterLeft, 60.f); Model.StrikePart(EAirPart::Fin, 60.f); }
	if (FMath::FloorToInt32(NetCheckTime) != FMath::FloorToInt32(Before))
	{
		for (const FFlightNet::FPeer& P : Net->GetPeers())
		{
			const ACessnaPawn* O = P.Pawn.Get();
			if (!O) continue;
			UE_LOG(LogTemp, Display, TEXT("NetCheck: t=%.0f me %s %s m, other %s %s m, apart %.1f m, seq %u, damage %d, fps %.0f"), NetCheckTime, CraftInfo(Model.Craft).Key, *Model.PosNed.ToCompactString(),
				CraftInfo(O->Model.Craft).Key, *O->Model.PosNed.ToCompactString(), FVector::Dist(O->Model.PosNed, Model.PosNed), P.Motion.Last.Seq, O->Model.Damage.Changes, 1.f / FMath::Max(Dt, 1e-3f));
		}
	}
	if (FMath::FloorToInt32(NetCheckTime / 6.f) != FMath::FloorToInt32(Before / 6.f))
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FString::Printf(TEXT("net_%03d.png"), FMath::RoundToInt32(NetCheckTime))), true, false);
}

bool ACessnaPawn::NetCheckCamera(FMinimalViewInfo& Out) const
{
	if (!Net || !NetCheck.Contains(TEXT("look")) || Net->GetPeers().Num() == 0) return false;
	const ACessnaPawn* O = Net->GetPeers()[0].Pawn.Get();
	if (!O) return false;
	const float Dist = O->IsToy() ? 70.f : O->IsRcCar() ? 120.f : O->IsWalker() ? (O->Parked ? 1200.f : 450.f) : O->IsJeep() ? 750.f : O->IsHeli() ? 2200.f : 1700.f;
	const FVector Off = FRotator(-18.f, O->GetActorRotation().Yaw + 215.f, 0.f).Vector() * -Dist;
	Out.Location = O->GetActorLocation() + Off;
	Out.Rotation = (-Off).Rotation();
	Out.FOV = 65.f;
	if (O->IsModel()) Out.PerspectiveNearClipPlane = 1.f;
	return true;
}

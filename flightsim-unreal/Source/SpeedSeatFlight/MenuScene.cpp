// What stands behind the menu: the player's own vehicle, seen from its better lit side, in the part of the screen that the
// menu leaves free. Also -menushots, the pictures of every menu page and of the instruments of every vehicle.

#include "CessnaPawn.h"
#include "FlightDayNight.h"
#include "FlightEggs.h"
#include "FlightGameMode.h"
#include "FlightHUD.h"
#include "FortState.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"

namespace
{
	struct FView
	{
		float Dist;        // m
		float Up;          // m above the vehicle's origin: what the camera looks at
		float Pitch;       // how far the camera looks down, degrees
		float Radius;      // m, for the light
	};
	FView ViewOf(ECraft C)
	{
		switch (C)
		{
		case ECraft::Jet: return { 39.f, 0.2f, 7.f, 8.f };
		case ECraft::Heli: return { 30.f, 0.4f, 7.f, 7.5f };
		case ECraft::Toy: return { 0.66f, 0.02f, 9.f, 0.2f };
		case ECraft::RcCar: return { 1.02f, 0.015f, 12.f, 0.3f };
		case ECraft::Jeep: return { 8.6f, 0.15f, 8.f, 2.f };
		case ECraft::Walker: return { 8.5f, 0.3f, 3.f, 1.f };
		default: return { 23.5f, 0.2f, 6.f, 5.f };
		}
	}
	constexpr float MenuFov = 40.f;
	bool bLoadingPicture = false;      // the picture for the loading screen: from further away, more of the island

	// The small pictures on the cards of the choice: every vehicle alone on the same plain floor, seen from the same side, with
	// the sun from the same side and the same margin. The island is hidden for them (only in the -menupics run).
	bool bStagePicture = false;
	constexpr float StageFov = 25.f, StageYaw = 40.f, StageSun = 38.f;
	FView StageViewOf(ECraft C)
	{
		// Dist: the vehicle fills about 85 % of the width or the height, whichever comes first
		switch (C)
		{
		case ECraft::Jet: return { 31.f, 0.3f, 12.f, 8.f };
		case ECraft::Heli: return { 33.f, 0.3f, 12.f, 7.5f };
		case ECraft::Toy: return { 0.64f, 0.02f, 12.f, 0.2f };
		case ECraft::RcCar: return { 1.06f, 0.015f, 12.f, 0.3f };
		case ECraft::Jeep: return { 9.8f, 0.05f, 12.f, 2.f };
		case ECraft::Walker: return { 6.9f, 0.f, 12.f, 1.f };
		default: return { 22.f, 0.35f, 12.f, 5.f };
		}
	}
	void SetStage(ACessnaPawn* P, float Clearance, float SunYaw)
	{
		UWorld* World = P->GetWorld();
		static TWeakObjectPtr<AStaticMeshActor> Floor;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (*It == P || *It == Floor.Get() || It->IsHidden()) continue;
			bool bSeen = It->GetClass()->GetName().Contains(TEXT("Cloud"));
			It->ForEachComponent<UPrimitiveComponent>(false, [&](const UPrimitiveComponent* C) { bSeen |= C->IsVisible(); });
			if (bSeen) It->SetActorHiddenInGame(true);
		}
		FRotator R = P->GetActorRotation();
		R.Yaw = SunYaw - StageSun - StageYaw;
		R.Roll = 0.f;
		if (P->IsDriven()) R.Pitch = 0.f;
		P->SetActorLocationAndRotation(FVector(P->GetActorLocation().X, P->GetActorLocation().Y, 150000.f), R);      // above the island: the landscape cannot be hidden
		if (!Floor.IsValid())
		{
			Floor = World->SpawnActor<AStaticMeshActor>();
			UStaticMeshComponent* C = Floor->GetStaticMeshComponent();
			C->SetMobility(EComponentMobility::Movable);
			C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			if (UMaterialInstanceDynamic* M = C->CreateDynamicMaterialInstance(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"))))
				M->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.10f, 0.15f, 0.22f));
			Floor->SetActorScale3D(FVector(6000.f, 6000.f, 1.f));
		}
		Floor->SetActorLocation(P->GetActorLocation() - FVector(0, 0, Clearance * 100.f));
	}
}

void ACessnaPawn::KeepDecalsOff()
{
	PartsWithoutDecals = GetComponents().Num();
	ForEachComponent<UPrimitiveComponent>(true, [](UPrimitiveComponent* C)
	{
		if (!C->bReceivesDecals) return;
		C->bReceivesDecals = false;
		C->MarkRenderStateDirty();
	});
}

void ACessnaPawn::PrepareMenuView()
{
	if (bRemote) return;
	// While the game is paused the engine does not add up the frames any more: without this, edges, leaves and soft shadows in
	// the menu are as rough as in a single frame.
	GetWorld()->bIsCameraMoveableWhenPaused = true;
	// the person is only a camera while it walks, in the menu it is seen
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
	KeepDecalsOff();
	if (bMenuOpen) PrestreamTextures(8.f, true);      // seen from close by all of a sudden, while the streaming still thinks of the flight
	if (Person)
	{
		Person->SetHiddenInGame(!bMenuOpen || !Model.IsWalker());
		Person->SetWorldRotation(FRotator(0.f, Model.Walk.HeadingDeg, 0.f));
	}
	// parts that only the view from inside hides or shows (propeller disc, canopy, pilot)
	{
		const TGuardValue<EFlightCamera> Outside(CameraMode, bMenuOpen && !Model.IsWalker() ? EFlightCamera::Chase : CameraMode);
		AnimateParts(0.001f);
	}
	if (!bMenuOpen)
	{
		if (MenuLight) MenuLight->SetVisibility(false);
		return;
	}

	// The side the sun shines on, from the front rather than from behind, and where nothing stands in the way.
	float SunYaw = 0.f;
	bool bSun = false;
	for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
		if (It->ActorHasTag(TEXT("Sun"))) { SunYaw = It->GetActorRotation().Yaw + 180.f; bSun = true; }
	const FView V = ViewOf(Model.Craft);
	const float Nose = Model.IsWalker() ? Model.Walk.HeadingDeg : GetActorRotation().Yaw;
	const FVector At = GetActorLocation() + FVector(0, 0, V.Up * 100.f);
	float Best = -1.0e9f;
	for (const float Off : { 38.f, -38.f, 24.f, -24.f, 60.f, -60.f, 78.f, -78.f, 142.f, -142.f })
	{
		const float Yaw = Nose + Off;
		const FVector From = At + FRotator(V.Pitch, Yaw, 0.f).Vector() * V.Dist * 100.f;
		float Points = FMath::Abs(Off) > 90.f ? -1.3f : 0.f;
		if (bSun) Points += FMath::Cos(FMath::DegreesToRadians(Yaw - SunYaw));
		if (FMath::Abs(Off) != 38.f) Points -= FMath::Abs(Off) > 45.f ? 0.45f : 0.15f;      // from the side a vehicle is long and flat
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(MenuCamera), false, this);
		if (GetWorld()->LineTraceSingleByObjectType(Hit, At, From, FCollisionObjectQueryParams(ECC_WorldStatic), Params)) Points -= 3.f * (1.f - Hit.Time);
		if (Points > Best) { Best = Points; MenuYaw = Yaw; }
	}

	// at night a soft light on the vehicle, otherwise the menu shows a black shape
	const float Night = AFlightDayNight::LampFactor;
	if (Night > 0.f && !MenuLight)
	{
		MenuLight = NewObject<UPointLightComponent>(this, TEXT("MenuLight"));
		MenuLight->SetupAttachment(Root);
		MenuLight->SetCastShadows(false);
		MenuLight->SetIntensityUnits(ELightUnits::Candelas);
		MenuLight->RegisterComponent();
	}
	if (MenuLight)
	{
		const float D = V.Radius * 1.8f;      // m
		MenuLight->SetVisibility(Night > 0.f);
		MenuLight->SetWorldLocation(At + FRotator(38.f, MenuYaw + 25.f, 0.f).Vector() * D * 100.f);
		MenuLight->SetAttenuationRadius(D * 320.f);
		MenuLight->SetIntensity(3.f * D * D * Night);
		MenuLight->SetLightColor(FLinearColor(1.f, 0.93f, 0.84f));
	}
}

void ACessnaPawn::MenuCamera(FMinimalViewInfo& Out) const
{
	// The clock of the materials stands still in the pause, but the step of the last frame stays: the engine would take the
	// plants for moving in the wind and smear them. The next frame sets it again.
	auto StopClock = [this]() { if (GetWorld()->IsPaused()) GetWorld()->DeltaTimeSeconds = 0.f; };
	if (bStagePicture)
	{
		const FView S = StageViewOf(Model.Craft);
		const FVector Middle = GetActorLocation() + FVector(0, 0, S.Up * 100.f);
		Out.Location = Middle + FRotator(S.Pitch, GetActorRotation().Yaw + StageYaw, 0.f).Vector() * S.Dist * 100.f;
		Out.Rotation = (Middle - Out.Location).Rotation();
		Out.FOV = StageFov;
		Out.PerspectiveNearClipPlane = Model.IsModel() ? 1.f : 10.f;
		Out.PostProcessBlendWeight = 0.f;
		StopClock();
		return;
	}
	FView V = ViewOf(Model.Craft);
	if (bLoadingPicture) { V.Dist *= 1.5f; V.Pitch = 9.f; }
	const FVector At = GetActorLocation() + FVector(0, 0, V.Up * 100.f);
	// a very slow swing keeps the picture alive; pictures for the menu itself are taken without it
	const float Swing = bMenuShots ? 0.f : 5.f * FMath::Sin(float(FMath::Fmod(FPlatformTime::Seconds(), 1000.0 * PI)) * 0.12f);
	const FVector Dir = FRotator(V.Pitch, MenuYaw + Swing, 0.f).Vector();
	FVector Eye = At + Dir * V.Dist * 100.f;
	const float Floor = -QueryGround(UeToNed(Eye + FVector(0, 0, 300.f))).GroundDown * 100.f + (Model.IsModel() ? 5.f : 60.f);
	Eye.Z = FMath::Max3(Eye.Z, double(Floor), double(SeaLevel + (Model.IsModel() ? 5.f : 60.f)));
	Out.Location = Eye;
	Out.FOV = MenuFov;
	Out.PerspectiveNearClipPlane = Model.IsModel() ? 1.f : 10.f;
	Out.Rotation = (At - Eye).Rotation();

	// the vehicle in the middle of what the panel leaves free (FlightMenu.cpp: it ends at 756 of 1080ths of the height)
	int32 W = 1920, H = 1080;
	if (const APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->GetViewportSize(W, H);
	const float Aspect = H > 0 ? float(W) / H : 16.f / 9.f, Full = 1080.f * Aspect;
	const float Shift = bLoadingPicture ? 0.22f : 756.f / Full;                                          // of half the width, to the right
	Out.Rotation.Yaw -= FMath::RadiansToDegrees(FMath::Atan(Shift * FMath::Tan(FMath::DegreesToRadians(MenuFov * 0.5f))));
	Out.Rotation.Pitch -= 1.2f;                                                // room for the name below it
	Out.PostProcessBlendWeight = 0.f;
	StopClock();
}

// ------------------------------------------------------------------ -menushots ---

/** Pictures of the displays of the arcade fight: sets the state for one of them in every frame and holds the aircraft where it is. */
static void PoseFight(ACessnaPawn& P, const FString& Name, float Time, TFunctionRef<double(const FVector&)> GroundDown, TFunctionRef<void()> Sync)
{
	UFortState* F = UFortState::Get(&P);
	if (!F) return;
	auto Is = [&](const TCHAR* Part) { return Name.Contains(Part); };
	if (Is(TEXT("echt")))
	{
		// nothing is posed: the real fight, or its own test with -forttest=<state>
		F->bPosed = false;
		if (Time < 0.4f)
		{
			P.Model.ResetAirborne(ACessnaPawn::UeToNed(UFortState::Centre) + FVector(-180.0, -760.0 - 3300.0, -330.0), 90.f, P.Model.bJet ? 150.f : 55.f);
			P.Model.Controls.Throttle = 0.65f;
			Sync();
		}
		return;
	}
	const bool bJet = P.Model.bJet, bWon = Is(TEXT("geschafft")) || Is(TEXT("offen"));
	F->bPosed = true;
	F->bHostile = true;
	if (F->Sites.Num() != 6)
	{
		// as in Tools/fort_layout.json, m from the middle of the island
		struct FAt { const TCHAR* Name; double N, E; };
		static const FAt At[6] = { { TEXT("Nordkap"), 900, -760 }, { TEXT("Westkap"), -820, -1040 }, { TEXT("Mole"), -180, -760 }, { TEXT("Gipfel"), 1020, 330 }, { TEXT("Ostküste"), 150, 1050 }, { TEXT("Südost"), -1080, 1010 } };
		F->Sites.Reset();
		for (int32 i = 0; i < 6; ++i)
		{
			FFortSite S;
			S.Id = i + 1;
			S.Name = At[i].Name;
			S.Pos = UFortState::Centre + FVector(At[i].N, At[i].E, 0.0) * 100.0;
			FVector Ned = ACessnaPawn::UeToNed(S.Pos);
			Ned.Z = -1000.0;
			S.Pos.Z = -GroundDown(Ned) * 100.0 + 300.0;
			F->Sites.Add(S);
		}
	}
	const bool bLate = Time > 0.8f;      // what is told when it happens needs a moment before
	const int32 Off = bWon ? (bLate ? 6 : 5) : Is(TEXT("werfer_aus")) ? (bLate ? 3 : 2) : Is(TEXT("gruss")) || Is(TEXT("gesehen")) ? 0 : 2;
	for (int32 i = 0; i < 6; ++i) F->Sites[i].bAlive = !(i == 1 ? Off > 0 : i == 4 ? Off > 1 : i == 2 ? Off > 2 : i == 0 ? Off > 3 : i == 3 ? Off > 4 : Off > 5);
	F->Alert = bWon && bLate ? EFortAlert::Disarmed : Is(TEXT("gruss")) ? EFortAlert::Calm : EFortAlert::Alarm;

	const bool bRocket = Is(TEXT("rakete")), bNow = Is(TEXT("jetzt"));
	const bool bNear = Is(TEXT("cockpit")) || Is(TEXT("kanone")) || Is(TEXT("leer")) || Is(TEXT("zielt"));
	if (!Name.StartsWith(TEXT("kampf_karte")))
	{
		// from the west towards the Nordkap; close by with the target in view
		const FVector Site = ACessnaPawn::UeToNed(F->Sites[0].Pos);
		const double Back = Is(TEXT("gruss")) ? 6200.0 : bNear ? (bJet ? 2300.0 : 2600.0) : 3300.0;
		const FVector Ned(Site.X - (bNear ? 130.0 : -60.0), Site.Y - Back, Site.Z - (bNear ? 170.0 : 260.0));
		P.Model.ResetAirborne(Ned, bNear ? 88.f : 95.f, bJet ? 150.f : 55.f);
		P.Model.Controls.Throttle = 0.65f;
		Sync();
	}
	const FVector Me = P.GetActorLocation(), Ahead = P.GetActorForwardVector(), Right = P.GetActorRightVector();
	F->Warning = bWon || Is(TEXT("gruss")) || Is(TEXT("werfer_aus")) ? 0 : Is(TEXT("gesehen")) || Is(TEXT("leer")) ? 1 : bRocket || bNow ? 3 : Is(TEXT("treffer")) && bLate ? 1 : 2;
	for (FFortSite& S : F->Sites)
	{
		const FRotator To = (Me - S.Pos).Rotation();
		S.AimYawDeg = S.Id == 1 ? float(To.Yaw) : 40.f * S.Id;
		S.AimPitchDeg = S.Id == 1 ? float(To.Pitch) : 20.f;
	}
	F->Threats.Reset();
	auto Threat = [&](const FVector& Pos, float ToGo, bool bAtPlayer)
	{
		FFortThreat T;
		T.Id = F->Threats.Num() + 1;
		T.Pos = Pos;
		T.Vel = (bAtPlayer ? Me - Pos : F->Sites[0].Pos - Pos).GetSafeNormal() * 25000.0;
		T.TimeToGo = ToGo;
		T.bAtPlayer = bAtPlayer;
		T.Site = 1;
		F->Threats.Add(T);
	};
	if (bRocket || Is(TEXT("karte_tormenta"))) Threat(Me - Ahead * 60000.0 - Right * 120000.0 - FVector(0, 0, 15000.0), 5.6f, true);
	if (bNow) { Threat(Me + Ahead * 52000.0 + Right * 9000.0 - FVector(0, 0, 3000.0), 2.4f, true); Threat(Me + Right * 110000.0 - FVector(0, 0, 12000.0), 6.f, true); }
	if (Is(TEXT("karte"))) for (FFortThreat& T : F->Threats) T.Pos = F->Sites[0].Pos + FVector(20000.0, -60000.0, 20000.0);
	F->Hits = Is(TEXT("treffer")) && bLate ? (bJet ? 2 : 1) : Is(TEXT("leer")) ? 1 : 0;
	F->MendIn = F->Hits ? FMath::Max(0.f, 24.f - Time) : 0.f;
	F->PlayerDamage = F->Hits * 0.5f;

	FFortArms& A = F->Arms;
	A = FFortArms();
	A.bShown = bJet;
	A.MissilesFull = 4; A.RoundsFull = 300; A.FlaresFull = 6;
	const bool bEmpty = Is(TEXT("leer"));
	A.Missiles = bEmpty ? 0 : 3; A.Rounds = bEmpty ? 0 : 212; A.Flares = bEmpty ? (bLate && Time > 3.6f ? 1 : 0) : 5;
	if (bJet && bNear)
	{
		A.Target = 1;
		A.Lock = Is(TEXT("feuer")) || Is(TEXT("kanone")) ? 1.f : 0.6f;
		A.bInRange = true;
		if (Is(TEXT("kanone")) || Is(TEXT("feuer"))) { A.Aim = F->Sites[0].Pos + FVector(0.0, 2500.0, 0.0) - Right * 4500.0; A.bCannonOn = Is(TEXT("kanone")); }
		if (Is(TEXT("kanone"))) Threat(Me + Ahead * 90000.0, 99.f, false);
	}
}

/**
 * -menushots[=preset] [-menuonly=<parts of names, + between them>]: every page of the menu, then the instruments of every
 * vehicle, into <Saved>/Screenshots; ends with a check of Esc. -menupics: the pictures the menu itself shows instead
 * (Tools/menu_pictures.py).
 */
void ACessnaPawn::UpdateMenuShots(float Dt)
{
	if (GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0) { MenuShotTime = 0.f; return; }
	APlayerController* Pc = Cast<APlayerController>(GetController());
	AFlightHUD* Hud = Pc ? Cast<AFlightHUD>(Pc->GetHUD()) : nullptr;
	if (!Hud) return;

	struct FStep { FString Name, Click, Click2; FString Craft; bool bAir; int32 Hints; float Wait; };      // no Click: in the game
	static TArray<FStep> Steps;
	if (Steps.Num() == 0)
	{
		GAreScreenMessagesEnabled = false;      // the engine's own red lines, a released game has none
		if (FParse::Param(FCommandLine::Get(), TEXT("menupics")))
		{
			for (const FCraftInfo& C : CraftList()) Steps.Add({ FString(TEXT("vehicle_")) + C.Key, TEXT("nothing"), FString(), C.Key, C.Craft == ECraft::Jet || C.Craft == ECraft::Cessna, 0, 7.f });
			Steps.Add({ TEXT("loading"), TEXT("nothing"), FString(), TEXT("cessna"), true, 0, 14.f });
			for (const FCraftInfo& C : CraftList()) Steps.Add({ FString(TEXT("stage_")) + C.Key, TEXT("nothing"), FString(), C.Key, false, 0, 5.f });      // last: hides the island
		}
		else
		{
			Steps = { { TEXT("menu_0_start"), TEXT("start"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_1_haupt"), TEXT("main"), FString(), FString(), false, 0, 2.5f },
				{ TEXT("menu_2_grafik"), TEXT("page_graphics"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_3_steuerung"), TEXT("page_controls"), TEXT("ctldev_0"), FString(), false, 0, 2.5f },
				{ TEXT("menu_3_steuerung_lenkrad"), TEXT("page_controls"), TEXT("ctldev_1"), FString(), false, 0, 2.5f },
				{ TEXT("menu_4_ton"), TEXT("page_sound"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_5_neue_taste"), TEXT("ctlgrp_2"), TEXT("bindkey_camera_next"), FString(), false, 0, 2.5f },
				{ TEXT("menu_6_tasten"), TEXT("page_keys"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_7_auswahl"), TEXT("page_choose"), FString(), FString(), false, 0, 3.f },
				{ TEXT("menu_7_auswahl_jet"), TEXT("page_choose"), TEXT("craft_eurofighter"), FString(), false, 0, 3.f },
				{ TEXT("menu_9_kampagne"), TEXT("page_campaign"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_9_kampagne_los"), TEXT("camp_pick_0"), TEXT("camp_go"), FString(), false, 0, 6.f },
				{ TEXT("karte_1_beide"), TEXT("page_map"), TEXT("mappart_0"), TEXT("cessna"), false, 0, 2.5f }, { TEXT("karte_2_vulkaninsel"), TEXT("page_map"), TEXT("mappart_1"), FString(), false, 0, 2.5f },
				{ TEXT("karte_3_tormenta"), TEXT("page_map"), TEXT("mappart_2"), FString(), false, 0, 2.5f },
				{ TEXT("karte_4_entdeckt"), TEXT("page_map"), TEXT("mappart_1"), FString(), false, 0, 2.5f },
				{ TEXT("menu_8_erweitert"), TEXT("page_advanced"), FString(), FString(), false, 0, 2.5f } };
			for (const FCraftInfo& C : CraftList())
			{
				Steps.Add({ FString(TEXT("start_")) + C.Key, TEXT("start"), FString(), C.Key, false, 0, 4.f });
				Steps.Add({ FString(TEXT("hud_")) + C.Key, FString(), FString(), C.Key, C.StartAir != nullptr, 1, 6.f });
			}
			// the small map: with north up, in the cockpit, and with the greeting of the second island
			Steps.Add({ TEXT("mini_norden_cessna"), FString(), FString(), TEXT("cessna"), true, 0, 5.f });
			Steps.Add({ TEXT("mini_cockpit_eurofighter"), FString(), FString(), TEXT("eurofighter"), true, 0, 5.f });
			// the arcade fight: every state of its displays, posed (PoseFight); only on request, it is no part of the menu
			FString Asked;
			if (FParse::Value(FCommandLine::Get(), TEXT("menuonly="), Asked) && Asked.Contains(TEXT("kampf")))
			{
				for (const TCHAR* N : { TEXT("gruss"), TEXT("1_gesehen"), TEXT("2_zielt"), TEXT("3_rakete"), TEXT("4_jetzt"), TEXT("5_treffer"), TEXT("6_cockpit"), TEXT("9_geschafft") })
					Steps.Add({ FString(TEXT("kampf_cessna_")) + N, FString(), FString(), TEXT("cessna"), true, 0, 4.f });
				for (const TCHAR* N : { TEXT("gruss"), TEXT("1_gesehen"), TEXT("2_zielt"), TEXT("3_rakete"), TEXT("4_jetzt"), TEXT("5_treffer"), TEXT("6_cockpit_ziel"), TEXT("6_cockpit_feuer"), TEXT("6_cockpit_rakete"), TEXT("7_kanone"), TEXT("7_leer"), TEXT("8_werfer_aus"), TEXT("9_geschafft") })
					Steps.Add({ FString(TEXT("kampf_eurofighter_")) + N, FString(), FString(), TEXT("eurofighter"), true, 0, 4.f });
				if (Asked.Contains(TEXT("echt")))
					for (const TCHAR* C : { TEXT("cessna"), TEXT("eurofighter") })
						for (const float T : { 3.f, 6.f, 9.f, 12.f }) Steps.Add({ FString::Printf(TEXT("kampf_echt_%s_%.0f"), C, T), FString(), FString(), C, true, 0, T });
				Steps.Add({ TEXT("kampf_karte_beide"), TEXT("page_map"), TEXT("mappart_0"), TEXT("cessna"), false, 0, 2.5f });
				Steps.Add({ TEXT("kampf_karte_tormenta"), TEXT("page_map"), TEXT("mappart_2"), FString(), false, 0, 2.5f });
				Steps.Add({ TEXT("kampf_karte_offen"), TEXT("page_map"), TEXT("mappart_2"), FString(), false, 0, 2.5f });
			}
			for (const FCraftInfo& C : CraftList()) Steps.Add({ FString(TEXT("tormenta_")) + C.Key, FString(), FString(), C.Key, C.StartAir != nullptr, 0, 6.f });
		}
		FString Only;
		if (FParse::Value(FCommandLine::Get(), TEXT("menuonly="), Only))
		{
			TArray<FString> Parts;
			Only.ParseIntoArray(Parts, TEXT("+"));
			Steps.RemoveAll([&](const FStep& S) { return !Parts.ContainsByPredicate([&](const FString& Part) { return S.Name.Contains(Part); }); });
		}
	}

	auto Pose = [&](const FString& Name) { PoseFight(*this, Name, MenuShotTime, [&](const FVector& Ned) { return double(QueryGround(Ned).GroundDown); }, [&]() { SyncTransform(); }); };
	const bool bFirst = MenuShotStep == 0;
	MenuShotTime += FApp::GetDeltaTime();
	const int32 I = MenuShotStep / 2;
	if (I < Steps.Num())
	{
		const FStep& S = Steps[I];
		if (MenuShotStep % 2 == 0)
		{
			if (bFirst && MenuShotTime < 8.f) return;      // textures and grass
			SetMenuOpen(false);
			bLoadingPicture = S.Name == TEXT("loading");
			bStagePicture = S.Name.StartsWith(TEXT("stage_"));
			if (!S.Craft.IsEmpty())
			{
				SetCraft(FindCraft(S.Craft)->Craft, false);
				if (S.bAir) ResetAirborne(); else ResetToRunway();
				if (S.bAir && S.Click == TEXT("nothing"))
				{
					// straight and level, where a flight begins: calm sea, the small island with the lagoon and the big one behind it
					if (bLoadingPicture) Model.ResetAirborne(Model.PosNed + FVector(170.f, 60.f, 60.f), 105.f, 55.f);
					else Model.ResetAirborne(Model.PosNed + FVector(170.f, 60.f, 60.f), 105.f, Model.bJet ? 150.f : 55.f);
					Model.Controls.Throttle = Model.IsHeli() ? 0.f : 0.65f;
					SyncTransform();
				}
			}
			Hud->ResetFight();
			const bool bFight = S.Name.StartsWith(TEXT("kampf_"));
			if (UFortState* F = UFortState::Get(this); F && !bFight && F->bPosed) { F->bPosed = false; F->Rearm(); }
			if (bFight) Pose(S.Name);
			const bool bFort = S.Name.StartsWith(TEXT("tormenta_"));
			if (bFort)
			{
				// off the coast, those without wings on the runway there
				if (S.bAir) Model.ResetAirborne(FVector(700.0, 11000.0 - (Model.bJet ? 5200.0 : Model.IsToy() ? 1250.0 : 3600.0), Model.IsToy() ? -45.0 : -350.0), 82.f, Model.bJet ? 150.f : Model.IsToy() ? 9.f : 55.f);
				else
				{
					FVector Ned(600.0, 10800.0, -300.0);
					Ned.Z = FMath::Min(double(QueryGround(Ned).GroundDown), -16.0);
					Model.ResetOnRunway(Ned, 60.f);
				}
				if (S.bAir) Model.Controls.Throttle = Model.IsHeli() ? 0.f : 0.65f;
				SyncTransform();
			}
			CameraMode = S.Name.StartsWith(TEXT("mini_cockpit")) || S.Name.Contains(TEXT("_cockpit")) ? EFlightCamera::Cockpit : EFlightCamera::Chase;
			Hud->SetMiniMap(S.Name.StartsWith(TEXT("mini_norden")) ? 0 : 1);
			Hud->ShowFortHint(bFort || S.Name.Contains(TEXT("_gruss")));
			if (AFlightEggs* Eg = AFlightEggs::Get(GetWorld()))
			{
				static const TSet<FName> Own = Eg->Found;      // the player's own ones come back with the next picture
				Eg->Found = Own;
				if (S.Name.Contains(TEXT("entdeckt"))) for (const AFlightEggs::FEgg& E : Eg->Eggs) Eg->Found.Add(E.Id);
			}
			Hud->bNothing = S.Click == TEXT("nothing");
			bAutopilot = S.bAir && !Hud->bNothing && !bFight;
			Hud->ShowHints(S.Hints != 0);
			if (!S.Click.IsEmpty() && !S.bAir)
			{
				// open the menu on the main page, then click to the page (same as the mouse would)
				SetMenuOpen(true);
				if (S.Click == TEXT("start")) Hud->ShowStartPage();
				else if (S.Click.StartsWith(TEXT("ctlgrp"))) { Hud->NotifyHitBoxClick("page_controls"); Hud->NotifyHitBoxClick("ctldev_0"); Hud->NotifyHitBoxClick(*S.Click); }
				else if (S.Click != TEXT("main") && S.Click != TEXT("nothing")) Hud->NotifyHitBoxClick(*S.Click);
				if (S.Click2.StartsWith(TEXT("craft_"))) Hud->FocusOn(*S.Click2);
				else if (!S.Click2.IsEmpty()) Hud->NotifyHitBoxClick(*S.Click2);
				if (bStagePicture)
				{
					float SunYaw = 0.f;
					for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
						if (It->ActorHasTag(TEXT("Sun"))) SunYaw = It->GetActorRotation().Yaw + 180.f;
					SetStage(this, StandHeight(), SunYaw);
					if (Person) Person->SetWorldRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f));
				}
			}
		}
		else
		{
			if (S.Name.StartsWith(TEXT("kampf_"))) Pose(S.Name);
			// in the air: a few seconds of flight first, then the menu stops the picture
			if (S.bAir && !S.Click.IsEmpty() && !bMenuOpen && MenuShotTime > 0.4f)
			{
				SetMenuOpen(true);
				if (bLoadingPicture) MenuYaw = 207.f;
			}
			if (MenuShotTime < S.Wait) return;
			const FString File = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), S.Name + TEXT(".png"));
			FScreenshotRequest::RequestScreenshot(File, true, false);
			UE_LOG(LogTemp, Display, TEXT("MenuShot %s preset=%d"), *File, FFlightGraphics::CurrentPreset());
		}
		++MenuShotStep;
		MenuShotTime = MenuShotStep % 2 ? 0.f : -0.3f;      // the picture is taken at the end of this frame
		return;
	}
	if (MenuShotStep == 2 * Steps.Num() && MenuShotTime > 1.f)
	{
		++MenuShotStep;
		if (MenuShotPreset >= 0)
		{
			FFlightGraphics::ApplyPreset(MenuShotPreset, false, true);   // what the menu button does
			UE_LOG(LogTemp, Display, TEXT("MenuShot: preset %d selected and saved"), MenuShotPreset);
		}
	}
	if (MenuShotStep == 2 * Steps.Num() + 1 && MenuShotTime > 3.f)
	{
		++MenuShotStep;
		// Esc: from every page to the main page with the menu still open, from there out of the menu
		for (const TCHAR* Sub : { TEXT("page_keys"), TEXT("page_map"), TEXT("page_choose"), TEXT("page_graphics"), TEXT("page_controls"), TEXT("page_sound"), TEXT("page_advanced") })
		{
			SetMenuOpen(false);
			MenuKey();
			const bool bOpened = bMenuOpen;
			Hud->NotifyHitBoxClick(Sub);
			MenuKey();
			const bool bStayed = bMenuOpen;
			MenuKey();
			UE_LOG(LogTemp, Display, TEXT("MenuShot Esc from %s: %s"), Sub, bOpened && bStayed && !bMenuOpen ? TEXT("ok") : TEXT("WRONG"));
		}
		UE_LOG(LogTemp, Display, TEXT("MenuShot finished, quitting"));
		if (Pc) Pc->ConsoleCommand(TEXT("quit"));
	}
}

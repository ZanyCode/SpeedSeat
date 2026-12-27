// What stands behind the menu: the player's own vehicle, seen from its better lit side, in the part of the screen that the
// menu leaves free. Also -menushots, the pictures of every menu page and of the instruments of every vehicle.

#include "CessnaPawn.h"
#include "FlightDayNight.h"
#include "FlightGameMode.h"
#include "FlightHUD.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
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
		case ECraft::Toy: return { 0.66f, 0.02f, 9.f, 0.2f };
		case ECraft::Jeep: return { 8.6f, 0.15f, 8.f, 2.f };
		case ECraft::Walker: return { 8.5f, 0.3f, 3.f, 1.f };
		default: return { 21.5f, 0.2f, 6.f, 5.f };
		}
	}
	constexpr float MenuFov = 40.f;
	bool bLoadingPicture = false;      // the picture for the loading screen: from further away, more of the island
}

void ACessnaPawn::PrepareMenuView()
{
	if (bRemote) return;
	// the person is only a camera while it walks, in the menu it is seen
	if (Model.IsWalker() && !Person)
	{
		for (const TCHAR* N : { TEXT("person_stand"), TEXT("person_walk") })
			PersonMeshes.Add(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Kit/Meshes/%s.%s"), N, N), nullptr, LOAD_NoWarn | LOAD_Quiet));
		Person = NewObject<UStaticMeshComponent>(this, TEXT("Person"));
		Person->SetupAttachment(Root);
		Person->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Person->SetGenerateOverlapEvents(false);
		Person->SetStaticMesh(PersonMeshes[0]);
		Person->SetRelativeLocation(FVector(0, 0, -100.f * FWalkModel::BodyCentre));
		Person->RegisterComponent();
	}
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
		if (FMath::Abs(Off) != 38.f) Points -= 0.15f;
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
	FView V = ViewOf(Model.Craft);
	if (bLoadingPicture) { V.Dist *= 1.5f; V.Pitch = 9.f; }
	const FVector At = GetActorLocation() + FVector(0, 0, V.Up * 100.f);
	// a very slow swing keeps the picture alive; pictures for the menu itself are taken without it
	const float Swing = bMenuShots ? 0.f : 5.f * FMath::Sin(float(FMath::Fmod(FPlatformTime::Seconds(), 1000.0 * PI)) * 0.12f);
	const FVector Dir = FRotator(V.Pitch, MenuYaw + Swing, 0.f).Vector();
	FVector Eye = At + Dir * V.Dist * 100.f;
	const float Floor = -QueryGround(UeToNed(Eye + FVector(0, 0, 300.f))).GroundDown * 100.f + (Model.IsToy() ? 5.f : 60.f);
	Eye.Z = FMath::Max3(Eye.Z, double(Floor), double(SeaLevel + (Model.IsToy() ? 5.f : 60.f)));
	Out.Location = Eye;
	Out.FOV = MenuFov;
	Out.PerspectiveNearClipPlane = Model.IsToy() ? 1.f : 10.f;
	Out.Rotation = (At - Eye).Rotation();

	// the vehicle in the middle of what the panel leaves free (FlightMenu.cpp: it ends at 756 of 1080ths of the height)
	int32 W = 1920, H = 1080;
	if (const APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->GetViewportSize(W, H);
	const float Aspect = H > 0 ? float(W) / H : 16.f / 9.f, Full = 1080.f * Aspect;
	const float Shift = bLoadingPicture ? 0.22f : 756.f / Full;                                          // of half the width, to the right
	Out.Rotation.Yaw -= FMath::RadiansToDegrees(FMath::Atan(Shift * FMath::Tan(FMath::DegreesToRadians(MenuFov * 0.5f))));
	Out.Rotation.Pitch -= 1.2f;                                                // room for the name below it
	Out.PostProcessBlendWeight = 0.f;
}

// ------------------------------------------------------------------ -menushots ---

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

	struct FStep { FString Name, Click, Click2; FString Craft; bool bAir; int32 Legend; float Wait; };      // no Click: in the game
	static TArray<FStep> Steps;
	if (Steps.Num() == 0)
	{
		GAreScreenMessagesEnabled = false;      // the engine's own red lines, a released game has none
		if (FParse::Param(FCommandLine::Get(), TEXT("menupics")))
		{
			for (const FCraftInfo& C : CraftList()) Steps.Add({ FString(TEXT("vehicle_")) + C.Key, TEXT("nothing"), FString(), C.Key, C.Craft == ECraft::Jet || C.Craft == ECraft::Cessna, 0, 7.f });
			Steps.Add({ TEXT("loading"), TEXT("nothing"), FString(), TEXT("cessna"), true, 0, 14.f });
		}
		else
		{
			Steps = { { TEXT("menu_0_start"), TEXT("start"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_1_haupt"), TEXT("main"), FString(), FString(), false, 0, 2.5f },
				{ TEXT("menu_2_grafik"), TEXT("page_graphics"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_3_steuerung"), TEXT("page_controls"), TEXT("ctldev_0"), FString(), false, 0, 2.5f },
				{ TEXT("menu_3_steuerung_lenkrad"), TEXT("page_controls"), TEXT("ctldev_1"), FString(), false, 0, 2.5f },
				{ TEXT("menu_4_ton"), TEXT("page_sound"), FString(), FString(), false, 0, 2.5f }, { TEXT("menu_5_neue_taste"), TEXT("ctlgrp_2"), TEXT("bindkey_camera_next"), FString(), false, 0, 2.5f },
				{ TEXT("menu_6_legende"), FString(), FString(), FString(), false, 2, 2.5f }, { TEXT("menu_7_auswahl"), TEXT("page_choose"), FString(), FString(), false, 0, 3.f },
				{ TEXT("menu_7_auswahl_jet"), TEXT("page_choose"), TEXT("craft_eurofighter"), FString(), false, 0, 3.f },
				{ TEXT("menu_8_erweitert"), TEXT("page_advanced"), FString(), FString(), false, 0, 2.5f } };
			for (const FCraftInfo& C : CraftList())
			{
				Steps.Add({ FString(TEXT("start_")) + C.Key, TEXT("start"), FString(), C.Key, false, 0, 4.f });
				Steps.Add({ FString(TEXT("hud_")) + C.Key, FString(), FString(), C.Key, C.StartAir != nullptr, C.Craft == ECraft::Cessna ? 1 : 0, 6.f });
			}
		}
		FString Only;
		if (FParse::Value(FCommandLine::Get(), TEXT("menuonly="), Only))
		{
			TArray<FString> Parts;
			Only.ParseIntoArray(Parts, TEXT("+"));
			Steps.RemoveAll([&](const FStep& S) { return !Parts.ContainsByPredicate([&](const FString& Part) { return S.Name.Contains(Part); }); });
		}
	}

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
			if (!S.Craft.IsEmpty())
			{
				SetCraft(FindCraft(S.Craft)->Craft, false);
				if (S.bAir) ResetAirborne(); else ResetToRunway();
				if (S.bAir && S.Click == TEXT("nothing"))
				{
					// straight and level. East of the mountain with the morning sun behind the camera, or for the loading picture
					// where a flight begins: the small island with the lagoon and the big one behind it
					if (bLoadingPicture) Model.ResetAirborne(Model.PosNed + FVector(170.f, 60.f, 60.f), 105.f, 55.f);
					else Model.ResetAirborne(FVector(-300.f, 2700.f, -330.f), 158.f, Model.bJet ? 150.f : 55.f);
					Model.Controls.Throttle = 0.65f;
					SyncTransform();
				}
			}
			Hud->bNothing = S.Click == TEXT("nothing");
			bAutopilot = S.bAir && !Hud->bNothing;
			Hud->SetLegend(S.Legend);
			if (!S.Click.IsEmpty() && !S.bAir)
			{
				// open the menu on the main page, then click to the page (same as the mouse would)
				SetMenuOpen(true);
				if (S.Click == TEXT("start")) Hud->ShowStartPage();
				else if (S.Click.StartsWith(TEXT("ctlgrp"))) { Hud->NotifyHitBoxClick("page_controls"); Hud->NotifyHitBoxClick("ctldev_0"); Hud->NotifyHitBoxClick(*S.Click); }
				else if (S.Click != TEXT("main") && S.Click != TEXT("nothing")) Hud->NotifyHitBoxClick(*S.Click);
				if (S.Click2.StartsWith(TEXT("craft_"))) Hud->FocusOn(*S.Click2);
				else if (!S.Click2.IsEmpty()) Hud->NotifyHitBoxClick(*S.Click2);
			}
		}
		else
		{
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
		for (const TCHAR* Sub : { TEXT("page_choose"), TEXT("page_graphics"), TEXT("page_controls"), TEXT("page_sound"), TEXT("page_advanced") })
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

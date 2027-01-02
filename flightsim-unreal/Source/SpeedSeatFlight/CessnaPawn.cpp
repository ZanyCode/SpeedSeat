#include "CessnaPawn.h"
#include "Components/StaticMeshComponent.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/TextRenderComponent.h"
#include "Camera/CameraTypes.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "LandscapeProxy.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "CockpitLayout.h"
#include "EurofighterRig.h"
#include "JeepCourse.h"
#include "JeepCourseShape.h"
#include "JeepRig.h"
#include "JeepSound.h"
#include "RcCarRig.h"
#include "HeliRig.h"
#include "ToyRig.h"
#include "CessnaDamage.h"
#include "JetSound.h"
#include "Misc/ConfigCacheIni.h"
#include "FlightAudio.h"
#include "FlightDayNight.h"
#include "FlightEggs.h"
#include "FieldFlora.h"
#include "CampaignDirector.h"
#include "FootFight.h"
#include "FortCombat.h"
#include "FieldGrass.h"
#include "FlightLife.h"
#include "FlightHUD.h"
#include "FlightBench.h"
#include "FlightGameMode.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Engine.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"
#include "Misc/Paths.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "RenderCore.h"
#include "RHI.h"

namespace
{
	UStaticMeshComponent* MakePart(ACessnaPawn* Self, const TCHAR* Name, USceneComponent* Parent)
	{
		UStaticMeshComponent* C = Self->CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		return C;
	}

	float WrapDeg(float D)
	{
		D = FMath::Fmod(D + 180.f, 360.f);
		if (D < 0) D += 360.f;
		return D - 180.f;
	}
}

/** Altimeter: hundreds and thousands of feet; clock: minutes and hours. */
static int32 GaugeHands(const TCHAR* Name)
{
	return FCString::Strcmp(Name, TEXT("alt")) == 0 || FCString::Strcmp(Name, TEXT("clock")) == 0 ? 2 : 1;
}

ACessnaPawn::ACessnaPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	AutoPossessPlayer = EAutoReceiveInput::Player0;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
	Airframe = MakePart(this, TEXT("Airframe"), Root);
	Propeller = MakePart(this, TEXT("Propeller"), Airframe);
	PropDisc = MakePart(this, TEXT("PropDisc"), Airframe);
	AileronL = MakePart(this, TEXT("AileronL"), Airframe);
	AileronR = MakePart(this, TEXT("AileronR"), Airframe);
	Elevator = MakePart(this, TEXT("Elevator"), Airframe);
	Rudder = MakePart(this, TEXT("Rudder"), Airframe);
	FlapL = MakePart(this, TEXT("FlapL"), Airframe);
	FlapR = MakePart(this, TEXT("FlapR"), Airframe);
	// Model built by Tools/build_cessna.py; hinge positions from its parts.json (cm, UE axes).
	struct FPartDef { UStaticMeshComponent* C; const TCHAR* Mesh; FVector Loc; };
	const FPartDef Defs[] = {
		{ Airframe, TEXT("/Game/Flight/Cessna/SM_Cessna_Airframe.SM_Cessna_Airframe"), FVector::ZeroVector },
		{ Propeller, TEXT("/Game/Flight/Cessna/SM_Cessna_Propeller.SM_Cessna_Propeller"), FVector(236, 0, 0) },
		{ PropDisc, TEXT("/Game/Flight/Cessna/SM_Cessna_PropDisc.SM_Cessna_PropDisc"), FVector(236, 0, 0) },
		{ FlapL, TEXT("/Game/Flight/Cessna/SM_Cessna_FlapL.SM_Cessna_FlapL"), FVector(-55.29, -187.5, 112.08) },
		{ FlapR, TEXT("/Game/Flight/Cessna/SM_Cessna_FlapR.SM_Cessna_FlapR"), FVector(-55.29, 187.5, 112.08) },
		{ AileronL, TEXT("/Game/Flight/Cessna/SM_Cessna_AileronL.SM_Cessna_AileronL"), FVector(-40.59, -417.5, 118.91) },
		{ AileronR, TEXT("/Game/Flight/Cessna/SM_Cessna_AileronR.SM_Cessna_AileronR"), FVector(-40.59, 417.5, 118.91) },
		{ Elevator, TEXT("/Game/Flight/Cessna/SM_Cessna_Elevator.SM_Cessna_Elevator"), FVector(-533, 0, 30) },
		{ Rudder, TEXT("/Game/Flight/Cessna/SM_Cessna_Rudder.SM_Cessna_Rudder"), FVector(-516.1, 0, 36) },
	};
	for (const FPartDef& D : Defs)
	{
		D.C->SetRelativeLocation(D.Loc);
		if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, D.Mesh, nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			D.C->SetStaticMesh(M);
		}
	}
	RudderAxis = FVector(-0.25f, 0.f, 0.968f);

	// Light lenses: emissive, but not part of the Lumen scene, otherwise the red and green lenses tint their own
	// wing tips (graphics review: red smear at night).
	Lights = MakePart(this, TEXT("Lights"), Airframe);
	if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Flight/Cessna/SM_Cessna_Lights.SM_Cessna_Lights"), nullptr, LOAD_NoWarn | LOAD_Quiet)) Lights->SetStaticMesh(M);
	Lights->bAffectDynamicIndirectLighting = false;
	Lights->bAffectDistanceFieldLighting = false;
	Lights->SetCastShadow(false);

	// Cockpit (Tools/build_cockpit.py): cabin with panel and bezels, glass over the dials, two yokes, moving gauge parts, the pilot seen from outside.
	auto CockpitMesh = [](const TCHAR* Name) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Flight/Cessna/%s.%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet); };
	Interior = MakePart(this, TEXT("Interior"), Airframe);
	Interior->SetStaticMesh(CockpitMesh(TEXT("SM_Cessna_Interior")));
	InstrumentGlass = MakePart(this, TEXT("InstrumentGlass"), Airframe);
	InstrumentGlass->SetStaticMesh(CockpitMesh(TEXT("SM_Cessna_InstrumentGlass")));
	InstrumentGlass->SetCastShadow(false);
	Pilot = MakePart(this, TEXT("Pilot"), Airframe);
	Pilot->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Flight/People/Crew/SM_Crew_Pilot.SM_Crew_Pilot"), nullptr, LOAD_NoWarn | LOAD_Quiet));
	YokeL = MakePart(this, TEXT("YokeL"), Airframe);
	YokeR = MakePart(this, TEXT("YokeR"), Airframe);
	UStaticMesh* YokeMesh = CockpitMesh(TEXT("SM_Cessna_Yoke"));
	YokeL->SetRelativeLocation(FVector(CockpitPanelX, CockpitYokeY, CockpitYokeZ));
	YokeR->SetRelativeLocation(FVector(CockpitPanelX, CockpitYokeYRight, CockpitYokeZ));
	if (YokeMesh) { YokeL->SetStaticMesh(YokeMesh); YokeR->SetStaticMesh(YokeMesh); }
	// one entry per FCockpitGauge::Kind; the parts are one unit (1 m) = the radius of the dial
	UStaticMesh* const GaugeMesh[] = { CockpitMesh(TEXT("SM_Gauge_Needle")), CockpitMesh(TEXT("SM_Gauge_Ball")), CockpitMesh(TEXT("SM_Gauge_Disc")), CockpitMesh(TEXT("SM_Gauge_Plane")) };
	auto AddGauge = [&](const FString& Name, UStaticMesh* Mesh, const FVector& Loc, const FVector& Scale)
	{
		UStaticMeshComponent* P = MakePart(this, *Name, Airframe);
		P->SetRelativeLocation(Loc);
		P->SetRelativeScale3D(Scale);
		P->SetStaticMesh(Mesh);
		P->SetCastShadow(false);
		return P;
	};
	for (const FCockpitGauge& G : CockpitGauges)
	{
		const float S = G.R / 100.f;
		const int32 Hands = GaugeHands(G.Name);
		for (int32 k = 0; k < Hands; ++k)
		{
			// second hand: shorter and wider. The ball stands behind the dial's opening, only its front shows
			const FVector Loc(G.Kind == 1 ? G.X + 1.06f * G.R - 0.3f : G.X - 0.15f - 0.08f * k, G.Y, G.Z);
			GaugeParts.Add(AddGauge(FString::Printf(TEXT("Gauge_%s_%d"), G.Name, k), GaugeMesh[G.Kind], Loc, k == 1 ? FVector(S, S * 1.7f, S * 0.62f) : FVector(S)));
		}
	}
	for (int32 i = 0; i < 5; ++i)
	{
		UTextRenderComponent* T = CreateDefaultSubobject<UTextRenderComponent>(*FString::Printf(TEXT("Gps_%d"), i));
		T->SetupAttachment(Airframe);
		const int32 Row = i == 0 ? 0 : (i + 1) / 2;       // DTK | DIS TK | GS ETE
		T->SetRelativeLocationAndRotation(FVector(CockpitGpsX, i % 2 == 0 ? CockpitGpsY1 : CockpitGpsY0, CockpitGpsZ - Row * CockpitGpsRow), FRotator(0.f, 180.f, 0.f));
		T->SetHorizontalAlignment(EHTA_Right);
		T->SetVerticalAlignment(EVRTA_TextCenter);
		T->SetWorldSize(0.80f);
		T->SetCastShadow(false);
		T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		T->SetVisibility(false);
		GpsTexts.Add(T);
	}
	CompassCard = AddGauge(TEXT("CompassCard"), CockpitMesh(TEXT("SM_Gauge_Compass")), FVector(CockpitCompassX, CockpitCompassY, CockpitCompassZ), FVector::OneVector);
	CockpitFill = CreateDefaultSubobject<UPointLightComponent>(TEXT("CockpitFill"));
	CockpitFill->SetupAttachment(Airframe);
	CockpitFill->SetRelativeLocation(FVector(CockpitPanelX - 45.f, 0.f, CockpitYokeZ + 25.f));
	CockpitFill->SetIntensity(60.f);   // candela-ish units: a soft lift of the panel and seats, not a lamp
	CockpitFill->SetAttenuationRadius(160.f);
	CockpitFill->SetCastShadows(false);
	CockpitFill->SetLightColor(FLinearColor(1.f, 0.95f, 0.88f));
	CockpitFill->SetVisibility(false);
	for (UStaticMeshComponent* C : { Interior.Get(), Pilot.Get(), YokeL.Get(), YokeR.Get() }) C->SetLightingChannels(true, true, false);
	DamageRig = CreateDefaultSubobject<UCessnaDamageRig>(TEXT("DamageRig"));
	DamageRig->SetupAttachment(Airframe);
	DamageRig->Build(this, Airframe, Elevator, Lights, Propeller, AileronL, AileronR, Rudder);
	Eurofighter = CreateDefaultSubobject<UEurofighterRig>(TEXT("Eurofighter"));
	Eurofighter->SetupAttachment(Root);
	Jeep = CreateDefaultSubobject<UJeepRig>(TEXT("Jeep"));
	Jeep->SetupAttachment(Root);
	Toy = CreateDefaultSubobject<UToyRig>(TEXT("Toy"));
	Toy->SetupAttachment(Root);
	RcCar = CreateDefaultSubobject<URcCarRig>(TEXT("RcCar"));
	RcCar->SetupAttachment(Root);
	Apache = CreateDefaultSubobject<UHeliRig>(TEXT("Apache"));
	Apache->SetupAttachment(Root);
	AircraftSound = CreateDefaultSubobject<UAircraftSynth>(TEXT("AircraftSound"));
	AircraftSound->SetupAttachment(Root);
}

void ACessnaPawn::BeginPlay()
{
	Super::BeginPlay();
	Airframe->SetRelativeLocation(ModelOffset);
	for (UStaticMeshComponent* C : { Propeller.Get(), AileronL.Get(), AileronR.Get(), Elevator.Get(), Rudder.Get(), FlapL.Get(), FlapR.Get() })
	{
		RestRotations.Add(C->GetFName(), C->GetRelativeRotation().Quaternion());
	}

	if (bRemote) { StartRemote(); return; }
	Input.Load();
	LoadEyeHeight();
	if (FFlightBench::Active())
	{
		Bench = MakeUnique<FFlightBench>();
		Bench->LevelLoaded = FFlightBench::ProcessAge();
	}
	else
	{
		Telemetry = MakeUnique<FSpeedSeatTelemetry>();
		Telemetry->Jet = Model.Jet();
	}
	Model.GroundQuery = [this](const FVector& Ned) { return QueryGround(Ned); };
	Model.ObstacleQuery = [this](const FVector& A, const FVector& B, const FVector& V, float R, FObstacleHit& Hit) { return Obstacles.Query(A, B, V, R, Hit); };
	Model.BallQuery = [this](const FVector& P, const FVector& V, float R, FObstacleHit& Hit) { return HitBall(P, V, R, Hit); };
	Model.CoreQuery = [this](const FVector& P, const FVector& V, float R, FObstacleHit& Hit) { return Obstacles.QueryBall(P, V, R, Hit, 0.f, 5000.f); };
	Model.FreeQuery = [this](const FVector& P, float R, bool bOpenSky) { return Obstacles.IsFree(GetWorld(), this, P, R, bOpenSky); };
	Model.OnSetDown = [this](const TCHAR* Why, const FVector& From, float Away)
	{
		UE_LOG(LogTemp, Display, TEXT("Jeep set down (%s) after %.1f s: from %s to %s, looked %.1f m around"), Why, GetWorld()->GetTimeSeconds(), *From.ToCompactString(), *Model.PosNed.ToCompactString(), Away);
	};
	Model.FoliageQuery = [this](const FVector& P) { return Obstacles.Foliage(P); };
	FindRunwayStart();
	for (TActorIterator<AActor> It(GetWorld()); It; ++It) if (It->ActorHasTag(TEXT("Ocean"))) Oceans.Add(*It);
	{
		// before the start: the jeep stands on it
		FActorSpawnParameters Sp;
		Sp.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		GetWorld()->SpawnActor<AJeepCourse>(FVector::ZeroVector, FRotator::ZeroRotator, Sp);
	}

	const TCHAR* Cmd = FCommandLine::Get();
	FString View;
	if (FParse::Value(Cmd, TEXT("view="), View))
	{
		CameraMode = View == TEXT("cockpit") ? EFlightCamera::Cockpit : View == TEXT("orbit") ? EFlightCamera::Orbit
			: View == TEXT("tower") ? EFlightCamera::Tower : EFlightCamera::Chase;
	}
	bAutopilot = FParse::Param(Cmd, TEXT("autopilot"));
	bJeepCheck = FParse::Param(Cmd, TEXT("jeepcheck"));
	bToyCheck = FParse::Param(Cmd, TEXT("toycheck"));
	bCarCheck = FParse::Param(Cmd, TEXT("rccheck"));
	bJetCamCheck = FParse::Param(Cmd, TEXT("jetcamcheck"));
	bLandCheck = FParse::Param(Cmd, TEXT("landcheck"));
	if (FParse::Param(Cmd, TEXT("demo")) || FParse::Value(Cmd, TEXT("demo="), DemoDuration))
	{
		bDemo = true;
		bAutopilot = true;
		bHudVisible = false;
	}
	if (FParse::Param(Cmd, TEXT("tour")) || FParse::Value(Cmd, TEXT("tour="), TourDuration))
	{
		bTour = true;
		bAutopilot = true;
		bHudVisible = false;
		if (TourDuration <= 0.f) TourDuration = 1800.f;
	}
	if (FParse::Param(Cmd, TEXT("menushots")) || FParse::Value(Cmd, TEXT("menushots="), MenuShotPreset))
	{
		bMenuShots = true;
	}
	FString ShotFile;
	if (FParse::Value(Cmd, TEXT("shotlist="), ShotFile, false))
	{
		TArray<FString> Lines;
		FFileHelper::LoadFileToStringArray(Lines, *ShotFile);
		ShotDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FPaths::GetBaseFilename(ShotFile));
		FParse::Value(Cmd, TEXT("shotdir="), ShotDir, false);
		for (FString L : Lines)
		{
			L.TrimStartAndEndInline();
			if (L.IsEmpty() || L.StartsWith(TEXT("#"))) continue;
			FShot S;
			if (ParseShot(L, S)) { Shots.Add(S); MotionScenes.Add(ParseMotion(L)); }
		}
		ShotIndex = Shots.Num() ? 0 : -1;
		bHudVisible = false;
	}
	{
		// aircraft: -aircraft=<key from Craft.h>, else the choice from the menu (photo, demo and tour runs: the Cessna)
		FString Craft;
		if (!FParse::Value(Cmd, TEXT("aircraft="), Craft) && !Bench && !bDemo && !bTour && ShotIndex < 0)
		{
			FConfigFile Cfg;
			Cfg.Read(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")));
			Cfg.GetString(TEXT("aircraft"), TEXT("type"), Craft);
			bool bAsked = false;
			Cfg.GetBool(TEXT("aircraft"), TEXT("asked"), bAsked);
			bAskCraft = !bAsked;
		}
		if (const FCraftInfo* Info = FindCraft(Craft); Info && Info->Craft != ECraft::Cessna) SetCraft(Info->Craft, false);
	}
	FString StartStr;
	if (FParse::Value(Cmd, TEXT("start="), StartStr, false))
	{
		// -start=north_m,east_m,alt_m,heading_deg[,speed_kt]
		TArray<FString> P;
		StartStr.ParseIntoArray(P, TEXT(","));
		if (P.Num() >= 4)
		{
			const float Kt = P.Num() > 4 ? FCString::Atof(*P[4]) : 100.f;
			Model.ResetAirborne(FVector(FCString::Atof(*P[0]), FCString::Atof(*P[1]), -FCString::Atof(*P[2])), FCString::Atof(*P[3]), Kt * 0.5144f);
			Model.Controls.Throttle = 0.62f;
			Model.Controls.Trim = 0.1f;
			SyncTransform();
		}
	}
	else if (FParse::Param(Cmd, TEXT("airborne")) || bAutopilot)
	{
		ResetAirborne();
	}
	else
	{
		ResetToRunway();
	}
	AircraftSound->Start();
	{
		FString Rec;
		if (FParse::Value(FCommandLine::Get(), TEXT("-recordaudio="), Rec, false))
		{
			FString Sec = Rec, Name = TEXT("flight");
			Rec.Split(TEXT(","), &Sec, &Name);
			if (Sec.IsEmpty()) Sec = Rec;
			RecordAudioSeconds = FMath::Max(1.f, FCString::Atof(*Sec));
			RecordAudioName = Name.IsEmpty() ? TEXT("flight") : Name;
		}
	}
	FActorSpawnParameters Sp;
	Sp.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Soundscape = GetWorld()->SpawnActor<AFlightSoundscape>(FVector::ZeroVector, FRotator::ZeroRotator, Sp);
	GetWorld()->SpawnActor<AFlightDayNight>(FVector::ZeroVector, FRotator::ZeroRotator, Sp);
	GetWorld()->SpawnActor<AFlightEggs>(FVector::ZeroVector, FRotator::ZeroRotator, Sp);
	Grass = GetWorld()->SpawnActor<AFieldGrass>(FVector::ZeroVector, FRotator::ZeroRotator, Sp);
	Flora = GetWorld()->SpawnActor<AFieldFlora>(FVector::ZeroVector, FRotator::ZeroRotator, Sp);
	if (Flora && Grass) Flora->SetShown(Grass->IsNew());
	GetWorld()->SpawnActor<AFlightLife>(FVector::ZeroVector, FRotator::ZeroRotator, Sp);
	PrevFlapNotch = FlapNotch;
	PrevTrim = Model.Controls.Trim;
	{
		const TCHAR* Cl = FCommandLine::Get();
		bStartScreen = !Bench && !bDemo && !bTour && !bMenuShots && ShotIndex < 0 && !FParse::Param(Cl, TEXT("nomenu"))
			&& !FParse::Param(Cl, TEXT("airborne")) && !FString(Cl).Contains(TEXT("-start=")) && !bAutopilot;
		if (!bDemo && !bTour && !bMenuShots && !bJeepCheck && !bCarCheck && !bLandCheck && !Bench && ShotIndex < 0 && !FParse::Param(Cl, TEXT("nonet"))) Net = MakeUnique<FFlightNet>(*this);
		FParse::Value(Cl, TEXT("netcheck="), NetCheck, false);
	}
	if (Bench) Bench->Started = FFlightBench::ProcessAge();
	Motion = FMotionRecorder::Create();
	Bot = FPlayBot::Create();
	if (Motion && Motion->Pictures() && !Motion->ShowHud()) bHudVisible = false;
}

bool ACessnaPawn::ParseShot(const FString& L, FShot& S)
{
	TArray<FString> P;
	L.ParseIntoArray(P, TEXT(","));
	if (P.Num() < 7) return false;
	S.Name = P[0].TrimStartAndEnd();
	// name, cam north m, cam east m, cam alt m, yaw, pitch, fov [, plane north, plane east, plane alt, heading, bank, plane pitch, eye height cm]
	S.CamUe = FVector(FCString::Atof(*P[1]), FCString::Atof(*P[2]), FCString::Atof(*P[3])) * 100.f;
	S.CamRot = FRotator(FCString::Atof(*P[5]), FCString::Atof(*P[4]), 0.f);
	S.Fov = FCString::Atof(*P[6]);
	if (P.Num() >= 11)
	{
		S.bPlane = true;
		S.PlaneNed = FVector(FCString::Atof(*P[7]), FCString::Atof(*P[8]), -FCString::Atof(*P[9]));
		S.PlaneHeading = FCString::Atof(*P[10]);
		S.PlaneBank = P.Num() >= 12 ? FCString::Atof(*P[11]) : 0.f;
		S.PlanePitch = P.Num() >= 13 ? FCString::Atof(*P[12]) : 0.f;
		S.EyeHeight = P.Num() >= 14 ? FCString::Atof(*P[13]) : 0.f;
	}
	return true;
}

void ACessnaPawn::FindRunwayStart()
{
	RunwayStartUe = GetActorLocation();
	RunwayHeadingDeg = GetActorRotation().Yaw;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (It->ActorHasTag(TEXT("RunwayStart")))
		{
			RunwayStartUe = It->GetActorLocation();
			RunwayHeadingDeg = It->GetActorRotation().Yaw;
			break;
		}
	}
	if (TowerLocation.IsZero())
	{
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (It->ActorHasTag(TEXT("TowerCamera")))
			{
				TowerLocation = It->GetActorLocation();
				break;
			}
		}
		if (TowerLocation.IsZero())
		{
			TowerLocation = RunwayStartUe + FRotator(0, RunwayHeadingDeg, 0).RotateVector(FVector(30000, -9000, 2500));
		}
	}
}

FGroundSample ACessnaPawn::QueryJeepGround(const FVector& WorldNed) const
{
	// From just above the point, so that a roof or a bridge over the jeep is not its ground; the sea bed counts, not the water.
	FGroundSample S;
	const FVector P = NedToUe(WorldNed);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(JeepGround), true, this);
	for (const TWeakObjectPtr<AActor>& O : Oceans) if (O.IsValid()) Params.AddIgnoredActor(O.Get());
	const FCollisionObjectQueryParams Types = FFlightObstacles::Solid();
	const FVector End(P.X, P.Y, FMath::Min(P.Z, SeaLevel) - 100000.f);
	FHitResult Hit;
	if (!FFlightObstacles::TraceGround(GetWorld(), Hit, FVector(P.X, P.Y, P.Z + 80.f), End, Params)
		&& !GetWorld()->LineTraceSingleByObjectType(Hit, FVector(P.X, P.Y, P.Z + 60000.f), End, Types, Params))
	{
		S.GroundDown = 1e5f;
		S.bWater = true;
		return S;
	}
	const UPrimitiveComponent* C = Hit.GetComponent();
	S.bLoose = C && C->ComponentHasTag(TEXT("JeepCourse"));
	S.bRunway = (C && C->ComponentHasTag(TEXT("Runway"))) || (Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("Runway")));
	S.bSolid = !S.bRunway && !(C && C->GetClass()->GetName().Contains(TEXT("Landscape")));
	S.Normal = FVector(Hit.ImpactNormal.X, Hit.ImpactNormal.Y, -Hit.ImpactNormal.Z);
	float GroundZ = float(Hit.ImpactPoint.Z);
	S.bWater = GroundZ < SeaLevel;
	if (!S.bRunway && !S.bSolid)
	{
		// the same bumps in the grass as for the aircraft
		const float Xm = P.X * 0.01f, Ym = P.Y * 0.01f;
		GroundZ += 3.f * (FMath::Sin(Xm * 0.73f) * FMath::Sin(Ym * 0.91f) + 0.5f * FMath::Sin(Xm * 2.3f + Ym * 1.7f));
	}
	S.GroundDown = -GroundZ * 0.01f;
	return S;
}

void ACessnaPawn::DriveJeep(float Dt)
{
	float Gas = 0.f, Brake = 0.f;
	Shifter.Update(Dt, float(Model.VelBody.X), Input.Throttle, FMath::Max3(Input.Brake, Input.BrakeLeft, Input.BrakeRight),
		Input.IsHeld("pitch_down"), Input.IsHeld("pitch_up"), Input.WasPressed("elevator_down"), Input.WasPressed("elevator_up"), Gas, Brake);
	Model.bReverse = Shifter.bReverse;
	Model.Controls.Aileron = Input.Roll;
	Model.Controls.Throttle = Gas;
	Model.Controls.Brake = Brake;
	Model.Controls.Elevator = Model.Controls.Rudder = 0.f;
}

void ACessnaPawn::UpdateJeepAutopilot(float Dt)
{
	// for test runs (-aircraft=jeep -autopilot): round the course at about 40 km/h
	float U, V, S, D, Tu, Tv, Du, Dv, N, E, Roll, Pitch, Heading;
	FJeepCourseShape::FromWorld(float(Model.PosNed.X), float(Model.PosNed.Y), U, V);
	FJeepCourseShape::Along(U, V, S, D);
	FJeepCourseShape::Centre(S + 9.f, Tu, Tv, Du, Dv);
	FJeepCourseShape::ToWorld(Tu, Tv, N, E);
	Model.GetEulerDeg(Roll, Pitch, Heading);
	const float Err = WrapDeg(FMath::RadiansToDegrees(FMath::Atan2(E - float(Model.PosNed.Y), N - float(Model.PosNed.X))) - Heading);
	const float Miss = 11.f - float(Model.VelBody.X);
	Model.bReverse = false;
	Model.Controls.Aileron = FMath::Clamp(Err / 22.f, -1.f, 1.f);
	Model.Controls.Throttle = FMath::Clamp(Miss * 0.25f, 0.f, 1.f);
	Model.Controls.Brake = FMath::Clamp(-Miss * 0.15f, 0.f, 0.6f);
	ApTime += Dt;
	if (FMath::FloorToInt32(ApTime) != FMath::FloorToInt32(ApTime - Dt))
	{
		UE_LOG(LogTemp, Display, TEXT("Jeep: t=%.0f s=%.0f off=%.1f m %.0f km/h roll %.0f pitch %.0f up %.2f m, bumps %d jumps %d rescues %d, seat %.2f / %.2f"), ApTime, S, D, Model.SpeedKmh(), Roll, Pitch,
			AltitudeAglM, Model.ImpactCount, Model.TouchdownCount, Model.RescueCount, Telemetry ? Telemetry->LastLateral : 0.f, Telemetry ? Telemetry->LastLongitudinal : 0.f);
	}
}

FGroundSample ACessnaPawn::QueryGround(const FVector& WorldNed) const
{
	if (Model.IsJeep()) return QueryJeepGround(WorldNed);
	if (Model.IsWalker() || Model.IsRcCar()) return QueryWalkGround(WorldNed);
	FGroundSample S;
	const FVector P = NedToUe(WorldNed);
	const bool bToy = Model.IsToy();
	const FVector Start(P.X, P.Y, P.Z + (bToy ? 40.f : 300.f));   // the model plane also flies under roofs and branches
	const FVector End(P.X, P.Y, FMath::Min(P.Z, SeaLevel) - 100000.f);
	FHitResult Hit;
	// the real triangles, so that the simple hull of an arch or a hangar is not ground in mid-air
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CessnaGround), true, this);
	const bool bHit = bToy ? GetWorld()->LineTraceSingleByObjectType(Hit, Start, End, FFlightObstacles::Solid(), Params) : FFlightObstacles::TraceGround(GetWorld(), Hit, Start, End, Params);
	if (bToy && !(bHit && Hit.ImpactPoint.Z >= SeaLevel))
	{
		// nothing below: over the sea, or it slipped under the terrain, then the terrain above is its ground
		TArray<FHitResult> Above;
		GetWorld()->LineTraceMultiByObjectType(Above, FVector(P.X, P.Y, P.Z + 60000.f), Start, FFlightObstacles::Solid(), Params);
		for (const FHitResult& H : Above)
		{
			const UPrimitiveComponent* C = H.GetComponent();
			if (!C || !C->GetClass()->GetName().Contains(TEXT("Landscape")) || H.ImpactPoint.Z < SeaLevel) continue;
			S.GroundDown = -float(H.ImpactPoint.Z) * 0.01f;
			return S;
		}
	}
	float LakeZ = -1e7f;
	if (bToy)
	{
		for (const FWalkLake& L : Lakes)
		{
			const double X = (P.X - L.Centre.X) / L.Size.X, Y = (P.Y - L.Centre.Y) / L.Size.Y;
			if (X * X + Y * Y < 1.0 && P.Z < L.Centre.Z + 500.0) LakeZ = FMath::Max(LakeZ, float(L.Centre.Z));
		}
	}
	float GroundZ = (bHit && !(Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("Ocean")))) ? Hit.ImpactPoint.Z : -1e7f;
	if (GroundZ < SeaLevel)
	{
		GroundZ = SeaLevel;
		S.bWater = true;
	}
	else if (GroundZ < LakeZ)
	{
		GroundZ = LakeZ;      // the model plane floats on the crater lake too
		S.bWater = true;
	}
	else if (bHit)
	{
		const UPrimitiveComponent* C = Hit.GetComponent();
		S.bRunway = (C && C->ComponentHasTag(TEXT("Runway"))) || (Hit.GetActor() && Hit.GetActor()->ActorHasTag(TEXT("Runway")));
		S.bSolid = !S.bRunway && !(C && C->GetClass()->GetName().Contains(TEXT("Landscape")));
		S.Normal = FVector(Hit.ImpactNormal.X, Hit.ImpactNormal.Y, -Hit.ImpactNormal.Z);
		if (!S.bRunway && !bToy)
		{
			// grass / sand is uneven: a few cm of bumps you feel through the gear and the seat
			const float Xm = P.X * 0.01f, Ym = P.Y * 0.01f;
			GroundZ += 3.f * (FMath::Sin(Xm * 0.73f) * FMath::Sin(Ym * 0.91f) + 0.5f * FMath::Sin(Xm * 2.3f + Ym * 1.7f));
		}
	}
	S.GroundDown = -GroundZ * 0.01f;
	return S;
}

FVector ACessnaPawn::PilotEye() const { return Model.IsJeep() ? UJeepRig::Eye + FVector(0, 0, JeepEyeLift) : Model.IsToy() ? UToyRig::Eye : Model.IsRcCar() ? URcCarRig::Eye : Model.IsHeli() ? UHeliRig::Eye + FVector(0, 0, JetEyeLift) : Model.bJet ? UEurofighterRig::Eye + FVector(0, 0, JetEyeLift) : EyePoint; }

bool ACessnaPawn::InCockpitView() const
{
	return Shots.IsValidIndex(ShotIndex) ? Shots[ShotIndex].Name.Contains(TEXT("cockpit")) : CameraMode == EFlightCamera::Cockpit;
}

void ACessnaPawn::SetCraft(ECraft NewCraft, bool bSave)
{
	const bool bJet = NewCraft == ECraft::Jet, bToy = NewCraft == ECraft::Toy, bJeep = NewCraft == ECraft::Jeep;
	ForgetParked();
	bToyFromFoot = false;
	if (Model.IsWalker()) CameraMode = CameraBeforeWalk;
	DamageRig->Repair();   // before hiding: pieces lying around belong to the Cessna
	Toy->Repair();
	Model.SetCraft(NewCraft);
	Airframe->SetHiddenInGame(NewCraft != ECraft::Cessna, true);        // the Cessna and everything attached to it
	Eurofighter->SetShown(bJet);
	Toy->SetShown(bToy);
	Jeep->SetShown(bJeep);
	RcCar->SetShown(NewCraft == ECraft::RcCar);
	Apache->SetShown(NewCraft == ECraft::Heli);
	if (Model.IsWalker()) { CameraBeforeWalk = CameraMode; CameraMode = EFlightCamera::Cockpit; }
	ApplyCraftModes();
	if (Model.IsModel() && CameraMode == EFlightCamera::Tower) CameraMode = EFlightCamera::Chase;
	if (!bSave) return;
	const FString Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini"));
	FConfigFile Cfg;
	Cfg.Read(Path);
	Cfg.SetString(TEXT("aircraft"), TEXT("type"), CraftInfo(NewCraft).Key);
	Cfg.SetBool(TEXT("aircraft"), TEXT("asked"), true);
	Cfg.Dirty = true;
	Cfg.Write(Path);
}

void ACessnaPawn::ApplyCraftModes()
{
	const bool bJet = Model.bJet, bToy = Model.IsToy(), bJeep = Model.IsJeep(), bHeli = Model.IsHeli();
	Input.bDriving = Model.IsDriven() || Model.IsWalker();
	Input.bHover = bHeli;
	Input.bSpringElevator = bJet || bToy || bHeli;
	Input.StickyElevator = 0.f;
	OrbitDist = bJeep ? 900.f : bToy ? 110.f : Model.IsRcCar() ? 150.f : bJet ? 2600.f : bHeli ? 2200.f : 1600.f;
	CamPull = 1.f;
	bChaseInit = false;
	if (Telemetry)
	{
		Telemetry->Jet = bJet || bToy || bHeli ? &Model : nullptr;   // they turn fast: same cues, without jumps
		Telemetry->bJeep = Model.IsDriven();
		Telemetry->bToy = bToy;
	}
}

void ACessnaPawn::LoadEyeHeight()
{
	FConfigFile Cfg;
	Cfg.Read(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini")));
	float H = 0.f;
	if (Cfg.GetFloat(TEXT("view"), TEXT("eye_height"), H)) EyePoint.Z = FMath::Clamp(H, EyeHeightMin, EyeHeightMax);
	if (Cfg.GetFloat(TEXT("view"), TEXT("jeep_eye_lift"), H)) JeepEyeLift = FMath::Clamp(H, -JeepEyeLiftMax, JeepEyeLiftMax);
	if (Cfg.GetFloat(TEXT("view"), TEXT("jet_eye_lift"), H)) JetEyeLift = FMath::Clamp(H, -JetEyeLiftMax, JetEyeLiftMax);
}

void ACessnaPawn::SaveEyeHeight() const
{
	// only these values, the rest of settings.ini stays as it is
	const FString Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.ini"));
	FConfigFile Cfg;
	Cfg.Read(Path);
	Cfg.SetFloat(TEXT("view"), TEXT("eye_height"), float(EyePoint.Z));
	Cfg.SetFloat(TEXT("view"), TEXT("jet_eye_lift"), JetEyeLift);
	Cfg.SetFloat(TEXT("view"), TEXT("jeep_eye_lift"), JeepEyeLift);
	Cfg.Dirty = true;
	Cfg.Write(Path);
}

void ACessnaPawn::ResetToRunway()
{
	LookYaw = LookPitch = 0.f;   // a nudged mouse must not leave the view in the sky
	Shifter.Reset();
	if (Model.IsWalker()) ResetWalk();
	else if (Model.IsJeep())
	{
		AJeepCourse::NeedGround(GetWorld());
		FVector Ned = UeToNed(AJeepCourse::StartUe(20000.f));   // at its course, on the ground below
		Ned = FreeStart(Ned, AJeepCourse::StartHeadingDeg, 8.f, 0.f);
		Ned.Z = QueryGround(Ned).GroundDown;
		Model.ResetOnRunway(Ned, AJeepCourse::StartHeadingDeg);
	}
	else if (ToyFromFoot()) { if (Model.IsRcCar()) PutCar(); else ThrowToy(); return; }
	else if (Model.IsRcCar())
	{
		FindLakes();
		FVector Ned;
		float Heading;
		FindVillageStart(Ned, Heading);
		Model.ResetOnRunway(Ned, Heading);
	}
	else if (Model.IsToy())
	{
		FindLakes();
		FindToyStart();
		FVector Ned = FreeStart(ToyStart, ToyStartHeading, 0.f, 1.f);
		if (Ned != ToyStart) Ned.Z = QueryGround(Ned - FVector(0, 0, 0.3)).GroundDown;
		Model.ResetOnRunway(Ned, ToyStartHeading);
	}
	else
	{
		FVector Ned = FreeStart(UeToNed(RunwayStartUe), RunwayHeadingDeg, 35.f, 0.f);
		const FGroundSample G = QueryGround(Ned);
		Ned.Z = G.GroundDown;
		Model.ResetOnRunway(Ned, RunwayHeadingDeg);
	}
	if (!Parked) DamageRig->Repair();
	Toy->Repair();
	Model.Controls = FFlightControls();
	Input.ResetForRespawn();
	FlapNotch = 0;
	CrashTimer = 0.f;
	WreckVel = FVector::ZeroVector;
	bChaseInit = false;
	PrevVelWorld = FVector::ZeroVector;
	SyncTransform();
	bFreshStart = true;
	FreshStartNed = Model.PosNed;
}

void ACessnaPawn::ResetAirborne(float AltitudeM, float SpeedKt)
{
	if (Model.IsDriven() || Model.IsWalker()) { ResetToRunway(); return; }
	LookYaw = LookPitch = 0.f;
	FVector Ned = UeToNed(RunwayStartUe);
	const FVector Back = FRotator(0, RunwayHeadingDeg, 0).RotateVector(FVector(-1, 0, 0));
	if (Model.bJet) { AltitudeM += 200.f; SpeedKt = FMath::Max(SpeedKt, 300.f); }
	Ned += FVector(Back.X, Back.Y, 0) * (Model.bJet ? 5000.f : 3000.f);
	if (Model.IsHeli()) { AltitudeM = FMath::Min(AltitudeM, 150.f); SpeedKt = FMath::Min(SpeedKt, 60.f); }
	Ned.Z = -AltitudeM;
	float StartHeading = RunwayHeadingDeg;
	if (Model.IsToy())
	{
		FindLakes();
		if (!bToyFromFoot) FindToyStart();
		Ned = (bToyFromFoot ? ToyFootNed : ToyStart) - FVector(0, 0, 32.f);      // just above the tree tops
		StartHeading = bToyFromFoot ? ToyFootHeading : ToyStartHeading;
	}
	Ned = FreeStart(Ned, StartHeading, 0.f, Model.IsToy() ? 2.f : 40.f);
	bFreshStart = false;
	Model.ResetAirborne(Ned, StartHeading, SpeedKt * 0.5144f);
	if (!Parked) DamageRig->Repair();
	Toy->Repair();
	Model.Controls = FFlightControls();
	Model.Controls.Throttle = 0.62f;      // level at 104 kt with this trim
	Model.Controls.Trim = 0.1f;
	if (Model.IsHeli()) { Model.Controls = FFlightControls(); Input.ResetForRespawn(); }      // holds height and speed by itself
	if (Model.bJet)
	{
		// keep flying until the player touches the throttle
		Model.Controls.Throttle = 0.4f;
		Input.ResetForRespawn();
		Input.SetKeyThrottle(0.4f);
	}
	if (Model.IsToy())
	{
		Model.Controls.Throttle = 0.55f;      // level flight
		Model.Controls.Trim = 0.f;
		Input.ResetForRespawn();
		Input.SetKeyThrottle(0.55f);
	}
	FlapNotch = 0;
	CrashTimer = 0.f;
	WreckVel = FVector::ZeroVector;
	bChaseInit = false;
	PrevVelWorld = Model.VelWorld();
	SyncTransform();
}

void ACessnaPawn::SetMenuOpen(bool bOpen)
{
	bMenuOpen = bOpen;
	PrepareMenuView();
	UpdateSound(0.f);   // fade the sound out / in (the pawn does not tick while paused)
	if (APlayerController* Pc = Cast<APlayerController>(GetController()))
	{
		Pc->SetShowMouseCursor(bOpen);
		if (bOpen)
		{
			FInputModeGameAndUI Mode;
			Mode.SetHideCursorDuringCapture(false);
			Pc->SetInputMode(Mode);
		}
		else
		{
			Pc->SetInputMode(FInputModeGameOnly());
			if (AFlightHUD* Hud = Cast<AFlightHUD>(Pc->GetHUD())) Hud->MenuClosed();
		}
	}
	UGameplayStatics::SetGamePaused(this, bOpen);
}

void ACessnaPawn::MenuKey()
{
	const APlayerController* Pc = Cast<APlayerController>(GetController());
	AFlightHUD* Hud = Pc ? Cast<AFlightHUD>(Pc->GetHUD()) : nullptr;
	if (bMenuOpen && Hud && Hud->MenuBack()) return;
	SetMenuOpen(!bMenuOpen);
}

void ACessnaPawn::ApplyActions(float Dt)
{
	if (Input.WasPressed("pause")) MenuKey();
	if (bMenuOpen) return;

	if (Model.IsJeep())
	{
		if (Input.WasPressed("flaps_up")) { Model.PutUpright(); SyncTransform(); }   // flaps_down is the horn
	}
	else if (Model.IsRcCar())
	{
		if (Input.WasPressed("flaps_up") || Input.WasPressed("flaps_down")) { Model.FlipOver(); SyncTransform(); }
	}
	else if (Model.bJet)
	{
		// the jet sets its flaperons itself: the flap keys work the landing gear
		if (Input.WasPressed("flaps_down") && !Model.bGearDown) { Model.bGearDown = true; ++SoundClicks; }
		if (Input.WasPressed("flaps_up") && !Model.bOnGround && Model.bGearDown) { Model.bGearDown = false; ++SoundClicks; }
	}
	else if (!Model.IsToy() && !Model.IsWalker() && !Model.IsHeli())
	{
		if (Input.WasPressed("flaps_down")) FlapNotch = FMath::Min(FlapNotch + 1, 3);
		if (Input.WasPressed("flaps_up")) FlapNotch = FMath::Max(FlapNotch - 1, 0);
	}
	if (Input.WasPressed("parking_brake") && !Model.IsRcCar()) Model.Controls.bParkingBrake = !Model.Controls.bParkingBrake;
	if (Input.WasPressed("toggle_hud")) bHudVisible = !bHudVisible;
	const UFootFight* Foot = UFootFight::Get(this);
	const bool bFights = Foot && Foot->IsOn();
	UCampaignDirector* Camp = UCampaignDirector::Get(this);
	if (Input.WasPressed("reset") && !bFights && !(Camp && Camp->TakesReset(*this))) ResetToRunway();      // on foot in the fight: reload
	if ((Input.WasPressed("use") && !(Camp && Camp->TakesUse(*this))) || bPressUse)
	{
		bPressUse = false;
		if (!Model.IsWalker()) GetOut();
		else if (CanGetIn()) GetIn();
		else if (!bFights) LaunchToy();
	}
	if (Input.WasPressed("use_car"))
	{
		if (Model.IsWalker()) { if (!bFights) LaunchCar(); }
		else if (Model.IsRcCar()) GetOut();
	}
	if (Input.WasPressed("camera_next") && !Model.IsWalker())
	{
		NextCamera();
		bChaseInit = false;
		LookYaw = LookPitch = 0.f;
	}
	// seat height in the cockpit: moves while held, saved on release
	const float Lift = (Input.IsHeld("view_up") ? 1.f : 0.f) - (Input.IsHeld("view_down") ? 1.f : 0.f);
	if (Lift != 0.f && CameraMode == EFlightCamera::Cockpit && !Model.IsModel() && !Model.IsWalker())
	{
		if (Model.IsJeep()) JeepEyeLift = FMath::Clamp(JeepEyeLift + Lift * 12.f * Dt, -JeepEyeLiftMax, JeepEyeLiftMax);
		else if (Model.bJet || Model.IsHeli()) JetEyeLift = FMath::Clamp(JetEyeLift + Lift * 12.f * Dt, -JetEyeLiftMax, JetEyeLiftMax);
		else EyePoint.Z = FMath::Clamp(float(EyePoint.Z) + Lift * 12.f * Dt, EyeHeightMin, EyeHeightMax);
		bEyeHeightChanged = true;
	}
	else if (bEyeHeightChanged)
	{
		bEyeHeightChanged = false;
		SaveEyeHeight();
	}
	if (!Model.IsDriven() && !Model.IsWalker() && !Model.bJet && !Model.IsHeli()) Model.Controls.Trim = FMath::Clamp(Model.Controls.Trim + Input.TrimRate * Dt * 0.25f, -1.f, 1.f);
}

namespace
{
	// Sightseeing route (north m, east m, altitude m): airport, Electra and Hammock Cay, Skull Cay with the galleon,
	// village, Turtle Cay, sea arch, lighthouse, climb along the east coast, over the crater lake, observatory,
	// Throne Cay, waterfall, back over the runway. Altitudes rise and fall gradually (C172 climbs ~3.5 m/s).
	struct FTourWp { float N, E, Alt; };
	const FTourWp TourRoute[] = {
		{ -1500.f, -3400.f, 160.f }, { -2550.f, -4250.f, 120.f }, { -4300.f, -1750.f, 140.f }, { -2400.f, -1050.f, 160.f },
		{ -4000.f, 1800.f, 180.f }, { 700.f, 4150.f, 220.f }, { 2650.f, 3400.f, 320.f }, { 3700.f, 1200.f, 620.f },
		{ 2300.f, 950.f, 860.f }, { 600.f, 900.f, 880.f }, { -900.f, 700.f, 760.f }, { 2150.f, -1860.f, 480.f },
		{ 3900.f, -2600.f, 260.f }, { 1500.f, -1200.f, 380.f }, { -350.f, -320.f, 330.f }, { -650.f, -2700.f, 180.f },
	};
}

void ACessnaPawn::UpdateAutopilot(float Dt)
{
	// Demo autopilot (-autopilot): circles the island at ~300 m for screenshots / videos.
	// With -tour it follows TourRoute instead.
	ApTime += Dt;
	float Roll, Pitch, Heading;
	Model.GetEulerDeg(Roll, Pitch, Heading);
	const FVector2D P(Model.PosNed.X, Model.PosNed.Y);
	const float R = 1900.f;
	const float Dist = P.Size();
	const FVector2D Radial = Dist > 1.f ? P / Dist : FVector2D(1, 0);
	const FVector2D Tangent(-Radial.Y, Radial.X); // counter-clockwise seen from above? (NED: turns left)
	const float Correction = FMath::Clamp((Dist - R) / R, -0.6f, 0.6f);
	FVector2D Want = (Tangent - Radial * Correction * 1.5f).GetSafeNormal();
	float WantAlt = 280.f;
	if (bTour)
	{
		const FTourWp& W = TourRoute[TourWp % UE_ARRAY_COUNT(TourRoute)];
		const FVector2D To(W.N - P.X, W.E - P.Y);
		// the jet turns with 1.8 km radius: it also goes on when it has flown past a point, instead of circling around it
		const bool bPassed = Model.bJet && To.Size() < 4000.f && FMath::Abs(WrapDeg(FMath::RadiansToDegrees(FMath::Atan2(To.Y, To.X)) - Heading)) > 80.f;
		if (bPassed || To.Size() < (Model.bJet ? 900.f : 350.f))
		{
			++TourWp;
			UE_LOG(LogTemp, Display, TEXT("Tour: waypoint %d reached at t=%.0f s, alt %.0f m"), TourWp, TourTime, -Model.PosNed.Z);
		}
		Want = To.GetSafeNormal();
		WantAlt = W.Alt;
	}
	if (Model.bJet) { UpdateJetAutopilot(Want, WantAlt, Heading, Roll); return; }
	if (Model.IsToy()) { UpdateToyAutopilot(Want, Heading); return; }
	if (Model.IsHeli()) { UpdateHeliAutopilot(Want, WantAlt, Heading); return; }
	const float WantHeading = FMath::RadiansToDegrees(FMath::Atan2(Want.Y, Want.X));
	const float HeadingErr = WrapDeg(WantHeading - Heading);
	const float WantBank = FMath::Clamp(HeadingErr * 1.2f, -28.f, 28.f);
	Model.Controls.Aileron = FMath::Clamp(0.04f * (WantBank - Roll) - 0.25f * Model.Omega.X, -1.f, 1.f);
	const float Alt = -Model.PosNed.Z;
	const float WantVs = FMath::Clamp((WantAlt - Alt) * 0.08f, -4.f, 4.f);
	const float VsErr = WantVs - VerticalSpeedMs;
	Model.Controls.Trim = FMath::Clamp(Model.Controls.Trim + VsErr * 0.02f * Dt, -1.f, 1.f);
	Model.Controls.Elevator = FMath::Clamp(0.06f * VsErr - 0.8f * Model.Omega.Y, -1.f, 1.f);
	Model.Controls.Throttle = bTour ? (WantAlt - Alt > 40.f ? 1.f : 0.62f) : 0.62f;   // full power on the climbs, 105 kt
	Model.Controls.Rudder = 0.f;
	Model.Controls.bWheelRudderAir = true;   // demo autopilot flies coordinated turns
}

void ACessnaPawn::UpdateJetAutopilot(const FVector2D& Want, float WantAlt, float Heading, float Roll)
{
	// 330 kt, steep turns, 250 m above the Cessna's route
	const float HeadingErr = WrapDeg(FMath::RadiansToDegrees(FMath::Atan2(Want.Y, Want.X)) - Heading);
	const float WantBank = FMath::Clamp(HeadingErr * 1.5f, -58.f, 58.f);
	Model.Controls.Aileron = FMath::Clamp(0.03f * (WantBank - Roll) - 0.12f * Model.Omega.X, -0.6f, 0.6f);
	const FVector V = Model.VelWorld();
	const float Gamma = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(-V.Z / FMath::Max(V.Size(), 1.0), -1.0, 1.0)));
	const float WantGamma = FMath::Clamp((WantAlt + 250.f + Model.PosNed.Z) * 0.05f, -8.f, 12.f);
	Model.Controls.Elevator = FMath::Clamp((WantGamma - Gamma) * 0.04f, -0.2f, 0.3f);
	Model.Controls.Throttle = FMath::Clamp(0.35f + (170.f - Model.IasMs) * 0.02f, 0.f, 0.78f);
	Model.Controls.Rudder = 0.f;
	Model.Controls.Brake = 0.f;
	Model.bGearDown = false;
}

void ACessnaPawn::UpdateToyAutopilot(const FVector2D& Want, float Heading)
{
	// along the same route, but low over the ground; what stands in the way is bumped into
	const float HeadingErr = WrapDeg(FMath::RadiansToDegrees(FMath::Atan2(Want.Y, Want.X)) - Heading);
	Model.Controls.Aileron = FMath::Clamp(HeadingErr / 40.f, -0.7f, 0.7f);
	// after a start in the air it comes down slowly (about 1 m/s), rising ground is followed at once
	Model.Controls.Elevator = FMath::Clamp((12.f - AltitudeAglM) * 0.08f, -0.12f, 0.4f);
	Model.Controls.Throttle = AltitudeAglM < 9.f ? 1.f : 0.65f;
	Model.Controls.Rudder = Model.Controls.Brake = Model.Controls.Trim = 0.f;
}

void ACessnaPawn::NextToy()
{
	// in the air where the last one still flew well; broken before it got going: from the start again
	FVector Place;
	float Heading;
	if (!Model.TakeLastGoodPlace(Place, Heading)) { ResetToRunway(); return; }
	Model.ResetAirborne(Place, Heading, 7.f);
	Toy->Repair();
	Model.Controls = FFlightControls();
	Model.Controls.Throttle = 0.55f;      // level flight
	Input.ResetForRespawn();
	Input.SetKeyThrottle(0.55f);
	bChaseInit = false;
	PrevVelWorld = Model.VelWorld();
	SyncTransform();
}

void ACessnaPawn::FindToyStart()
{
	if (bToyStartFound) return;
	const FVector Runway = UeToNed(RunwayStartUe);
	bToyStartFound = Obstacles.FindForestEdge(GetWorld(), Runway, [this](const FVector& Ned) { return QueryGround(Ned); }, ToyStart, ToyStartHeading);
	if (!bToyStartFound)
	{
		// no wood found (plants not placed yet): beside the runway start, asked again next time
		ToyStart = Runway;
		ToyStart.Z = QueryGround(Runway - FVector(0, 0, 1.0)).GroundDown;
		ToyStartHeading = RunwayHeadingDeg;
	}
	// no fallen sticks of the forest floor lying across it (its own litter comes from ToyRig)
	else ALandscapeProxy::AddExclusionBox(this, FBox::BuildAABB(NedToUe(ToyStart), FVector(110.0, 110.0, 200.0)));
	UE_LOG(LogTemp, Display, TEXT("Model plane start: %s m, heading %.0f, %s"), *ToyStart.ToCompactString(), ToyStartHeading, bToyStartFound ? TEXT("edge of a wood") : TEXT("runway"));
}

void ACessnaPawn::NextCamera()
{
	if (Model.IsWalker()) return;      // only through the own eyes
	CameraMode = EFlightCamera((uint8(CameraMode) + 1) % 4);
	if (Model.IsModel() && CameraMode == EFlightCamera::Tower) CameraMode = EFlightCamera::Cockpit;
}

void ACessnaPawn::UpdateDemo(float Dt)
{
	static double LastLog = 0;
	const double Now = FPlatformTime::Seconds();
	if (Now - LastLog > 2.0)
	{
		LastLog = Now;
		UE_LOG(LogTemp, Display, TEXT("Demo: t=%.1f wait=%.1f dt=%.3f shaders=%d alt=%.0f crashed=%d"), DemoTime, DemoWait, Dt,
			GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : -1, -Model.PosNed.Z, Model.bCrashed ? 1 : 0);
	}
	// Wait until the shaders are compiled and streaming has settled, so frames are representative.
	if (GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0)
	{
		DemoWait = 0.f;
		return;
	}
	DemoWait += Dt;
	if (DemoWait < 5.f) return;
	DemoTime += Dt;
	static const EFlightCamera Seq[] = { EFlightCamera::Chase, EFlightCamera::Orbit, EFlightCamera::Cockpit, EFlightCamera::Orbit, EFlightCamera::Tower, EFlightCamera::Chase };
	const float Slot = 8.f;
	const int32 Idx = int32(DemoTime / Slot) % UE_ARRAY_COUNT(Seq);
	if (CameraMode != Seq[Idx])
	{
		CameraMode = Seq[Idx];
		bChaseInit = false;
		OrbitYaw = Idx == 1 ? 150.f : 230.f;
		OrbitPitch = Idx == 1 ? -10.f : -25.f;
	}
	if (CameraMode == EFlightCamera::Orbit) OrbitYaw += 9.f * Dt;
	if (CameraMode == EFlightCamera::Cockpit) LookYaw = 20.f * FMath::Sin(DemoTime * 0.3f);
	const int32 ShotIdx = int32((DemoTime - 4.f) / Slot);
	if (DemoTime > 4.f && ShotIdx >= DemoShot && FMath::Fmod(DemoTime - 4.f, Slot) < 0.5f)
	{
		DemoShot = ShotIdx + 1;
		const FString File = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FString::Printf(TEXT("demo_%02d.png"), ShotIdx));
		FScreenshotRequest::RequestScreenshot(File, false, false);
		UE_LOG(LogTemp, Display, TEXT("Demo screenshot %s"), *File);
	}
	if (DemoTime > DemoDuration)
	{
		UE_LOG(LogTemp, Display, TEXT("Demo finished, quitting"));
		if (APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->ConsoleCommand(TEXT("quit"));
	}
}

void ACessnaPawn::StartTour()
{
	bTour = true;
	bAutopilot = true;
	TourDuration = 1.0e9f;
	TourTime = 0.f;
	ResetAirborne();
}

void ACessnaPawn::StopTour()
{
	bTour = false;
	bAutopilot = false;
}

void ACessnaPawn::UpdateTour(float Dt)
{
	TourTime += Dt;
	{
		// diagnostics for jerky outside views: per second the worst frame time, roll range and yaw rate range
		static float Acc = 0.f, MaxDt = 0.f, MinRoll = 999.f, MaxRoll = -999.f, MinR = 999.f, MaxR = -999.f;
		float Roll, Pitch, Heading;
		Model.GetEulerDeg(Roll, Pitch, Heading);
		Acc += Dt; MaxDt = FMath::Max(MaxDt, Dt);
		MinRoll = FMath::Min(MinRoll, Roll); MaxRoll = FMath::Max(MaxRoll, Roll);
		const float YawRate = FMath::RadiansToDegrees(Model.Omega.Z);
		MinR = FMath::Min(MinR, YawRate); MaxR = FMath::Max(MaxR, YawRate);
		if (Acc >= 1.f)
		{
			UE_LOG(LogTemp, Display, TEXT("TourDiag t=%.0f maxdt=%.0fms roll=%.1f..%.1f yawrate=%.1f..%.1f cam=%d alt=%.0f"), TourTime, MaxDt * 1000.f,
				MinRoll, MaxRoll, MinR, MaxR, int32(CameraMode), -Model.PosNed.Z);
			Acc = 0.f; MaxDt = 0.f; MinRoll = MinR = 999.f; MaxRoll = MaxR = -999.f;
		}
	}
	// camera: 90 s chase, 60 s cockpit, 45 s slowly circling orbit, repeated
	const float Cycle = FMath::Fmod(TourTime, 195.f);
	const EFlightCamera Want = Cycle < 90.f ? EFlightCamera::Chase : Cycle < 150.f ? EFlightCamera::Cockpit : EFlightCamera::Orbit;
	if (CameraMode != Want)
	{
		CameraMode = Want;
		bChaseInit = false;
		OrbitYaw = 200.f;
		OrbitPitch = -12.f;
	}
	if (CameraMode == EFlightCamera::Orbit) OrbitYaw += 6.f * Dt;
	if (CameraMode == EFlightCamera::Cockpit) LookYaw = 25.f * FMath::Sin(TourTime * 0.15f);
	if (TourTime > TourDuration)
	{
		UE_LOG(LogTemp, Display, TEXT("Tour finished after %.0f s, %d waypoints, quitting"), TourTime, TourWp);
		if (APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->ConsoleCommand(TEXT("quit"));
	}
}

void ACessnaPawn::UpdateGrass(APlayerController* Pc)
{
	if (!Grass) return;
#if !UE_BUILD_SHIPPING      // comparison while developing; in the shipped game -altesgras does the same
	if (Pc && Pc->WasInputKeyJustPressed(EKeys::N) && !Input.IsCapturing() && !bMenuOpen)
	{
		Grass->SetNew(!Grass->IsNew());
		if (Flora) Flora->SetShown(Grass->IsNew());
	}
#endif
	const FVector At = NedToUe(Model.PosNed);
	if (Model.IsRcCar())
	{
		// blades of 40 cm: they lie down around the car and up to the camera behind it
		const FVector Mid = CameraMode == EFlightCamera::Chase ? At - GetActorForwardVector().GetSafeNormal2D() * 45.0 : At;
		Grass->SetPusher(Mid, 170.f, 0.f);
		if (Flora) Flora->SetPusher(Mid, 170.f, 0.f);
		return;
	}
	const float Radius = Model.IsJeep() ? 170.f : Model.IsToy() ? 16.f : Model.IsWalker() ? 45.f : 140.f;
	// blades of 40 cm would bury the parked model plane: a clearing stays where it last stood, until it is 15 m away
	if (Model.IsToy() && Model.bOnGround && Model.AirspeedMs < 0.3f) ToyStood = At;
	const bool bMown = Model.IsToy() && FVector::DistSquared(At, ToyStood) < FMath::Square(1500.f);
	Grass->SetPusher(bMown ? ToyStood : At, bMown ? 250.f : Radius, bMown ? 1.f : 0.f);
	if (Flora) Flora->SetPusher(bMown ? ToyStood : At, bMown ? 250.f : Radius, bMown ? 1.f : 0.f);
}

void ACessnaPawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (GetComponents().Num() != PartsWithoutDecals) KeepDecalsOff();      // another vehicle, wreckage or the person came along
	const float Dt = FMath::Min(DeltaSeconds, 0.1f);
	if (Motion) Motion->Tick(GetWorld(), MotionPlace());
	if (bDemo) UpdateDemo(Dt);
	if (bTour) UpdateTour(Dt);
	if (bStartScreen)
	{
		APlayerController* Pc0 = Cast<APlayerController>(GetController());
		if (AFlightHUD* Hud = Pc0 ? Cast<AFlightHUD>(Pc0->GetHUD()) : nullptr)
		{
			bStartScreen = false;
			SetMenuOpen(true);
			if (bAskCraft) Hud->ShowChoosePage();
			else Hud->ShowStartPage();
			Hud->ShowCurtain();
		}
	}
	if (bMenuShots) UpdateMenuShots(Dt);
	if (Bench) { if (!UpdateBench(Dt)) return; }
	else if (ShotIndex >= 0) { if (Motion && Motion->Pictures()) UpdateMotion(Dt); else UpdateShots(Dt); return; }

	APlayerController* Pc = Cast<APlayerController>(GetController());
	auto IsKeyDown = [Pc](const FKey& K) { return Pc && Pc->IsInputKeyDown(K); };
	if (Bot) Bot->Tick(*this, Dt);
	if (!Bench)
	{
		Input.Update(Dt, IsKeyDown);
		if (Pc && Pc->WasInputKeyJustPressed(EKeys::Escape) && !Input.IsCapturing())
		{
			MenuKey();
		}
		ApplyActions(Dt);
	}
	if (bToyCheck) UpdateToyCheck(Dt);
	if (bCarCheck) UpdateCarCheck(Dt);
	if (bJetCamCheck) UpdateJetCamCheck(Dt);
	NoticeLeft = FMath::Max(NoticeLeft - Dt, 0.f);
	UpdateGrass(Pc);

	if (!bMenuOpen)
	{
		if (Bench || Model.IsWalker()) {}      // UpdateBench above, DriveWalk below
		else if (Model.IsJeep())
		{
			if (bJeepCheck) UpdateJeepCheck(Dt); else if (bAutopilot) UpdateJeepAutopilot(Dt); else DriveJeep(Dt);
		}
		else if (Model.IsRcCar())
		{
			if (!bCarCheck) DriveJeep(Dt);
			Model.bHandbrake = Input.IsHeld("jump") || Input.IsHeld("parking_brake") || Model.Controls.bParkingBrake;
		}
		else if (UFortCombat* Fight = UFortCombat::Get(this); Fight && Fight->Fly(*this, Dt)) {}      // -fortpilot
		else if (bAutopilot)
		{
			UpdateAutopilot(Dt);
		}
		else if (Model.IsHeli()) DriveHeli();
		else
		{
			Model.Controls.Elevator = Input.Pitch;
			Model.Controls.Aileron = Input.Roll;
			Model.Controls.Rudder = Input.Yaw;
			Model.Controls.Throttle = Input.Throttle;
			Model.Controls.Brake = Input.Brake;
			Model.Controls.BrakeLeft = Input.BrakeLeft;
			Model.Controls.BrakeRight = Input.BrakeRight;
			Model.Controls.bWheelSteersGround = Input.bWheelSteersGround;
			Model.Controls.bWheelRudderAir = Input.bWheelRudderAir;
		}
		if (bLandCheck) UpdateLandCheck(Dt);      // after the player's hands, which are off
		Model.Controls.Flaps = FlapNotch / 3.f;
		Model.bObstaclesNear = false;
		if (Model.IsWalker()) DriveWalk(Dt);
		else if (Model.IsModel())
		{
			Obstacles.GatherSmall(GetWorld(), this, Model.PosNed, 1.5f + float(Model.VelBody.Size()) * Dt);
			Model.bObstaclesNear = Obstacles.AnySmallNear() || Parked.IsValid();
		}
		else
		{
			Obstacles.Gather(GetWorld(), this, Model.PosNed, (Model.bJet || Model.IsHeli() ? 11.f : 8.f) + float(Model.VelBody.Size()) * Dt);
			Model.bObstaclesNear = Obstacles.AnyNear();
		}
		const int32 WasDamaged = Model.Damage.Changes;
		Model.Step(Dt);
		if (Bench && !Model.IsDriven()) Bench->PlaceOnRoute(Model);
		if (!Model.bJet && Model.Damage.Changes != WasDamaged)
		{
			FString Lost;
			for (int32 i = 0; i < int32(EAirPart::Count); ++i) if (Model.Damage.Lost[i]) Lost += FString::Printf(TEXT(" %d"), i);
			UE_LOG(LogTemp, Verbose, TEXT("Damage: pos %s m, %.1f m/s, impacts %d (%.1f m/s), lost parts:%s"), *Model.PosNed.ToCompactString(), Model.VelBody.Size(), Model.ImpactCount, Model.LastImpactSpeed, *Lost);
		}

		const FVector V = Model.VelWorld();
		VerticalSpeedMs = -V.Z;
		const FGroundSample G = QueryGround(Model.PosNed);
		AltitudeAglM = G.GroundDown - Model.PosNed.Z - StandHeight();

		// The Cessna never ends the flight by itself: it stays damaged until the player resets it. Only the unattended
		// demo and video runs start again.
		// A wrecked model plane is replaced by a whole one after a moment.
		const bool bWrecked = !Model.IsModel() && Model.Damage.EngineDead() && Model.VelBody.Size() < 1.f && (bDemo || (bTour && TourDuration < 1.0e8f));
		if (Model.IsToy() && Model.WreckTime > 2.5f) NextToy();
		else if (Model.bCrashed || bWrecked)
		{
			if (CrashTimer == 0.f) UE_LOG(LogTemp, Display, TEXT("Crash: %s at %s m, %.0f m/s"), *Model.CrashReason, *Model.PosNed.ToCompactString(), Model.VelBody.Size());
			CrashTimer += Dt;
			FallAsWreck(Dt);
			if (CrashTimer > 4.f)
			{
				if (bAutopilot) ResetAirborne(); else ResetToRunway();
			}
		}
		SyncTransform(false);
		AnimateParts(Dt);

		// Mouse look (cockpit) / orbit.
		if (Pc && !Bench)
		{
			float Mx = 0, My = 0;
			Pc->GetInputMouseDelta(Mx, My);
			if (Model.IsWalker())
			{
				if (UFootFight* Foot = UFootFight::Get(this)) Foot->Look(Mx, My);
				Model.Walk.HeadingDeg = FRotator::NormalizeAxis(Model.Walk.HeadingDeg + Mx * 2.f);
				LookPitch = Input.IsHeld("look") ? 0.f : FMath::Clamp(LookPitch - My * 2.f, -85.f, 85.f);      // mouse up = look up
			}
			else if (CameraMode == EFlightCamera::Cockpit)
			{
				LookYaw = FMath::Clamp(LookYaw + Mx * 0.15f * 10.f, -150.f, 150.f);
				LookPitch = FMath::Clamp(LookPitch + My * 0.15f * 10.f, -60.f, 60.f);
				if (Input.IsHeld("look")) { LookYaw = LookPitch = 0.f; }
			}
			else if (CameraMode == EFlightCamera::Orbit)
			{
				OrbitYaw += Mx * 1.5f;
				OrbitPitch = FMath::Clamp(OrbitPitch + My * 1.5f, -80.f, 60.f);
			}
		}
	}

	UpdateSound(Dt);
	if (RecordAudioSeconds > 0.f)
	{
		RecordAudioTime += DeltaSeconds;
		if (!bRecordingAudio && RecordAudioTime > 2.f)
		{
			UAudioMixerBlueprintLibrary::StartRecordingOutput(this, RecordAudioSeconds);
			bRecordingAudio = true;
			RecordAudioTime = 0.f;
		}
		else if (bRecordingAudio && RecordAudioTime > RecordAudioSeconds)
		{
			UAudioMixerBlueprintLibrary::StopRecordingOutput(this, EAudioRecordingExportType::WavFile, RecordAudioName, FString()); // no path: UE 5.9 only takes one relative to Saved/BouncedWavFiles
			RecordAudioSeconds = 0.f;
			UE_LOG(LogTemp, Display, TEXT("Audio recording written: %s"), *RecordAudioName);
			// the file is written in the background: quit only when it is done
			FTimerHandle QuitTimer;
			GetWorldTimerManager().SetTimer(QuitTimer, FTimerDelegate::CreateWeakLambda(this, [this]() { if (APlayerController* Pq = Cast<APlayerController>(GetController())) Pq->ConsoleCommand(TEXT("quit")); }), 3.f, false);
		}
	}

	if (Telemetry)
	{
		const bool bLive = !Model.bCrashed && !Model.IsWalker();      // on foot the seat stays level
		Telemetry->Tick(Dt, Model, bLive, bMenuOpen, GetActorLocation());
	}
	if (Net) { Net->Tick(DeltaSeconds); UpdateNetCheck(DeltaSeconds); }
}

void ACessnaPawn::HitByRocket(bool bDown)
{
	if (Model.bCrashed) return;
	// a shake that the player flies out of; the seat gets no more than from a hard landing (FSeatMotion, ImpactCount)
	const float Side = FMath::RandBool() ? 1.f : -1.f;
	Model.Omega += Model.bJet ? FVector(1.2f * Side, 0.15f, 0.05f * Side) : FVector(0.9f * Side, -0.15f, 0.2f * Side);
	Model.LastImpactSpeed = bDown ? 4.f : 3.f;
	++Model.ImpactCount;
	if (!bDown) return;
	WreckVel = Model.VelWorld();
	Model.bCrashed = true;
	Model.CrashReason = TEXT("Von einer Rakete getroffen");
}

void ACessnaPawn::FallAsWreck(float Dt)
{
	if (WreckVel.IsZero()) return;
	WreckVel.Z += 9.8 * Dt;
	WreckVel *= FMath::Exp(-0.15f * Dt);
	Model.PosNed += WreckVel * Dt;
	Model.Attitude = Model.Attitude * FQuat(FVector(1, 0, 0), 1.6f * Dt);
	Model.Attitude.Normalize();
	const FGroundSample G = QueryGround(Model.PosNed);
	if (Model.PosNed.Z < G.GroundDown - 0.5) return;
	Model.PosNed.Z = G.GroundDown - 0.5;
	WreckVel = FVector::ZeroVector;
}

void ACessnaPawn::EndPlay(const EEndPlayReason::Type Reason)
{
	Net.Reset();      // says goodbye
	Super::EndPlay(Reason);
}

void ACessnaPawn::UpdateSound(float Dt)
{
	if (!AircraftSound) return;
	FAircraftSoundParams S;
	S.Rpm = Model.EngineRpm;
	FJetSoundParams J;
	if (Model.bJet) { J.Spool = Model.Spool; J.Afterburner = Model.Afterburner; J.Airbrake = Model.AirbrakeActual; J.Gear = Model.GearActual; }
	S.Load = FMath::Clamp(Model.ThrottleActual, 0.f, 1.f);
	S.EngineDamage = Model.Damage.Of(EAirPart::Engine);
	S.bEngineDead = Model.Damage.EngineDead();
	S.IasMs = Model.IasMs;
	S.BetaDeg = Model.BetaDeg;
	S.AlphaDeg = Model.AlphaDeg;
	S.StallWarning = Model.StallWarning;
	S.bStalled = Model.bStalled;
	S.bOnGround = Model.bOnGround;
	S.bCrashed = Model.bCrashed;
	const FGroundSample G = QueryGround(Model.PosNed);
	S.bRunway = G.bRunway || (Model.IsRcCar() && G.bSolid);
	S.bWater = G.bWater;
	const FVector V = Model.VelWorld();
	S.GroundSpeedMs = FVector2D(V.X, V.Y).Size();
	S.Brake = FMath::Max(Model.Controls.Brake, Model.Controls.bParkingBrake ? 1.f : 0.f);
	S.FlapRate = Dt > 0.f ? (Model.FlapsActual - PrevFlapsActual) / Dt : 0.f;
	PrevFlapsActual = Model.FlapsActual;
	if (FlapNotch != PrevFlapNotch) { ++SoundClicks; PrevFlapNotch = FlapNotch; }
	if (FMath::Abs(Model.Controls.Trim - PrevTrim) >= 0.04f) { ++SoundClicks; PrevTrim = Model.Controls.Trim; }
	S.ClickCount = SoundClicks;
	S.TouchdownCount = Model.TouchdownCount;
	S.TouchdownSink = Model.LastTouchdownSink;
	S.ImpactCount = Model.ImpactCount;
	S.ImpactSpeed = Model.LastImpactSpeed;
	S.bCockpit = CameraMode == EFlightCamera::Cockpit && !Model.IsWalker();
	const bool bMuted = bMenuOpen && !bSoundPreview;
	S.Fade = bMuted ? 0.f : RemoteVolume;
	// exterior views: distance, side and Doppler from the camera
	if (APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0))
	{
		const FVector Rel = GetActorLocation() - Cam->GetCameraLocation();
		const float Dist = Rel.Size() * 0.01f;
		S.DistanceM = Dist;
		S.AspectCos = FVector::DotProduct(-Rel.GetSafeNormal(), GetActorForwardVector());
		S.Pan = FVector::DotProduct(Rel.GetSafeNormal(), Cam->GetCameraRotation().RotateVector(FVector(0, 1, 0)));
		float Vr = 0.f;
		if (PrevCamDist >= 0.f && PrevSoundCam == CameraMode && Dt > 0.f) Vr = FMath::Clamp((Dist - PrevCamDist) / Dt, -150.f, 150.f);
		S.Doppler = 343.f / (343.f + Vr);
		PrevCamDist = Dist;
	}
	PrevSoundCam = CameraMode;
	const FlightAudio::FVolumes& Vol = FlightAudio::FVolumes::Get();
	S.VolMaster = Vol.Master;
	S.VolEngine = Vol.Engine;
	S.VolEffects = Vol.Effects;
	if (Model.IsJeep() && Jeep->Sound)
	{
		FJeepSoundParams Js;
		Js.Slip = Model.SlipAmount;
		Js.bLoose = !G.bRunway || G.bLoose;
		Js.bWheelsDown = Model.WheelDown[0] || Model.WheelDown[1] || Model.WheelDown[2] || Model.WheelDown[3];
		Js.bHorn = bRemote ? bRemoteHorn : Input.IsHeld("flaps_down");
		Js.Water = FMath::Clamp(Model.WaterDepth / 0.5f, 0.f, 1.f);
		Jeep->Sound->SetParams(S, Js);
		S.Fade = 0.f;      // the aircraft are silent
	}
	if (!bRemote) UpdateWalkSound(S.Fade, Vol.Effects * Vol.Master);
	if (Model.IsWalker()) S.Fade = 0.f;
	S.Slip = Model.SlipAmount;
	if (Model.IsHeli()) S.StallWarning = Model.bTailLost ? 1.f : 0.f;      // the alarm in its cockpit
	AircraftSound->SetParams(S, Model.bJet ? &J : nullptr, Model.IsToy() ? ESmallSound::Plane : Model.IsRcCar() ? ESmallSound::Car : Model.IsHeli() ? ESmallSound::Heli : ESmallSound::None);
	if (Soundscape)
	{
		Soundscape->Masking = S.bCockpit ? (Model.IsJeep() ? 0.5f : Model.IsRcCar() ? 0.1f : Model.bJet || Model.IsHeli() ? 1.f : FMath::Clamp((Model.EngineRpm - 600.f) / 1200.f, 0.f, 1.f)) : 0.f;
		Soundscape->bPaused = bMuted;
	}
}

void ACessnaPawn::SyncTransform(bool bJump)
{
	const FVector F = Model.Attitude.RotateVector(FVector(1, 0, 0));
	const FVector R = Model.Attitude.RotateVector(FVector(0, 1, 0));
	if (bJump) ++NetJumps;
	const FRotator Rot = FRotationMatrix::MakeFromXY(FVector(F.X, F.Y, -F.Z), FVector(R.X, R.Y, -R.Z)).Rotator();
	// Teleport only for real jumps: since Unreal 5.9 a teleport also drops the motion vectors, and doing it every frame
	// left the flying aircraft jagged and smeared under TSR (Henry).
	SetActorLocationAndRotation(NedToUe(Model.PosNed), Rot, false, nullptr, bJump ? ETeleportType::TeleportPhysics : ETeleportType::None);
}

void ACessnaPawn::RotatePart(UStaticMeshComponent* C, const FVector& Axis, float Deg)
{
	if (!C || !C->GetStaticMesh()) return;
	const FQuat* Rest = RestRotations.Find(C->GetFName());
	const FQuat Q = FQuat(Axis.GetSafeNormal(), FMath::DegreesToRadians(Deg)) * (Rest ? *Rest : FQuat::Identity);
	C->SetRelativeRotation(Q);
}

/** The navigation display shows the way back to the airfield. */
void ACessnaPawn::UpdateGps(float Dt)
{
	const bool bShow = InCockpitView();
	const int32 Slot = InstrumentGlass->GetMaterialIndex(TEXT("M_Display"));
	for (UTextRenderComponent* T : GpsTexts)
	{
		if (T->GetVisibleFlag() != bShow) T->SetVisibility(bShow);
		if (Slot != INDEX_NONE && T->GetMaterial(0) != InstrumentGlass->GetMaterial(Slot)) T->SetMaterial(0, InstrumentGlass->GetMaterial(Slot));
	}
	GpsTimer -= Dt;
	if (!bShow || GpsTimer > 0.f || GpsTexts.Num() < 5) return;
	GpsTimer = 0.5f;
	const FVector To = RunwayStartUe - GetActorLocation(), V = Model.VelWorld();
	const float Dist = To.Size2D() / 100.f, Speed = V.Size2D();
	auto Course = [](double North, double East) { const int32 D = FMath::RoundToInt(FMath::RadiansToDegrees(FMath::Atan2(East, North))); return FString::Printf(TEXT("%03d"), D <= 0 ? D + 360 : D); };
	const int32 Eta = Speed > 5.f ? FMath::Min(FMath::RoundToInt(Dist / Speed), 5999) : -1;
	const FString Values[] = { Course(To.X, To.Y), FString::Printf(TEXT("%.1fnm"), Dist / 1852.f), Speed > 2.f ? Course(V.X, V.Y) : TEXT("---"),
		FString::Printf(TEXT("%dkt"), FMath::RoundToInt(Speed * 1.9438f)), Eta < 0 ? TEXT("-:--") : FString::Printf(TEXT("%d:%02d"), Eta / 60, Eta % 60) };
	for (int32 i = 0; i < 5; ++i) GpsTexts[i]->SetText(FText::FromString(Values[i]));
}

void ACessnaPawn::AnimateCockpit(float Dt)
{
	UpdateGps(Dt);
	if (CockpitFill)
	{
		static IConsoleVariable* GI = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DynamicGlobalIlluminationMethod"));
		const bool bNoLumen = GI && GI->GetInt() != 1;
		const bool bCockpitShot = Shots.IsValidIndex(ShotIndex) && Shots[ShotIndex].Name.Contains(TEXT("cockpit"));
		// with Lumen the panel was almost black as well (backlog 49): on in every cockpit view, weak at night
		const bool bInside = InCockpitView() || CameraMode == EFlightCamera::Cockpit || bCockpitShot;
		// seen from outside it is the daylight that falls on the pilot through all windows; only cabin and pilot get it, not the skin
		const APlayerCameraManager* Eye = UGameplayStatics::GetPlayerCameraManager(this, 0);
		const bool bOn = bInside || (Eye && FVector::DistSquared(Eye->GetCameraLocation(), GetActorLocation()) < FMath::Square(6000.f));
		if (CockpitFill->LightingChannels.bChannel0 != bInside)
		{
			CockpitFill->SetLightingChannels(bInside, true, false);
			CockpitFill->SetRelativeLocation(bInside ? FVector(CockpitPanelX - 45.f, 0.f, CockpitYokeZ + 25.f) : FVector(CockpitPanelX - 38.f, -34.f, CockpitYokeZ + 52.f));
		}
		static float LumenFill = 330.f;   // light that comes back from the sunlit sills and seats of the dark cabin
		static const bool bFillParam = FParse::Value(FCommandLine::Get(), TEXT("cockpitfill="), LumenFill);   // for tests
		(void)bFillParam;
		CockpitFill->SetIntensity((bNoLumen ? 60.f : LumenFill) * FMath::Lerp(1.f, 0.14f, AFlightDayNight::NightFactor));
		// at night it is the red-orange flood light under the glareshield
		CockpitFill->SetLightColor(FMath::Lerp(FLinearColor(1.f, 0.95f, 0.88f), FLinearColor(1.f, 0.42f, 0.16f), AFlightDayNight::NightFactor));
		if (CockpitFill->IsVisible() != bOn)
		{
			CockpitFill->SetVisibility(bOn);
			UE_LOG(LogTemp, Display, TEXT("CockpitFill %s"), bOn ? TEXT("on") : TEXT("off"));
		}
	}
	float Roll, Pitch, Heading;
	Model.GetEulerDeg(Roll, Pitch, Heading);
	ClockTime += Dt;
	const float Kt = Model.IasMs * 1.9438f;
	const float AltFt = -Model.PosNed.Z * 3.2808f;
	const float Fpm = VerticalSpeedMs * 196.85f;
	const float TurnRate = FMath::RadiansToDegrees(Model.Omega.Z) / 3.f;  // 1 = standard rate turn
	int32 Part = 0;
	auto Needle = [&](float Value, const FCockpitGauge& G)
	{
		const float T = FMath::Clamp((Value - G.Min) / FMath::Max(G.Max - G.Min, 1e-3f), 0.f, 1.f);
		return G.A0 + T * (G.A1 - G.A0);
	};
	const float Clock = FMath::Fmod(AFlightDayNight::Hour, 12.f);
	for (const FCockpitGauge& G : CockpitGauges)
	{
		const FString N = G.Name;
		if (!GaugeParts.IsValidIndex(Part)) break;
		UStaticMeshComponent* P = GaugeParts[Part++];
		float Deg = 0.f, Deg2 = 0.f;
		if (G.Kind == 1)
		{
			// Attitude: the horizon stays level while the aircraft banks around it, so it turns the other way. Nose up: the front of
			// the ball goes down and more sky shows (the picture on it is made for that, a free ball would show the opposite).
			P->SetRelativeRotation(FRotator(0.f, 0.f, -Roll).Quaternion() * FRotator(FMath::Clamp(Pitch, -60.f, 60.f), 0.f, 0.f).Quaternion());
			continue;
		}
		if (G.Kind == 2)
		{
			P->SetRelativeRotation(FRotator(0.f, 0.f, -Heading));   // heading card: the flown heading comes to the top
			continue;
		}
		if (N == TEXT("asi")) Deg = Needle(Kt, G);
		else if (N == TEXT("alt")) { Deg = FMath::Fmod(AltFt, 1000.f) / 1000.f * 360.f; Deg2 = FMath::Fmod(AltFt, 10000.f) / 10000.f * 360.f; }
		else if (N == TEXT("vsi")) Deg = Needle(Fpm, G);
		else if (N == TEXT("rpm")) Deg = Needle(Model.EngineRpm, G);
		else if (N == TEXT("tc")) Deg = Needle(TurnRate, G);
		else if (N == TEXT("flaps")) Deg = Needle(Model.FlapsActual * 30.f, G);
		else if (N == TEXT("fuel_l")) Deg = Needle(0.82f, G);
		else if (N == TEXT("fuel_r")) Deg = Needle(0.78f, G);
		else if (N == TEXT("oil_t")) Deg = Needle(0.25f + 0.4f * FMath::Clamp(ClockTime / 300.f, 0.f, 1.f), G);
		else if (N == TEXT("oil_p")) Deg = Needle(FMath::Clamp(Model.EngineRpm / 2400.f, 0.f, 1.f) * 0.7f, G);
		else if (N == TEXT("clock")) { Deg = FMath::Frac(Clock) * 360.f; Deg2 = Clock * 30.f; }
		// clockwise as seen by the pilot = positive roll about +X
		P->SetRelativeRotation(FRotator(0.f, 0.f, Deg));
		if (GaugeHands(G.Name) == 2 && GaugeParts.IsValidIndex(Part)) GaugeParts[Part++]->SetRelativeRotation(FRotator(0.f, 0.f, Deg2));
	}
	CompassCard->SetRelativeRotation(FRotator(0.f, -Heading, 0.f));   // stays with the earth
	Pilot->SetVisibility(!InCockpitView());
	// yokes: pull = towards the pilot, turn = rotate
	const float Pull = FMath::Clamp(Model.Controls.Elevator, -1.f, 1.f) * 7.f;
	for (UStaticMeshComponent* Yk : { YokeL.Get(), YokeR.Get() })
	{
		const FVector Base(CockpitPanelX, Yk == YokeL ? CockpitYokeY : CockpitYokeYRight, CockpitYokeZ);
		Yk->SetRelativeLocation(Base - FVector(Pull, 0.f, 0.f));
		Yk->SetRelativeRotation(FRotator(0.f, 0.f, Model.Controls.Aileron * 40.f));
	}
}

void ACessnaPawn::AnimateParts(float Dt)
{
	if (Model.IsWalker())
	{
		if (CockpitFill) CockpitFill->SetVisibility(false);
		return;
	}
	if (Model.IsJeep())
	{
		if (CockpitFill) CockpitFill->SetVisibility(false);
		Jeep->Animate(Dt, Model, InCockpitView(), AFlightDayNight::NightFactor);
		return;
	}
	if (Model.IsRcCar())
	{
		if (CockpitFill) CockpitFill->SetVisibility(false);
		RcCar->Animate(Dt, Model, AFlightDayNight::NightFactor);
		return;
	}
	if (Model.IsHeli())
	{
		if (CockpitFill) CockpitFill->SetVisibility(false);
		AnimateHeli(Dt);
		return;
	}
	if (Model.bJet)
	{
		if (CockpitFill) CockpitFill->SetVisibility(false);
		Eurofighter->Animate(Dt, Model, InCockpitView(), AFlightDayNight::NightFactor);
		return;
	}
	if (Model.IsToy())
	{
		if (CockpitFill) CockpitFill->SetVisibility(false);
		Toy->Animate(Dt, Model, CameraMode == EFlightCamera::Cockpit);
		const FVector W = Model.Attitude.RotateVector(Model.Omega);
		Toy->UpdateDamage(Dt, Model.Damage, NedToUe(Model.VelWorld()), FVector(-W.X, -W.Y, W.Z), [this](const FVector& Ned) { return QueryGround(Ned); });
		Toy->Surround(Dt, float(Model.VelBody.Size()), [this](const FVector& Ned) { return QueryGround(Ned); });
		return;
	}
	AnimateCockpit(Dt);
	const FFlightControls& C = Model.Controls;
	// +angle about +Y raises the trailing edge, +angle about +Z moves it to the left.
	RotatePart(AileronL, AileronAxis, -C.Aileron * 17.f);
	RotatePart(AileronR, AileronAxis, C.Aileron * 17.f);
	const float ElevatorDeg = FMath::Clamp(C.Elevator + C.Trim * 0.35f, -1.f, 1.f) * 25.f;
	RotatePart(Elevator, ElevatorAxis, ElevatorDeg);
	RotatePart(Rudder, RudderAxis, -C.Rudder * 16.f);
	RotatePart(FlapL, FlapAxis, -Model.FlapsActual * 30.f);
	RotatePart(FlapR, FlapAxis, -Model.FlapsActual * 30.f);
	{
		const FVector W = Model.Attitude.RotateVector(Model.Omega);
		// NED -> UE mirrors one axis, so a rotation vector changes its sign on the other two
		DamageRig->Update(Dt, Model.Damage, NedToUe(Model.VelWorld()), FVector(-W.X, -W.Y, W.Z), ElevatorDeg, [this](const FVector& Ned) { return QueryGround(Ned); });
	}
	UStaticMeshComponent* Prop = DamageRig->PropellerNow();
	PropAngle = FMath::Fmod(PropAngle + Model.EngineRpm / 60.f * 360.f * Dt, 360.f);
	const bool bFast = Model.EngineRpm > 1200.f;
	// Above ~1200 rpm a stroboscopic blade looks wrong: show the blurred disc instead.
	if (PropDisc->GetStaticMesh())
	{
		// the picture of the two blurred blades turns slowly, as the shutter of a camera makes it look; from the seat it is left out
		PropDisc->SetVisibility(bFast && !InCockpitView());
		PropDiscAngle = FMath::Fmod(PropDiscAngle + 75.f * Dt, 360.f);
		RotatePart(PropDisc, PropellerAxis, PropDiscAngle);
		Propeller->SetVisibility(!bFast && Prop == Propeller);
		if (Prop != Propeller) Prop->SetVisibility(!bFast);
	}
	RotatePart(Prop, PropellerAxis, PropAngle);
}

void ACessnaPawn::PlaceShot(const FShot& S)
{
	// "name@18.5": time of day for this shot
	FString Base, HourStr;
	if (S.Name.Split(TEXT("@"), &Base, &HourStr)) { AFlightDayNight::SetHour(FCString::Atof(*HourStr)); AFlightDayNight::SetSpeed(0.f); }
	else AFlightDayNight::SetHour(11.f);
	// -shotvars=;r.A=0;r.B=1+r.C=2: console variables per picture, set after the graphics preset and taken back with the next picture
	static const TArray<FString> Vars = []() { FString V; TArray<FString> A; if (FParse::Value(FCommandLine::Get(), TEXT("shotvars="), V, false)) V.ParseIntoArray(A, TEXT(";"), false); return A; }();
	static TArray<FString> Before;
	const TArray<FString> Back = MoveTemp(Before);
	TArray<FString> Now;
	if (Vars.IsValidIndex(ShotIndex)) Vars[ShotIndex].ParseIntoArray(Now, TEXT("+"));
	Before.Reset();
	for (const TArray<FString>* List : { &Back, &static_cast<const TArray<FString>&>(Now) })
	{
		for (const FString& One : *List)
		{
			FString N, V;
			IConsoleVariable* C = One.Split(TEXT("="), &N, &V) ? IConsoleManager::Get().FindConsoleVariable(*N) : nullptr;
			if (!C) continue;
			const FString Old = C->GetString();
			C->SetWithCurrentPriority(*V);
			if (List == &Now) Before.Add(N + TEXT("=") + Old);
			UE_LOG(LogTemp, Display, TEXT("Shot %s: %s=%s (was %s)"), *S.Name, *N, *C->GetString(), *Old);
		}
	}
	if (S.bPlane)
	{
		Model.ResetAirborne(S.PlaneNed, S.PlaneHeading, 50.f);
		if (!Model.IsDriven()) Model.Attitude = FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(S.PlaneHeading)) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(S.PlanePitch)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(S.PlaneBank));
		if (!Model.IsHeli()) Model.EngineRpm = 2400.f;
		if (Model.bJet)
		{
			// photo names set the scene: _ab = afterburner, _gear = landing gear down, _brake = airbrake
			Model.AlphaDeg = 4.f;
			Model.IasMs = 180.f;
			Model.VelBody = FVector(180.0, 0.0, 12.6);   // the head-up display shows where it goes
			Model.EngineRpm = 96.f;
			Model.Controls.Throttle = 0.9f;
			Model.Spool = 0.9f;
			Model.Afterburner = S.Name.Contains(TEXT("_ab")) ? 1.f : 0.f;
			Model.GearActual = S.Name.Contains(TEXT("_gear")) ? 1.f : 0.f;
			Model.AirbrakeActual = S.Name.Contains(TEXT("_brake")) ? 1.f : 0.f;
		}
		if (!Model.bJet && !Model.IsHeli() && !Model.IsDriven() && !Model.IsToy() && !Model.IsWalker())
		{
			// nothing flies in the pictures: the instruments get what fits the attitude, a steady climb at 74 kt or level flight at 97 kt
			const bool bClimb = S.PlanePitch > 4.f;
			Model.IasMs = bClimb ? 38.f : 50.f;
			VerticalSpeedMs = bClimb ? Model.IasMs * FMath::Sin(FMath::DegreesToRadians(FMath::Max(S.PlanePitch - 6.5f, 0.5f))) : Model.IasMs * FMath::Sin(FMath::DegreesToRadians(S.PlanePitch));
			Model.VelBody = FVector(Model.IasMs, 0.0, 0.0);
			Model.Omega.Z = 9.81 * FMath::Tan(FMath::DegreesToRadians(S.PlaneBank)) / Model.IasMs;
			GpsTimer = 0.f;
		}
		PlaceShotVehicle(S);
		SyncTransform(true);
		// the picture before must not shine through: the temporal filters start again
		if (APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0)) Cam->SetGameCameraCutThisFrame();
		SetActorHiddenInGame(false);
	}
	else
	{
		SetActorHiddenInGame(true);
	}
}

void ACessnaPawn::UpdateShots(float Dt)
{
	if (GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0)
	{
		ShotTimer = 0.f;
		return;
	}
	FShot& S = Shots[ShotIndex];
	if (ShotTimer == 0.f)
	{
		PlaceShot(S);
		// -shotcmds=<file>: lines "<picture> <console command>", run before that picture (tries settings one by one in a single start)
		static const TArray<FString> Cmds = []() { FString F; TArray<FString> L; if (FParse::Value(FCommandLine::Get(), TEXT("shotcmds="), F)) FFileHelper::LoadFileToStringArray(L, *F); return L; }();
		for (const FString& L : Cmds)
		{
			FString Name, Line;
			APlayerController* Pc = Cast<APlayerController>(GetController());
			if (Pc && L.Split(TEXT(" "), &Name, &Line) && Name == S.Name.Left(Name.Len()) && (S.Name.Len() == Name.Len() || S.Name[Name.Len()] == TEXT('@'))) Pc->ConsoleCommand(Line);
		}
	}
	ShotTimer += Dt;
	// -shotsettle=<s>: time before each picture; the first one gets 4 s more
	static const float SettleArg = []() { float V = 4.f; FParse::Value(FCommandLine::Get(), TEXT("shotsettle="), V); return FMath::Max(V, 0.5f); }();
	const float Settle = (ShotIndex == 0 ? SettleArg + 4.f : SettleArg) + ShotDriveTime(S);
	RunShotVehicle(S, Settle - ShotTimer);
	AnimateParts(Dt);
	// -profilegpu: one ProfileGPU dump per shot into the log, before the timing window so it does not distort it
	static const bool bProfileGpu = FParse::Param(FCommandLine::Get(), TEXT("profilegpu"));
	if (bProfileGpu && ShotTimer >= Settle - 2.5f && ShotTimer - Dt < Settle - 2.5f)
	{
		if (APlayerController* Pc = Cast<APlayerController>(GetController()))
		{
			UE_LOG(LogTemp, Display, TEXT("ShotProfile %s"), *S.Name);
			Pc->ConsoleCommand(TEXT("r.ProfileGPU.ShowUI 0"));
			Pc->ConsoleCommand(TEXT("ProfileGPU"));
		}
	}
	if (ShotTimer > Settle - 2.f && ShotTimer < Settle)
	{
		PerfFrame += FApp::GetDeltaTime() * 1000.0;          // real frame time: Dt is capped
		PerfWorst = FMath::Max(PerfWorst, FApp::GetDeltaTime() * 1000.0);
		PerfGame += FPlatformTime::ToMilliseconds(GGameThreadTime);
		PerfRender += FPlatformTime::ToMilliseconds(GRenderThreadTime);
		PerfGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		++PerfN;
	}
	if (ShotTimer >= Settle && ShotTimer - Dt < Settle)
	{
		FString ShotName = S.Name;
		ShotName.Split(TEXT("@"), &ShotName, nullptr);
		const FString File = FPaths::Combine(ShotDir, ShotName + TEXT(".png"));
		FScreenshotRequest::RequestScreenshot(File, false, false);
		UE_LOG(LogTemp, Display, TEXT("Shot %s"), *File);
		if (PerfN > 0)
		{
			UE_LOG(LogTemp, Display, TEXT("ShotPerf %s frame=%.1f ms game=%.1f ms render=%.1f ms gpu=%.1f ms (%d frames) screenpercentage=%.0f worst=%.1f ms"), *ShotName,
				PerfFrame / PerfN, PerfGame / PerfN, PerfRender / PerfN, PerfGpu / PerfN, PerfN,
				IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"))->GetFloat(), PerfWorst);
		}
		FString Groups;
		for (const TCHAR* G : { TEXT("sg.ShadowQuality"), TEXT("sg.GlobalIlluminationQuality"), TEXT("sg.ReflectionQuality"), TEXT("sg.PostProcessQuality"),
			TEXT("sg.EffectsQuality"), TEXT("sg.FoliageQuality"), TEXT("sg.AntiAliasingQuality"), TEXT("sg.ShadingQuality"), TEXT("sg.ViewDistanceQuality") })
		{
			const IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(G);
			Groups += FString::Printf(TEXT(" %s=%d"), G + 3, C ? C->GetInt() : -1);
		}
		UE_LOG(LogTemp, Display, TEXT("ShotGroups%s"), *Groups);
		PerfFrame = PerfGame = PerfRender = PerfGpu = PerfWorst = 0; PerfN = 0;
	}
	if (ShotTimer > Settle + 0.25f)
	{
		ShotTimer = 0.f;
		if (++ShotIndex >= Shots.Num())
		{
			ShotIndex = -1;
			if (APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->ConsoleCommand(TEXT("quit"));
			ShotIndex = Shots.Num() - 1;
		}
	}
}

void ACessnaPawn::CalcCamera(float DeltaTime, FMinimalViewInfo& Out)
{
	if (Shots.IsValidIndex(ShotIndex) && Shots[ShotIndex].Name.Contains(TEXT("cockpit")))
	{
		const FTransform Tc = GetActorTransform();
		FVector Eye = PilotEye();
		if (!Model.bJet && Shots[ShotIndex].EyeHeight > 0.f) Eye.Z = Shots[ShotIndex].EyeHeight;
		Out.Location = Tc.TransformPosition(Eye);
		Out.Rotation = (Tc.GetRotation() * Shots[ShotIndex].CamRot.Quaternion()).Rotator();
		Out.FOV = Shots[ShotIndex].Fov;
		if (Model.IsModel()) Out.PerspectiveNearClipPlane = 1.f;
		return;
	}
	if (ShotCamera(Out) || NetCheckCamera(Out)) return;
	if (bMenuOpen) { MenuCamera(Out); return; }
	if (Shots.IsValidIndex(ShotIndex))
	{
		Out.Location = Shots[ShotIndex].CamUe;
		// "_tempo" in the name: rushes along the view at 160 m/s and is at the place when the picture is taken
		if (Shots[ShotIndex].Name.Contains(TEXT("_tempo")))
		{
			const float Settle = ShotIndex == 0 ? 8.f : 4.f;
			Out.Location += FRotator(0.f, Shots[ShotIndex].CamRot.Yaw, 0.f).Vector() * 16000.f * FMath::Min(ShotTimer - Settle, 0.f);
		}
		Out.Rotation = Shots[ShotIndex].CamRot;
		// "_pan120": looks round at 120 degrees/s and is at the direction when the picture is taken (does anything appear late?)
		if (Shots[ShotIndex].Name.Contains(TEXT("_pan120"))) Out.Rotation.Yaw += 120.f * FMath::Min(ShotTimer - (ShotIndex == 0 ? 8.f : 4.f), 0.f);
		Out.FOV = Shots[ShotIndex].Fov;
		return;
	}
	const FTransform T = GetActorTransform();
	const FVector Loc = T.GetLocation();
	Out.FOV = 70.f;
	switch (CameraMode)
	{
	case EFlightCamera::Cockpit:
	{
		if (Model.IsWalker())
		{
			// the heading straight from the mouse, not one frame behind it
			WalkEye(Out.Location, Out.Rotation);
			Out.FOV = CockpitFov;
			if (const UFootFight* Foot = UFootFight::Get(this))
			{
				Out.FOV = Foot->Fov(CockpitFov);
				Out.Rotation += Foot->Shake();
				if (Foot->IsDown()) Out.Location.Z -= 125.0 * FMath::SmoothStep(0.f, 0.6f, Foot->DownFor);      // lies down
			}
			Out.PerspectiveNearClipPlane = 5.f;
			break;
		}
		Out.Location = T.TransformPosition(PilotEye());
		const FQuat Look = FRotator(-LookPitch - (Model.IsToy() ? 7.f : Model.IsRcCar() ? 3.f : Model.bJet ? 9.f : Model.IsHeli() ? 11.f : CockpitTilt), LookYaw, 0).Quaternion();   // jet: displays in sight
		Out.Rotation = (T.GetRotation() * Look).Rotator();
		Out.FOV = CockpitFov;
		if (Model.IsModel()) { Out.FOV = 90.f; Out.PerspectiveNearClipPlane = 1.f; }
		break;
	}
	case EFlightCamera::Chase:
	{
		const FVector Fwd = T.GetRotation().GetForwardVector();
		const FVector Flat = FVector(Fwd.X, Fwd.Y, 0).GetSafeNormal();
		// the camera's offset from the aircraft is smoothed, not its world position: a world-space lag grew with the
		// speed (14 m at 55 m/s) and one long frame snapped it shut, so the aircraft jumped closer and then drifted
		// back (Henry, tour video). ChaseLoc now holds the smoothed offset.
		const bool bJeep = Model.IsJeep();
		const FVector WantOff = bJeep ? -Flat * 680.f + FVector(0, 0, 270.f) : -Flat * 1300.f + FVector(0, 0, 350.f);
		if (Model.IsModel())
		{
			// 72 cm behind it and close to the ground: trunks and roots are as big as they are for the plane
			const bool bCar = Model.IsRcCar();
			// on its nose or its tail the car has no direction from above: the camera stays where it is
			const FVector Last = -ChaseLoc.GetSafeNormal2D();
			const FVector Behind = bCar && FMath::Abs(Fwd.Z) > 0.85 && bChaseInit ? Last : Flat;
			const FVector ToyOff = bCar ? -Behind * 112.f + FVector(0, 0, 44.f) : -Flat * 72.f + FVector(0, 0, 21.f);
			if (!bChaseInit) { ChaseLoc = ToyOff; bChaseInit = true; }
			ChaseLoc = FMath::VInterpTo(ChaseLoc, ToyOff, FMath::Min(DeltaTime, 1.f / 30.f), 5.f);
			const FVector Off = FreeCamera(Loc, ChaseLoc, DeltaTime);
			Out.Location = Loc + Off;
			// over the car in a narrow place: looks ahead instead of straight down
			const FVector Ahead = bCar ? -Off.GetSafeNormal2D() * 22.f * FMath::GetMappedRangeValueClamped(FVector2f(44.f, 15.f), FVector2f(0.f, 1.f), float(Off.Size2D())) : FVector::ZeroVector;
			Out.Rotation = (Ahead + FVector(0, 0, bCar ? 13.f : 9.f) - Off).Rotation();
			Out.FOV = 78.f;
			Out.PerspectiveNearClipPlane = 1.f;
			break;
		}
		if (Model.bJet) { JetChaseCamera(T, DeltaTime, Out); break; }
		if (Model.IsHeli()) { HeliChaseCamera(T, DeltaTime, Out); break; }
		if (!bChaseInit) { ChaseLoc = WantOff; bChaseInit = true; }
		ChaseLoc = FMath::VInterpTo(ChaseLoc, WantOff, FMath::Min(DeltaTime, 1.f / 30.f), bJeep ? 4.f : 2.5f);
		Out.Location = Loc + ChaseLoc;
		if (bJeep)
		{
			// behind a hilltop the ground would be in the way
			const float Floor = -QueryGround(UeToNed(Out.Location + FVector(0, 0, 300.f))).GroundDown * 100.f + 70.f;
			Out.Location.Z = FMath::Max(Out.Location.Z, double(Floor));
			Out.Rotation = (Loc + FVector(0, 0, 80.f) - Out.Location).Rotation();
			Out.FOV = 72.f;
			break;
		}
		Out.Rotation = (FVector(0, 0, 80.f) - ChaseLoc).Rotation();
		Out.FOV = 68.f;
		break;
	}
	case EFlightCamera::Orbit:
	{
		FRotator R(OrbitPitch, OrbitYaw + GetActorRotation().Yaw, 0);
		Out.Location = Loc - R.Vector() * OrbitDist;
		if (Model.IsModel())
		{
			const FVector Off = FreeCamera(Loc, -R.Vector() * OrbitDist, DeltaTime);
			Out.Location = Loc + Off;
			R = (-Off).Rotation();
			Out.PerspectiveNearClipPlane = 1.f;
		}
		Out.Rotation = R;
		break;
	}
	case EFlightCamera::Tower:
	{
		Out.Location = TowerLocation;
		const FVector D = Loc - TowerLocation;
		Out.Rotation = D.Rotation();
		Out.FOV = FMath::Clamp(FMath::RadiansToDegrees(2.f * FMath::Atan(2500.f / FMath::Max(D.Size(), 1.f))), 4.f, 70.f);
		break;
	}
	}
	Out.PostProcessBlendWeight = 0.f;
}

/** -aircraft=eurofighter -airborne -jetcamcheck: leads the jet through dives, a loop, a roll and a climb out of low height, with pictures and "JetCam" lines. */
void ACessnaPawn::UpdateJetCamCheck(float Dt)
{
	struct FPose { float Time, Pitch, Roll; const TCHAR* Picture; };      // the picture is taken when the time is reached
	static const FPose Poses[] = {
		{ 0.f, 0.f, 0.f, nullptr }, { 10.f, 0.f, 0.f, TEXT("level") }, { 11.f, -25.f, 0.f, nullptr }, { 14.f, -25.f, 0.f, TEXT("dive25") },
		{ 16.f, -70.f, 0.f, nullptr }, { 19.f, -70.f, 0.f, TEXT("dive70") }, { 25.f, 60.f, 0.f, TEXT("climb60") }, { 30.f, 180.f, 0.f, TEXT("loop_top") },
		{ 34.f, 280.f, 0.f, TEXT("loop_down") }, { 37.f, 360.f, 0.f, nullptr }, { 40.f, 360.f, 0.f, TEXT("after_loop") }, { 42.f, 360.f, 180.f, nullptr },
		{ 44.f, 360.f, 180.f, TEXT("rolled") }, { 46.f, 360.f, 360.f, nullptr }, { 48.f, 360.f, 360.f, nullptr },
		{ 49.f, 360.f, 360.f, nullptr }, { 49.6f, 400.f, 360.f, TEXT("low_climb") }, { 51.f, 400.f, 360.f, nullptr } };
	const float Before = CheckTime;
	CheckTime += Dt;
	int32 K = 1;
	while (K < int32(UE_ARRAY_COUNT(Poses)) - 1 && Poses[K].Time < CheckTime) ++K;
	const FPose &A = Poses[K - 1], &B = Poses[K];
	const float S = FMath::Clamp((CheckTime - A.Time) / (B.Time - A.Time), 0.f, 1.f);
	if (Before == 0.f) Model.PosNed.Z = -3000.0;
	if (Before < 48.f && CheckTime >= 48.f)
	{
		Model.PosNed = UeToNed(RunwayStartUe);
		Model.PosNed.Z = QueryGround(Model.PosNed - FVector(0.0, 0.0, 20.0)).GroundDown - 6.0;
		bChaseInit = false;
	}
	const double Heading = FMath::DegreesToRadians(RunwayHeadingDeg);
	Model.Attitude = FQuat(FVector(0, 0, 1), Heading) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(FMath::Lerp(A.Pitch, B.Pitch, S))) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(FMath::Lerp(A.Roll, B.Roll, S)));
	Model.VelBody = FVector(CheckTime < 48.f ? 180.0 : 80.0, 0.0, 0.0);
	Model.Omega = FVector::ZeroVector;
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (Cam && FMath::FloorToInt32(CheckTime * 2.f) != FMath::FloorToInt32(Before * 2.f))
	{
		const FRotator R = Cam->GetCameraRotation(), J = GetActorRotation();
		const FVector C = Cam->GetCameraLocation();
		UE_LOG(LogTemp, Display, TEXT("JetCam t=%.1f jet pitch %.0f roll %.0f, camera pitch %.0f roll %.0f, %.1f m away, %.1f m above ground"), CheckTime, J.Pitch, J.Roll, R.Pitch, R.Roll,
			FVector::Dist(C, GetActorLocation()) * 0.01, QueryGround(UeToNed(C + FVector(0.0, 0.0, 1000.0))).GroundDown + C.Z * 0.01);
	}
	for (const FPose& P : Poses)
	{
		if (P.Picture && Before < P.Time && CheckTime >= P.Time)
			FScreenshotRequest::RequestScreenshot(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Screenshots"), FString::Printf(TEXT("jetcam_%s.png"), P.Picture)), true, false);
	}
	if (CheckTime > 52.f)
	{
		bJetCamCheck = false;
		if (APlayerController* Pc = Cast<APlayerController>(GetController())) Pc->ConsoleCommand(TEXT("quit"));
	}
}

void ACessnaPawn::JetChaseCamera(const FTransform& T, float DeltaTime, FMinimalViewInfo& Out)
{
	const FVector Loc = T.GetLocation(), Fwd = T.GetRotation().GetForwardVector();
	const FVector Flat = FVector(Fwd.X, Fwd.Y, 0).GetSafeNormal();
	// it looks along the nose, so a dive shows the ground ahead; a wreck that tumbles must not take the view with it
	const FVector Want = !Model.bCrashed ? Fwd : Flat.IsZero() ? ChaseRot.GetForwardVector() : Flat;
	if (!bChaseInit) { ChaseRot = FRotationMatrix::MakeFromXZ(Want, FVector::UpVector).ToQuat(); bChaseInit = true; }
	const float Dt = FMath::Min(DeltaTime, 1.f / 30.f);
	// the shortest turn to the new direction: unlike heading and pitch it has no jump when the nose passes the vertical
	const FQuat Turn = FQuat::FindBetweenNormals(ChaseRot.GetForwardVector(), Want);
	ChaseRot = (FQuat::Slerp(FQuat::Identity, Turn, 1.f - FMath::Exp(-3.5f * Dt)) * ChaseRot).GetNormalized();
	// Rolls do not turn the horizon in the picture. Only over the top of a loop the camera stays on its back like the jet,
	// until the jet is upright again.
	const FVector F = ChaseRot.GetForwardVector(), Up = ChaseRot.GetUpVector();
	const FVector Level = FVector::UpVector - F * F.Z;      // short when it looks steeply up or down: no direction is level there
	if ((Up | Level) > 0.0 || (T.GetRotation().GetUpVector() | Level) > 0.0)
	{
		const double Roll = FMath::Atan2((Up ^ Level) | F, Up | Level);
		const double Most = FMath::DegreesToRadians(90.0) * Dt;
		ChaseRot = (FQuat(F, FMath::Clamp(Roll * (1.0 - FMath::Exp(-2.5 * Level.SizeSquared() * Dt)), -Most, Most)) * ChaseRot).GetNormalized();
	}
	Out.Location = Loc + ChaseRot.RotateVector(FVector(-2300.f, 0.f, 520.f));
	// in a climb it is below the jet: keep it out of the ground and the sea
	const FVector Above(Out.Location.X, Out.Location.Y, FMath::Max(Out.Location.Z, Loc.Z) - 200.0);
	Out.Location.Z = FMath::Max(Out.Location.Z, -double(QueryGround(UeToNed(Above)).GroundDown) * 100.0 + 120.0);
	Out.Rotation = FRotationMatrix::MakeFromXZ(Loc + ChaseRot.GetUpVector() * 80.0 - Out.Location, ChaseRot.GetUpVector()).Rotator();
	Out.FOV = 68.f;
}

FVector ACessnaPawn::FreeCamera(const FVector& From, const FVector& Offset, float DeltaTime)
{
	float Free = 1.f;
	constexpr float Ball = 4.f;      // cm
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ToyCamera), true, this);
	if (GetWorld()->SweepSingleByObjectType(Hit, From, From + Offset, FQuat::Identity, FFlightObstacles::Solid(), FCollisionShape::MakeSphere(Ball), Params)
		&& !Hit.bStartPenetrating) Free = Hit.Time;
	// the sea has no collision everywhere: stay above it
	if (Offset.Z < 0.f && From.Z + Offset.Z * Free < SeaLevel + 5.f) Free = FMath::Clamp(float((From.Z - SeaLevel - 5.f) / -Offset.Z), 0.05f, Free);
	const int32 Steps = FMath::CeilToInt32(float(Offset.Size()) / 5.f);
	for (int32 i = 3; i <= Steps; ++i)
	{
		const float T = float(i) / Steps;
		FObstacleHit Wood;
		if (T >= Free) break;
		if (Obstacles.QueryLimbs(UeToNed(From + Offset * T), Ball * 0.01f, Wood)) { Free = float(i - 1) / Steps; break; }
	}
	// in at once, out again gently
	CamPull = Free < CamPull ? Free : FMath::FInterpTo(CamPull, Free, DeltaTime, 4.f);
	FVector Pulled = Offset * FMath::Max(CamPull, 0.12f);
	// the car is 42 cm long: with a wall close behind it the camera would be inside, so it goes up over the car instead
	constexpr float Clear = 46.f;      // cm
	if (Model.IsRcCar() && Offset.Size() > Clear && Pulled.Size() < Clear)
	{
		const double Up = FMath::Sqrt(FMath::Square(double(Clear)) - Pulled.SizeSquared2D()) - Pulled.Z;
		const FVector At = From + Pulled;
		const bool bCeiling = GetWorld()->SweepSingleByObjectType(Hit, At, At + FVector(0, 0, Up), FQuat::Identity, FFlightObstacles::Solid(), FCollisionShape::MakeSphere(Ball), Params) && !Hit.bStartPenetrating;
		Pulled.Z += Up * (bCeiling ? Hit.Time : 1.f);
	}
	return Pulled;
}

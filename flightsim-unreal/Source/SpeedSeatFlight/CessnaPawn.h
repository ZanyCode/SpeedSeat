#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "HeliAim.h"
#include "PlayerModel.h"
#include "FlightObstacles.h"
#include "FlightControls.h"
#include "SpeedSeatTelemetry.h"
#include "FlightNet.h"
#include "FlightBench.h"
#include "MotionRecorder.h"
#include "PlayBot.h"
#include "CessnaPawn.generated.h"

class UStaticMeshComponent;
class UAudioComponent;
class UAircraftSynth;
class AFlightSoundscape;
class AFieldGrass;
class AFieldFlora;
class UEurofighterRig;
class UJeepRig;
class UCessnaDamageRig;
class UToyRig;
class URcCarRig;
class UHeliRig;
class UWalkSynth;
class UPointLightComponent;

UENUM(BlueprintType)
enum class EFlightCamera : uint8
{
	Cockpit,
	Chase,
	Orbit,
	Tower
};

/**
 * The player's aircraft: Cessna 172 or, chosen in the menu, the Eurofighter (UEurofighterRig, FJetModel). Owns the flight model (FFlightModel, fixed 240 Hz steps), reads the
 * controls (keyboard + DirectInput wheel/joystick), streams SpeedSeat telemetry and provides
 * the cameras (cockpit, chase, orbit, tower) through CalcCamera.
 */
UCLASS()
class SPEEDSEATFLIGHT_API ACessnaPawn : public APawn
{
	GENERATED_BODY()

public:
	ACessnaPawn();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void CalcCamera(float DeltaTime, struct FMinimalViewInfo& OutResult) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Airframe;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Propeller;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> AileronL;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> AileronR;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Elevator;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Rudder;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> FlapL;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> FlapR;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> PropDisc;
	/** Synthesised engine, propeller, wind and effects (FlightAudio.h). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UAircraftSynth> AircraftSound;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Interior;
	/** Light lenses (nav, beacon, strobes, landing light); kept out of Lumen so they don't light their own wing tips. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Lights;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> YokeL;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> YokeR;
	/** Moving parts of the instruments, one per entry of CockpitGauges (altimeter and clock have a second hand). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<TObjectPtr<UStaticMeshComponent>> GaugeParts;
	/** Card of the magnetic compass on the glareshield. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> CompassCard;
	/** Figures on the navigation display: track to the field, distance, own track, ground speed, time to go. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<TObjectPtr<class UTextRenderComponent>> GpsTexts;
	float GpsTimer = 0.f;
	void UpdateGps(float Dt);
	/** Cover glass of all instruments. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> InstrumentGlass;
	/** Figure in the left seat, hidden in the cockpit view. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Pilot;
	/** Weak shadowless fill light in the cockpit, only in the cockpit view without Lumen (preset "Niedrig"). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<class UPointLightComponent> CockpitFill;

	/** The second aircraft's model, shown instead of the Cessna's parts while bJet. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UEurofighterRig> Eurofighter;

	/** The jeep's model and sound, shown while Model.IsJeep(). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UJeepRig> Jeep;

	/** The model plane, 30 cm. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UToyRig> Toy;

	/** The radio-controlled car, 42 cm. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<URcCarRig> RcCar;

	/** The Apache. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UHeliRig> Apache;

	/** The Cessna's break-off parts, shown from the first damage on. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UCessnaDamageRig> DamageRig;

	/** Mesh offset: the model's origin relative to the CG (cm, UE axes), applied to Airframe. */
	UPROPERTY(EditAnywhere, Category = "Model") FVector ModelOffset = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, Category = "Model") FVector PropellerAxis = FVector(1, 0, 0);
	UPROPERTY(EditAnywhere, Category = "Model") FVector AileronAxis = FVector(0, 1, 0);
	UPROPERTY(EditAnywhere, Category = "Model") FVector ElevatorAxis = FVector(0, 1, 0);
	UPROPERTY(EditAnywhere, Category = "Model") FVector RudderAxis = FVector(0, 0, 1);
	UPROPERTY(EditAnywhere, Category = "Model") FVector FlapAxis = FVector(0, 1, 0);
	/** Pilot eye point, cm, UE body axes (x fwd, y right, z up), relative to the CG. */
	UPROPERTY(EditAnywhere, Category = "Camera") FVector EyePoint = FVector(-5.f, -28.f, 84.f);
	/** Cockpit view tilted down a little, so that the panel and the runway fill the screen and not the sky. */
	UPROPERTY(EditAnywhere, Category = "Camera") float CockpitTilt = 5.f;
	/** Seat height range (cm above the CG): below 66 the cowling hides the horizon, the roof liner is at 103. */
	static constexpr float EyeHeightMin = 62.f;
	static constexpr float EyeHeightMax = 92.f;
	/** Eurofighter: seat height relative to the design eye point of the head-up display, cm. */
	float JetEyeLift = 0.f;
	static constexpr float JetEyeLiftMax = 6.f;
	/** Jeep: seat height, cm. */
	float JeepEyeLift = 0.f;
	static constexpr float JeepEyeLiftMax = 10.f;
	UPROPERTY(EditAnywhere, Category = "Camera") FVector TowerLocation = FVector(0, 0, 0);
	UPROPERTY(EditAnywhere, Category = "Camera") float CockpitFov = 80.f;

	/** Sea level in UE units (cm): ground below it is water. */
	UPROPERTY(EditAnywhere, Category = "World") float SeaLevel = 0.f;

	// ---- state for the HUD ----
	FPlayerModel Model;
	FFlightControlsInput Input;
	TUniquePtr<FSpeedSeatTelemetry> Telemetry;
	/** The other players in the home network; none in photo, demo and test runs. */
	TUniquePtr<FFlightNet> Net;
	/** Only in a -bench run. */
	TUniquePtr<FFlightBench> Bench;
	/** Only with -motiondir or -hitchlog. */
	TUniquePtr<FMotionRecorder> Motion;
	/** Only with -playbot. */
	TUniquePtr<FPlayBot> Bot;
	friend class FPlayBot;
	EFlightCamera CameraMode = EFlightCamera::Chase;
	bool bHudVisible = true;
	bool bAutopilot = false;
	float CrashTimer = 0.f;
	/** Shot down: the wreck falls instead of standing in the air until the restart; m/s, NED. */
	FVector WreckVel = FVector::ZeroVector;
	void FallAsWreck(float Dt);
	float VerticalSpeedMs = 0.f;
	float AltitudeAglM = 0.f;
	int32 FlapNotch = 0;

	UFUNCTION(BlueprintCallable) void ResetToRunway();
	UFUNCTION(BlueprintCallable) void ResetAirborne(float AltitudeM = 400.f, float SpeedKt = 100.f);
	void SetMenuOpen(bool bOpen);
	/** Arcade fight (FortCombat.h): a rocket hit the aircraft; bDown: this one ends the flight. */
	void HitByRocket(bool bDown);
	/** Esc or the menu button: opens the menu, goes back to its first page, or closes it. */
	void MenuKey();
	/** Change what is flown (Craft.h); the caller resets the flight afterwards. bSave: remember it for the next start (settings.ini [aircraft]). */
	void SetCraft(ECraft Craft, bool bSave);
	ECraft Craft() const { return Model.Craft; }
	bool IsJeep() const { return Model.IsJeep(); }
	bool IsJet() const { return Model.bJet; }
	bool IsToy() const { return Model.IsToy(); }
	bool IsRcCar() const { return Model.IsRcCar(); }
	bool IsHeli() const { return Model.IsHeli(); }
	FVector HeliAimDir() const;
	FVector HeliMuzzle() const;
	bool IsDriven() const { return Model.IsDriven(); }
	bool IsModel() const { return Model.IsModel(); }
	bool IsWalker() const { return Model.IsWalker(); }
	/** On foot: the eyes and where they look, straight from the mouse. */
	void WalkEye(FVector& Eye, FRotator& Look) const;
	/** On foot somewhere else, soles at FeetNed (NED, m). */
	void StandAt(const FVector& FeetNed, float HeadingDeg);
	/** For a computer player on foot: turns the view (degrees), walks (ahead, right). */
	void TurnWalk(float Yaw, float Pitch);
	/** In this, here (NED, m; on the ground a little above or on it), for a mission of the campaign (CampaignPawn.cpp). */
	void PlaceForCampaign(ECraft What, const FVector& Ned, float HeadingDeg, bool bAir);
	FVector2D PilotWalk = FVector2D::ZeroVector;
	/** Out of the standing Cessna, jet or jeep and on by foot; it waits there to be used again. */
	bool CanGetOut() const;
	bool CanGetIn() const;
	void GetOut();
	void GetIn();
	/** On foot: the model plane flies off from the hand, wherever the person is. After it has landed (CanGetOut) the person goes on from there. */
	void LaunchToy();
	/** On foot: puts the radio-controlled car down in front of the feet and drives it. */
	void LaunchCar();
	/** From the model plane or the radio-controlled car back on foot next to it, also while it still flies (menu). */
	void LeaveToy();
	bool ToyFromFoot() const { return Model.IsModel() && bToyFromFoot; }
	/** Cockpit, chase, orbit, tower; without the tower for the two small models, they would be invisible from there. */
	void NextCamera();
	FVector PilotEye() const;
	/** Cockpit view, also in cockpit photos of a shot list. */
	bool InCockpitView() const;
	/** Main menu "Rundflug": sightseeing autopilot without end; turning the autopilot off ends it. */
	void StartTour();
	void StopTour();
	bool IsMenuOpen() const { return bMenuOpen; }
	/** Sound page of the menu open: keep the sound playing so the sliders can be heard. */
	bool bSoundPreview = false;
	void RefreshSound() { UpdateSound(0.f); }

	/** UE <-> flight model frames. */
	static FVector NedToUe(const FVector& Ned) { return FVector(Ned.X, Ned.Y, -Ned.Z) * 100.f; }
	static FVector UeToNed(const FVector& Ue) { return FVector(Ue.X, Ue.Y, -Ue.Z) * 0.01f; }

	// ---- playing together (RemotePawn.cpp) ----
	/** What the others get to know. */
	void FillNetState(FNetState& S) const;
	/** A pawn that shows another player. */
	static ACessnaPawn* SpawnRemote(ACessnaPawn& Local);
	void ShowRemote(const FNetState& S, const FVector& Pos, const FQuat& Att, bool bJump, float Dt, const ACessnaPawn& Local);
	bool IsRemote() const { return bRemote; }
	/** Two players standing at the same start: one moves on. */
	void LeaveSharedStart();

private:
	bool bRemote = false, bRemoteShown = false, bRemoteHorn = false;
	float RemoteVolume = 1.f, PersonWay = 0.f;
	uint16 NetJumps = 0;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Person;
	UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMesh>> PersonMeshes;
	void StartRemote();
	void LoadPerson();
	void ShowRemoteCraft(const FNetState& S);
	/** The start place, or the next free one if another player stands there (m ahead / to the right). */
	FVector FreeStart(const FVector& Ned, float HeadingDeg, float Ahead, float Aside) const;
	FString NetCheck;
	float NetCheckTime = 0.f;
	void UpdateNetCheck(float Dt);
	bool NetCheckCamera(struct FMinimalViewInfo& Out) const;
	bool bFreshStart = false;
	FVector FreshStartNed = FVector::ZeroVector;
	bool bMenuOpen = false;
	FVector RunwayStartUe = FVector::ZeroVector;
	float RunwayHeadingDeg = 0.f;
	FVector ChaseLoc = FVector::ZeroVector;
	bool bChaseInit = false;
	/** Behind the jet, following its nose up and down as well. */
	void JetChaseCamera(const FTransform& T, float DeltaTime, struct FMinimalViewInfo& Out);
	FQuat ChaseRot = FQuat::Identity;
	// Apache (HeliPawn.cpp)
	FHeliAim HeliAim;
	void DriveHeli();
	void UpdateHeliAutopilot(const FVector2D& Want, float WantAlt, float Heading);
	void AnimateHeli(float Dt);
	void HeliChaseCamera(const FTransform& T, float DeltaTime, struct FMinimalViewInfo& Out);
	void FillHeliState(FNetState& S) const;
	void ShowHeliState(const FNetState& S);
	float LookYaw = 0.f, LookPitch = 0.f;
	bool bEyeHeightChanged = false;
	/** First start: ask what to fly before anything else (until something was chosen there once). */
	bool bAskCraft = false;
	// model plane
	FVector ToyStart = FVector::ZeroVector;      // NED, on the ground at the edge of a wood
	float ToyStartHeading = 0.f;
	bool bToyStartFound = false;
	void FindToyStart();
	void NextToy();
	bool bToyFromFoot = false;                   // the person threw it or put it down: it starts again from there
	FVector ToyFootNed = FVector::ZeroVector;    // middle of the person's body at that moment
	float ToyFootHeading = 0.f;
	EFlightCamera ToyCamera = EFlightCamera::Chase;
	void ThrowToy();
	/** A dry, free place for the car near the person; P is on the ground. */
	bool FindCarPlace(FVector& P) const;
	void PutCar();
	void UpdateToyAutopilot(const FVector2D& Want, float Heading);
	/** Pulls the camera in when a trunk, a wall or the ground is between it and the model plane. */
	FVector FreeCamera(const FVector& From, const FVector& Offset, float DeltaTime);
	float CamPull = 1.f;
	void LoadEyeHeight();
	void SaveEyeHeight() const;
	float OrbitYaw = 180.f, OrbitPitch = -12.f, OrbitDist = 1600.f;
	FVector PrevVelWorld = FVector::ZeroVector;
	TMap<FName, FQuat> RestRotations;
	float PropAngle = 0.f;
	float ApTime = 0.f;
	// -demo[=seconds]: autopilot, cycles the cameras, takes screenshots, quits (for videos / previews)
	bool bDemo = false;
	float DemoDuration = 60.f;
	float DemoTime = 0.f;
	float DemoWait = 0.f;
	int32 DemoShot = 0;
	void UpdateDemo(float Dt);
	// -tour[=seconds]: sightseeing flight over the island's highlights (default 30 min) for the showcase video;
	// the autopilot follows waypoints, the camera alternates chase / cockpit / orbit, quits at the end
	bool bTour = false;
	float TourDuration = 1800.f;
	float TourTime = 0.f;
	int32 TourWp = 0;
	void UpdateTour(float Dt);
	/** Main menu on a normal start (not in photo / demo / tour runs, not with -nomenu, -airborne or -start=). */
	bool bStartScreen = false;
	// -menushots[=preset]: screenshots of the pause menu pages (Saved/Screenshots/menu_*.png) for the docs; with a
	// preset number it then selects that graphics preset through the menu code (saved to settings.ini) and quits,
	// so a second run can show that the choice survived the restart
	bool bMenuShots = false;
	int32 MenuShotPreset = -1;
	float MenuShotTime = 0.f;
	int32 MenuShotStep = 0;
	int32 MenuShotKeys = 0;          // key presses of the check that the arrows reach the choice of vehicles
	void UpdateMenuShots(float Dt);
	// the view of the own vehicle behind the menu (MenuScene.cpp)
	float MenuYaw = 0.f;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> MenuLight;
	void PrepareMenuView();
	/** The soil of the village and the airfield is one large decal: it must not lie on the vehicles and on the person too. */
	void KeepDecalsOff();
	int32 PartsWithoutDecals = 0;
	void MenuCamera(struct FMinimalViewInfo& Out) const;
	// -shotlist=<file>: fixed photo cameras for review screenshots (see Tools/shots/*.txt)
	struct FShot { FString Name; FVector CamUe; FRotator CamRot; float Fov = 70.f; bool bPlane = false; FVector PlaneNed; float PlaneHeading = 0.f; float PlaneBank = 0.f; float PlanePitch = 0.f; float EyeHeight = 0.f; };
	TArray<FShot> Shots;
	int32 ShotIndex = -1;
	float ShotTimer = 0.f;
	// frame timings over the 2 s before each shot, logged as "ShotPerf" (graphics: Low vs Epic comparison)
	double PerfFrame = 0, PerfGame = 0, PerfRender = 0, PerfGpu = 0, PerfWorst = 0; int32 PerfN = 0;
	FString ShotDir;
	void UpdateShots(float Dt);
	// MotionRun.cpp: every frame of short clips, with a camera that stands, moves or stops (-shotlist with -motiondir)
	struct FMotionScene { FVector CamSpeed = FVector::ZeroVector; float YawRate = 0.f, PitchRate = 0.f, Stop = 0.f, Fly = 0.f, TimeSpeed = 0.f, Settle = 4.f; int32 Frames = 90; bool bFreeze = false; TArray<FString> Vars, Cmds; };
	TArray<FMotionScene> MotionScenes;
	FShot MotionBase;
	int32 MotionFrame = -1;
	double MotionSince = 0;
	TArray<FString> MotionBack;
	static FMotionScene ParseMotion(const FString& Line);
	void UpdateMotion(float Dt);
	void SetMotionVars(const TArray<FString>& List, TArray<FString>* Before);
	FString MotionPlace() const;
	static bool ParseShot(const FString& Line, FShot& Out);
	void PlaceShot(const FShot& S);
	// ShotRun.cpp: jeep and model plane, standing, flying or driving, with the camera fixed to them
	int32 ShotDriven = 0;
	float ShotDriveTime(const FShot& S) const;
	void PlaceShotVehicle(const FShot& S);
	void RunShotVehicle(const FShot& S, float ToPicture);
	bool ShotCamera(FMinimalViewInfo& Out) const;
	/** -bench (FlightBench.cpp): sets up and drives the scenes; true = the rest of the tick runs as in a normal game. */
	bool UpdateBench(float Dt);

	FGroundSample QueryGround(const FVector& WorldNed) const;
	FGroundSample QueryJeepGround(const FVector& WorldNed) const;
	/** The water surface: the jeep drives on the bottom, not on the sea. */
	TArray<TWeakObjectPtr<AActor>> Oceans;
	FFlightObstacles Obstacles;
	FJeepShifter Shifter;
	// on foot (WalkPawn.cpp)
	struct FWalkLake { FVector Centre, Size; };       // cm; Centre.Z = surface
	TArray<FWalkLake> Lakes;
	TUniquePtr<FPlayerModel> Parked;                  // the vehicle the person got out of
	FTransform ParkedRest;                            // its rig relative to the pawn
	EFlightCamera CameraBeforeWalk = EFlightCamera::Chase;
	TWeakObjectPtr<class AIslandScatter> Scatter;
	uint8 WalkGround = 0;                             // EWalkGround
	UPROPERTY(Transient) TObjectPtr<UWalkSynth> WalkSynth;
	FGroundSample QueryWalkGround(const FVector& WorldNed) const;
	bool HitBall(const FVector& P, const FVector& V, float R, FObstacleHit& Hit) const;
	void ResetWalk();
	/** A free, level place on the plaza of the village, or the start of the runway. */
	void FindVillageStart(FVector& Start, float& Heading);
	/** m from the origin of the model down to the ground when it stands. */
	float StandHeight() const;
	void FindLakes();
	void DriveWalk(float Dt);
	void ForgetParked();
	USceneComponent* RigOf(ECraft C) const;
	void UpdateWalkSound(float Fade, float Volume);
	/** Input, orbit distance and seat cues that belong to what is flown, driven or walked. */
	void ApplyCraftModes();
	void DriveJeep(float Dt);
	void UpdateJeepAutopilot(float Dt);
	/** -jeepcheck: a lap, steering, a rollover and drives across the island, logged and with pictures; then it quits (JeepCheck.cpp). */
	void UpdateJeepCheck(float Dt);
	bool bJeepCheck = false;
	void UpdateToyCheck(float Dt);      // WalkPawn.cpp
	bool bToyCheck = false;
	void UpdateCarCheck(float Dt);
	/** -landcheck: touches down on Isla Tormenta, gets out, walks away and back, gets in and flies off; logged and with pictures, then it quits (LandCheck.cpp). */
	void UpdateLandCheck(float Dt);
	bool bLandCheck = false, bPressUse = false;
	float LandFar = 0.f, LandWalked = 0.f, LandStuck = 0.f;
	bool bLandAwake = false;
	FVector LandLast = FVector::ZeroVector;
	bool bCarCheck = false;
	float CheckFast = 0.f;
	bool bJetCamCheck = false;
	void UpdateJetCamCheck(float Dt);
	FVector CheckLanded = FVector::ZeroVector;
	float CheckTime = 0.f;
	int32 CheckStep = -1;
	void FindRunwayStart();
	void ApplyActions(float Dt);
	void SyncTransform(bool bJump = true);
	void AnimateParts(float Dt);
	void UpdateAutopilot(float Dt);
	void UpdateJetAutopilot(const FVector2D& Want, float WantAlt, float Heading, float Roll);
	void RotatePart(UStaticMeshComponent* C, const FVector& Axis, float Deg);
	void AnimateCockpit(float Dt);
	FVector YokeRest = FVector::ZeroVector;
	float PropDiscAngle = 0.f;
	// sound
	UPROPERTY() TObjectPtr<AFlightSoundscape> Soundscape;
	UPROPERTY() TObjectPtr<AFieldGrass> Grass;
	UPROPERTY() TObjectPtr<AFieldFlora> Flora;
	FVector ToyStood = FVector(1e9);                        // cm: where the model plane last stood still, the grass is cut there
	void UpdateGrass(class APlayerController* Pc);
public:
	/** What the HUD says for a moment after a switch (key N: new and old grass, for comparing). */
	/** The vehicle the person got out of, null when there is none. */
	const FPlayerModel* ParkedVehicle() const { return Parked.Get(); }
	FString Notice;
	float NoticeLeft = 0.f;
private:
	float PrevFlapsActual = 0.f, PrevCamDist = -1.f, PrevTrim = 0.f;
	int32 SoundClicks = 0, PrevFlapNotch = 0;
	EFlightCamera PrevSoundCam = EFlightCamera::Chase;
	void UpdateSound(float Dt);
	// -recordaudio=<seconds>[,name]: records the game's audio output to Saved/BouncedWavFiles/<name>.wav
	float RecordAudioSeconds = 0.f, RecordAudioTime = 0.f;
	FString RecordAudioName;
	bool bRecordingAudio = false;
	float ClockTime = 0.f;
};

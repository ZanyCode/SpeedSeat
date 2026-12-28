#include "EurofighterRig.h"
#include "JetModel.h"
#include "CanvasPen.h"
#include "HudText.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Scalability.h"

const FVector UEurofighterRig::Eye(471.f, 0.f, 106.76f);
const FVector UEurofighterRig::HudCentre(533.f, 0.f, 101.56f);
const FVector UEurofighterRig::HudUp(-0.52992f, 0.f, 0.84805f);

namespace
{
	enum EPart { Airframe, Glow, Flame, FlaperonL, FlaperonR, CanardL, CanardR, RudderFin, Airbrake, Pilot, Interior, Stick, ThrottleGrip, GearL, GearR, GearN, NavLights,
		DoorML, DoorMR, DoorNL, DoorNR, GearLamps, HudGlass, CanopyIn, Canopy, LegDoorL, LegDoorR, WheelL, WheelR, WheelN, Haze, Legs, HandStick, HandThrottle, NumParts };
	// hinge positions and axes from Tools/out/eurofighter/parts.json and cockpit_parts.json (cm, UE axes)
	struct FPartDef { const TCHAR* Name; FVector Loc, Axis; };
	const FPartDef Defs[NumParts] = {
		{ TEXT("Airframe"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("Glow"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("Flame"), FVector(-558.92, 0, -24.33), FVector(1, 0, 0) },
		{ TEXT("FlaperonL"), FVector(-280.28, -125.60, -53.38), FVector(-0.08646, -0.99614, 0.01538) },
		{ TEXT("FlaperonR"), FVector(-280.28, 125.60, -53.38), FVector(0.08646, -0.99614, -0.01538) },
		{ TEXT("CanardL"), FVector(558.92, -67.51, -2.08), FVector(0, -1, 0) },
		{ TEXT("CanardR"), FVector(558.92, 67.51, -2.08), FVector(0, -1, 0) },
		{ TEXT("Rudder"), FVector(-460.01, 0, 51.81), FVector(-0.5145, 0, 0.8575) },
		{ TEXT("Airbrake"), FVector(262.19, 0, 96.98), FVector(0, -1, 0) },
		{ TEXT("Pilot"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("Interior"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("Stick"), FVector(515.0, 0, 28.76), FVector(0, -1, 0) },
		{ TEXT("Throttle"), FVector(496.0, -39.2, 47.76), FVector(0, -1, 0) },
		{ TEXT("GearL"), FVector(-28.26, -150.0, -58.09), FVector(1, 0, 0) },
		{ TEXT("GearR"), FVector(-28.26, 150.0, -58.09), FVector(1, 0, 0) },
		{ TEXT("GearN"), FVector(354.82, 0, -102.05), FVector(0, -1, 0) },
		{ TEXT("Lights"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("DoorML"), FVector(0, -5.5, -106.71), FVector(1, 0, 0) },
		{ TEXT("DoorMR"), FVector(0, 5.5, -106.71), FVector(1, 0, 0) },
		{ TEXT("DoorNL"), FVector(0, -20.8, -112.38), FVector(1, 0, 0) },
		{ TEXT("DoorNR"), FVector(0, 20.8, -112.38), FVector(1, 0, 0) },
		{ TEXT("GearLamps"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("HudGlass"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("CanopyIn"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("Canopy"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("LegDoorL"), FVector(-28.26, -150.0, -58.09), FVector(1, 0, 0) },
		{ TEXT("LegDoorR"), FVector(-28.26, 150.0, -58.09), FVector(1, 0, 0) },
		{ TEXT("WheelL"), FVector(-28.26, -150.0, -58.09), FVector(1, 0, 0) },
		{ TEXT("WheelR"), FVector(-28.26, 150.0, -58.09), FVector(1, 0, 0) },
		{ TEXT("WheelN"), FVector(354.82, 0, -102.05), FVector(0, -1, 0) },
		{ TEXT("Haze"), FVector(-558.92, 0, -24.33), FVector(1, 0, 0) },
		{ TEXT("Legs"), FVector(0, 0, 0), FVector(1, 0, 0) },
		{ TEXT("HandStick"), FVector(515.0, 0, 28.76), FVector(0, -1, 0) },
		{ TEXT("HandThrottle"), FVector(496.0, -39.2, 47.76), FVector(0, -1, 0) },
	};

	/** Folder below /Game/Flight with the parts; -efdir=... shows a trial version from a folder of its own (build_level.py, SSF_EF_DIR). */
	FString PartsDir()
	{
		FString Dir = TEXT("Eurofighter");
		FParse::Value(FCommandLine::Get(), TEXT("efdir="), Dir);
		return Dir;
	}

	/** -mithaenden: the pilot sees his own legs and gloved hands. Without it their meshes are not even loaded. */
	bool WithHands()
	{
		static const bool bHands = FParse::Param(FCommandLine::Get(), TEXT("mithaenden"));
		return bHands;
	}

	/** Direction in which the piston with the wheel hangs out of each leg (parts.json, slide), and how far while nothing rests on it. */
	const FVector StrutDir[3] = { FVector(-0.0838, -0.0794, -0.9933), FVector(-0.0838, 0.0794, -0.9933), FVector(0.2391, 0, -0.9710) };
	constexpr float StrutTravel = 22.f;

	constexpr float ScreenPx = 512.f;
	const FLinearColor Green(0.06f, 0.82f, 0.16f), Cyan(0.06f, 0.55f, 0.80f), White(0.75f, 0.78f, 0.80f), Yellow(0.86f, 0.62f, 0.06f), Red(0.9f, 0.05f, 0.03f), Grey(0.05f, 0.065f, 0.075f), Dark(0.0015f, 0.003f, 0.004f);

	struct FQueuedText { FString S; float X, Y, Px; FLinearColor Col; int32 Align; };
	TArray<FQueuedText> Texts;  // drawn after the shapes
	void ScreenText(UCanvas*, const FString& S, float X, float Y, float Px, const FLinearColor& Col, int32 Align = 0) { Texts.Add({ S, X, Y, Px, Col, Align }); }
	void DrawQueuedText(UCanvas* C, const FString& S, float X, float Y, float Px, const FLinearColor& Col, int32 Align)
	{
		HudText::Draw(C, S, X, Y, Px * 0.95f, Col, HudText::EWeight::SemiBold, 0.5f * Align);
	}

	FCanvasPen Pen;             // game thread only, emptied by every DrawScreen
	void Line(UCanvas*, const FVector2D& A, const FVector2D& B, const FLinearColor& Col, float W = 2.f) { Pen.Line(A, B, Col, W); }
	void Box(UCanvas*, float X, float Y, float W, float H, const FLinearColor& Col) { Pen.Box(X, Y, W, H, Col); }
	void Poly(UCanvas*, const TArray<FVector2D>& P, const FLinearColor& Col)
	{
		for (int32 i = 1; i + 1 < P.Num(); ++i) Pen.Tri(P[0], P[i], P[i + 1], Col);
	}

	void Arc(UCanvas* C, const FVector2D& O, float R, float A0, float A1, const FLinearColor& Col, float W)
	{
		const int32 N = FMath::Max(2, FMath::CeilToInt(FMath::Abs(A1 - A0) / 9.f));
		FVector2D Last;
		for (int32 i = 0; i <= N; ++i)
		{
			const float A = FMath::DegreesToRadians(FMath::Lerp(A0, A1, float(i) / N));   // 0 = up, clockwise
			const FVector2D P = O + FVector2D(FMath::Sin(A), -FMath::Cos(A)) * R;
			if (i) Line(C, Last, P, Col, W);
			Last = P;
		}
	}
}

UEurofighterRig::UEurofighterRig()
{
	PrimaryComponentTick.bCanEverTick = false;
	for (const FPartDef& D : Defs)
	{
		if (&D >= &Defs[Legs] && !WithHands()) { Meshes.Add(nullptr); continue; }
		const FString Path = FString::Printf(TEXT("/Game/Flight/%s/SM_Eurofighter_%s.SM_Eurofighter_%s"), *PartsDir(), D.Name, D.Name);
		Meshes.Add(LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
	MapTexture = LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/Flight/%s/T_Ef_Map.T_Ef_Map"), *PartsDir()), nullptr, LOAD_NoWarn | LOAD_Quiet);
}

void UEurofighterRig::Build()
{
	AActor* Owner = GetOwner();
	for (int32 i = 0; i < NumParts; ++i)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner, *FString::Printf(TEXT("Ef_%s"), Defs[i].Name));
		C->SetupAttachment(this);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetRelativeLocation(Defs[i].Loc);
		C->SetStaticMesh(Meshes[i]);
		C->RegisterComponent();
		Parts.Add(C);
	}
	for (int32 i : { int32(Glow), int32(Flame), int32(Haze), int32(NavLights), int32(GearLamps), int32(HudGlass), int32(CanopyIn) })
	{
		// not part of the Lumen scene, like the Cessna's lenses: they would tint their own aircraft
		Parts[i]->bAffectDynamicIndirectLighting = false;
		Parts[i]->bAffectDistanceFieldLighting = false;
		Parts[i]->SetCastShadow(false);
		Parts[i]->MarkRenderStateDirty();
	}
	auto Dynamic = [&](int32 Part, const TCHAR* Slot) -> UMaterialInstanceDynamic*
	{
		const int32 Idx = Parts[Part]->GetMaterialIndex(Slot);
		return Idx == INDEX_NONE ? nullptr : Parts[Part]->CreateDynamicMaterialInstance(Idx);
	};
	GlowMat = Dynamic(Glow, TEXT("M_EfGlow"));
	FlameMat = Dynamic(Flame, TEXT("M_EfFlame"));
	for (const TCHAR* Slot : { TEXT("M_EfMfdL"), TEXT("M_EfMfdC"), TEXT("M_EfMfdR") })
	{
		UTextureRenderTarget2D* Rt = UKismetRenderingLibrary::CreateRenderTarget2D(Owner, int32(ScreenPx), int32(ScreenPx), RTF_RGBA8_SRGB, FLinearColor::Black);
		UMaterialInstanceDynamic* M = Dynamic(Interior, Slot);
		if (M && Rt) M->SetTextureParameterValue(TEXT("Screen"), Rt);
		Screens.Add(Rt);
		ScreenMats.Add(M);
	}
	auto Light = [&](const TCHAR* Name, const FVector& Loc, const FLinearColor& Col, float Radius)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(Owner, Name);
		L->SetupAttachment(this);
		L->SetRelativeLocation(Loc);
		L->SetCastShadows(false);
		L->SetLightColor(Col);
		L->SetAttenuationRadius(Radius);
		L->SetVisibility(false);
		L->RegisterComponent();
		return L;
	};
	BurnerLight = Light(TEXT("Ef_BurnerLight"), FVector(-790.f, 0.f, -24.f), FLinearColor(1.f, 0.55f, 0.34f), 1300.f);
	CockpitFill = Light(TEXT("Ef_CockpitFill"), FVector(500.f, 0.f, 92.f), FLinearColor(1.f, 0.97f, 0.92f), 150.f);
	FootLight = Light(TEXT("Ef_FootLight"), FVector(532.f, 0.f, 42.f), FLinearColor(1.f, 0.96f, 0.90f), 95.f);
}

void UEurofighterRig::SetShown(bool bShow)
{
	if (bShow && Parts.Num() == 0) Build();
	bShown = bShow;
	TArray<UTexture*> Used;
	for (UStaticMeshComponent* C : Parts)
	{
		C->SetVisibility(bShow);
		if (bShow) C->GetUsedTextures(Used, EMaterialQualityLevel::High);
	}
	// the player sits in it at once: its few textures are read now, so that markings and labels are sharp in the first picture
	for (UTexture* T : TSet<UTexture*>(Used))
	{
		if (UTexture2D* T2 = Cast<UTexture2D>(T); T2 && T2->GetName().Contains(TEXT("_E")))      // T_Eurofighter_..., T_Ef_...
		{
#if WITH_EDITOR
			T2->BlockOnAnyAsyncBuild();
#endif
			T2->SetForceMipLevelsToBeResident(20.f);
			T2->WaitForStreaming();
		}
	}
	if (!bShow && BurnerLight) { BurnerLight->SetVisibility(false); CockpitFill->SetVisibility(false); FootLight->SetVisibility(false); }
	Fuel = 4300.f;
}

void UEurofighterRig::Turn(int32 Part, const FVector& Axis, float Deg)
{
	Parts[Part]->SetRelativeRotation(FQuat(Axis.GetSafeNormal(), FMath::DegreesToRadians(Deg)));
}

void UEurofighterRig::Animate(float Dt, const FJetModel& M, bool bCockpitView, float NightFactor)
{
	if (!bShown || Parts.Num() == 0) return;
	const float K = FMath::Clamp(Dt * 12.f, 0.f, 1.f);
	Pitch += (M.SurfacePitch - Pitch) * K;
	Roll += (M.SurfaceRoll - Roll) * K;
	Yaw += (M.SurfaceYaw - Yaw) * K;
	// parts.json gives the hinge axes for the angles of the Blender model; seen in UE's mirrored axes the same turn is negative
	auto Hinge = [&](int32 Part, float Deg) { Turn(Part, Defs[Part].Axis, -Deg); };
	Hinge(FlaperonL, FMath::Clamp(Pitch * 12.f - Roll * 14.f, -22.f, 22.f));      // + = trailing edge up
	Hinge(FlaperonR, FMath::Clamp(Pitch * 12.f + Roll * 14.f, -22.f, 22.f));
	const float Canard = -Pitch * 18.f + FMath::Clamp(M.AlphaDeg * 0.5f, -5.f, 12.f);   // nose-up command: leading edge up
	Hinge(CanardL, Canard);
	Hinge(CanardR, Canard);
	Hinge(RudderFin, Yaw * 18.f);
	Hinge(Airbrake, M.AirbrakeActual * 48.f);
	// -efgearcycle=<s>: the gear runs in and out all the time, to look at the way in between
	static const float Cycle = [] { float S = 0.f; FParse::Value(FCommandLine::Get(), TEXT("efgearcycle="), S); return S; }();
	const float Gear = Cycle > 0.f ? float(FMath::Abs(FMath::Fmod(FPlatformTime::Seconds() / Cycle, 1.0) * 2.0 - 1.0)) : M.GearActual;
	// the doors open first, then the legs come out of the bays
	const float Open = FMath::SmoothStep(0.f, 0.25f, Gear), Up = 1.f - FMath::SmoothStep(0.18f, 1.f, Gear);
	Hinge(DoorML, -86.f * Open);
	Hinge(DoorMR, 86.f * Open);
	Hinge(DoorNL, 84.f * Open);
	Hinge(DoorNR, -84.f * Open);
	Hinge(GearL, -88.f * Up);
	Hinge(GearR, 88.f * Up);
	Hinge(GearN, 95.f * Up);
	Hinge(WheelL, -88.f * Up);
	Hinge(WheelR, 88.f * Up);
	Hinge(WheelN, 95.f * Up);
	{
		// in the air the oleo legs are stretched; near the ground the wheel stays on it and pushes the piston in, up to 12 cm above the
		// wheel points of the flight model: its springs carry the standing aircraft about 9 cm below them. 1 cm is left for the flat tyre
		const FVector* Contact[3] = { &FJetModel::JetLeft, &FJetModel::JetRight, &FJetModel::JetNose };
		const float Locked = FMath::SmoothStep(0.92f, 1.f, Gear);
		for (int32 i = 0; i < 3; ++i)
		{
			float Want = M.bOnGround ? 0.f : StrutTravel;
			if (Locked > 0.f && M.GroundQuery)
			{
				const FVector P = M.PosNed + M.Attitude.RotateVector(*Contact[i]);
				const float Gap = float(M.GroundQuery(P).GroundDown - P.Z) * 100.f;
				Want = FMath::Clamp(Gap < 0.f ? Gap + FMath::Min(1.f, -Gap) : Gap, -12.f, StrutTravel);
				Strut[i] = Want;
			}
			Strut[i] += (Want - Strut[i]) * K;
			Parts[WheelL + i]->SetRelativeLocation(Defs[WheelL + i].Loc + StrutDir[i] * Strut[i] * Locked);
		}
	}
	Hinge(LegDoorL, -88.f * Up);      // they close the bays when the legs are gone
	Hinge(LegDoorR, 88.f * Up);
	Parts[Stick]->SetRelativeRotation(FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(M.Controls.Aileron * -12.f)) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(-M.Controls.Elevator * 12.f)));
	// the bays are flatter than the wheels: the legs are gone before the doors are closed
	for (int32 i : { int32(GearL), int32(GearR), int32(GearN), int32(WheelL), int32(WheelR), int32(WheelN) }) Parts[i]->SetVisibility(Gear > 0.10f);
	// the grips run along the slot of the console, from LEER to NB
	Turn(ThrottleGrip, FVector(0, 1, 0), (M.Controls.Throttle - 0.5f) * 16.f);
	Parts[ThrottleGrip]->SetRelativeLocation(Defs[ThrottleGrip].Loc + FVector(FMath::Lerp(-7.5f, 10.5f, M.Controls.Throttle), 0.f, 0.f));

	Parts[Pilot]->SetVisibility(!bCockpitView);
	for (int32 i : { int32(Legs), int32(HandStick), int32(HandThrottle) }) Parts[i]->SetVisibility(bCockpitView && WithHands());
	Parts[HandStick]->SetRelativeRotation(Parts[Stick]->GetRelativeRotation());
	Parts[HandThrottle]->SetRelativeLocationAndRotation(Parts[ThrottleGrip]->GetRelativeLocation(), Parts[ThrottleGrip]->GetRelativeRotation());
	Parts[CanopyIn]->SetVisibility(bCockpitView);
	Parts[Canopy]->SetVisibility(!bCockpitView);      // glass and outer frame: the frame of the cockpit stands in the same place
	Parts[GearLamps]->SetVisibility(bCockpitView && M.GearActual > 0.99f);

	const float Ab = M.Afterburner;
	if (GlowMat) GlowMat->SetScalarParameterValue(TEXT("Power"), FMath::Max(0.12f + 0.3f * M.Spool, Ab));
	const bool bFlame = Ab > 0.02f;
	Parts[Flame]->SetVisibility(bFlame && !bCockpitView);
	Parts[Haze]->SetVisibility(bFlame && !bCockpitView && Scalability::GetQualityLevels().EffectsQuality >= 2);      // bends the picture: only from Hoch on
	if (bFlame && FlameMat)
	{
		FlameMat->SetScalarParameterValue(TEXT("Power"), FMath::Lerp(0.75f, 1.2f, Ab));
		Parts[Flame]->SetRelativeScale3D(FVector(0.45f + 0.55f * Ab, 1.f, 1.f));
	}
	Parts[Airframe]->SetCustomPrimitiveDataFloat(0, Ab);      // the paint glows beside the nozzles (ef_livery_material)
	BurnerLight->SetVisibility(bFlame);
	if (bFlame) BurnerLight->SetIntensity(Ab * FMath::Lerp(6000.f, 1300.f, NightFactor));
	CockpitFill->SetVisibility(bCockpitView);
	FootLight->SetVisibility(bCockpitView);
	FootLight->SetIntensity(FMath::Lerp(110.f, 1.5f, NightFactor));
	CockpitFill->SetIntensity(FMath::Lerp(130.f, 2.f, NightFactor));

	Fuel = FMath::Max(0.f, Fuel - Dt * (0.15f + 2.4f * M.Spool + 5.f * Ab));       // for the display only, the engines never stop
	if (bCockpitView)
	{
		for (UMaterialInstanceDynamic* S : ScreenMats) if (S) S->SetScalarParameterValue(TEXT("Brightness"), FMath::Lerp(2.2f, 0.35f, NightFactor));
		// one display per turn: each gets 15 pictures a second, the render thread never three at once
		ScreenTimer -= Dt;
		static const bool bNoScreens = FParse::Param(FCommandLine::Get(), TEXT("noscreens"));   // to measure what they cost
		if (ScreenTimer <= 0.f && !bNoScreens)
		{
			ScreenTimer = FMath::Max(ScreenTimer + 1.f / 45.f, 0.f);
			DrawScreen(NextScreen, M);
			NextScreen = (NextScreen + 1) % 3;
		}
	}
}

float UEurofighterRig::ShownMach(const FJetModel& M)
{
	const double Kelvin = FMath::Max(288.15 + 0.0065 * M.PosNed.Z, 200.0), Density = FMath::Pow(Kelvin / 288.15, 4.256);
	return M.IasMs / FMath::Sqrt(Density * 1.4 * 287.05 * Kelvin);
}

void UEurofighterRig::DrawScreen(int32 I, const FJetModel& M)
{
	UTextureRenderTarget2D* Rt = Screens.IsValidIndex(I) ? Screens[I].Get() : nullptr;
	if (!Rt) return;
	float RollDeg, PitchDeg, Heading;
	M.GetEulerDeg(RollDeg, PitchDeg, Heading);
	UCanvas* C = nullptr;
	FVector2D Size;
	FDrawToRenderTargetContext Ctx;
	UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(this, Rt, C, Size, Ctx);
	if (!C) return;
	const FVector2D O(256.f, 256.f);
	Box(C, 0, 0, ScreenPx, ScreenPx, FLinearColor(0.0015f, 0.003f, 0.004f));
	if (I == 0)
	{
		// primary flight display: attitude over the whole picture, tapes for speed and height, compass strip below
		const float PxDeg = 6.4f, Mid = 236.f;
		const FVector2D P(256.f, Mid);
		const float A = FMath::DegreesToRadians(-RollDeg);
		const FVector2D Right(FMath::Cos(A), FMath::Sin(A)), Down(-FMath::Sin(A), FMath::Cos(A));
		const FVector2D Hz = P + Down * FMath::Clamp(PitchDeg * PxDeg, -420.f, 420.f);
		Poly(C, { Hz - Right * 900.f - Down * 1400.f, Hz + Right * 900.f - Down * 1400.f, Hz + Right * 900.f, Hz - Right * 900.f }, FLinearColor(0.010f, 0.075f, 0.23f));
		Poly(C, { Hz - Right * 900.f, Hz + Right * 900.f, Hz + Right * 900.f + Down * 1400.f, Hz - Right * 900.f + Down * 1400.f }, FLinearColor(0.085f, 0.042f, 0.014f));
		Line(C, Hz - Right * 900.f, Hz + Right * 900.f, White, 3.f);
		for (int32 D = -85; D <= 85; D += 5)
		{
			const float Y = (PitchDeg - D) * PxDeg;
			if (D == 0 || FMath::Abs(Y) > 128.f) continue;
			const float W = D % 10 ? 22.f : 50.f;
			Line(C, P + Down * Y - Right * W, P + Down * Y + Right * W, White, 2.f);
			if (D % 10 == 0) for (float Sd : { -1.f, 1.f }) { const FVector2D T = P + Down * Y + Right * (Sd * 70.f); ScreenText(C, FString::FromInt(FMath::Abs(D)), T.X, T.Y, 21.f, White, 1); }
		}
		for (float T : { -60.f, -45.f, -30.f, -20.f, -10.f, 0.f, 10.f, 20.f, 30.f, 45.f, 60.f })
		{
			const FVector2D Dir(FMath::Sin(FMath::DegreesToRadians(T)), -FMath::Cos(FMath::DegreesToRadians(T)));
			Line(C, P + Dir * 156.f, P + Dir * (FMath::Fmod(T, 30.f) == 0.f ? 174.f : 166.f), White, 2.5f);
		}
		const FVector2D Bug(FMath::Sin(A), -FMath::Cos(A)), Side(-Bug.Y, Bug.X);
		Poly(C, { P + Bug * 154.f, P + Bug * 138.f + Side * 10.f, P + Bug * 138.f - Side * 10.f }, Yellow);
		Line(C, P + FVector2D(-92, 0), P + FVector2D(-36, 0), Yellow, 6.f);
		Line(C, P + FVector2D(-36, 0), P + FVector2D(-36, 14), Yellow, 6.f);
		Line(C, P + FVector2D(36, 0), P + FVector2D(92, 0), Yellow, 6.f);
		Line(C, P + FVector2D(36, 0), P + FVector2D(36, 14), Yellow, 6.f);
		Box(C, P.X - 4, P.Y - 4, 8, 8, Yellow);
		const float Vel = M.AlphaDeg * PxDeg;                                      // where the aircraft really flies
		Arc(C, P + FVector2D(0, FMath::Clamp(Vel, -110.f, 110.f)), 11.f, 0.f, 360.f, Green, 3.f);
		auto Tape = [&](float X, float W, float Value, float Step, int32 Big, float Px, bool bLeft)
		{
			Box(C, X, 48, W, 376, Dark);
			const float Edge = bLeft ? X + W : X;
			Line(C, FVector2D(Edge, 48), FVector2D(Edge, 424), White, 2.f);
			const int32 First = FMath::FloorToInt32(Value / Step) - 9;
			for (int32 k = First; k < First + 20; ++k)
			{
				const float Y = Mid - (k * Step - Value) * Px;
				if (k < 0 || Y < 58.f || Y > 414.f) continue;
				const bool bBig = k % Big == 0;
				Line(C, FVector2D(Edge, Y), FVector2D(Edge + (bLeft ? -1.f : 1.f) * (bBig ? 16.f : 9.f), Y), White, 2.f);
				if (bBig && FMath::Abs(Y - Mid) > 30.f) ScreenText(C, FString::Printf(TEXT("%.0f"), k * Step), bLeft ? Edge - 20.f : Edge + 20.f, Y, 21.f, White, bLeft ? 2 : 0);
			}
			Box(C, X - 2, Mid - 24, W + 4, 48, White);
			Box(C, X + 1, Mid - 21, W - 2, 42, FLinearColor(0.f, 0.f, 0.f));
			ScreenText(C, FString::Printf(TEXT("%.0f"), Value), X + W * 0.5f, Mid, 33.f, Green, 1);
		};
		Tape(0.f, 80.f, FMath::Max(0.f, M.IasMs * 1.9438f), 10.f, 5, 2.1f, true);
		Tape(420.f, 92.f, FMath::Max(0.f, float(-M.PosNed.Z) * 3.2808f), 100.f, 5, 0.21f, false);
		Box(C, 0, 0, ScreenPx, 46, Dark);
		ScreenText(C, TEXT("KT"), 40, 24, 24, Cyan, 1);
		ScreenText(C, FString::Printf(TEXT("M %.2f"), ShownMach(M)), 104, 24, 28, White);
		ScreenText(C, FString::Printf(TEXT("%.1f G"), M.LoadFactor), 262, 24, 28, M.LoadFactor > FJetModel::MaxG - 0.5f ? Red : White, 1);
		ScreenText(C, FString::Printf(TEXT("A %.0f"), M.AlphaDeg), 404, 24, 28, M.AlphaDeg > 20.f ? Yellow : White, 2);
		ScreenText(C, TEXT("FT"), 466, 24, 24, Cyan, 1);
		Box(C, 0, 424, ScreenPx, 88, Dark);
		const float Hdg = FMath::Fmod(Heading + 360.f, 360.f);
		for (int32 k = FMath::CeilToInt32((Hdg - 44.f) / 5.f); k <= FMath::FloorToInt32((Hdg + 44.f) / 5.f); ++k)
		{
			const float X = 256.f + (k * 5.f - Hdg) * 5.6f;
			Line(C, FVector2D(X, 426), FVector2D(X, k % 2 ? 434.f : 442.f), White, 2.f);
			if (k % 2 == 0 && FMath::Abs(X - 256.f) > 44.f) ScreenText(C, FString::Printf(TEXT("%02d"), ((k / 2) % 36 + 36) % 36), X, 460, 24, White, 1);
		}
		Box(C, 216, 444, 80, 38, White);
		Box(C, 218, 446, 76, 34, FLinearColor(0.f, 0.f, 0.f));
		ScreenText(C, FString::Printf(TEXT("%03d"), FMath::RoundToInt32(Hdg) % 360), 256, 463, 31, Green, 1);
		const float Climb = -float(M.Attitude.RotateVector(M.VelBody).Z) * 196.85f;
		ScreenText(C, FString::Printf(TEXT("%+.0f FT/MIN"), FMath::RoundToFloat(Climb / 100.f) * 100.f), 504, 494, 22, White, 2);
		ScreenText(C, TEXT("KURS"), 8, 494, 22, Cyan);
	}
	else if (I == 1)
	{
		// moving map, north up; the island colour map covers +-5040 m, u = north, v = east (like the landscape)
		const float Range = M.IasMs > 130.f ? 5000.f : 2500.f;                       // metres from the centre to the edge
		const double N = M.PosNed.X, E = M.PosNed.Y;
		if (MapTexture && MapTexture->GetResource())
		{
			Pen.Flush(C);
			auto Uv = [&](float Sx, float Sy) { return FVector2D((N - Sy * Range + 5040.0) / 10080.0, (E + Sx * Range + 5040.0) / 10080.0); };
			const FLinearColor Tint(0.8f, 0.8f, 0.8f);
			const FVector2D P[4] = { FVector2D(0, 0), FVector2D(ScreenPx, 0), FVector2D(ScreenPx, ScreenPx), FVector2D(0, ScreenPx) };
			const FVector2D U[4] = { Uv(-1, -1), Uv(1, -1), Uv(1, 1), Uv(-1, 1) };
			for (int32 k = 0; k < 2; ++k)
			{
				FCanvasTriangleItem T(P[0], P[k + 1], P[k + 2], U[0], U[k + 1], U[k + 2], MapTexture->GetResource());
				T.SetColor(Tint);
				C->DrawItem(T);
			}
		}
		auto At = [&](double Pn, double Pe) { return O + FVector2D((Pe - E) / Range, -(Pn - N) / Range) * 256.0; };
		// runway: centre (-650, -2700), heading 30 deg, 1300 m
		const FVector2D Dir(FMath::Cos(FMath::DegreesToRadians(30.0)), FMath::Sin(FMath::DegreesToRadians(30.0)));
		Line(C, At(-650 - Dir.X * 650, -2700 - Dir.Y * 650), At(-650 + Dir.X * 650, -2700 + Dir.Y * 650), FLinearColor::White, 7.f);
		const FLinearColor Ring(0.42f, 0.50f, 0.52f);
		Arc(C, O, 100.f, 0.f, 360.f, Ring, 1.5f);
		Arc(C, O, 200.f, 0.f, 360.f, Ring, 2.f);
		for (int32 k = 0; k < 36; ++k)
		{
			const double G = FMath::DegreesToRadians(k * 10.0);
			const FVector2D U(FMath::Sin(G), -FMath::Cos(G));
			Line(C, O + U * (k % 3 ? 193.f : 186.f), O + U * 200.f, White, k % 3 ? 1.5f : 2.5f);
			if (k % 9 == 0) ScreenText(C, k == 0 ? TEXT("N") : k == 9 ? TEXT("O") : k == 18 ? TEXT("S") : TEXT("W"), O.X + U.X * 172.f, O.Y + U.Y * 172.f, 27, k ? White : Yellow, 1);
		}
		// approach paths of both runway directions and the bearing to the airfield
		for (double S : { -1.0, 1.0 }) Line(C, At(-650 + Dir.X * 650 * S, -2700 + Dir.Y * 650 * S), At(-650 + Dir.X * 3600 * S, -2700 + Dir.Y * 3600 * S), Cyan, 1.5f);
		{
			FVector2D To = At(-650, -2700) - O;
			if (To.Size() > 210.0) { To = To.GetSafeNormal(); const FVector2D Sd(-To.Y, To.X); Poly(C, { O + To * 226.f, O + To * 204.f + Sd * 10.f, O + To * 204.f - Sd * 10.f }, Cyan); }
		}
		const double Hr = FMath::DegreesToRadians(double(Heading));
		const FVector2D F(FMath::Sin(Hr), -FMath::Cos(Hr)), Rt2(-F.Y, F.X);
		Line(C, O, O + F * 230.f, Yellow, 1.5f);
		Poly(C, { O + F * 22.f, O - F * 16.f + Rt2 * 15.f, O - F * 8.f, O - F * 16.f - Rt2 * 15.f }, Yellow);
		Box(C, 0, 0, ScreenPx, 46, Dark);
		ScreenText(C, FString::Printf(TEXT("KURS %03d"), FMath::RoundToInt(Heading + 360.f) % 360), 12, 23, 30, Green);
		ScreenText(C, FString::Printf(TEXT("%.0f KM"), Range * 0.001f), 500, 23, 30, Cyan, 2);
		const FVector2D ToRwy(-650.0 - N, -2700.0 - E);
		const float RwyKm = float(ToRwy.Size()) * 0.001f, Speed = FMath::Max(1.f, float(M.VelBody.Size()));
		const int32 Eta = FMath::Min(5999, FMath::RoundToInt32(RwyKm * 1000.f / Speed));
		Box(C, 0, 428, ScreenPx, 84, Dark);
		ScreenText(C, FString::Printf(TEXT("GS %.0f KT"), Speed * 1.9438f), 12, 450, 25, White);
		ScreenText(C, FString::Printf(TEXT("ZEIT %d:%02d"), Eta / 60, Eta % 60), 500, 450, 25, White, 2);
		ScreenText(C, FString::Printf(TEXT("PISTE %03d   %.1f KM"), FMath::RoundToInt32(FMath::RadiansToDegrees(FMath::Atan2(ToRwy.Y, ToRwy.X)) + 360.0) % 360, ToRwy.Size() * 0.001), 256, 491, 28, White, 1);
	}
	else
	{
		// engines above, their values as a table, fuel by tank, state of the systems
		const float G = M.GearActual, Ab = M.Afterburner;
		const FLinearColor Col = Ab > 0.05f ? Yellow : Green, Edge(0.10f, 0.13f, 0.145f);
		for (int32 E = 0; E < 2; ++E)
		{
			const FVector2D Q(E ? 402.f : 110.f, 86.f);
			const float N = M.EngineRpm - (E ? 0.6f : 0.f), T = FMath::Clamp((N - 40.f) / 65.f, 0.f, 1.f);
			Arc(C, Q, 70.f, -135.f, 135.f, Edge, 12.f);
			Arc(C, Q, 70.f, 112.f, 135.f, Red, 12.f);
			Arc(C, Q, 70.f, -135.f, -135.f + 270.f * T, Col, 12.f);
			ScreenText(C, FString::Printf(TEXT("%.0f"), N), Q.X, Q.Y, 50, Col, 1);
			ScreenText(C, E ? TEXT("R") : TEXT("L"), Q.X, Q.Y + 46.f, 26, Cyan, 1);
			const float X = E ? 402.f : 110.f, Dl = E ? 1.f : 0.f;
			const float Vals[4] = { 420.f + 380.f * M.Spool + 90.f * Ab - 4.f * Dl, 12.f + 62.f * M.Spool + 158.f * Ab - Dl, 38.f + 22.f * M.Spool - Dl, 32.f - 10.f * M.Spool + 68.f * Ab };
			for (int32 k = 0; k < 4; ++k) ScreenText(C, FString::Printf(TEXT("%.0f"), Vals[k]), X, 172.f + k * 29.f, 27, k == 0 && Vals[0] > 850.f ? Yellow : Green, 1);
		}
		ScreenText(C, TEXT("N %"), 256, 86, 26, White, 1);
		const TCHAR* Names[4] = { TEXT("TGT °C"), TEXT("KG/MIN"), TEXT("ÖL PSI"), TEXT("DÜSE %") };
		for (int32 k = 0; k < 4; ++k) ScreenText(C, Names[k], 256, 172.f + k * 29.f, 24, White, 1);
		Line(C, FVector2D(12, 280), FVector2D(500, 280), Edge, 2.5f);
		// 5000 kg in the fuselage and two wing tanks: the wings run dry first
		ScreenText(C, TEXT("KRAFTSTOFF"), 14, 302, 24, White);
		ScreenText(C, FString::Printf(TEXT("%d KG"), FMath::RoundToInt32(Fuel * 0.01f) * 100), 498, 302, 30, Fuel < 800.f ? Red : Green, 2);
		const float Wing = FMath::Clamp((Fuel - 2600.f) / 2400.f, 0.f, 1.f), Body = FMath::Clamp(Fuel / 2600.f, 0.f, 1.f);
		for (int32 k = 0; k < 3; ++k)
		{
			const float X = k == 0 ? 14.f : k == 1 ? 136.f : 392.f, W = k == 1 ? 240.f : 106.f, Part = k == 1 ? Body : Wing;
			Box(C, X, 322, W, 26, Edge);
			Box(C, X + 2, 324, (W - 4) * Part, 22, k == 1 && Part < 0.3f ? Red : FLinearColor(0.03f, 0.40f, 0.09f));
			ScreenText(C, k == 0 ? TEXT("FL L") : k == 1 ? TEXT("RUMPF") : TEXT("FL R"), X + W * 0.5f, 335, 21, White, 1);
		}
		Line(C, FVector2D(12, 362), FVector2D(500, 362), Edge, 2.5f);
		auto State = [&](int32 k, const TCHAR* K, const TCHAR* V, const FLinearColor& On)
		{
			const float X = 14.f + (k % 3) * 164.f, Y = 374.f + (k / 3) * 68.f;
			Box(C, X, Y, 156, 60, Edge);
			Box(C, X + 2, Y + 2, 152, 56, FLinearColor(0.006f, 0.010f, 0.012f));
			ScreenText(C, K, X + 78.f, Y + 17.f, 20, White, 1);
			ScreenText(C, V, X + 78.f, Y + 42.f, 27, On, 1);
		};
		State(0, TEXT("FAHRWERK"), G > 0.99f ? TEXT("UNTEN") : G < 0.01f ? TEXT("OBEN") : TEXT("LÄUFT"), G > 0.01f && G < 0.99f ? Yellow : Green);
		State(1, TEXT("BREMSE"), M.AirbrakeActual > 0.02f ? TEXT("OFFEN") : TEXT("ZU"), M.AirbrakeActual > 0.02f ? Yellow : Green);
		State(2, TEXT("NACHBR."), Ab > 0.05f ? TEXT("AN") : TEXT("AUS"), Ab > 0.05f ? Yellow : Green);
		State(3, TEXT("HYD BAR"), TEXT("280 280"), Green);
		State(4, TEXT("GEN"), TEXT("L  R"), Green);
		State(5, TEXT("FCS"), TEXT("1 2 3 4"), Green);
	}
	Pen.Flush(C);
	for (const FQueuedText& T : Texts) DrawQueuedText(C, T.S, T.X, T.Y, T.Px, T.Col, T.Align);
	Texts.Reset();
	UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, Ctx);
}

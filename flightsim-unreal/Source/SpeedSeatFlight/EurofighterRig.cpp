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
		DoorML, DoorMR, DoorNL, DoorNR, GearLamps, HudGlass, CanopyIn, Canopy, LegDoorL, LegDoorR, WheelL, WheelR, WheelN, Haze, NumParts };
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
	};

	/** Folder below /Game/Flight with the parts; -efdir=... shows a trial version from a folder of its own (build_level.py, SSF_EF_DIR). */
	FString PartsDir()
	{
		FString Dir = TEXT("Eurofighter");
		FParse::Value(FCommandLine::Get(), TEXT("efdir="), Dir);
		return Dir;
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
			T2->BlockOnAnyAsyncBuild();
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
	// the doors open first, then the legs come out of the bays
	const float Open = FMath::SmoothStep(0.f, 0.25f, M.GearActual), Up = 1.f - FMath::SmoothStep(0.18f, 1.f, M.GearActual);
	const float OpenMain = Open * (1.f - FMath::SmoothStep(0.90f, 1.f, M.GearActual));      // the inner doors shut again behind the legs
	Hinge(DoorML, -86.f * OpenMain);
	Hinge(DoorMR, 86.f * OpenMain);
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
		const float Locked = FMath::SmoothStep(0.92f, 1.f, M.GearActual);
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
	for (int32 i : { int32(GearL), int32(GearR), int32(GearN), int32(WheelL), int32(WheelR), int32(WheelN) }) Parts[i]->SetVisibility(M.GearActual > 0.10f);
	// the grips run along the slot of the console, from LEER to NB
	Turn(ThrottleGrip, FVector(0, 1, 0), (M.Controls.Throttle - 0.5f) * 16.f);
	Parts[ThrottleGrip]->SetRelativeLocation(Defs[ThrottleGrip].Loc + FVector(FMath::Lerp(-7.5f, 10.5f, M.Controls.Throttle), 0.f, 0.f));

	Parts[Pilot]->SetVisibility(!bCockpitView);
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
		// attitude: sky and ground as two polygons clipped to the circle
		const float R = 172.f, PxDeg = 5.2f;
		const float A = FMath::DegreesToRadians(-RollDeg);
		const FVector2D Right(FMath::Cos(A), FMath::Sin(A)), Down(-FMath::Sin(A), FMath::Cos(A));
		const float H = FMath::Clamp(PitchDeg * PxDeg, -R * 0.96f, R * 0.96f);        // horizon below the centre with the nose up
		const float Half = FMath::Acos(H / R);
		TArray<FVector2D> Sky, Ground;
		for (int32 k = 0; k <= 32; ++k)
		{
			const float G = FMath::Lerp(-Half, Half, k / 32.f);                       // around "down"
			Ground.Add(O + (Down * FMath::Cos(G) + Right * FMath::Sin(G)) * R);
			const float S = FMath::Lerp(Half, 2.f * PI - Half, k / 32.f);
			Sky.Add(O + (Down * FMath::Cos(S) + Right * FMath::Sin(S)) * R);
		}
		Poly(C, Sky, FLinearColor(0.012f, 0.105f, 0.30f));
		Poly(C, Ground, FLinearColor(0.115f, 0.055f, 0.016f));
		for (int32 D = -80; D <= 80; D += 10)
		{
			const float Y = (PitchDeg - D) * PxDeg;
			if (FMath::Abs(Y) > R - 24.f) continue;
			const float W = D == 0 ? FMath::Sqrt(R * R - Y * Y) : 46.f;
			Line(C, O + Down * Y - Right * W, O + Down * Y + Right * W, White, D == 0 ? 3.f : 2.f);
			if (D) { const FVector2D T = O + Down * Y + Right * 66.f; ScreenText(C, FString::FromInt(FMath::Abs(D)), T.X, T.Y, 20.f, White, 1); }
		}
		Arc(C, O, R, 0.f, 360.f, White, 2.f);
		for (float T : { -60.f, -30.f, -20.f, -10.f, 0.f, 10.f, 20.f, 30.f, 60.f })
		{
			const FVector2D Dir(FMath::Sin(FMath::DegreesToRadians(T)), -FMath::Cos(FMath::DegreesToRadians(T)));
			Line(C, O + Dir * R, O + Dir * (R + (FMath::Fmod(T, 30.f) == 0.f ? 18.f : 10.f)), White, 2.f);
		}
		const FVector2D Bug(FMath::Sin(A), -FMath::Cos(A));
		Line(C, O + Bug * (R - 22.f), O + Bug * R, Yellow, 6.f);
		Line(C, O + FVector2D(-90, 0), O + FVector2D(-30, 0), Yellow, 5.f);
		Line(C, O + FVector2D(30, 0), O + FVector2D(90, 0), Yellow, 5.f);
		Box(C, O.X - 3, O.Y - 3, 6, 6, Yellow);
		ScreenText(C, FString::Printf(TEXT("%.0f kt"), M.IasMs * 1.9438f), 14, 28, 34, Green);
		ScreenText(C, FString::Printf(TEXT("%.0f ft"), -M.PosNed.Z * 3.2808f), 498, 28, 34, Green, 2);
		ScreenText(C, FString::Printf(TEXT("M %.2f"), ShownMach(M)), 14, 484, 30, White);
		ScreenText(C, FString::Printf(TEXT("%.1f g"), M.LoadFactor), 498, 484, 30, M.LoadFactor > 7.5f ? Red : White, 2);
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
		for (float Rr : { 102.4f, 204.8f }) Arc(C, O, Rr, 0.f, 360.f, FLinearColor(0.25f, 0.3f, 0.32f), 1.5f);
		const double Hr = FMath::DegreesToRadians(double(Heading));
		const FVector2D F(FMath::Sin(Hr), -FMath::Cos(Hr)), Rt2(-F.Y, F.X);
		Line(C, O, O + F * 230.f, Yellow, 1.5f);
		Poly(C, { O + F * 22.f, O - F * 16.f + Rt2 * 15.f, O - F * 8.f, O - F * 16.f - Rt2 * 15.f }, Yellow);
		Box(C, 0, 0, ScreenPx, 46, Dark);
		ScreenText(C, FString::Printf(TEXT("KURS %03d"), FMath::RoundToInt(Heading + 360.f) % 360), 12, 23, 30, Green);
		ScreenText(C, FString::Printf(TEXT("%.0f KM"), Range * 0.001f), 500, 23, 30, Cyan, 2);
		const FVector2D ToRwy(-650.0 - N, -2700.0 - E);
		Box(C, 0, 470, ScreenPx, 42, Dark);
		ScreenText(C, FString::Printf(TEXT("PISTE %03d   %.1f KM"), FMath::RoundToInt32(FMath::RadiansToDegrees(FMath::Atan2(ToRwy.Y, ToRwy.X)) + 360.0) % 360, ToRwy.Size() * 0.001), 256, 491, 28, White, 1);
	}
	else
	{
		ScreenText(C, TEXT("TRIEBWERK"), 256, 22, 26, Cyan, 1);
		for (int32 E = 0; E < 2; ++E)
		{
			const FVector2D Q(E ? 372.f : 140.f, 142.f);
			const float N = M.EngineRpm - (E ? 0.6f : 0.f);
			const float T = FMath::Clamp((N - 40.f) / 65.f, 0.f, 1.f);
			const FLinearColor Col = M.Afterburner > 0.05f ? Yellow : Green;
			Arc(C, Q, 76.f, -135.f, 135.f, Grey, 11.f);
			Arc(C, Q, 76.f, -135.f, -135.f + 270.f * T, Col, 11.f);
			ScreenText(C, FString::Printf(TEXT("%.0f"), N), Q.X, Q.Y - 2.f, 50, Col, 1);
			ScreenText(C, TEXT("% N"), Q.X, Q.Y + 36.f, 20, White, 1);
			ScreenText(C, FString::Printf(TEXT("TGT %.0f"), 420.f + 380.f * M.Spool + 90.f * M.Afterburner), Q.X, 246, 26, Col, 1);
		}
		Line(C, FVector2D(30, 274), FVector2D(482, 274), Grey, 2.f);
		ScreenText(C, TEXT("KRAFTSTOFF"), 36, 300, 24, White);
		ScreenText(C, FString::Printf(TEXT("%d KG"), FMath::RoundToInt32(Fuel * 0.01f) * 100), 476, 300, 28, Fuel < 800.f ? Red : Green, 2);
		Box(C, 36, 322, 440, 14, Grey);
		Box(C, 36, 322, 440.f * Fuel / 5000.f, 14, Fuel < 800.f ? Red : Green);
		auto Row = [&](float Y, const TCHAR* K, const TCHAR* V, const FLinearColor& Col) { ScreenText(C, K, 36, Y, 26, White); ScreenText(C, V, 476, Y, 28, Col, 2); };
		const float G = M.GearActual;
		Row(372, TEXT("FAHRWERK"), G > 0.99f ? TEXT("UNTEN") : G < 0.01f ? TEXT("OBEN") : TEXT("LÄUFT"), G > 0.01f && G < 0.99f ? Yellow : Green);
		Row(414, TEXT("LUFTBREMSE"), M.AirbrakeActual > 0.02f ? TEXT("OFFEN") : TEXT("ZU"), M.AirbrakeActual > 0.02f ? Yellow : Green);
		Row(456, TEXT("NACHBRENNER"), M.Afterburner > 0.05f ? TEXT("AN") : TEXT("AUS"), M.Afterburner > 0.05f ? Yellow : Green);
	}
	Pen.Flush(C);
	for (const FQueuedText& T : Texts) DrawQueuedText(C, T.S, T.X, T.Y, T.Px, T.Col, T.Align);
	Texts.Reset();
	UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, Ctx);
}

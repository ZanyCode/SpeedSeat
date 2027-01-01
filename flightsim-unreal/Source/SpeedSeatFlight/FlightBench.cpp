#include "FlightBench.h"
#include "CessnaPawn.h"
#include "FlightDayNight.h"
#include "FlightGameMode.h"
#include "FlightHUD.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMemory.h"
#include "HAL/PlatformMisc.h"
#include "IslandScatter.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ProfilingDebugging/MiscTrace.h"
#include "RenderCore.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "RHIGlobals.h"
#include "RHIStats.h"
#include "ShaderCompiler.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "UnrealClient.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UObjectIterator.h"
#include "Components/DecalComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "FieldGrass.h"
#include "Materials/Material.h"
#if PLATFORM_WINDOWS
#include "Windows/WindowsHWrapper.h"
#endif

namespace
{
	constexpr float RouteStep = 20.f, RouteSpeed = 65.f;
	/** Rain forest, slope, village; about 3 km = 45 s. */
	const FVector2D RoutePoints[] = { { 250, 550 }, { -350, 30 }, { -1200, -500 }, { -2150, -930 }, { -2650, -1200 } };

	/** (FPlatformMisc::IsRunningOnBattery only tells whether there is a battery.) */
	bool OnBattery()
	{
#if PLATFORM_WINDOWS
		SYSTEM_POWER_STATUS S;
		return ::GetSystemPowerStatus(&S) && S.ACLineStatus == 0;
#else
		return false;
#endif
	}

	const TCHAR* PresetName(int32 P)
	{
		static const TCHAR* N[] = { TEXT("Niedrig"), TEXT("Mittel"), TEXT("Hoch"), TEXT("Episch"), TEXT("Kino") };
		return N[FMath::Clamp(P, 0, 4)];
	}
}

bool FFlightBench::Active()
{
	static const bool b = FParse::Param(FCommandLine::Get(), TEXT("bench"));
	return b;
}

double FFlightBench::ProcessAge()
{
#if PLATFORM_WINDOWS
	FILETIME Born, Exit, Kernel, User, Now;
	if (::GetProcessTimes(::GetCurrentProcess(), &Born, &Exit, &Kernel, &User))
	{
		::GetSystemTimeAsFileTime(&Now);
		auto Ticks = [](const FILETIME& F) { return (int64(F.dwHighDateTime) << 32) | F.dwLowDateTime; };
		return double(Ticks(Now) - Ticks(Born)) * 1e-7;
	}
#endif
	return FPlatformTime::Seconds() - GStartTime;
}

FFlightBench::FFlightBench()
{
	auto View = [this](const TCHAR* Name, const TCHAR* Line) { FScene S; S.Name = Name; S.View = Line; Scenes.Add(S); };
	auto Drive = [this](const TCHAR* Name, EKind Kind, float Seconds, FVector2D Place = FVector2D::ZeroVector, float Heading = 0.f)
	{
		FScene S; S.Name = Name; S.Kind = Kind; S.Settle = Kind == EKind::Jeep ? 3.f : 0.f; S.Seconds = Seconds; S.Place = Place; S.Heading = Heading;
		Scenes.Add(S);
	};
	const float Fly = 45.f;
	Drive(TEXT("Flug 1 Wald-Dorf"), EKind::Flight, Fly);      // first, so that it shows the hitches right after the start
	// Tools/shots/review/perf10.txt
	View(TEXT("Lagune"), TEXT("lagune, -3058, -3470, 148, 40, -8, 62, -3020, -3440, 140, 38, 18"));
	View(TEXT("Cockpit Anflug"), TEXT("cockpit, 0, 0, 0, 0, -8, 80, -1350, -3100, 90, 30, 0"));
	View(TEXT("Dorf"), TEXT("dorf, -2140, -1510, 45, 112, -8, 70"));
	View(TEXT("Wasserfall"), TEXT("wasserfall, -350, -323, 98, 58, -6, 70"));
	View(TEXT("Vulkan"), TEXT("vulkan, -900, -300, 900, 38, -24, 70"));
	View(TEXT("Galeone"), TEXT("galeone, -4150, -1300, 60, -90, -10, 70"));
	View(TEXT("Piste Daemmerung"), TEXT("piste@18.45, -1400, -3150, 60, 30, -6, 70, -1250, -3060, 50, 30, 0"));
	View(TEXT("Sonnenuntergang"), TEXT("abend@17.95, -2600, -4300, 120, 265, -3, 70, -2480, -4420, 110, 265, -8"));
	View(TEXT("Dorf Nacht"), TEXT("nacht@21.5, -2480, -700, 70, -68, -13, 70"));
	View(TEXT("Wald Boden"), TEXT("wald, -200, 500, 312.97, 60, 2, 70"));
	Drive(TEXT("Jeep Wald A"), EKind::Jeep, 17.f, FVector2D(150, -300), 616.f);
	Drive(TEXT("Jeep Wald B"), EKind::Jeep, 17.f, FVector2D(-600, 300), 693.f);
	// the military island (Saved/Overhaul/fort/perf1)
	View(TEXT("Tormenta Anflug"), TEXT("fort_anflug_west, 600, 8900, 300, 90, -9, 70"));
	View(TEXT("Tormenta Flugplatz"), TEXT("fb_airfield_air, 490, 10960, 95, 65.9, -8.7, 62"));
	View(TEXT("Tormenta Hof"), TEXT("fl_hof@9.5, 1068, 11476, 23.7, 106, -4, 88"));
	View(TEXT("Tormenta Kantine"), TEXT("fl_essen@12.7, 1010, 11113, 23.7, 129, -5, 70"));
	Drive(TEXT("Flug 2 Wald-Dorf"), EKind::Flight, Fly);
	// last, because it is an experiment: the same view twice, the second time without the wait of FlightRhi.cpp
	const FString Village = TEXT("dorf, -2140, -1510, 45, 112, -8, 70");
	View(TEXT("Dorf Vergleich"), *Village);
	View(TEXT("Dorf ohne Warten"), *Village);
	Scenes.Last().bFastReadback = true;
	FString Only;
	if (FParse::Value(FCommandLine::Get(), TEXT("benchonly="), Only))
	{
		// the other places of JeepCheck.cpp, only when asked for (-benchonly=Platz)
		Drive(TEXT("Platz 5"), EKind::Jeep, 9.f, FVector2D(1200, 400), 770.f);
		Drive(TEXT("Platz 6"), EKind::Jeep, 9.f, FVector2D(-1200, -600), 847.f);
		Drive(TEXT("Platz 7"), EKind::Jeep, 9.f, FVector2D(1500, -900), 924.f);
		View(TEXT("Krater"), TEXT("krater, 480, 780, 560, 45, -16, 70"));
		// the dearest views of the island of 27 December (Saved/Overhaul/island/i7low)
		View(TEXT("Neu Lava"), TEXT("lava, 940, 885, 512.35, 34, -10, 60"));
		View(TEXT("Neu Waldtal"), TEXT("waldtal, -200, 300, 306.86, 60, -12, 70"));
		View(TEXT("Neu Savanne"), TEXT("savanne, 1090, -2000, 89.03, 200, -12, 70"));
		View(TEXT("Neu Savanne Boden"), TEXT("savanneboden, 1090, -2000, 30.83, 200, -3, 70"));
		View(TEXT("Neu Mangroven"), TEXT("mangroven, -2850, -1185, 1.80, 15, 3, 70"));
		View(TEXT("Neu Palmenstrand"), TEXT("palmen, -1660, 3220, 3.68, 30, 4, 70"));
		View(TEXT("Neu Piste"), TEXT("pisteboden, -1150, -2990, 7.79, 30, 0, 75"));
		View(TEXT("Neu Strasse"), TEXT("strasse, -2330, -1060, 5.65, -68, 0, 75"));
		View(TEXT("Neu Landzunge"), TEXT("landzunge, -4300, -900, 300, 40, -20, 70"));
		View(TEXT("Neu Waldflug"), TEXT("waldflug, -681, -125, 520, 38.7, -10, 60"));
		View(TEXT("Neu Wolken"), TEXT("wolken, -2600, -3900, 600, 60, 8, 70"));
		View(TEXT("Neu Wolken nah"), TEXT("wolkennah@17.6, -2600, -3900, 1500, 240, 0, 75"));      // flies past their edges: the finest steps through the clouds
		View(TEXT("Neu Abend"), TEXT("abendrot@18.45, -2140, -1510, 45, 112, -8, 70"));
		View(TEXT("Meer offen"), TEXT("offen, -4400, -4300, 12, 225, -4, 70"));
		View(TEXT("Meer Riff"), TEXT("riff, -3600, -2500, 350, 60, -25, 70"));
		View(TEXT("Meer Brandung"), TEXT("brandung, -2290, -1378, 1.87, -6, -7, 70"));
		View(TEXT("Flaschenpost"), TEXT("flasche, 2498, -906, 2.3, 70, -17.9, 60"));
		TArray<FString> Parts;
		Only.ParseIntoArray(Parts, TEXT("+"));
		Scenes.RemoveAll([&](const FScene& S) { return !Parts.ContainsByPredicate([&](const FString& P) { return S.Name.Contains(P); }); });
	}
	// -benchvars=r.Foo=1,r.Bar=0: every scene again with each of these, one at a time, to see in one run what they are worth
	FString Vars;
	if (FParse::Value(FCommandLine::Get(), TEXT("benchvars="), Vars, false))
	{
		TArray<FString> Parts;
		Vars.ParseIntoArray(Parts, TEXT(","));
		const TArray<FScene> Plain = MoveTemp(Scenes);
		Scenes.Reset();
		for (const FScene& S : Plain)
		{
			Scenes.Add(S);
			for (const FString& P : Parts)
			{
				FScene V = S;
				if (!P.Split(TEXT("="), &V.Variable, &V.Value)) continue;
				V.Name = P;
				Scenes.Add(V);
			}
			Scenes.Add(S);      // and once more without: how much the numbers wander by themselves
		}
	}
	FParse::Value(FCommandLine::Get(), TEXT("gfx="), Preset);
	if (!FParse::Value(FCommandLine::Get(), TEXT("benchfile="), Path))
	{
		// next to the start file of the packaged game
		Path = FPaths::Combine(FPlatformProperties::RequiresCookedData() ? FPaths::RootDir() : FPaths::ProjectSavedDir(), TEXT("Benchmark-Ergebnis.txt"));
	}
	Path = FPaths::ConvertRelativePathToFull(Path);
}

void FFlightBench::Close()
{
	if (Times.Num() == 0) return;
	const double N = Times.Num();
	FResult R = Sum;
	R.Scene = Index;
	R.Preset = Preset;
	R.Frames = Times.Num();
	R.Way = WayM;
	R.Percent = FFlightGraphics::GetResolutionScale();
	for (double* V : { &R.Game, &R.Render, &R.Rhi, &R.Gpu, &R.Draws, &R.Tris }) *V /= N;
	R.Fps = N / FMath::Max(R.Time, 1e-6);
	// 1 % low: the average of the slowest hundredth of the frames
	Times.Sort([](float A, float B) { return A > B; });
	const int32 Slow = FMath::Max(1, Times.Num() / 100);
	double T = 0;
	for (int32 i = 0; i < Slow; ++i) T += Times[i];
	R.Low = Slow / FMath::Max(T, 1e-6);
	R.Worst = Times[0] * 1000.0;
	Results.Add(R);
	UE_LOG(LogTemp, Display, TEXT("Bench %s %s: %.1f fps, low %.1f, worst %.0f ms, game %.1f render %.1f rhi %.1f gpu %.1f ms, %.0f draws, %.0f k triangles, %.0f m"), PresetName(Preset), *Scenes[Index].Name,
		R.Fps, R.Low, R.Worst, R.Game, R.Render, R.Rhi, R.Gpu, R.Draws, R.Tris / 1000.0, R.Way);
	Write(false);
}

bool FFlightBench::Frame(double Real)
{
	if (Finished()) return false;
	if (++Ticks == 3) FirstFrame = ProcessAge();      // two frames of the game have been handed over
	if (Ticks <= 3) { SceneTime = 0; return Ticks == 1; }
	if (FirstMinute < 60.0 && Index == 0 && !bSecondPass)      // only the first scene: later the camera jumps
	{
		FirstMinute += Real;
		Over50 += Real > 0.05;
		Over100 += Real > 0.1;
		Over250 += Real > 0.25;
		if (Real > FirstMinuteWorst) { FirstMinuteWorst = Real; FirstMinuteWorstAt = FirstMinute; }
	}
	SceneTime += Real;
	static bool bShot = !FParse::Param(FCommandLine::Get(), TEXT("benchshot"));      // one picture with the progress text, for checks
	if (!bShot && SceneTime > 2.0)
	{
		bShot = true;
		FScreenshotRequest::RequestScreenshot(Path + TEXT(".png"), true, false);
	}
	const FScene& S = Scenes[Index];
	// -benchprofile: eight times a second the time of every pass on the graphics card into the log (development builds);
	// -benchjump: and every frame right after the jump to a scene
	static const bool bProfile = FParse::Param(FCommandLine::Get(), TEXT("benchprofile"));
	static const bool bJump = FParse::Param(FCommandLine::Get(), TEXT("benchjump"));
	if (bJump && SceneTime < 0.4 && GEngine) GEngine->Exec(nullptr, TEXT("ProfileGPU"));
	if (SceneTime > S.Settle)
	{
		if (bProfile && GEngine && int32(SceneTime * 8.0) != int32((SceneTime - Real) * 8.0)) GEngine->Exec(nullptr, TEXT("ProfileGPU"));
		// a region per scene for Unreal Insights (-trace=...)
		if (Times.Num() == 0) { TRACE_BEGIN_REGION(*FString::Printf(TEXT("%s %s"), PresetName(Preset), *S.Name)); }
		Times.Add(float(Real));
		Sum.Time += Real;
		Sum.Game += FPlatformTime::ToMilliseconds(GGameThreadTime);
		Sum.Render += FPlatformTime::ToMilliseconds(GRenderThreadTime);
		Sum.Rhi += FPlatformTime::ToMilliseconds(GRHIThreadTime);
		Sum.Gpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		Sum.Draws += GNumDrawCallsRHI[0];
		Sum.Tris += GNumPrimitivesDrawnRHI[0];
	}
	if (SceneTime < S.Settle + S.Seconds) return false;
	TRACE_END_REGION(*FString::Printf(TEXT("%s %s"), PresetName(Preset), *S.Name));
	Close();
	Times.Reset();
	Sum = FResult();
	SceneTime = 0;
	WayM = 0;
	if (++Index < Scenes.Num()) return true;
	if (!bSecondPass && Preset == 0 && Results.Num() > 0 && !FParse::Param(FCommandLine::Get(), TEXT("benchonepass")))
	{
		double T = 0, N = 0;
		for (const FResult& R : Results) { T += R.Time; N += R.Frames; }
		if (N / T >= 50.0)
		{
			bSecondPass = true;
			Preset = 1;
			// the first flight is about the start of the game; its first scene now waits until the forest is planted again
			const int32 Gone = Scenes.RemoveAll([](const FScene& X) { return X.Name.StartsWith(TEXT("Flug 1")); });
			for (FResult& R : Results) R.Scene -= Gone;      // -1 = the removed one
			Index = 0;
			if (Scenes.Num() > 0) Scenes[0].Settle += 6.f;
			return true;
		}
	}
	Write(true);
	return true;
}

/** For -benchvars=hide=...: trees (drawn across the whole island), plants (the rest of the scatter), meadow (FieldGrass), grass
 *  (ground cover around the camera), props (houses, gardens, everything else placed in numbers), land; or by path: mesh:<part>,
 *  mat:<part> (everything with such a material), decal:<part of the material's path>. Hides only what is visible, an empty name
 *  shows it again. */
static void HideGroup(const FString& Group)
{
	static TArray<TWeakObjectPtr<USceneComponent>> Hidden;
	for (const TWeakObjectPtr<USceneComponent>& C : Hidden)
	{
		if (C.IsValid()) C->SetVisibility(true);
	}
	Hidden.Reset();
	if (Group.IsEmpty()) return;
	FString Kind, Part;
	const bool bPath = Group.Split(TEXT(":"), &Kind, &Part);
	auto Hide = [](USceneComponent* C) { if (C->GetVisibleFlag()) { C->SetVisibility(false); Hidden.Add(C); } };
	auto InGame = [](const UActorComponent* C) { return C->GetOwner() && C->GetWorld() && C->GetWorld()->IsGameWorld(); };
	if (Kind == TEXT("decal"))
	{
		for (TObjectIterator<UDecalComponent> It; It; ++It)
		{
			if (InGame(*It) && It->GetDecalMaterial() && It->GetDecalMaterial()->GetPathName().Contains(Part)) Hide(*It);
		}
	}
	else for (TObjectIterator<UPrimitiveComponent> It; It; ++It)
	{
		if (!InGame(*It)) continue;
		if (bPath)
		{
			bool bHit = false;
			if (Kind == TEXT("mesh"))
			{
				const UStaticMeshComponent* M = Cast<UStaticMeshComponent>(*It);
				bHit = M && M->GetStaticMesh() && M->GetStaticMesh()->GetPathName().Contains(Part);
			}
			else for (int32 i = 0; i < It->GetNumMaterials() && !bHit; ++i) bHit = It->GetMaterial(i) && It->GetMaterial(i)->GetPathName().Contains(Part);
			if (bHit) Hide(*It);
			continue;
		}
		const AActor* Owner = It->GetOwner();
		const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(*It);
		const TCHAR* G = nullptr;
		if (Owner->IsA<AIslandScatter>()) G = I && I->InstanceEndCullDistance >= 800000 ? TEXT("trees") : TEXT("plants");
		else if (Owner->IsA<AFieldGrass>()) G = TEXT("meadow");
		else if (Owner->GetClass()->GetName().StartsWith(TEXT("Landscape"))) G = I ? TEXT("grass") : TEXT("land");
		else if (I) G = TEXT("props");
		if (G && Group == G) Hide(*It);
	}
	UE_LOG(LogTemp, Display, TEXT("Bench hide %s: %d components"), *Group, Hidden.Num());
}

/** For -benchvars=plain=<part of a material's path>: such materials become the engine's grey one, to see what the shader costs;
 *  -benchvars=swap=<part>><path of another material>: that one instead. */
static void PlainMaterial(const FString& What)
{
	FString Part = What, Other;
	What.Split(TEXT(">"), &Part, &Other);
	struct FSlot { TWeakObjectPtr<UPrimitiveComponent> C; int32 Index; TStrongObjectPtr<UMaterialInterface> Old; };      // strong: nothing else holds the old material while it is swapped out
	static TArray<FSlot> Changed;
	for (const FSlot& S : Changed)
	{
		if (S.C.IsValid()) S.C->SetMaterial(S.Index, S.Old.Get());
	}
	Changed.Reset();
	if (Part.IsEmpty()) return;
	UMaterialInterface* Grey = Other.IsEmpty() ? nullptr : LoadObject<UMaterialInterface>(nullptr, *Other);
	if (!Grey) Grey = UMaterial::GetDefaultMaterial(MD_Surface);
	for (TObjectIterator<UPrimitiveComponent> It; It; ++It)
	{
		if (!It->GetOwner() || !It->GetWorld() || !It->GetWorld()->IsGameWorld()) continue;
		for (int32 i = 0; i < It->GetNumMaterials(); ++i)
		{
			UMaterialInterface* M = It->GetMaterial(i);
			if (M && M->GetPathName().Contains(Part)) { Changed.Add({ *It, i, TStrongObjectPtr<UMaterialInterface>(M) }); It->SetMaterial(i, Grey); }
		}
	}
	UE_LOG(LogTemp, Display, TEXT("Bench plain %s: %d slots"), *Part, Changed.Num());
}

/** For -benchvars=plants=<folder>: plants of the scatter use the mesh of the same name in that folder (an earlier version of them). */
static void OtherPlants(const FString& Folder)
{
	static TArray<TPair<TWeakObjectPtr<UHierarchicalInstancedStaticMeshComponent>, TStrongObjectPtr<UStaticMesh>>> Changed;
	auto Put = [](UHierarchicalInstancedStaticMeshComponent* C, UStaticMesh* M) { C->UnregisterComponent(); C->SetStaticMesh(M); C->RegisterComponent(); C->BuildTreeIfOutdated(false, true); };      // a static component only takes a new mesh while it is out of the scene
	for (auto& P : Changed) if (P.Key.IsValid()) Put(P.Key.Get(), P.Value.Get());
	Changed.Reset();
	if (Folder.IsEmpty()) return;
	TArray<UHierarchicalInstancedStaticMeshComponent*> All;
	for (TObjectIterator<UHierarchicalInstancedStaticMeshComponent> It; It; ++It)
	{
		if (It->GetOwner() && It->GetOwner()->IsA<AIslandScatter>() && It->GetWorld() && It->GetWorld()->IsGameWorld() && It->GetStaticMesh()) All.Add(*It);
	}
	for (UHierarchicalInstancedStaticMeshComponent* C : All)
	{
		const FString Name = C->GetStaticMesh()->GetName();
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *(Folder / Name + TEXT(".") + Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!M) continue;
		Changed.Emplace(C, TStrongObjectPtr<UStaticMesh>(C->GetStaticMesh()));
		Put(C, M);
	}
	UE_LOG(LogTemp, Display, TEXT("Bench plants of %s: %d of %d components"), *Folder, Changed.Num(), All.Num());
}

void FFlightBench::ApplyVariable()
{
	auto Set = [](const FString& Name, const FString& Value)
	{
		if (Name == TEXT("hide")) { HideGroup(Value); return; }
		if (Name == TEXT("plants")) { OtherPlants(Value); return; }
		if (Name == TEXT("plain") || Name == TEXT("swap")) { PlainMaterial(Value); return; }
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(*Name)) C->SetWithCurrentPriority(*Value);
	};
	// r.A=1+r.B=2: several at once
	auto SetAll = [&Set](const FString& Name, const FString& Value)
	{
		TArray<FString> Parts;
		(Name + TEXT("=") + Value).ParseIntoArray(Parts, TEXT("+"));
		FString N, V;
		for (const FString& P : Parts) if (P.Split(TEXT("="), &N, &V)) Set(N, V);
	};
	if (!ChangedVariable.IsEmpty()) SetAll(ChangedVariable, OldValue);
	ChangedVariable = Finished() ? FString() : Scenes[Index].Variable;
	if (ChangedVariable.IsEmpty()) return;
	const IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(*ChangedVariable);
	OldValue = C ? C->GetString() : FString();
	TArray<FString> More;
	Scenes[Index].Value.ParseIntoArray(More, TEXT("+"));
	for (int32 i = 1; i < More.Num(); ++i)
	{
		FString N, V;
		const IConsoleVariable* O = More[i].Split(TEXT("="), &N, &V) ? IConsoleManager::Get().FindConsoleVariable(*N) : nullptr;
		if (O) OldValue += TEXT("+") + N + TEXT("=") + O->GetString();
	}
	SetAll(ChangedVariable, Scenes[Index].Value);
}

FString FFlightBench::Progress() const
{
	if (Finished()) return FString::Printf(TEXT("Fertig. Ergebnis: %s"), *FPaths::GetCleanFilename(Path));
	double Left = -SceneTime;
	for (int32 i = Index; i < Scenes.Num(); ++i) Left += Scenes[i].Settle + Scenes[i].Seconds;
	const int32 Sec = FMath::Max(0, FMath::CeilToInt(float(Left)));
	return FString::Printf(TEXT("Leistungstest %s   %d / %d   %s   noch %d:%02d   (Esc bricht ab)"), PresetName(Preset), Index + 1, Scenes.Num(), *Scenes[Index].Name, Sec / 60, Sec % 60);
}

void FFlightBench::PlanRoute(TFunctionRef<float(const FVector2D&)> GroundM)
{
	Route.Reset();
	for (int32 i = 0; i + 1 < UE_ARRAY_COUNT(RoutePoints); ++i)
	{
		const FVector2D D = RoutePoints[i + 1] - RoutePoints[i];
		const int32 N = FMath::CeilToInt(float(D.Size()) / RouteStep);
		for (int32 k = 0; k < N; ++k)
		{
			const FVector2D P = RoutePoints[i] + D * (double(k) / N);
			Route.Add(FVector(P.X, P.Y, FMath::Max(GroundM(P), 0.f)));
		}
	}
	const int32 N = Route.Num();
	TArray<double> H;
	H.SetNum(N);
	// 50 m above the highest ground within 160 m, then smoothed together with the corners
	for (int32 i = 0; i < N; ++i)
	{
		H[i] = 0;
		for (int32 k = FMath::Max(0, i - 8); k <= FMath::Min(N - 1, i + 8); ++k) H[i] = FMath::Max(H[i], Route[k].Z);
	}
	for (int32 i = 0; i < N; ++i) Route[i].Z = H[i] + 50.0;
	for (int32 Pass = 0; Pass < 3; ++Pass)
	{
		const TArray<FVector> Old = Route;
		for (int32 i = 0; i < N; ++i)
		{
			FVector Total = FVector::ZeroVector;
			for (int32 k = -4; k <= 4; ++k) Total += Old[FMath::Clamp(i + k, 0, N - 1)];
			Route[i] = Total / 9.0;
		}
	}
}

void FFlightBench::PlaceOnRoute(FPlayerModel& Model) const
{
	if (Route.Num() < 4) return;
	auto At = [this](double M)
	{
		const double F = FMath::Clamp(M / RouteStep, 0.0, Route.Num() - 1.001);
		return FMath::Lerp(Route[int32(F)], Route[int32(F) + 1], F - int32(F));
	};
	const double M = SceneTime * RouteSpeed;
	const FVector P = At(M), A = At(M + 40.0), B = At(M + 80.0);
	const FVector Dir = (A - P).GetSafeNormal(), Next = (B - A).GetSafeNormal();
	const double Heading = FMath::Atan2(Dir.Y, Dir.X), Turn = FMath::Atan2(Next.Y, Next.X) - Heading;
	Model.PosNed = FVector(P.X, P.Y, -P.Z);
	Model.Attitude = FQuat(FVector(0, 0, 1), Heading) * FQuat(FVector(0, 1, 0), FMath::Asin(FMath::Clamp(Dir.Z, -1.0, 1.0)))
		* FQuat(FVector(1, 0, 0), FMath::Clamp(FMath::UnwindRadians(Turn) * 3.0, -0.6, 0.6));
	Model.VelBody = FVector(RouteSpeed, 0, 0);
	Model.Omega = FVector::ZeroVector;
}

void FFlightBench::Write(bool bComplete) const
{
	FString T = TEXT("SpeedSeat Flight, Leistungstest\n");
	T += bComplete ? TEXT("Vollständig\n") : TEXT("ABGEBROCHEN oder abgestürzt, bis hierher gemessen\n");
	T += FString::Printf(TEXT("Datum: %s, Version der Dateien: %s %s\n\n"), *FDateTime::Now().ToString(TEXT("%Y-%m-%d %H:%M")), *FString(LexToString(FApp::GetBuildConfiguration())), *FString(FApp::GetBuildDate()));

	FTextureMemoryStats Mem;
	RHIGetTextureMemoryStats(Mem);
	const FPlatformMemoryStats Ram = FPlatformMemory::GetStats();
	const FPlatformMemoryConstants& RamAll = FPlatformMemory::GetConstants();
	T += FString::Printf(TEXT("Grafikkarte:    %s, %lld MB Grafikspeicher, Treiber %s (%s)\n"), *GRHIAdapterName, Mem.DedicatedVideoMemory / (1024 * 1024), *GRHIAdapterUserDriverVersion, *GRHIAdapterDriverDate);
	T += FString::Printf(TEXT("Schnittstelle:  %s\n"), *FFlightGraphics::RhiDescription());
	T += FString::Printf(TEXT("Prozessor:      %s, %d Kerne / %d Threads\n"), *FPlatformMisc::GetCPUBrand().TrimStartAndEnd(), FPlatformMisc::NumberOfCores(), FPlatformMisc::NumberOfCoresIncludingHyperthreads());
	T += FString::Printf(TEXT("Arbeitsspeicher: %d GB, vom Spiel belegt %lld MB (höchstens %lld MB)\n"), RamAll.TotalPhysicalGB, int64(Ram.UsedPhysical >> 20), int64(Ram.PeakUsedPhysical >> 20));
	T += FString::Printf(TEXT("Texturen:       %lld MB gestreamt (Grenze %lld MB), %lld MB fest\n"), int64(Mem.StreamingMemorySize >> 20), int64(Mem.TexturePoolSize >> 20), int64(Mem.NonStreamingMemorySize >> 20));
	T += FString::Printf(TEXT("System:         %s\n"), *FPlatformMisc::GetOSVersion());
	T += FString::Printf(TEXT("Netzbetrieb:    %s\n"), OnBattery() ? TEXT("NEIN, läuft mit Akku (dann ist es langsamer)") : TEXT("ja"));
	FIntPoint Win(0, 0);
	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport) Win = GEngine->GameViewport->Viewport->GetSizeXY();
	FDisplayMetrics Dm;
	FDisplayMetrics::RebuildDisplayMetrics(Dm);
	T += FString::Printf(TEXT("Auflösung:      Spiel %d x %d; Bildschirm %d x %d\n\n"), Win.X, Win.Y, Dm.PrimaryDisplayWidth, Dm.PrimaryDisplayHeight);

	T += FString::Printf(TEXT("Ladezeit vom Start des Programms bis zum ersten Bild im Spiel: %.1f s\n"), FirstFrame);
	T += FString::Printf(TEXT("  davon bis die Insel geladen ist %.1f s, Aufbau (Pflanzen, Strecke, ...) %.1f s, erste Bilder %.1f s; Pflanzen setzen %.2f s (%s)\n"), LevelLoaded, Started - LevelLoaded, FirstFrame - Started, AIslandScatter::LastBuildSeconds, AIslandScatter::bLastBaked ? TEXT("aus der Datei") : TEXT("berechnet"));
	T += FString::Printf(TEXT("Ruckler in den ersten %.0f s: %d Bilder über 50 ms, %d über 100 ms, %d über 250 ms, das längste %.0f ms nach %.1f s\n"), FirstMinute, Over50, Over100, Over250, FirstMinuteWorst * 1000.0, FirstMinuteWorstAt);

	for (int32 P = 0; P < 5; ++P)
	{
		double Time = 0, Frames = 0, Slowest = 1e9, Percent = 0;
		FString Lines;
		for (const FResult& R : Results)
		{
			if (R.Preset != P) continue;
			const FString Name = Scenes.IsValidIndex(R.Scene) ? Scenes[R.Scene].Name : FString(TEXT("Flug 1 Wald-Dorf"));
			Lines += FString::Printf(TEXT("%-18s %7.1f %7.1f %8.0f %7.1f %7.1f %7.1f %7.1f %9.0f %9.0f"), *Name, R.Fps, R.Low, R.Worst, R.Game, R.Render, R.Rhi, R.Gpu, R.Draws, R.Tris / 1000.0);
			if (R.Way > 0) Lines += FString::Printf(TEXT("   %.0f m gefahren"), R.Way);
			Lines += TEXT("\n");
			Time += R.Time;
			Frames += R.Frames;
			Percent = R.Percent;
			Slowest = FMath::Min(Slowest, R.Fps);
		}
		if (Frames <= 0) continue;
		T += FString::Printf(TEXT("\nEinstellung %s, gerechnet mit %.0f %% der Auflösung: im Mittel %.1f Bilder je Sekunde, langsamste Szene %.1f\n"), PresetName(P), Percent, Frames / Time, Slowest);
		T += FString::Printf(TEXT("%-18s %7s %7s %8s %7s %7s %7s %7s %9s %9s\n"), TEXT("Szene"), TEXT("fps"), TEXT("1%-low"), TEXT("max ms"), TEXT("Spiel"), TEXT("Render"), TEXT("RHI"), TEXT("GPU"), TEXT("Aufrufe"), TEXT("Tsd.Drei"));
		T += Lines;
	}
	T += TEXT("\nSpiel, Render, RHI (Prozessor) und GPU (Grafikkarte) in Millisekunden je Bild. 1%-low: Mittel der langsamsten 1 % der Bilder, als Bilder je Sekunde.\n"
		"GPU enthält mit DirectX 11 auch das Warten auf den Prozessor: Ist GPU deutlich größer als Render, bremst die Grafikkarte, sonst der Prozessor.\n");
	FFileHelper::SaveStringToFile(T.Replace(TEXT("\n"), TEXT("\r\n")), *Path, FFileHelper::EEncodingOptions::ForceUTF8);
}

bool ACessnaPawn::UpdateBench(float Dt)
{
#if WITH_EDITOR
	if (GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0) return false;
#endif
	const APlayerController* Pc = Cast<APlayerController>(GetController());
	if (Pc && Pc->WasInputKeyJustPressed(EKeys::Escape)) { FPlatformMisc::RequestExit(false); return false; }
	const int32 WasPreset = Bench->GetPreset();
	const bool bNew = Bench->Frame(FApp::GetDeltaTime());
	if (Bench->Finished())
	{
		Bench->EndTime += FApp::GetDeltaTime();
		if (Bench->EndTime > 3.0) FPlatformMisc::RequestExit(false);
		return false;
	}
	const FFlightBench::FScene& S = Bench->Scene();
	if (bNew)
	{
		if (Bench->GetPreset() != WasPreset) FFlightGraphics::ApplyPreset(Bench->GetPreset(), true, false);
		for (const TCHAR* Name : { TEXT("r.VSync"), TEXT("t.MaxFPS") })
		{
			if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name)) C->Set(0, ECVF_SetByGameOverride);
		}
		Shots.Reset();
		ShotIndex = -1;
		const ECraft Want = S.Kind == FFlightBench::EKind::Jeep ? ECraft::Jeep : ECraft::Cessna;
		if (Craft() != Want) SetCraft(Want, false);
		SetActorHiddenInGame(false);
		FFlightGraphics::UnblockReadbacks(S.bFastReadback);
		Bench->ApplyVariable();
		AFlightDayNight::SetHour(11.f);
		AFlightDayNight::SetSpeed(0.f);
		CameraMode = EFlightCamera::Chase;
		bChaseInit = false;
		bHudVisible = S.Kind != FFlightBench::EKind::View;
		if (S.Kind == FFlightBench::EKind::View)
		{
			FShot Shot;
			if (ParseShot(S.View, Shot)) { Shots.Add(Shot); ShotIndex = 0; PlaceShot(Shot); }
		}
		else if (S.Kind == FFlightBench::EKind::Flight)
		{
			Bench->PlanRoute([this](const FVector2D& P) { return -QueryGround(FVector(P.X, P.Y, -900.0)).GroundDown; });
			Model.ResetAirborne(FVector(0, 0, -900.0), 0.f, 60.f);
			Model.Controls = FFlightControls();
			Model.Controls.Throttle = 0.7f;
			Bench->PlaceOnRoute(Model);
			SyncTransform();
		}
		else
		{
			FVector Ned(S.Place.X, S.Place.Y, -500.0);
			Ned.Z = QueryGround(Ned).GroundDown;
			Model.ResetOnRunway(Ned, S.Heading);
			Shifter.Reset();
			SyncTransform();
		}
	}
	if (S.Kind == FFlightBench::EKind::View) { AnimateParts(Dt); return false; }
	if (S.Kind == FFlightBench::EKind::Jeep)
	{
		Input.Throttle = Model.SpeedKmh() > 45.f ? 0.f : 0.6f;
		Input.Brake = Input.BrakeLeft = Input.BrakeRight = 0.f;
		Input.Roll = 0.35f * FMath::Sin(Bench->Time() * 0.9f);
		DriveJeep(Dt);
		Bench->WayM += Model.VelBody.Size() * Dt;
	}
	return true;
}

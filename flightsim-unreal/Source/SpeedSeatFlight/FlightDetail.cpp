// What Niedrig and Mittel leave out so that old laptops keep their frame rate: small things far away, and pixels.
#include "FlightGameMode.h"
#include "FlightBench.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "DynamicRHI.h"
#include "DynamicResolutionState.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "LegacyScreenPercentageDriver.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RenderTimer.h"
#include "SceneView.h"
#include "UObject/UObjectIterator.h"

// ------------------------------------------------------------------ small things ---

/** Things of the map (houses, fences, garden, rocks, single meshes) are no longer drawn once they are only a few pixels high: too small to
 *  be seen vanishing, and their solid materials stay solid (a fade would make all of them masked, which costs more than it saves). The
 *  distances of village.py and places.py stay where they are shorter. */
void FFlightGraphics::ApplyDetail(int32 Level)
{
	float Pixels = Level == 0 ? 4.f : Level == 1 ? 2.f : 0.f;      // of a 1080 line picture, 70 degrees wide
	FParse::Value(FCommandLine::Get(), TEXT("cullpixels="), Pixels);      // measurements only
	struct FOld { TWeakObjectPtr<UStaticMeshComponent> C; int32 Start, End; float Max; };
	static TArray<FOld> Changed;
	for (const FOld& O : Changed)
	{
		UStaticMeshComponent* C = O.C.Get();
		if (!C) continue;
		if (UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C)) I->SetCullDistances(O.Start, O.End);
		else C->SetCullDistance(O.Max);
	}
	Changed.Reset();
	if (Pixels <= 0.f) return;
	const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ViewDistanceScale"));
	const float ViewScale = V ? FMath::Max(V->GetFloat(), 0.1f) : 1.f;      // the engine multiplies all these distances with it
	const bool bList = FParse::Param(FCommandLine::Get(), TEXT("listcull"));
	for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
	{
		UStaticMeshComponent* C = *It;
		const AActor* Owner = C->GetOwner();
		if (!Owner || !C->GetWorld() || !C->GetWorld()->IsGameWorld() || !C->GetStaticMesh()) continue;
		// only what the map contains: vehicles, forest, meadow, lamps and animals look after themselves
		if (!Owner->IsA<AStaticMeshActor>() && Owner->GetClass() != AActor::StaticClass()) continue;
		bool bGlows = false;
		for (int32 i = 0; i < C->GetNumMaterials() && !bGlows; ++i)
		{
			const UMaterialInterface* M = C->GetMaterial(i);
			const FString Name = M ? M->GetName() : FString();
			bGlows = Name.Contains(TEXT("Lamp")) || Name.Contains(TEXT("Flame")) || Name.Contains(TEXT("Beam")) || Name.Contains(TEXT("Light"));
		}
		if (bGlows) continue;
		UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C);
		float Radius = C->GetStaticMesh()->GetBounds().SphereRadius * float(C->GetComponentScale().GetMax());
		if (I)
		{
			float Largest = 0.f;
			FTransform T;
			for (int32 k = 0; k < I->GetInstanceCount(); ++k) if (I->GetInstanceTransform(k, T)) Largest = FMath::Max(Largest, float(T.GetScale3D().GetAbsMax()));
			Radius *= Largest;
		}
		const float Far = 2.f * Radius * 1371.f / Pixels;      // cm; 1371 = 960 / tan(35 degrees)
		if (Radius <= 0.f || Far > 1500000.f) continue;
		const float Old = I ? float(I->InstanceEndCullDistance) : C->LDMaxDrawDistance;
		if (Old > 0.f && Old * ViewScale <= Far) continue;
		Changed.Add({ C, I ? I->InstanceStartCullDistance : 0, I ? I->InstanceEndCullDistance : 0, C->LDMaxDrawDistance });
		if (I) I->SetCullDistances(int32(Far * 0.85f / ViewScale), int32(Far / ViewScale));
		else C->SetCullDistance(Far / ViewScale);
		if (bList) UE_LOG(LogTemp, Display, TEXT("Cull %s: %.0f m (was %.0f), %d pieces, radius %.1f m"), *C->GetStaticMesh()->GetName(), Far / 100.f, Old * ViewScale / 100.f, I ? I->GetInstanceCount() : 1, Radius / 100.f);
	}
	UE_LOG(LogTemp, Display, TEXT("Detail preset %d: %d components end at %.0f pixels"), Level, Changed.Num(), Pixels);
}

// ------------------------------------------------------------------ pixels ---

namespace
{
	/**
	 * Render resolution that follows the graphics card. Unreal's own dynamic resolution does not exist with DirectX 11 (only D3D12, Vulkan
	 * and Metal report support for it); this one takes its place through the same interface. The picture's buffers are always as large as
	 * the highest step, so changing a step allocates nothing. Slow on purpose: four steps of 6 %, down after 0.7 s of overload, up after
	 * 6 s with plenty of reserve, and a step that turned out too much is not tried again for a while.
	 */
	class FSteadyResolution final : public IDynamicResolutionState
	{
	public:
		static constexpr float Lowest = 0.62f, Highest = 0.85f, Step = 0.0575f;
		float Fraction = 0.735f, TargetFps = 40.f;

		virtual void ResetHistory() override { Gpu = 0; Over = Under = 0; }
		virtual bool IsSupported() const override { return true; }
		virtual void SetTemporalUpscaler(const UE::Renderer::Private::ITemporalUpscaler*) override {}
		virtual void SetupMainViewFamily(FSceneViewFamily& Family) override
		{
			if (bOn) Family.SetScreenPercentageInterface(new FLegacyScreenPercentageDriver(Family, Fraction, Highest));
		}

	protected:
		virtual DynamicRenderScaling::TMap<float> GetResolutionFractionsApproximation() const override { return All(Fraction); }
		virtual DynamicRenderScaling::TMap<float> GetResolutionFractionsUpperBound() const override { return All(Highest); }
		virtual void SetEnabled(bool b) override { bOn = b; ResetHistory(); Last = Age = 0; }
		virtual bool IsEnabled() const override { return bOn; }
		virtual void ProcessEvent(EDynamicResolutionStateEvent Event) override
		{
			if (Event != EDynamicResolutionStateEvent::BeginFrame || !bOn) return;
			const double Now = FPlatformTime::Seconds(), Dt = Last > 0 ? Now - Last : 0;
			Last = Now;
			if (Dt <= 0 || Dt > 0.25) return;      // a hitch, loading, a paused window: tells nothing about the resolution
			const double K = 1.0 - FMath::Exp(-Dt / 0.5);
			const double G = FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
			const double C = FPlatformTime::ToMilliseconds(FMath::Max(GGameThreadTime, GRenderThreadTime))      /* not the RHI thread: it waits for the card in Present */;
			if (Gpu <= 0) { Gpu = G; Cpu = C; }
			Gpu += (G - Gpu) * K;
			Cpu += (C - Cpu) * K;
			if ((Age += Dt) < 5.0) return;      // the first seconds still load and compile
			SinceChange += Dt;
			static const bool bTell = FParse::Param(FCommandLine::Get(), TEXT("autores"));
			if (bTell && int32(Now / 5.0) != int32((Now - Dt) / 5.0)) UE_LOG(LogTemp, Display, TEXT("Resolution stays %.0f %% (graphics card %.1f ms, processor %.1f, RHI %.1f)"), Fraction * 100.f, Gpu, Cpu, FPlatformTime::ToMilliseconds(GRHIThreadTime));
			Blocked -= Dt;
			const double Budget = 1000.0 / TargetFps;
			// with DirectX 11 the time of the graphics card contains its waiting for the processor; fewer pixels do not help against that
			Over = Gpu > Budget * 0.92 && Gpu > Cpu * 1.05 ? Over + Dt : 0;
			const double Next = FMath::Square((Fraction + Step) / Fraction);
			Under = Gpu * Next < Budget * 0.78 ? Under + Dt : 0;
			if (Over > 0.7 && SinceChange > 1.5 && Fraction > Lowest + 0.01f)
			{
				if (bLastWasUp && SinceChange < 30.0) { Pause = FMath::Min(Pause * 2.0, 240.0); Blocked = Pause; }      // up was wrong
				Change(-Step);
			}
			else if (Under > 6.0 && SinceChange > 6.0 && Blocked <= 0 && Fraction < Highest - 0.01f) Change(Step);
		}

	private:
		void Change(float By)
		{
			Fraction = FMath::Clamp(Fraction + By, Lowest, Highest);
			UE_LOG(LogTemp, Display, TEXT("Resolution %.0f %% (graphics card %.1f ms, processor %.1f ms)"), Fraction * 100.f, Gpu, Cpu);
			bLastWasUp = By > 0;
			SinceChange = Over = Under = 0;
		}
		static DynamicRenderScaling::TMap<float> All(float F)
		{
			DynamicRenderScaling::TMap<float> M;
			M.SetAll(1.0f);
			M[GDynamicPrimaryResolutionFraction] = F;
			return M;
		}
		double Last = 0, Age = 0, Gpu = 0, Cpu = 0, Over = 0, Under = 0, SinceChange = 0, Blocked = 0, Pause = 15;
		bool bOn = false, bLastWasUp = false;
	};
	TSharedPtr<FSteadyResolution> Steady;
}

void FFlightGraphics::RunAutoResolution(bool bOn, float TargetFps)
{
	// measurements and review pictures need a known resolution; -autores for a test of this very thing
	const TCHAR* Cl = FCommandLine::Get();
	FString Shots;
	if ((FFlightBench::Active() || FParse::Value(Cl, TEXT("gfx="), Shots) || FParse::Value(Cl, TEXT("shotlist="), Shots)) && !FParse::Param(Cl, TEXT("autores"))) bOn = false;
	FParse::Value(Cl, TEXT("autorestarget="), TargetFps);      // to see it work on a fast PC
	if (!GEngine) return;
	if (bOn && !Steady)
	{
		Steady = MakeShared<FSteadyResolution>();
		GEngine->ChangeDynamicResolutionStateAtNextFrame(Steady);
	}
	if (Steady) Steady->TargetFps = TargetFps;
	if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(TEXT("r.DynamicRes.OperationMode"))) C->Set(bOn ? 2 : 0, ECVF_SetByGameOverride);
	bAutoRunning = bOn;
}

float FFlightGraphics::AutoResolutionPercent()
{
	return bAutoRunning && Steady ? Steady->Fraction * 100.f : 0.f;
}

bool FFlightGraphics::bAutoRunning = false;

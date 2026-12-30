#include "FortSound.h"
#include "Engine/Engine.h"
#include "Engine/World.h"

struct FFortMix {};
UFortSynth::UFortSynth(const FObjectInitializer& I) : Super(I) { bAllowSpatialization = false; bIsUISound = true; }
bool UFortSynth::Init(int32&) { NumChannels = 2; return true; }
int32 UFortSynth::OnGenerateAudio(float* Out, int32 N) { FMemory::Memzero(Out, N * sizeof(float)); return N; }
UFortSound* UFortSound::Get(const UObject* C)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(C, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortSound>() : nullptr;
}
void UFortSound::Play(EFortSfx, const FVector&, float, float) {}
void UFortSound::Engine(uint32, EFortLoop, const FVector&, const FVector&, float) {}
int32 UFortSound::AddLoop(EFortLoop, const FVector&, float) { return 0; }
void UFortSound::RemoveLoop(int32) {}
void UFortSound::OnWorldBeginPlay(UWorld& W) { Super::OnWorldBeginPlay(W); }
void UFortSound::Deinitialize() { Super::Deinitialize(); }
void UFortSound::Tick(float Dt) { Super::Tick(Dt); }
TStatId UFortSound::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortSound, STATGROUP_Tickables); }

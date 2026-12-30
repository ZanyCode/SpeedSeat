#include "FortEffects.h"
#include "Engine/Engine.h"
#include "Engine/World.h"

struct FFortFx {};
UFortEffects* UFortEffects::Get(const UObject* C)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(C, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortEffects>() : nullptr;
}
void UFortEffects::Dust(uint32, const FVector&, const FVector&, float) {}
void UFortEffects::Exhaust(uint32, const FVector&, const FVector&, float) {}
void UFortEffects::Wake(uint32, const FVector&, const FVector&, float, float) {}
int32 UFortEffects::AddSource(EFortSource, const FVector&, const FVector&, float) { return 0; }
void UFortEffects::RemoveSource(int32) {}
void UFortEffects::Clear() {}
void UFortEffects::OnWorldBeginPlay(UWorld& W) { Super::OnWorldBeginPlay(W); }
void UFortEffects::Deinitialize() { Super::Deinitialize(); }
void UFortEffects::Tick(float Dt) { Super::Tick(Dt); }
TStatId UFortEffects::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UFortEffects, STATGROUP_Tickables); }

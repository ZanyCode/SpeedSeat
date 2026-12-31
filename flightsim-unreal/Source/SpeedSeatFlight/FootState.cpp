#include "FootState.h"
#include "FootRules.h"
#include "Engine/Engine.h"
#include "Engine/World.h"

UFootState* UFootState::Get(const UObject* Ctx)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Ctx, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFootState>() : nullptr;
}

void UFootState::SetPhase(EFootPhase New)
{
	if (New == Phase) return;
	const EFootPhase Old = Phase;
	Phase = New;
	OnPhase.Broadcast(Old, New);
}

#include "FortState.h"

#include "Engine/Engine.h"
#include "Engine/World.h"

const FVector UFortState::Centre(150000.0, 1100000.0, 0.0);

UFortState* UFortState::Get(const UObject* WorldContext)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortState>() : nullptr;
}

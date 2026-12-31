#include "FortState.h"

#include "Engine/Engine.h"
#include "Engine/World.h"

const FVector UFortState::Centre(150000.0, 1100000.0, 0.0);

UFortState* UFortState::Get(const UObject* WorldContext)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return W ? W->GetSubsystem<UFortState>() : nullptr;
}

int32 UFortState::SitesLeft() const
{
	int32 N = 0;
	for (const FFortSite& S : Sites) N += S.bAlive;
	return N;
}

void UFortState::SetAlert(EFortAlert New)
{
	if (New == Alert) return;
	const EFortAlert Old = Alert;
	Alert = New;
	OnAlert.Broadcast(Old, New);
}

void UFortState::Rearm()
{
	for (FFortSite& S : Sites)
	{
		S.bAlive = true;
		S.Health = 1.f;
		S.Rockets = 4;
		S.bUnderFire = false;
	}
	Threats.Reset();
	Warning = 0;
	SetAlert(EFortAlert::Calm);
	OnRearm.Broadcast();
}

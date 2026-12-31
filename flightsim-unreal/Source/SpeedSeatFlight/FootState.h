#pragma once

#include "CoreMinimal.h"
#include "FootTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "FootState.generated.h"

DECLARE_MULTICAST_DELEGATE_OneParam(FOnFootEvent, const struct FFootEvent&);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnFootPhase, EFootPhase /*Old*/, EFootPhase /*New*/);

/** The arcade fight on foot on Isla Tormenta (Tools/dev/FOOT.md) as the displays, effects and sounds see it. UFootFight writes it. */
UCLASS()
class SPEEDSEATFLIGHT_API UFootState : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	static UFootState* Get(const UObject* WorldContext);

	EFootPhase Phase = EFootPhase::Off;
	FFootPlayer Player;
	TArray<FFootEnemy> Enemies;
	TArray<FFootShot> Shots;
	int32 Wave = 0;

	/** Everything that happened, in the frame in which it happened (FootRules.h). */
	FOnFootEvent OnEvent;
	FOnFootPhase OnPhase;

	/** The fight is on: shooting keys work, nobody of the peaceful garrison is outside. */
	bool IsOn() const { return Phase == EFootPhase::Fight || Phase == EFootPhase::Down; }
	void SetPhase(EFootPhase New);
};

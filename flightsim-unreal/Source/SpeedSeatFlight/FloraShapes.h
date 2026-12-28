#pragma once

#include "CoreMinimal.h"

struct FMeshDescription;

/** Shapes of the flowers, herbs and insects, computed (no model files). All sizes in cm, z up, insects look along +x. */
namespace FloraShapes
{
	enum EPlant { Bidens, Porterweed, Lantana, Turnera, Milkweed, Fern, Heliconia, Impatiens, BeachVine, SeaOats, Cattail, SpiderLily, Tussock, NumPlants };
	enum EBug { Monarch, Sulphur, White, Morpho, DragonRed, DragonBlue, Bee, Firefly, NumBugs };
	enum EPart { Body, RightWing, LeftWing };

	/** Top of a flower and how far it leans in the wind there. */
	struct FTop { FVector3f At; float Flex; };

	/** Detail 0 = close, 1 = from about 9 m. Returns the places where an insect can sit. */
	TArray<FTop> Plant(FMeshDescription& Out, int32 Kind, int32 Detail);
	void Bug(FMeshDescription& Out, int32 Kind, int32 Part);
}

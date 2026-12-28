#pragma once

#include "CoreMinimal.h"

/** Where the undergrowth of the forest stands in groups: 1 = middle of a group, 0 = open floor between them; x north, y east in metres.
 *  The same sum of sines is in Content/Python/build_level.py (FOREST_CLUMPS): plants of the landscape grass, scattered plants, flowers and
 *  the dark ground under them have to meet in the same places. */
inline float ForestClump(double X, double Y)
{
	const double A = FMath::Sin(X * 0.55 + 1.7 * FMath::Sin(Y * 0.31)) * FMath::Sin(Y * 0.51 + 1.9 * FMath::Sin(X * 0.27));
	const double B = FMath::Sin(X * 0.17 + 1.3 * FMath::Sin(Y * 0.13)) * FMath::Sin(Y * 0.15 + 1.1 * FMath::Sin(X * 0.11));
	return FMath::SmoothStep(-0.30f, 0.0f, float(0.62 * A + 0.38 * B));
}

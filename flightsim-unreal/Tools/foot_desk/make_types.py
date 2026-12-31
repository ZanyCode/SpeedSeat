src = open(r'C:/Code/SpeedSeat/flightsim-unreal/Source/SpeedSeatFlight/FootState.h', encoding='utf8').read()
a = src.index('enum class EFootPhase')
b = src.index('DECLARE_MULTICAST_DELEGATE_OneParam')
body = src[a:b].rstrip()
old = '	float Age = 0.f;\n'
assert body.count(old) == 1
body = body.replace(old, old + '	bool bPassed = false;                    // it has gone past the player already\n')
head = '''#pragma once

#include "CoreMinimal.h"

// The arcade fight on foot on Isla Tormenta (Tools/dev/FOOT.md): what the rules, the displays, effects and sounds share.
// A game: made-up weapons and numbers, tuned only for fun. Positions cm and cm/s, world.

'''
open('FootTypes.h', 'w', encoding='utf8', newline='\n').write(head + body + '\n')

"""Writes <dir>/FlightAudio.h with only the structs JetSound.cpp needs, cut from the real FlightAudio.h / .cpp."""
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "..", "..", "Source", "SpeedSeatFlight")
out = sys.argv[1] if len(sys.argv) > 1 else "stub"
h = open(os.path.join(src, "FlightAudio.h"), encoding="utf-8").read()
c = open(os.path.join(src, "FlightAudio.cpp"), encoding="utf-8").read()
cut = lambda s, a, b: s[s.index(a):s.index(b)]
rng = cut(h, "\tstruct FRng", "\t/** Two-pole resonator")
pink = cut(h, "\tstruct FPink", "}\n\nnamespace FlightAudio\n{\n\t/** One recording")
params = cut(h, "struct SPEEDSEATFLIGHT_API FAircraftSoundParams", "class SPEEDSEATFLIGHT_API FAircraftSoundGen").replace("SPEEDSEATFLIGHT_API ", "")
biquad = cut(c, "\tstatic void Norm(", "\tvoid FResonator::Set").replace("\tvoid FBiquad", "\tinline void FBiquad")
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "FlightAudio.h"), "w", encoding="utf-8") as f:
    f.write('#pragma once\n#include "CoreMinimal.h"\nnamespace FlightAudio {\n' + rng + pink + biquad + "}\n" + params)

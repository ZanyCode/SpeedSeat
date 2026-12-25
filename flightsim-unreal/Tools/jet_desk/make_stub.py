"""Writes <dir>/FlightAudio.h with only the structs JetSound.cpp needs, cut from the real FlightAudio.h / .cpp.

Also <dir>/CessnaSound.h and .cpp with the generator of the Cessna (for ../engine_desk)."""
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

gen = cut(h, "class SPEEDSEATFLIGHT_API FAircraftSoundGen", "UENUM()").replace("SPEEDSEATFLIGHT_API ", "")
reson = cut(h, "\tstruct FResonator", "\tstruct FPink")
helpers = cut(c, "\tvoid FResonator::Set", "\tstatic float Env(").replace("\tvoid FResonator", "\tinline void FResonator")
body = cut(c, "FAircraftSoundGen::FAircraftSoundGen(", "// ======================================================================= ambience ===")
with open(os.path.join(out, "CessnaSound.h"), "w", encoding="utf-8") as f:
    f.write('#pragma once\n#include "FlightAudio.h"\n#include "EngineSound.h"\nnamespace FlightAudio {\n' + reson + helpers + "}\n" + gen)
with open(os.path.join(out, "CessnaSound.cpp"), "w", encoding="utf-8") as f:
    f.write('#include "CessnaSound.h"\nusing namespace FlightAudio;\n' + body)
jh = open(os.path.join(src, "JeepSound.h"), encoding="utf-8").read()
jc = open(os.path.join(src, "JeepSound.cpp"), encoding="utf-8").read()
with open(os.path.join(out, "JeepSound.h"), "w", encoding="utf-8") as f:
    f.write('#pragma once\n#include "FlightAudio.h"\n#include "EngineSound.h"\n' + cut(jh, "/** What the jeep adds", "UCLASS()"))
with open(os.path.join(out, "JeepSound.cpp"), "w", encoding="utf-8") as f:
    f.write('#include "JeepSound.h"\nusing namespace FlightAudio;\n' + cut(jc, "FJeepSoundGen::FJeepSoundGen(", "UJeepSynth::UJeepSynth("))

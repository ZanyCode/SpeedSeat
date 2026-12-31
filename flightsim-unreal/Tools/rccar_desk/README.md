# Desk tests of the radio-controlled car
Driving model (`RcCarModel.*`) and sound (`RcSound.*`) without Unreal, in a second. The driving test runs with the others:

    python Tools/physics_desk/run.py rccar

It checks standing, acceleration, brakes, curves, slides and catching them, the handbrake turn, a jump, slopes, walls, trunks, landing on the
roof, the sea, five wild minutes on bumpy ground, equal results at every frame rate and the seat.

The sound, on Linux from `Tools` (on Windows the same files with `cl /std:c++20`):

    python3 jet_desk/make_stub.py /tmp/stub
    g++ -std=c++20 -O2 -w -I/tmp/stub -Ijet_desk -I/tmp/rc rccar_desk/rc_render.cpp /tmp/rc/*.cpp ../Source/SpeedSeatFlight/{FlightModel,FlightDamage,JetModel,ToyModel,JeepModel,WalkModel,RcCarModel}.cpp -I../Source/SpeedSeatFlight -o rc_render

with copies of `RcSound.*` and `ToySound.*` in `/tmp/rc`, so that they take the stand-in for `FlightAudio.h`. `rc_render out.wav` writes standing,
half gas, full gas, coasting, a turn with the handbrake and braking, 1.5 s each, as heard from the camera behind the car.

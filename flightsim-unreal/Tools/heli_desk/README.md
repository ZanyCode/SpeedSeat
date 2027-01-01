# Desk tests of the Apache

Flight model (`HeliModel.*`), gun (`HeliAim.h`) and sound (`HeliSound.*`) without Unreal, in a few seconds. The flight test runs with the others:

    python Tools/physics_desk/run.py heli

It checks the hover, climbing, sinking, top speed, curves, braking, flying backwards and sideways, hills, the sea, walls, the landing without a tail
rotor, slopes, rolling on the ground, where the gun points, ten wild minutes, equal results at every frame rate and the limits of the seat.

The sound, on Linux from `Tools`:

    python3 jet_desk/make_stub.py /tmp/stub && cp ../Source/SpeedSeatFlight/HeliSound.* /tmp/stub/
    g++ -std=c++20 -O2 -w -I/tmp/stub -Ijet_desk -I../Source/SpeedSeatFlight heli_desk/heli_render.cpp /tmp/stub/HeliSound.cpp ../Source/SpeedSeatFlight/{FlightModel,FlightDamage,JetModel,ToyModel,JeepModel,WalkModel,RcCarModel,HeliModel}.cpp -o heli_render

`heli_render out.wav [outside]` writes six scenes of 4 s from the cockpit or from outside and fails when a level is wrong.

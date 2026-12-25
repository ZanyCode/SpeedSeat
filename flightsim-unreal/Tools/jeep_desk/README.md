# Desk test for the jeep
Driving model, gear selection, seat cues and course shape, built without the engine (seconds instead of minutes). Uses the stand-in types of `../jet_desk`.

    cl /std:c++20 /O2 /EHsc /I ..\jet_desk /I ..\..\Source\SpeedSeatFlight jeep_test.cpp ..\..\Source\SpeedSeatFlight\JeepModel.cpp ..\..\Source\SpeedSeatFlight\ToyModel.cpp ..\..\Source\SpeedSeatFlight\JetModel.cpp ..\..\Source\SpeedSeatFlight\FlightModel.cpp ..\..\Source\SpeedSeatFlight\FlightDamage.cpp

`island_test.cpp` (same command, plus the path of `Tools/out/island_height.r16`) climbs slopes and drives 3000 times across the real terrain: how often it gets stuck or lands on its roof.

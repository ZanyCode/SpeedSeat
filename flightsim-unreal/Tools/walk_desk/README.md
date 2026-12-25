# Desk test for walking
Walking, running, jumping, steps, slopes, wading, swimming and trunks, built without the engine (seconds instead of minutes). The same
checks run in the engine as `SpeedSeat.Walk.Model`. Uses the stand-in types of `../jet_desk`.

    cl /std:c++20 /O2 /EHsc /I ..\jet_desk /I ..\..\Source\SpeedSeatFlight walk_test.cpp ..\..\Source\SpeedSeatFlight\WalkModel.cpp ..\..\Source\SpeedSeatFlight\JeepModel.cpp ..\..\Source\SpeedSeatFlight\ToyModel.cpp ..\..\Source\SpeedSeatFlight\JetModel.cpp ..\..\Source\SpeedSeatFlight\FlightModel.cpp ..\..\Source\SpeedSeatFlight\FlightDamage.cpp

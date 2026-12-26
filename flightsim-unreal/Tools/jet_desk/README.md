# Desk tests for the jet
Flight model, seat cues and sound of the Eurofighter, built without the engine (seconds instead of minutes).
`CoreMinimal.h` stands in for the few Unreal types they use; `make_stub.py` cuts the audio structs out of the real FlightAudio files.

    python make_stub.py stub
    cl /std:c++20 /O2 /EHsc /I . /I ..\..\Source\SpeedSeatFlight jet_test.cpp ..\..\Source\SpeedSeatFlight\JetModel.cpp ..\..\Source\SpeedSeatFlight\FlightModel.cpp ..\..\Source\SpeedSeatFlight\FlightDamage.cpp
    cl /std:c++20 /O2 /EHsc /I stub /I . /I ..\..\Source\SpeedSeatFlight jet_sound_render.cpp ..\..\Source\SpeedSeatFlight\JetSound.cpp

Model plane (hands off, turn radius, trunks, corners, a small room, slopes, water; exit code = failed checks):

    cl /std:c++20 /O2 /EHsc /I . /I ..\..\Source\SpeedSeatFlight toy_test.cpp ..\..\Source\SpeedSeatFlight\ToyModel.cpp ..\..\Source\SpeedSeatFlight\JeepModel.cpp ..\..\Source\SpeedSeatFlight\WalkModel.cpp ..\..\Source\SpeedSeatFlight\JetModel.cpp ..\..\Source\SpeedSeatFlight\FlightModel.cpp ..\..\Source\SpeedSeatFlight\FlightDamage.cpp

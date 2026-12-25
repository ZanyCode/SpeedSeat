# Desk tests for the piston engines
Sound of the Cessna and the jeep engine (`EngineSound.*`, simulated with Firing Order), built without Unreal in a few seconds.
In a folder of its own, from the x64 command prompt of Visual Studio (S = `..\..\Source\SpeedSeatFlight`):

    cl /std:c++20 /O2 /fp:fast /EHsc /I %S% ..\engine_test.cpp %S%\EngineSound.cpp
    python ..\..\jet_desk\make_stub.py stub
    cl /std:c++20 /O2 /fp:fast /EHsc /I stub /I ..\..\jet_desk /I %S% ..\cessna_render.cpp stub\CessnaSound.cpp %S%\EngineSound.cpp
    cl /std:c++20 /O2 /fp:fast /EHsc /I stub /I ..\..\jet_desk /I %S% ..\jeep_render.cpp stub\JeepSound.cpp %S%\EngineSound.cpp

`engine_test` checks both engines (damage, engine off, computing time; exit code = failed checks), `engine_test --levels` measures the
numbers for `setLevels`. `cessna_render <folder> [layers]` writes the mix of the game as WAV: idle, cruise, full throttle, take-off, fly-by, damaged, dead.
`jeep_render <folder> [effects volume]` does the same for the jeep (idle, half gas, full gas, coasting, a drive through the gears).

Another engine: an entry like `Cessna()` / `Jeep()` in `EngineSound.cpp` (the fields are explained in `FiringOrder.inl`), a value in
`EEngineSound`, then `--levels`. Computing time: 8 to 14 % of one i5-11400F core per engine.

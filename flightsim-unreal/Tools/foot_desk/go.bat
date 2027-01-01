@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "%~dp0"
cl /nologo /std:c++20 /O2 /EHsc /W3 /wd4244 /wd4305 /wd4267 /utf-8 /I. /I..\..\Source\SpeedSeatFlight play.cpp ..\..\Source\SpeedSeatFlight\FootRules.cpp /Fe:play.exe || exit /b 1
.\play.exe

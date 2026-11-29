@echo off
rem SpeedSeat Flight (Unreal). "Start-FlightSim.bat compat" uses DirectX 11 (old graphics cards, e.g. GTX 965M).
setlocal
set EXE=%~dp0SpeedSeatFlight.exe
if not exist "%EXE%" set EXE=%~dp0Build\Package\Windows\SpeedSeatFlight.exe
if not exist "%EXE%" (
  echo SpeedSeatFlight.exe not found. Package the project first ^(see README.md^).
  pause
  exit /b 1
)
if /I "%1"=="compat" (
  start "" "%EXE%" -dx11 %2 %3 %4
) else (
  start "" "%EXE%" %*
)

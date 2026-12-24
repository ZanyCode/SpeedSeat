@echo off
rem ---------------------------------------------------------------------------
rem  SpeedSeat Flight - start the Cessna island flight simulator from the repo.
rem
rem  1. If a packaged build exists (build\SpeedSeatFlight.exe), start it.
rem  2. Otherwise download the official Godot engine once into .engine\ (~70 MB,
rem     pinned version, from github.com/godotengine) and run the project with it.
rem
rem  Options:  Start-FlightSim.bat         -> Forward+ renderer (best quality, falls back to OpenGL)
rem            Start-FlightSim.bat compat  -> Compatibility renderer (OpenGL) for old GPUs
rem  Start the SpeedSeat app as well; telemetry goes to 127.0.0.1:20777 automatically.
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"
set GODOT_VERSION=4.7.1-stable
set GODOT_EXE=.engine\Godot_v%GODOT_VERSION%_win64.exe
set EXTRA=
if /i "%~1"=="compat" set EXTRA=--rendering-method gl_compatibility

if exist "build\SpeedSeatFlight.exe" (
    start "" "build\SpeedSeatFlight.exe" %EXTRA%
    exit /b 0
)

if not exist "%GODOT_EXE%" (
    echo Downloading Godot %GODOT_VERSION% ^(one time only^)...
    if not exist .engine mkdir .engine
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol='Tls12';" ^
      "Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/godotengine/godot/releases/download/%GODOT_VERSION%/Godot_v%GODOT_VERSION%_win64.exe.zip' -OutFile '.engine\godot.zip';" ^
      "Expand-Archive -Force '.engine\godot.zip' '.engine'; Remove-Item '.engine\godot.zip'"
    if errorlevel 1 (
        echo Download failed. Check your internet connection and try again.
        pause
        exit /b 1
    )
)

rem Import on every start (a few seconds when nothing changed): after a git pull this
rem registers new scripts and assets, otherwise new world parts (e.g. the village) stay missing.
echo Preparing project...
"%GODOT_EXE%" --headless --import --path . >nul 2>&1

start "" "%GODOT_EXE%" --path . %EXTRA%

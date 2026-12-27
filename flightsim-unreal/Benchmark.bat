@echo off
rem SpeedSeat Flight: Leistungstest fuer Niedrig mit DirectX 11, etwa 4 bis 8 Minuten. Ergebnis: Benchmark-Ergebnis.txt in diesem Ordner.
rem Eigener Ordner fuer Einstellungen: die des Spielers bleiben, wie sie sind, und jeder Lauf misst den ersten Start.
setlocal
set EXE=%~dp0SpeedSeatFlight.exe
if not exist "%EXE%" set EXE=%~dp0Build\PackageBench\Windows\SpeedSeatFlight.exe
if not exist "%EXE%" (
  echo SpeedSeatFlight.exe wurde nicht gefunden.
  pause
  exit /b 1
)
set DATA=%TEMP%\SpeedSeatFlight-Bench
if exist "%DATA%" rmdir /s /q "%DATA%"
echo Der Leistungstest laeuft. Bitte Maus und Tastatur in Ruhe lassen, andere Programme schliessen, Netzteil anstecken.
echo Er beendet sich von selbst.
start "" /wait "%EXE%" -bench -dx11 -nonet -telemetryport=20999 -fullscreen -resx=1920 -resy=1080 -nosplash -userdir="%DATA:\=/%/"
if exist "%DATA%" rmdir /s /q "%DATA%"
if exist "%~dp0Benchmark-Ergebnis.txt" (
  echo Fertig. Bitte diese Datei zurueckschicken: "%~dp0Benchmark-Ergebnis.txt"
  explorer /select,"%~dp0Benchmark-Ergebnis.txt"
) else (
  echo Es ist kein Ergebnis entstanden.
)
pause

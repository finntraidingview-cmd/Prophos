@echo off
rem Prophos KI-Helfer Version 0 (KA3) - startet den Helfer mit Statusfenster. Noch KEIN Autostart.
rem Stopp: Pause oder F12 dreimal schnell, das Statusfenster schliessen, oder KI-HELFER-STOP.txt auf den Schreibtisch legen.
title Prophos KI-Helfer
cd /d "%~dp0"
python ki_helfer.py %*
echo.
echo KI-Helfer beendet. Log: %~dp0ki_helfer.log
pause

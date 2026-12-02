@echo off
rem Probe OHNE Prophos-Backend (KA3): lokale Attrappe mit schritte-probe.json (nur Foto + Mausbewegung + Warten, KEIN Klick, KEIN Tippen).
rem Die Attrappe meldet immer "frei" - die Trade-Sperre von Prophos gilt in der Probe NICHT. Lokal prueft der Helfer trotzdem vor jedem
rem Schritt: Panel meldet keine Arbeit (127.0.0.1:8770/api/beschaeftigt), kein Puls-Chrome/Handelsfenster vorn oder unter der Maus,
rem niemand an Maus/Tastatur. Darum: vorher Panel/Puls pausieren oder einen PC ohne Handel nehmen.
title Prophos KI-Helfer - Probe
cd /d "%~dp0"
echo.
echo  PROBE: Die echte Maus wird bewegt (kein Klick, kein Tippen).
echo  Vorher: in Prophos steht in der naechsten Stunde KEIN Start auf diesem PC, Panel/Puls PAUSIERT (nicht beenden:
echo  der Helfer fragt das Panel, ohne Panel tut er nichts), Puls-Chrome minimiert, ein harmloses Fenster (Editor) vorn.
echo.
set /p OK=Wenn das stimmt, PROBE eintippen und Enter druecken: 
if /i not "%OK%"=="PROBE" (
  echo Abgebrochen - nichts gestartet.
  pause
  exit /b 1
)
start "KI-Helfer Attrappe" python attrappe.py --port 8799 --schritte schritte-probe.json
timeout /t 3 /nobreak >nul
python ki_helfer.py --backend http://127.0.0.1:8799
echo.
echo Probe beendet. Log: %~dp0ki_helfer.log  -  das Fenster "KI-Helfer Attrappe" bitte schliessen.
pause

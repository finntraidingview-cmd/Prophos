@echo off
rem Nur BEOBACHTEN (KA3c-Auflage 3): Attrappe ohne Schritte - der Helfer macht KEINE Eingabe (keine Maus, keine Taste, kein Foto-Auftrag).
rem Er zeigt nur im kleinen Fenster, ob er den PC fuer frei oder belegt haelt, und schreibt ins Log, welches Chrome er wofuer haelt.
rem Panel und Puls laufen dabei normal weiter (nicht pausieren) - so laesst sich belegen, dass ein Puls-Lauf als "gesperrt" erscheint.
title Prophos KI-Helfer - nur beobachten
cd /d "%~dp0"
start "KI-Helfer Attrappe (leer)" python attrappe.py --port 8799 --schritte schritte-leer.json
timeout /t 3 /nobreak >nul
python ki_helfer.py --backend http://127.0.0.1:8799
echo.
echo Beobachten beendet. Log: %~dp0ki_helfer.log  -  das Fenster "KI-Helfer Attrappe (leer)" bitte schliessen.
pause

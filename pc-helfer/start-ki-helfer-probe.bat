@echo off
rem Probe OHNE Prophos-Backend (KA3): startet die lokale Attrappe mit schritte-probe.json (nur Foto + Mausbewegung + Warten,
rem KEIN Klick, KEIN Tippen) und den Helfer dagegen. Nur starten, wenn in Prophos in der naechsten Stunde kein Trade auf diesem PC ansteht:
rem die Attrappe gibt immer "frei" - die Trade-Sperre von Prophos gilt in der Probe NICHT (die lokale Puls-Sperre schon).
title Prophos KI-Helfer - Probe
cd /d "%~dp0"
start "KI-Helfer Attrappe" python attrappe.py --port 8799 --schritte schritte-probe.json
timeout /t 3 /nobreak >nul
python ki_helfer.py --backend http://127.0.0.1:8799
echo.
echo Probe beendet. Log: %~dp0ki_helfer.log  -  das Fenster "KI-Helfer Attrappe" bitte schliessen.
pause

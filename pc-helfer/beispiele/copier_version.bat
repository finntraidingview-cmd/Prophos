@echo off
rem Prophos-KI Beispiel-Befehl (nur lesend): zeigt Windows-Version, Copier-Version und die Copier-Skripte.
rem Ablage am PC: C:\Prophos-KI\befehle\copier_version.bat (ausserhalb der Datei-Wurzeln und von C:\mt5-copier).
rem Startet nichts, aendert nichts.
ver
echo.
echo Copier-Version:
type "C:\mt5-copier\VERSION"
echo.
echo Copier-Skripte:
dir /b "C:\mt5-copier\*.py"

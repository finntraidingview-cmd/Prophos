"""KI-Helfer (KB3 Zone 3, Prüfer-KANN zu 50b8fa0b): Stand von Run-Schlüsseln, Autostart-Ordnern und Diensten — NUR LESEN (OpenKey/EnumValue/EnumKey,
os.listdir). Nie schreiben; der Selbsttest prüft, dass hier keine schreibende Registry-Funktion vorkommt."""
import os


def lesen():
    """Prüfer-KANN zu 50b8fa0b: Run/RunOnce-Schlüssel (HKCU/HKLM), Autostart-Ordner (Benutzer + alle), Dienste (Namen) — für den Vorher/Nachher-Vergleich
    eines Setups. Fehler je Teil → leer."""
    import winreg
    aus = {"run": [], "autostart": [], "dienste": []}
    for wurzel, wname in ((winreg.HKEY_CURRENT_USER, "HKCU"), (winreg.HKEY_LOCAL_MACHINE, "HKLM")):
        for pfad in (r"Software\Microsoft\Windows\CurrentVersion\Run", r"Software\Microsoft\Windows\CurrentVersion\RunOnce"):
            try:
                with winreg.OpenKey(wurzel, pfad) as k:
                    i = 0
                    while True:
                        try:
                            n, v, _t = winreg.EnumValue(k, i)
                        except OSError:
                            break
                        aus["run"].append(f"{wname}\\{pfad.rsplit(chr(92), 1)[-1]}\\{n}={str(v)[:120]}")
                        i += 1
            except OSError:
                pass
    for ordner in (os.path.join(os.environ.get("APPDATA") or "", r"Microsoft\Windows\Start Menu\Programs\Startup"),
                   os.path.join(os.environ.get("ProgramData") or "", r"Microsoft\Windows\Start Menu\Programs\StartUp")):
        try:
            aus["autostart"] += [os.path.join(ordner, n) for n in os.listdir(ordner)]
        except OSError:
            pass
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services") as k:
            i = 0
            while True:
                try:
                    aus["dienste"].append(winreg.EnumKey(k, i))
                except OSError:
                    break
                i += 1
    except OSError:
        pass
    return aus

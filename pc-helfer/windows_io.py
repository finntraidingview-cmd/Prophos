"""KI-Helfer Version 0 — Augen und Hände unter Windows (KA3, 02.12.2026).

Nur ctypes + Standardbibliothek (schwache PCs, kein pip). Optional: Pillow (JPEG statt PNG), comtypes (kommt mit pywinauto, prüft
Passwortfelder auch im Browser über UI Automation).

UNGEPRÜFT AUF WINDOWS bis zum ersten Test am PC von Finn — siehe ANLEITUNG.md, Abschnitt „Was noch nie auf Windows lief“.
"""
import ctypes
import os
import re
import threading
import time
from ctypes import wintypes as wt

import helfer_kern as K

u32 = ctypes.WinDLL("user32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32")
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_ssize_t


# ── DPI: physische Pixel überall (Foto, Mausziel, Fenster) ───────────────────
def dpi_bewusst():
    try:
        u32.SetProcessDpiAwarenessContext.restype = wt.BOOL
        if u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):      # PER_MONITOR_AWARE_V2
            return "per_monitor_v2"
    except Exception:
        pass
    try:
        if ctypes.WinDLL("shcore").SetProcessDpiAwareness(2) == 0:
            return "per_monitor"
    except Exception:
        pass
    try:
        u32.SetProcessDPIAware()
        return "system"
    except Exception:
        return "keins"


def bildschirm():
    """Virtueller Bildschirm in physischen Pixeln → {x, y, b, h}."""
    gsm = u32.GetSystemMetrics
    gsm.argtypes, gsm.restype = [ctypes.c_int], ctypes.c_int
    return {"x": gsm(76), "y": gsm(77), "b": gsm(78), "h": gsm(79)}


# ── Bildschirmfoto (GDI wie order_bot._fehlerfoto_gdi) ──────────────────────
class _BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


for _f, _a, _r in ((u32.GetDC, [wt.HWND], wt.HDC), (u32.ReleaseDC, [wt.HWND, wt.HDC], ctypes.c_int),
                   (g32.CreateCompatibleDC, [wt.HDC], wt.HDC), (g32.CreateCompatibleBitmap, [wt.HDC, ctypes.c_int, ctypes.c_int], wt.HBITMAP),
                   (g32.SelectObject, [wt.HDC, wt.HGDIOBJ], wt.HGDIOBJ), (g32.DeleteObject, [wt.HGDIOBJ], wt.BOOL),
                   (g32.DeleteDC, [wt.HDC], wt.BOOL),
                   (g32.BitBlt, [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD], wt.BOOL),
                   (g32.GetDIBits, [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT], ctypes.c_int)):
    _f.argtypes, _f.restype = _a, _r


def foto(bild):
    """Ganzer virtueller Bildschirm → (bytes, typ 'jpg'|'png', {b, h} des Fotos)."""
    x, y, w, h = bild["x"], bild["y"], bild["b"], bild["h"]
    hdc = u32.GetDC(None)
    if not hdc:
        raise RuntimeError("GetDC gescheitert (keine Desktop-Sitzung?)")
    mdc, bmp = g32.CreateCompatibleDC(hdc), g32.CreateCompatibleBitmap(hdc, w, h)
    try:
        if not mdc or not bmp:
            raise RuntimeError("GDI-Speicher nicht angelegt")
        alt = g32.SelectObject(mdc, bmp)
        ok = g32.BitBlt(mdc, 0, 0, w, h, hdc, x, y, 0x00CC0020 | 0x40000000)
        g32.SelectObject(mdc, alt)
        if not ok:
            raise RuntimeError("BitBlt gescheitert (Sperrbildschirm/UAC vorn?)")
        bi = _BIH(ctypes.sizeof(_BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        puf = ctypes.create_string_buffer(w * h * 4)
        if g32.GetDIBits(mdc, bmp, 0, h, puf, ctypes.byref(bi), 0) != h:
            raise RuntimeError("GetDIBits las nicht alle Zeilen")
    finally:
        if bmp:
            g32.DeleteObject(bmp)
        if mdc:
            g32.DeleteDC(mdc)
        u32.ReleaseDC(None, hdc)
    fb, fh = K.foto_groesse(w, h)
    rgb = K.skalieren_bgra(puf.raw, w, h, fb, fh)
    daten, typ = K.foto_kodieren(rgb, fb, fh)
    return daten, typ, {"b": fb, "h": fh}


# ── Fenster ──────────────────────────────────────────────────────────────────
u32.GetForegroundWindow.restype = wt.HWND
u32.GetWindowTextLengthW.argtypes = [wt.HWND]
u32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
u32.WindowFromPoint.argtypes = [wt.POINT]
u32.WindowFromPoint.restype = wt.HWND
u32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
u32.GetAncestor.restype = wt.HWND


def _titel(hwnd):
    if not hwnd:
        return ""
    n = u32.GetWindowTextLengthW(hwnd)
    puf = ctypes.create_unicode_buffer(n + 1)
    u32.GetWindowTextW(hwnd, puf, n + 1)
    return puf.value


u32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.OpenProcess.restype = wt.HANDLE
k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]


def _prozess(hwnd):
    """Prozessname des Fensters (z. B. 'chrome.exe', 'terminal64.exe'); '' wenn nicht lesbar."""
    if not hwnd:
        return ""
    pid = wt.DWORD(0)
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    h = k32.OpenProcess(0x1000, False, pid.value)                       # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        puf, n = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
        if not k32.QueryFullProcessImageNameW(h, 0, puf, ctypes.byref(n)):
            return ""
        return os.path.basename(puf.value)
    finally:
        k32.CloseHandle(h)


class _UNICODE_STRING(ctypes.Structure):
    _fields_ = [("Length", wt.USHORT), ("MaximumLength", wt.USHORT), ("Buffer", ctypes.c_void_p)]


_BEFEHLSZEILE = {}                                                      # pid → (Zeit, Befehlszeile|None)


def _befehlszeile(pid):
    """Befehlszeile eines Prozesses (NtQueryInformationProcess, ProcessCommandLineInformation = 60, ab Windows 8.1) → str | None.
    Nur für Browser-Fenster gebraucht (Puls-Chrome-Profil bzw. Debug-Port 9333 erkennen). 10 s zwischengespeichert."""
    jetzt = time.time()
    alt = _BEFEHLSZEILE.get(pid)
    if alt and jetzt - alt[0] < 10:
        return alt[1]
    wert = None
    h = k32.OpenProcess(0x1000, False, pid)                             # PROCESS_QUERY_LIMITED_INFORMATION
    if h:
        try:
            nt = ctypes.WinDLL("ntdll")
            nt.NtQueryInformationProcess.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG)]
            nt.NtQueryInformationProcess.restype = ctypes.c_long
            n = wt.ULONG(0)
            nt.NtQueryInformationProcess(h, 60, None, 0, ctypes.byref(n))
            if 0 < n.value < 1 << 20:
                puf = ctypes.create_string_buffer(n.value)
                if nt.NtQueryInformationProcess(h, 60, puf, n.value, ctypes.byref(n)) == 0:
                    us = _UNICODE_STRING.from_buffer(puf)
                    wert = ctypes.wstring_at(us.Buffer, us.Length // 2) if us.Buffer and us.Length else ""
        except Exception:
            wert = None
        finally:
            k32.CloseHandle(h)
    _BEFEHLSZEILE[pid] = (jetzt, wert)
    return wert


def _klasse(hwnd):
    puf = ctypes.create_unicode_buffer(128)
    try:
        u32.GetClassNameW(hwnd, puf, 128)
    except Exception:
        return ""
    return puf.value or ""


def _shell_dialog(hwnd):
    """KB3-Gegenblick 3: Datei-/Druck-/Ordner-Dialog unabhängig vom Titel — Dialog-Klasse #32770 mit einer Shell-Ansicht (SHELLDLL_DefView,
    DirectUIHWND) oder Adresszeile (Breadcrumb Parent) darin. Fehler → True (im Zweifel gesperrt) bei #32770."""
    if not hwnd or _klasse(hwnd) != "#32770":
        return False
    gefunden = [False]
    WNDENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def je(h, _):
        if _klasse(h) in ("SHELLDLL_DefView", "DirectUIHWND", "Breadcrumb Parent", "ReBarWindow32"):
            gefunden[0] = True
            return False
        return True
    try:
        u32.EnumChildWindows(hwnd, WNDENUM(je), 0)
    except Exception:
        return True
    return gefunden[0]


def _fenster_info(hwnd):
    """(Titel, Prozess, Art) — Art = helfer_kern.browser_art (Puls-Chrome / KI-Browser / fremder Browser / kein Browser). KB3: Shell-Datei-Dialoge
    bekommen „[Datei-Dialog] “ vor den Titel (helfer_kern.dateidialog sperrt sie dann, gleich welcher Titel/Prozess)."""
    titel, prozess = _titel(hwnd), _prozess(hwnd)
    if _shell_dialog(hwnd):
        titel = "[Datei-Dialog] " + str(titel or "")
    if not prozess:
        return titel, prozess, "unbekannt" if hwnd else ""
    if K.os_basis(prozess) not in K.BROWSER_PROZESSE:
        return titel, prozess, "kein_browser"
    pid = wt.DWORD(0)
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return titel, prozess, K.browser_art(prozess, _befehlszeile(pid.value) if pid.value else None)


def browser_fenster():
    """KA3c-Auflage 3: alle sichtbaren Hauptfenster von Browsern mit ihrer Art (Puls-Chrome / KI-Chrome / fremd / unklar) → [(art, prozess, titel)]."""
    WNDENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    u32.EnumWindows.argtypes = [WNDENUM, wt.LPARAM]
    u32.IsWindowVisible.argtypes = [wt.HWND]
    u32.GetWindow.argtypes, u32.GetWindow.restype = [wt.HWND, wt.UINT], wt.HWND
    out = []

    def je(h, _):
        try:
            if u32.IsWindowVisible(h) and not u32.GetWindow(h, 4) and _titel(h):       # GW_OWNER: nur Hauptfenster
                t, p, a = _fenster_info(h)
                if K.os_basis(p) in K.BROWSER_PROZESSE:
                    out.append((a, p, t))
        except Exception:
            pass
        return True
    u32.EnumWindows(WNDENUM(je), 0)
    return out


def _fenster_profil(hwnd):
    """KA5: Chrome-Profil-Verzeichnis eines Fensters aus PKEY_AppUserModel_RelaunchCommand (wie order_bot._fenster_profil, pywin32). '' = nicht lesbar."""
    try:
        import pywintypes
        from win32com.propsys import propsys
        fmt = pywintypes.IID("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")
        store = propsys.SHGetPropertyStoreForWindow(int(hwnd), propsys.IID_IPropertyStore)
        return K.chrome_profil_aus_befehl(str(store.GetValue((fmt, 2)).GetValue() or ""))
    except Exception:
        return ""


def kennung_vorn():
    """KA5: (Fenster-Kennung, Chrome-Profil) des Vordergrundfensters."""
    h = u32.GetForegroundWindow()
    return (int(h) if h else None), (_fenster_profil(h) if h else "")


def kennung_bei(px, py):
    """KA5: (Fenster-Kennung des Wurzelfensters unter dem Punkt, Chrome-Profil)."""
    h = u32.WindowFromPoint(wt.POINT(int(px), int(py)))
    r = u32.GetAncestor(h, 2) if h else None
    return (int(r) if r else None), (_fenster_profil(r) if r else "")


def popup_besitzer_bei(px, py):
    """KL1: Liegt unter dem Punkt ein titelloses Chrome-Popup (z. B. Autovorschlag gespeicherter Zugangsdaten), das einem anderen Fenster gehört?
    → Besitzer-Fenster (GA_ROOTOWNER) oder None. Nur Klasse Chrome_WidgetWin_1, kein Titel, derselbe Prozess wie der Besitzer."""
    h = u32.WindowFromPoint(wt.POINT(int(px), int(py)))
    r = u32.GetAncestor(h, 2) if h else None
    if not r:
        return None
    o = u32.GetAncestor(r, 3)                                          # GA_ROOTOWNER
    if not o or int(o) == int(r) or _klasse(r) != "Chrome_WidgetWin_1" or _titel(r).strip():
        return None
    pr, po = wt.DWORD(), wt.DWORD()
    u32.GetWindowThreadProcessId(r, ctypes.byref(pr))
    u32.GetWindowThreadProcessId(o, ctypes.byref(po))
    return int(o) if pr.value and pr.value == po.value else None


def vorn_hwnd():
    """KB2: Handle des Vordergrundfensters (Wechsel während einer Aktion = loslassen)."""
    return int(u32.GetForegroundWindow() or 0)


def passwort_rechtecke(px, py):
    """Prüfer-Folgepunkt KL1 (03.12.2026): Rechtecke aller Felder mit IsPassword (UI Automation) im Fenster unter dem Punkt, dazu das Element am Punkt,
    wenn es selbst ein Passwortfeld ist. → [(l, o, r, u)] oder None (UIA nicht verfügbar/Fehler — der Helfer sperrt dann den Klick)."""
    try:
        if _UIA["obj"] is None and _UIA["fehler"] is None:
            import comtypes.client
            mod = comtypes.client.GetModule("UIAutomationCore.dll")
            _UIA["obj"] = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=mod.IUIAutomation)
        ua = _UIA["obj"]
        if ua is None:
            return None
    except Exception as e:
        _UIA["fehler"] = f"{type(e).__name__}"
        return None
    try:   # Fehler beim Suchen schalten UIA NICHT dauerhaft ab (nur dieser Klick wird gesperrt)
        import comtypes.client
        punkt_typ = getattr(comtypes.client.GetModule("UIAutomationCore.dll"), "tagPOINT")   # comtypes erwartet seinen eigenen POINT-Typ
        aus = []
        el = ua.ElementFromPoint(punkt_typ(int(px), int(py)))
        if el is not None and el.CurrentIsPassword:
            b = el.CurrentBoundingRectangle
            aus.append((b.left, b.top, b.right, b.bottom))
        h = u32.WindowFromPoint(wt.POINT(int(px), int(py)))
        r = u32.GetAncestor(h, 2) if h else None
        if not r:
            return None
        wurzel = ua.ElementFromHandle(r)
        bedingung = ua.CreatePropertyCondition(30019, True)          # UIA_IsPasswordPropertyId
        liste = wurzel.FindAll(4, bedingung)                         # TreeScope_Descendants
        for i in range(int(liste.Length or 0)):
            b = liste.GetElement(i).CurrentBoundingRectangle
            aus.append((b.left, b.top, b.right, b.bottom))
        return aus
    except Exception:
        return None


def inhalte_vorn():
    """ATC1b: wie viele sichtbare Seiten-Inhalte (Chrome_RenderWidgetHostHWND) hat das Vordergrundfenster? 1 = nur der Tab; >1 = Seitenleiste/geteilte
    Ansicht; 0 = keine gefunden; None = nicht lesbar."""
    try:
        r = u32.GetForegroundWindow()
        if not r:
            return None
        n = [0]
        WNDENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def je(c, _):
            if _klasse(c) == "Chrome_RenderWidgetHostHWND" and u32.IsWindowVisible(c):
                rc = wt.RECT()
                if u32.GetWindowRect(c, ctypes.byref(rc)) and rc.right > rc.left and rc.bottom > rc.top:
                    n[0] += 1
            return True
        u32.EnumChildWindows(r, WNDENUM(je), 0)
        return n[0]
    except Exception:
        return None


def inhalt_bei(px, py):
    """ATC1: liegt der Punkt im Seiten-Inhalt (Chrome_RenderWidgetHostHWND) des Chrome-Fensters unter ihm? → True · False (Fenster hat sichtbaren Inhalt,
    der Punkt liegt daneben: Tab-Leiste, Lesezeichen-Leiste, Knöpfe) · None (kein Inhalt gefunden/unlesbar — zählt wie Inhalt, fail-closed)."""
    pt = wt.POINT(int(px), int(py))
    h = u32.WindowFromPoint(pt)
    if not h:
        return None
    if _klasse(h) == "Chrome_RenderWidgetHostHWND":
        return True
    r = u32.GetAncestor(h, 2)
    if not r or _klasse(r) != "Chrome_WidgetWin_1":
        return None
    rechtecke = []
    WNDENUM = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def je(c, _):
        try:
            if _klasse(c) == "Chrome_RenderWidgetHostHWND" and u32.IsWindowVisible(c):
                rc = wt.RECT()
                if u32.GetWindowRect(c, ctypes.byref(rc)):
                    rechtecke.append((rc.left, rc.top, rc.right, rc.bottom))
        except Exception:
            pass
        return True
    u32.EnumChildWindows(r, WNDENUM(je), 0)
    return K.punkt_im_inhalt(int(px), int(py), rechtecke)


def titel_vorn():
    return _titel(u32.GetForegroundWindow())


def fenster_vorn():
    """(Titel, Prozess, Art) des Vordergrundfensters."""
    return _fenster_info(u32.GetForegroundWindow())


def fenster_bei(px, py):
    """(Titel, Prozess, Art) des obersten Fensters unter dem Punkt (Wurzelfenster, nicht das Kind-Steuerelement)."""
    h = u32.WindowFromPoint(wt.POINT(int(px), int(py)))
    return _fenster_info(u32.GetAncestor(h, 2) if h else None)          # GA_ROOT


def titel_bei(px, py):
    return fenster_bei(px, py)[0]


# ── Bildschirm gesperrt? ─────────────────────────────────────────────────────
u32.OpenInputDesktop.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
u32.OpenInputDesktop.restype = wt.HANDLE
u32.GetUserObjectInformationW.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD)]
u32.CloseDesktop.argtypes = [wt.HANDLE]


def bildschirm_gesperrt():
    """True, wenn nicht der normale Desktop die Eingabe hat (Sperrbildschirm, UAC, Strg+Alt+Entf) oder es nicht feststellbar ist."""
    h = u32.OpenInputDesktop(0, False, 0x0100 | 0x0001)                # DESKTOP_SWITCHDESKTOP | DESKTOP_READOBJECTS (scheitert gesperrt)
    if not h:
        return True
    try:
        puf = ctypes.create_unicode_buffer(256)
        n = wt.DWORD(0)
        if not u32.GetUserObjectInformationW(h, 2, puf, ctypes.sizeof(puf), ctypes.byref(n)):   # UOI_NAME
            return True
        return puf.value.lower() != "default"
    finally:
        u32.CloseDesktop(h)


# ── Puls/Echo arbeitet gerade? (lokale zweite Linie neben dem Backend) ───────
k32.OpenMutexW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
k32.OpenMutexW.restype = wt.HANDLE
k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
k32.ReleaseMutex.argtypes = [wt.HANDLE]
k32.CloseHandle.argtypes = [wt.HANDLE]


def echo_tipp_belegt():
    """Hält gerade ein Echo-/Panel-Lauf die PC-Tipp-Sperre (Local\\ProphosEchoTipp)? Kurz probieren, sofort wieder freigeben."""
    h = k32.OpenMutexW(0x00100000 | 0x0001, False, "Local\\ProphosEchoTipp")   # SYNCHRONIZE | MUTEX_MODIFY_STATE
    if not h:
        return False                                                    # gibt es nicht = niemand tippt
    try:
        r = k32.WaitForSingleObject(h, 0)
        if r in (0, 0x80):                                              # WAIT_OBJECT_0 / ABANDONED → war frei
            k32.ReleaseMutex(h)
            return False
        return True
    finally:
        k32.CloseHandle(h)


def panel_beschaeftigt():
    """S1: das Panel meldet über seine vorhandene Tür GET 127.0.0.1:8770/api/beschaeftigt jeden Halter von TV_ORDER_LOCK (alle TradingView-/
    TopstepX-Läufe: Orbit-Start, Close, Lesungen, Neuladen), MT5-Orders, Polar, K3, laufende Panel-Aufrufe. → (belegt, gründe).
    Nicht erreichbar / unlesbar → belegt (fail-closed)."""
    import json
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:8770/api/beschaeftigt", timeout=1.5) as r:
            d = json.loads(r.read().decode("utf-8") or "{}")
        if d.get("ok") is True and d.get("frei") is True:
            return False, []
        return True, [str(x) for x in (d.get("gruende") or ["Panel meldet belegt"])][:4]
    except Exception as e:
        return True, [f"Panel nicht erreichbar ({type(e).__name__})"]


def puls_laeuft(mt5_ordner):
    """→ (läuft, grund). Panel meldet Arbeit, Handlauf-Sperre von Puls frisch (≤ 15 min) oder Echo-Tipp-Sperre belegt."""
    try:
        if puls_kommt():                                                # KB2: schnellster Weg — Puls/Echo hat „ich komme“ gesetzt
            return True, "Puls/Echo kommt (Vorrang-Signal)"
    except Exception:
        return True, "Vorrang-Signal nicht lesbar"
    belegt, gruende = panel_beschaeftigt()
    if belegt:
        return True, "Panel: " + "; ".join(gruende)[:120]
    p = os.path.join(mt5_ordner, "puls_handlauf.lock")
    try:
        if K.handlauf_frisch(os.path.getmtime(p), time.time()):
            return True, "Puls-Handlauf-Sperre"
    except OSError:
        pass
    try:
        return (True, "Echo-Tipp-Sperre") if echo_tipp_belegt() else (False, "")
    except Exception:
        return True, "Echo-Tipp-Sperre nicht lesbar"                    # nicht feststellbar → wie belegt


# ── KB2 KI-VORRANG, Helfer-Seite (02.12.2026; Puls-Seite: mt5-copier/panel.py + order_bot.py, Block „KB2 KI-VORRANG“) ──
# Der Mutex Local\ProphosKiEingabe EXISTIERT, solange der Helfer läuft (ein Handle für die ganze Laufzeit) — daran erkennt Puls, dass es einen Helfer
# gibt. BESESSEN wird er nur während einer Aktion. Vor jedem einzelnen Eingabe-Ereignis prüft der Helfer das Ereignis Local\ProphosPulsKommt: gesetzt →
# sofort loslassen (Puls wartet höchstens 1,5 s und läuft dann in jedem Fall).
KI_EINGABE_MUTEX = "Local\\ProphosKiEingabe"
# Prüfer KB2 W2: Panel und Bot setzen je ein eigenes Ereignis (Name aus ihrem Dateinamen) — der Helfer prüft beide
KI_PULS_KOMMT = ("Local\\ProphosPulsKommt-panel.py", "Local\\ProphosPulsKommt-order_bot.py")
_KI_MUTEX = {"h": None}
k32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
k32.CreateMutexW.restype = wt.HANDLE
k32.OpenEventW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
k32.OpenEventW.restype = wt.HANDLE


def ki_mutex_anlegen():
    """Beim Start des Helfers einmal: Mutex anlegen (nicht besitzen) und den Handle bis zum Prozess-Ende halten."""
    if not _KI_MUTEX["h"]:
        _KI_MUTEX["h"] = k32.CreateMutexW(None, False, KI_EINGABE_MUTEX)
    return bool(_KI_MUTEX["h"])


_VORRANG = {"an": None, "at": 0.0}


def vorrang_an(mt5_ordner, jetzt=None):
    """KB2d: ist der Vorrang-Kern im Panel/Bot dieses PCs freigeschaltet (mt5_ordner\\ki_vorrang.json {"vorrang": true})? Höchstens alle 30 s gelesen,
    fehlt/kaputt/Lesefehler = aus. Ohne ihn öffnet Puls den Helfer-Mutex nie — der Helfer darf dann keine Eingabe machen."""
    import json
    import time
    j = time.monotonic() if jetzt is None else jetzt
    if _VORRANG["an"] is None or j - _VORRANG["at"] >= 30.0:
        try:
            with open(os.path.join(mt5_ordner, "ki_vorrang.json"), "r", encoding="utf-8") as f:
                d = json.load(f)
            _VORRANG["an"] = isinstance(d, dict) and d.get("vorrang") is True
        except Exception:
            _VORRANG["an"] = False
        _VORRANG["at"] = j
    return _VORRANG["an"] is True


def puls_kommt():
    """Hat Puls/Echo „ich komme“ gesetzt? Das Ereignis wird je Prüfung nur kurz geöffnet (stirbt das Panel, verschwindet es)."""
    for name in KI_PULS_KOMMT:
        h = k32.OpenEventW(0x00100000, False, name)                     # SYNCHRONIZE
        if not h:
            continue
        try:
            if k32.WaitForSingleObject(h, 0) == 0:
                return True
        finally:
            k32.CloseHandle(h)
    return False


class EingabeSperre:
    """Besitz des Mutex für EINE Aktion. ok = False, wenn er nicht in 2 s zu bekommen war (dann keine Eingabe)."""

    def __init__(self):
        ki_mutex_anlegen()
        self.h, self.ok = _KI_MUTEX["h"], False

    def __enter__(self):
        if self.h:
            self.ok = k32.WaitForSingleObject(self.h, 2000) in (0, 0x80)
        return self

    def __exit__(self, *a):
        if self.h and self.ok:
            try:
                k32.ReleaseMutex(self.h)
            except Exception:
                pass
        self.ok = False


# ── Passwortfeld im Fokus? ───────────────────────────────────────────────────
class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("flags", wt.DWORD), ("hwndActive", wt.HWND), ("hwndFocus", wt.HWND), ("hwndCapture", wt.HWND),
                ("hwndMenuOwner", wt.HWND), ("hwndMoveSize", wt.HWND), ("hwndCaret", wt.HWND), ("rcCaret", wt.RECT)]


_UIA = {"obj": None, "fehler": None}


_UIA_TYPEN = {50000: "button", 50002: "checkbox", 50003: "combobox", 50004: "edit", 50005: "hyperlink", 50008: "list", 50007: "listitem",
              50011: "menuitem", 50013: "radiobutton", 50020: "text", 50030: "document", 50032: "window", 50033: "pane", 50018: "tab"}
_FOKUS_HINWEIS = (("password", ("password", "passwort", "kennwort")), ("card", ("card", "karte", "cvc", "cvv", "expiry", "ablauf", "iban")),
                  ("otp", ("otp", "one-time", "einmal", "2fa", "verification code", "bestätigungscode")), ("code", ("pin", "code")))


def fokus_art():
    """Art des fokussierten Elements für den Kopf: 'password' | 'card' | 'otp' | 'code' | Steuerelement-Art ('edit', 'button', …) | ''.
    Über UI Automation (auch Chrome-Felder), sonst klassisches Feld (ES_PASSWORD → 'password', sonst 'edit')."""
    try:
        pw = passwortfeld_im_fokus()
        if pw is True:
            return "password"
        if _UIA["obj"] is not None:
            el = _UIA["obj"].GetFocusedElement()
            name = " ".join(str(x or "") for x in (el.CurrentName, el.CurrentAutomationId, el.CurrentHelpText)).lower()
            art = _UIA_TYPEN.get(int(el.CurrentControlType), "")
            if art in ("edit", "combobox") and _ADRESSLEISTE.search(str(el.CurrentName or "")):   # Prüfer-Auflage SOLL 2: Adressleiste des Browsers
                return "adressleiste"
            if art in ("edit", "combobox", "document", ""):
                for kurz, woerter in _FOKUS_HINWEIS:
                    if any(w in name for w in woerter):
                        return kurz
            return art
        return "edit" if pw is False else ""
    except Exception:
        return ""


_ADRESSLEISTE = re.compile(r"adress|address|suchleiste|search bar|omnibox", re.I)


def adresse_browser(arten=("ki_browser",)):
    """KA3d/KA5: Adresse des aktiven Tabs — NUR wenn das Vordergrundfenster eine der Browser-Arten ist (Standard das eigene KI-Chrome; KA5 auch
    das lokal freigegebene normale Chrome, nie Puls-Chrome). Über UI Automation (Bedienhilfen-
    Schnittstelle) das Eingabefeld der Adressleiste des Fensters (Name „Adress- und Suchleiste“ / „Address and search bar“) und dessen
    Wert. Kein Debug-Port, keine Erweiterung. Nicht erkennbar → '' (der Kopf geht dann auf braucht_finn)."""
    try:
        hwnd = u32.GetForegroundWindow()
        if _fenster_info(hwnd)[2] not in tuple(a for a in arten if a in ("ki_browser", "browser_fremd")):
            return ""
        if _UIA["obj"] is None:
            passwortfeld_im_fokus()                                    # legt das UIA-Objekt an, falls comtypes da ist
        uia = _UIA["obj"]
        if uia is None:
            return ""
        wurzel = uia.ElementFromHandle(hwnd)
        bed = uia.CreatePropertyCondition(30003, 50004)                 # UIA_ControlTypePropertyId = Edit
        felder = wurzel.FindAll(4, bed)                                 # TreeScope_Descendants
        for i in range(min(felder.Length, 40)):
            el = felder.GetElement(i)
            if _ADRESSLEISTE.search(str(el.CurrentName or "")):
                return K.adresse_bereinigen(el.GetCurrentPropertyValue(30045))   # UIA_ValueValuePropertyId
        return ""
    except Exception:
        return ""


def passwortfeld_im_fokus():
    """True/False, None = nicht prüfbar. Erst UI Automation (auch Chrome-Felder; comtypes kommt mit pywinauto), sonst klassisches
    Eingabefeld mit ES_PASSWORD."""
    try:
        if _UIA["obj"] is None and _UIA["fehler"] is None:
            import comtypes.client
            mod = comtypes.client.GetModule("UIAutomationCore.dll")
            _UIA["obj"] = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=mod.IUIAutomation)
        if _UIA["obj"] is not None:
            el = _UIA["obj"].GetFocusedElement()
            return bool(el.CurrentIsPassword)
    except Exception as e:
        _UIA["fehler"] = f"{type(e).__name__}"
    try:
        vorn = _prozess(u32.GetForegroundWindow())
        if K.os_basis(vorn) in K.BROWSER_PROZESSE:
            return None                                                 # W1: Web-Felder sieht ES_PASSWORD nie → ehrlich „nicht prüfbar“
        gi = _GUITHREADINFO()
        gi.cbSize = ctypes.sizeof(gi)
        u32.GetGUIThreadInfo.argtypes = [wt.DWORD, ctypes.POINTER(_GUITHREADINFO)]
        if u32.GetGUIThreadInfo(0, ctypes.byref(gi)) and gi.hwndFocus:
            u32.GetWindowLongW.argtypes, u32.GetWindowLongW.restype = [wt.HWND, ctypes.c_int], ctypes.c_long
            return bool(u32.GetWindowLongW(gi.hwndFocus, -16) & 0x0020)   # GWL_STYLE & ES_PASSWORD
    except Exception:
        pass
    return None


# ── Eingaben (SendInput, eingespeist) ───────────────────────────────────────
class _MI(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _KI(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _HI(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _U(ctypes.Union):
    _fields_ = [("mi", _MI), ("ki", _KI), ("hi", _HI)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _U)]


u32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
u32.SendInput.restype = wt.UINT
u32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
MARKE = 0x4B41334B                                                     # dwExtraInfo „KA3K“: unsere eigenen Eingaben

M_MOVE, M_ABS, M_VDESK = 0x0001, 0x8000, 0x4000
M_LDOWN, M_LUP, M_RDOWN, M_RUP, M_WHEEL = 0x0002, 0x0004, 0x0008, 0x0010, 0x0800
K_UP, K_UNICODE = 0x0002, 0x0004


def _senden(*eingaben):
    arr = (_INPUT * len(eingaben))(*eingaben)
    n = u32.SendInput(len(eingaben), arr, ctypes.sizeof(_INPUT))
    if n != len(eingaben):
        raise RuntimeError(f"SendInput nahm {n}/{len(eingaben)} (UIPI: höher berechtigtes Fenster vorn?)")


def _maus(flags, dx=0, dy=0, data=0):
    return _INPUT(0, _U(mi=_MI(dx, dy, data & 0xFFFFFFFF, flags, 0, MARKE)))


def _taste(vk=0, scan=0, flags=0):
    return _INPUT(1, _U(ki=_KI(vk, scan, flags, 0, MARKE)))


def cursor():
    p = wt.POINT()
    u32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def maustaste_unten():
    """0.9.20 Maus-Aufnahme: ist die linke Maustaste gerade gedrückt? (GetAsyncKeyState VK_LBUTTON, nur Lesen)"""
    try:
        return bool(u32.GetAsyncKeyState(0x01) & 0x8000)
    except Exception:
        return False


def maus_auf(px, py, bild):
    nx, ny = K.norm_absolut(px, py, bild)
    _senden(_maus(M_MOVE | M_ABS | M_VDESK, nx, ny))


# KT1 (03.12.2026): Tasten wie eine echte Tastatur — Tastencode UND Scancode, Erweitert-Bit für Pfeile/Pos1/Ende/Entf/Einfg/Bild/rechte Alt/Strg
# (wie pywinauto im Puls-Weg). Vorher nur der Tastencode ohne Scancode.
K_EXT = 0x0001
_VK_ERWEITERT = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0xA3, 0xA5, 0x5B, 0x5C, 0x6F, 0x90}
u32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
u32.MapVirtualKeyW.restype = wt.UINT
u32.MapVirtualKeyExW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p]
u32.MapVirtualKeyExW.restype = wt.UINT
u32.VkKeyScanExW.argtypes = [wt.WCHAR, ctypes.c_void_p]
u32.VkKeyScanExW.restype = ctypes.c_short
u32.GetKeyboardLayout.argtypes = [wt.DWORD]
u32.GetKeyboardLayout.restype = ctypes.c_void_p
u32.GetKeyState.argtypes = [ctypes.c_int]
u32.GetKeyState.restype = ctypes.c_short


def _hkl_vorn():
    """Tastatur-Layout des Fensters vorn (DE/US: Z/Y vertauscht) — für Scancode und Tastenplan."""
    hwnd = u32.GetForegroundWindow()
    return u32.GetKeyboardLayout(u32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0)


def _taste_ev(vk, unten, hkl=None):
    # Prüfer-Stopp e6aa1425 H2: Scancode nach dem Layout des ZIELfensters (MapVirtualKeyExW), nicht nach dem des Helfer-Threads
    flags = (0 if unten else K_UP) | (K_EXT if vk in _VK_ERWEITERT else 0)
    return _taste(vk=vk, scan=u32.MapVirtualKeyExW(vk, 0, hkl if hkl is not None else _hkl_vorn()) & 0xFF, flags=flags)


def taste_unten_oben(vk, unten):
    _senden(_taste_ev(vk, unten))


def zeichen_plan(c):
    """KT1: Tastenplan für ein Zeichen auf dem Tastatur-Layout des Fensters vorn → (vk, [umschalter]) oder None (helfer_kern.zeichen_plan)."""
    if len(c) != 1 or ord(c) > 0xFFFF:                                 # Gegenblick: außerhalb BMP (Emoji) → Unicode-Ersatzpaar wie bisher
        return None
    hkl = _hkl_vorn()
    caps = bool(u32.GetKeyState(0x14) & 1)
    v = int(u32.VkKeyScanExW(c, hkl))                                 # c_short: -1 = keine Taste → None
    tot = v >= 0 and bool(u32.MapVirtualKeyExW(v & 0xFF, 2, hkl) & 0x80000000)   # Gegenblick: tote Taste (^ ´ `) → Unicode
    buchstabe = c.isalpha() and c.lower() != c.upper() and len(c.upper()) == 1 and len(c.lower()) == 1   # ß/µ: keine eindeutige Großform
    return K.zeichen_plan(v, caps, buchstabe, tot)


def zeichen(c, halte=None, mod_abstand=None):
    """KT1 (03.12.2026, „genau wie ein Puls“): ein Zeichen wie auf einer echten Tastatur — Umschalter (Shift/AltGr) drücken, Taste drücken,
    halte Sekunden unten lassen, loslassen, Umschalter lösen (Tastencode + Scancode). Nur wenn das Layout keine Taste dafür hat (Emoji,
    fremde Schrift): Unicode-Paket wie bisher, aber auch mit Haltezeit. halte/mod_abstand kommen gewürfelt vom Helfer (helfer_kern-Takte);
    ohne Angabe 30–110 ms bzw. 20–60 ms."""
    import random as _r
    h = float(halte) if halte is not None else _r.uniform(0.03, 0.11)
    m = float(mod_abstand) if mod_abstand is not None else _r.uniform(0.02, 0.06)
    if c == "\n":
        _senden(_taste_ev(0x0D, True))
        time.sleep(h)
        _senden(_taste_ev(0x0D, False))
        return
    plan = zeichen_plan(c)
    if plan:
        vk, mods = plan
        gedrueckt = []
        try:
            for mv in mods:
                _senden(_taste_ev(mv, True))
                gedrueckt.append(mv)
                time.sleep(m)
            _senden(_taste_ev(vk, True))
            gedrueckt.append(vk)
            time.sleep(h)
        finally:                                                        # nie eine Taste unten hängen lassen
            for gv in reversed(gedrueckt):
                _senden(_taste_ev(gv, False))
                if gv != vk:
                    time.sleep(m * 0.6)
        return
    code = ord(c)
    if code > 0xFFFF:                                                   # außerhalb BMP: Ersatzpaar
        code -= 0x10000
        teile = (0xD800 + (code >> 10), 0xDC00 + (code & 0x3FF))
    else:
        teile = (code,)
    for t in teile:
        _senden(_taste(scan=t, flags=K_UNICODE))
        time.sleep(h)                                                   # KT1: auch hier Haltezeit statt Drücken+Loslassen im selben Paket
        _senden(_taste(scan=t, flags=K_UNICODE | K_UP))


def knopf(art, unten):
    f = {("links", True): M_LDOWN, ("links", False): M_LUP, ("rechts", True): M_RDOWN, ("rechts", False): M_RUP}[(art, bool(unten))]
    _senden(_maus(f))


def rad(menge):
    _senden(_maus(M_WHEEL, data=int(menge) * 120))


KI_CHROME_PROFIL = os.path.join(os.environ.get("LOCALAPPDATA", r"C:\Users\Public"), "Prophos", "ki-chrome")


def chrome_pfad():
    for basis in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if basis:
            p = os.path.join(basis, "Google", "Chrome", "Application", "chrome.exe")
            if os.path.isfile(p):
                return p
    return None


def ki_chrome_einstellungen_setzen():
    """Vorbereitung Stufe 2: im KI-Chrome-Profil (nur dort) „vor jedem Download fragen“ + Download-Ordner, den es nicht gibt (helfer_kern.
    ki_chrome_einstellungen). Läuft das KI-Chrome schon, überschreibt es Preferences beim Beenden — darum vor JEDEM Start neu gesetzt."""
    import json
    pfad = os.path.join(KI_CHROME_PROFIL, "Default", "Preferences")
    try:
        with open(pfad, encoding="utf-8") as f:
            roh = json.load(f)
    except (OSError, ValueError):
        roh = {}
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad + ".neu", "w", encoding="utf-8") as f:
        json.dump(K.ki_chrome_einstellungen(roh), f)
    os.replace(pfad + ".neu", pfad)


def programm_starten(befehl):
    """KB3 Zone programme: argv aus helfer_kern.programm_befehl (Programm aus der lokalen Liste + höchstens eine erlaubte Datei). Ohne Shell
    (shell=False), keine freie Befehlszeile, eigenes Fenster."""
    import subprocess
    if not isinstance(befehl, list) or not befehl or not str(befehl[0]).lower().endswith(".exe"):
        raise RuntimeError("programm_starten: nur eine .exe aus der lokalen Liste")
    befehl = [str(x) for x in befehl]
    if not os.path.exists(befehl[0]) and os.path.basename(befehl[0]).lower() == "mspaint.exe":
        # Windows 11: Paint ist eine Store-App, System32\mspaint.exe fehlt — der App-Alias im Benutzerprofil startet sie (0.9.24, 03.12.2026)
        alias = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WindowsApps\mspaint.exe")
        if os.path.exists(alias):
            befehl[0] = alias
    subprocess.Popen(befehl, close_fds=True, shell=False)


def _job_fuer(p):
    """S2: Prozess in ein Job-Objekt mit JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE — Schließen des Jobs beendet den ganzen Baum. Fehler → None (taskkill /T)."""
    try:
        k32_ = ctypes.WinDLL("kernel32", use_last_error=True)

        class _BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wt.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]

        class _IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("a", "b", "c", "d", "e", "f")]

        class _EXT(ctypes.Structure):
            _fields_ = [("Basic", _BASIC), ("Io", _IO), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
        job = k32_.CreateJobObjectW(None, None)
        if not job:
            return None
        info = _EXT()
        info.Basic.LimitFlags = 0x2000   # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k32_.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):   # JobObjectExtendedLimitInformation
            k32_.CloseHandle(job)
            return None
        h = k32_.OpenProcess(0x0101, False, p.pid)   # PROCESS_TERMINATE | PROCESS_SET_QUOTA
        ok = h and k32_.AssignProcessToJobObject(job, h)
        if h:
            k32_.CloseHandle(h)
        if not ok:
            k32_.CloseHandle(job)
            return None
        return job
    except Exception:
        return None


def _job_zu(job):
    if job:
        try:
            ctypes.WinDLL("kernel32").CloseHandle(job)   # beendet noch laufende Kinder (KILL_ON_JOB_CLOSE)
        except Exception:
            pass


def _baum_beenden(p, job):
    """S2: ganzen Prozessbaum beenden — Job schließen; zusätzlich taskkill /T /F (voller Pfad), falls kein Job da war."""
    import subprocess
    _job_zu(job)
    try:
        subprocess.run([K.SYSTEM32 + r"\taskkill.exe", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=20, creationflags=0x08000000)
    except Exception:
        pass
    try:
        p.kill()
        p.wait(5)
    except Exception:
        pass


def system_schnappschuss():
    """Prüfer-KANN zu 50b8fa0b: Vorher/Nachher-Stand eines Setups — eigenes, nur LESENDES Modul (dieses Modul bleibt ohne Registry-Zugriff)."""
    import schnappschuss
    return schnappschuss.lesen()


def _uac_offen():
    """Gegenblick Zone 3 Wichtig 2: läuft gerade eine UAC-Abfrage (consent.exe)? Über tasklist mit vollem Pfad; Fehler → False."""
    import subprocess
    try:
        r = subprocess.run([K.SYSTEM32 + r"\tasklist.exe", "/FI", "IMAGENAME eq consent.exe", "/NH"], capture_output=True, text=True, timeout=10,
                           creationflags=0x08000000)
        return "consent.exe" in (r.stdout or "").lower()
    except Exception:
        return False


def befehl_ausfuehren(argv, ordner, sekunden, stopp, uac_pruefen=False):
    """KB3 Zone shell: benannten Befehl ausführen (argv aus helfer_kern.befehl_argv, shell=False, ohne Fenster), Ausgabe einsammeln, bei Not-Aus
    oder Zeitlimit beenden. → (Rückgabecode | None bei Abbruch, Ausgabe)."""
    import subprocess
    import tempfile
    with tempfile.TemporaryFile() as aus:
        try:
            p = subprocess.Popen([str(x) for x in argv], cwd=ordner or None, stdout=aus, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 shell=False, creationflags=0x08000000)   # CREATE_NO_WINDOW
        except OSError as e:
            if getattr(e, "winerror", None) == 740:   # ERROR_ELEVATION_REQUIRED: Setup will Admin-Rechte (UAC) — von außen nicht bestätigbar
                return -740, "Administratorrechte nötig (UAC)"
            raise
        job = _job_fuer(p)   # Prüfer-Stopp b32c0172 S2: Kindprozesse mitbeenden (Job-Objekt KILL_ON_JOB_CLOSE, sonst taskkill /T)
        ende = time.time() + float(sekunden)
        t_uac = time.time() + 5
        while p.poll() is None:
            if uac_pruefen and time.time() >= t_uac:   # Setup, das sich selbst mit Admin-Rechten neu startet: wartet still auf die UAC-Abfrage
                t_uac = time.time() + 5
                if _uac_offen():
                    _baum_beenden(p, job)
                    aus.seek(0)
                    return -740, "UAC-Abfrage offen (Setup startet sich mit Administratorrechten neu) — nur ein Mensch am PC"
            if stopp() or time.time() > ende:
                _baum_beenden(p, job)
                aus.seek(0)
                return None, aus.read()[-4000:].decode("utf-8", "replace")
            time.sleep(0.5)
        _job_zu(job)
        aus.seek(0)
        return p.returncode, aus.read()[-4000:].decode("utf-8", "replace")


def system_befehl(argv):
    """KB3 Zone system: shutdown mit 60 s Vorlauf (helfer_kern.system_befehl)."""
    import subprocess
    if not argv or str(argv[0]).lower() != K.SHUTDOWN_EXE.lower() or (len(argv) > 1 and argv[1] not in ("/r", "/s", "/a")):
        raise RuntimeError("system: nur %SystemRoot%\\System32\\shutdown.exe")
    subprocess.Popen([str(x) for x in argv], shell=False, creationflags=0x08000000)


def url_oeffnen(url, ziel="ki_browser", profil=""):
    """S3: NIE os.startfile (könnte im Puls-Chrome landen). Standard: eigenes Chrome-Profil %LOCALAPPDATA%\\Prophos\\ki-chrome, neues Fenster,
    ohne Debug-Port. KA5: ziel browser_fremd (nur per lokaler Einstellung) = normales Chrome-Profil des Benutzers, neuer Tab — Befehl aus
    helfer_kern.url_befehl (nie Puls-Profil, nie Debug-Port). Adresse vorher von helfer_kern.url_erlaubt geprüft."""
    import subprocess
    ok, grund = K.url_erlaubt(url)
    if not ok:
        raise RuntimeError(grund)
    exe = chrome_pfad()
    if not exe:
        raise RuntimeError("Google Chrome nicht gefunden — url_oeffnen geht nur im eigenen KI-Chrome")
    befehl = K.url_befehl(exe, url, ziel, KI_CHROME_PROFIL, profil)
    if ziel == "ki_browser":
        os.makedirs(KI_CHROME_PROFIL, exist_ok=True)
        ki_chrome_einstellungen_setzen()
    subprocess.Popen(befehl, close_fds=True)


def konsolen_titel(text):
    try:
        k32.SetConsoleTitleW(str(text))
    except Exception:
        pass


# ── Haken: Mensch am PC + Not-Aus-Taste ─────────────────────────────────────
class _MSLL(ctypes.Structure):
    _fields_ = [("pt", wt.POINT), ("mouseData", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _KBLL(ctypes.Structure):
    _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)
u32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD]
u32.SetWindowsHookExW.restype = wt.HHOOK
u32.CallNextHookEx.argtypes = [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM]
u32.CallNextHookEx.restype = LRESULT
u32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]


class Wache:
    """Eigener Faden mit Low-Level-Haken für Maus und Tastatur: jede NICHT eingespeiste Eingabe = Mensch am PC; Pause/F12 dreimal
    = Not-Aus. Die Haken tun nichts weiter (kein Blockieren, kein Mitschreiben von Tasten)."""

    def __init__(self):
        self.mensch_at = 0.0
        self.not_aus = False
        self.haken_tick = None                                          # Windows-Tick der letzten Eingabe, die ein Haken sah
        self._nt = K.NotAusTaste()
        self._lock = threading.Lock()
        self._procs = []

    def _mensch(self):
        with self._lock:
            self.mensch_at = time.time()

    def _maus_proc(self, n, w, l):
        try:
            if n == 0:
                d = ctypes.cast(l, ctypes.POINTER(_MSLL)).contents
                self.haken_tick = d.time
                if K.eingabe_von_mensch(d.dwExtraInfo, MARKE):          # W3: auch eingespeiste fremde Eingaben (Parsec, Puls) = jemand anderes
                    self._mensch()
        except Exception:
            pass
        return u32.CallNextHookEx(None, n, w, l)

    def _tasten_proc(self, n, w, l):
        try:
            if n == 0:
                d = ctypes.cast(l, ctypes.POINTER(_KBLL)).contents
                self.haken_tick = d.time
                if K.eingabe_von_mensch(d.dwExtraInfo, MARKE):
                    self._mensch()
                    if w in (0x0100, 0x0104):                           # WM_KEYDOWN / WM_SYSKEYDOWN
                        name = "pause" if d.vkCode == 0x13 else "f12" if d.vkCode == 0x7B else "x"
                        if self._nt.taste(name, time.time()):
                            self.not_aus = True
        except Exception:
            pass
        return u32.CallNextHookEx(None, n, w, l)

    def starten(self):
        def lauf():
            mp, tp = HOOKPROC(self._maus_proc), HOOKPROC(self._tasten_proc)
            self._procs = [mp, tp]                                      # Referenzen halten (sonst räumt Python sie weg)
            hm = u32.SetWindowsHookExW(14, mp, None, 0)                 # WH_MOUSE_LL
            hk = u32.SetWindowsHookExW(13, tp, None, 0)                 # WH_KEYBOARD_LL
            if not hm or not hk:
                self.not_aus = True                                     # ohne Wache kein Arbeiten
                return
            msg = wt.MSG()
            while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        threading.Thread(target=lauf, name="wache", daemon=True).start()

    def tot(self):
        """W3: hat Windows eine Eingabe gesehen, die kein Haken mitbekam? (Haken wegen Zeitüberschreitung abgehängt) → True."""
        class _LII(ctypes.Structure):
            _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]
        lii = _LII(ctypes.sizeof(_LII), 0)
        if not u32.GetLastInputInfo(ctypes.byref(lii)):
            return False
        if self.haken_tick is None:
            self.haken_tick = lii.dwTime                                # Start: Stand übernehmen
            return False
        return K.haken_tot(lii.dwTime, self.haken_tick)


# ── Zwischenablage lesen (Finn 03.12.2026: „Atlas kopiert alles und holt das Kopierte zurück nach Prophos") ───────────────
# Vorfall 03.12.2026 Tradeify CFD 1229002/1228501: Passwort vom Foto abgelesen → zweimal falsch („Invalid account"). Kopieren (Strg+C) und den Text
# hier lesen ist buchstabengenau. Nur LESEN — nie in die Zwischenablage schreiben, nie einfügen.
u32.OpenClipboard.argtypes = [wt.HWND]
u32.OpenClipboard.restype = wt.BOOL
u32.CloseClipboard.restype = wt.BOOL
u32.GetClipboardData.argtypes = [wt.UINT]
u32.GetClipboardData.restype = wt.HANDLE
u32.IsClipboardFormatAvailable.argtypes = [wt.UINT]
u32.IsClipboardFormatAvailable.restype = wt.BOOL
k32.GlobalLock.argtypes = [wt.HGLOBAL]
k32.GlobalLock.restype = ctypes.c_void_p
k32.GlobalUnlock.argtypes = [wt.HGLOBAL]


def zwischenablage_text():
    """Text der Windows-Zwischenablage (CF_UNICODETEXT) oder "" — höchstens 2000 Zeichen. Belegt (anderes Programm hält sie) → 5 Versuche."""
    for _ in range(5):
        if u32.OpenClipboard(None):
            break
        time.sleep(0.1)
    else:
        return ""
    try:
        if not u32.IsClipboardFormatAvailable(13):                     # CF_UNICODETEXT
            return ""
        h = u32.GetClipboardData(13)
        if not h:
            return ""
        p = k32.GlobalLock(h)
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)[:2000]
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()

"""KI-Helfer Version 0 — Augen und Hände unter Windows (KA3, 02.12.2026).

Nur ctypes + Standardbibliothek (schwache PCs, kein pip). Optional: Pillow (JPEG statt PNG), comtypes (kommt mit pywinauto, prüft
Passwortfelder auch im Browser über UI Automation).

UNGEPRÜFT AUF WINDOWS bis zum ersten Test am PC von Finn — siehe ANLEITUNG.md, Abschnitt „Was noch nie auf Windows lief“.
"""
import ctypes
import os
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


def titel_vorn():
    return _titel(u32.GetForegroundWindow())


def fenster_vorn():
    """(Titel, Prozess) des Vordergrundfensters."""
    h = u32.GetForegroundWindow()
    return _titel(h), _prozess(h)


def fenster_bei(px, py):
    """(Titel, Prozess) des obersten Fensters unter dem Punkt (Wurzelfenster, nicht das Kind-Steuerelement)."""
    h = u32.WindowFromPoint(wt.POINT(int(px), int(py)))
    w = u32.GetAncestor(h, 2) if h else None                            # GA_ROOT
    return _titel(w), _prozess(w)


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


def puls_laeuft(mt5_ordner):
    """Handlauf-Sperre von Puls frisch (≤ 15 min) oder Echo-Tipp-Sperre belegt."""
    p = os.path.join(mt5_ordner, "puls_handlauf.lock")
    try:
        if K.handlauf_frisch(os.path.getmtime(p), time.time()):
            return True
    except OSError:
        pass
    try:
        return echo_tipp_belegt()
    except Exception:
        return True                                                     # nicht feststellbar → wie belegt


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
            if art in ("edit", "combobox", "document", ""):
                for kurz, woerter in _FOKUS_HINWEIS:
                    if any(w in name for w in woerter):
                        return kurz
            return art
        return "edit" if pw is False else ""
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


def maus_auf(px, py, bild):
    nx, ny = K.norm_absolut(px, py, bild)
    _senden(_maus(M_MOVE | M_ABS | M_VDESK, nx, ny))


def taste_unten_oben(vk, unten):
    _senden(_taste(vk=vk, flags=0 if unten else K_UP))


def zeichen(c):
    if c == "\n":
        _senden(_taste(vk=0x0D), _taste(vk=0x0D, flags=K_UP))
        return
    code = ord(c)
    if code > 0xFFFF:                                                   # außerhalb BMP: Ersatzpaar
        code -= 0x10000
        teile = (0xD800 + (code >> 10), 0xDC00 + (code & 0x3FF))
    else:
        teile = (code,)
    for t in teile:
        _senden(_taste(scan=t, flags=K_UNICODE), _taste(scan=t, flags=K_UNICODE | K_UP))


def knopf(art, unten):
    f = {("links", True): M_LDOWN, ("links", False): M_LUP, ("rechts", True): M_RDOWN, ("rechts", False): M_RUP}[(art, bool(unten))]
    _senden(_maus(f))


def rad(menge):
    _senden(_maus(M_WHEEL, data=int(menge) * 120))


def url_oeffnen(url):
    os.startfile(url)                                                   # Standard-Browser des Nutzers (nicht das Puls-Chrome)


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
                if not (d.flags & 0x01) and d.dwExtraInfo != MARKE:     # LLMHF_INJECTED
                    self._mensch()
        except Exception:
            pass
        return u32.CallNextHookEx(None, n, w, l)

    def _tasten_proc(self, n, w, l):
        try:
            if n == 0:
                d = ctypes.cast(l, ctypes.POINTER(_KBLL)).contents
                if not (d.flags & 0x10) and d.dwExtraInfo != MARKE:     # LLKHF_INJECTED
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

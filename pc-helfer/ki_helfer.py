"""KI-Helfer Version 0 (KA3, 02.12.2026, Finn: „mit den echten Mausklicks … im ersten PC bei Finn als Test installieren“).

PROPHOS gibt Auftrag + Freigabe · KOPF (Claude über die API) entscheidet jeden Schritt · HELFER (dieses Programm) = Augen + Hände.
Der Helfer fragt von sich aus am Prophos-Backend (HTTPS, ausgehend):
  POST /ki/helfer/abholen {pc_id, helfer_version, bildschirm:{b,h}} → {frei, grund, schritt: {id, aktion} | null}
  POST /ki/helfer/melden  {schritt_id, ok, fehler, code, foto_b64, foto_typ, foto:{b,h}, fenster_titel, bildschirm} → {frei}
Anmeldung wie die anderen PC-Helfer: Header X-Code-Token aus code_token.txt (legt der Prophos-Tab ab), pc_id aus pc_id.json —
beides im Ordner C:\\mt5-copier, nie im Repo, nie im Log.

Start: start-ki-helfer.bat (Statusfenster) · Not-Aus: Pause oder F12 dreimal schnell, oder Datei KI-HELFER-STOP.txt auf den
Schreibtisch bzw. in diesen Ordner legen · Selbsttest am Mac: python3 tools/selftest_ka3_pc_helfer.py
"""
import argparse
import base64
import json
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import helfer_kern as K  # noqa: E402

BACKEND = "https://web-production-bec81.up.railway.app"
STOP_DATEI = "KI-HELFER-STOP.txt"
# KE1 (02.12.2026): Panel-Autostart. Panel → Helfer: ENDE_DATEI „stopp“ (sofort, wie Not-Aus) | „neustart“ (erst nach zwei leeren Takten);
# Helfer → Panel: STATUS_DATEI {version, pid, zustand, at, leer, autostart}. Beide nur im Helfer-Ordner, ohne Zugangsdaten.
ENDE_DATEI = "ki_helfer_ende.txt"
STATUS_DATEI = "ki_helfer_status.json"
STATUS_TAKT_S = 5.0
LOG_DATEI = "ki_helfer.log"
LOG_MAX = 2 * 1024 * 1024


# ── Log ─────────────────────────────────────────────────────────────────────
class Log:
    def __init__(self, ordner):
        self.pfad = os.path.join(ordner, LOG_DATEI)
        self._lock = threading.Lock()

    def __call__(self, text):
        zeile = time.strftime("%Y-%m-%d %H:%M:%S") + "  " + str(text).replace("\n", " ")[:400]
        with self._lock:
            try:
                if os.path.exists(self.pfad) and os.path.getsize(self.pfad) > LOG_MAX:
                    os.replace(self.pfad, self.pfad + ".1")
                with open(self.pfad, "a", encoding="utf-8") as f:
                    f.write(zeile + "\n")
            except OSError:
                pass
        try:
            print(zeile, flush=True)
        except Exception:
            pass


# ── Netz ────────────────────────────────────────────────────────────────────
class Netz:
    """POST mit X-Code-Token. Wirft bei Netz-/HTTP-Fehlern (die Schleife wartet dann länger)."""

    def __init__(self, backend, token, timeout=20):
        if not (backend.startswith("https://") or backend.startswith("http://127.0.0.1") or backend.startswith("http://localhost")):
            raise ValueError("Backend nur über https (http nur für die lokale Attrappe)")
        self.backend, self._token, self.timeout = backend.rstrip("/"), token, timeout

    def post(self, pfad, body):
        req = urllib.request.Request(self.backend + pfad, data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"X-Code-Token": self._token, "Content-Type": "application/json",
                                              "User-Agent": "prophos-ki-helfer/" + K.VERSION})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code} bei {pfad}") from None


def zugang_lesen(mt5_ordner):
    """(pc_id, token) aus C:\\mt5-copier — wie panel.py/order_bot. Fehlt etwas → ValueError mit Klartext für Finn."""
    try:
        with open(os.path.join(mt5_ordner, "code_token.txt"), "r", encoding="utf-8") as f:
            tok = f.read().strip()
    except OSError:
        tok = ""
    try:
        with open(os.path.join(mt5_ordner, "pc_id.json"), "r", encoding="utf-8") as f:
            pc = (json.load(f) or {}).get("pc_id")
    except (OSError, ValueError):
        pc = None
    if not tok:
        raise ValueError(f"code_token.txt fehlt in {mt5_ordner} — Prophos auf http://localhost:5000 einloggen und Tab offen lassen")
    if not pc:
        raise ValueError(f"pc_id.json fehlt in {mt5_ordner}")
    return pc, tok


def _json_datei(pfad):
    try:
        with open(pfad, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def browser_cfg_ergaenzen(cfg, mt5_cfg, local_state):
    """KA5: Freigabe des normalen Chrome fertig bauen (helfer_kern.browser_freigabe_bauen) — chrome_profil, Tabu-Profile, Hinweis fürs Log."""
    profile = {}
    try:
        profile = {str(d): str((v or {}).get("name") or "") for d, v in ((local_state or {}).get("profile") or {}).get("info_cache", {}).items()}
    except Exception:
        profile = {}
    e, p, tabu, hinweis = K.browser_freigabe_bauen(cfg.pop("_erlaubte_browser_roh", None), cfg.pop("_chrome_profil_roh", None), mt5_cfg, profile)
    # KA5c: „Default“ ohne tv_chrome_profil in einer Bot-Config → nur, solange das Puls-Chrome im eigenen Datenordner erkannt wird (vor jeder Eingabe)
    cfg.update(erlaubte_browser=e, chrome_profil=p, chrome_tabu=tabu, browser_hinweis=hinweis, puls_eigen_noetig=bool(p) and K.puls_bedingung(p, mt5_cfg, profile),
               # ATC1: Profil „Atlas“ (Anzeigename aus Local State) — nur wenn es das freigegebene Profil ist
               atlas_profil=p if p and p == K.atlas_profil_finden(profile, tabu) else "",
               # Finn 03.12.2026 (Auftrag e8710640: wieder ein neues Chrome-Fenster): Chrome nimmt --profile-directory wörtlich — „profile 3“ statt
               # „Profile 3“ machte ein zweites Fenster mit „Seiten wiederherstellen?“. Zum Starten deshalb der echte Verzeichnisname.
               chrome_profil_start=next((str(d) for d in profile if str(d).lower() == p), p))
    return cfg


def cfg_lesen(ordner):
    """ki_helfer_config.json (optional): Sperrliste und gesperrte Tasten nur ERWEITERN; mt5_ordner/backend; KA5 erlaubte_browser + chrome_profil."""
    c = _cfg_roh(ordner)
    cfg = _cfg_aus(c)
    import glob
    bot = [_json_datei(f) for f in [os.path.join(cfg["mt5_ordner"], "config.json")] + sorted(glob.glob(os.path.join(cfg["mt5_ordner"], "config-*.json")))]
    cfg["puls_im_eigenen_chrome"] = c.get("puls_im_eigenen_chrome") is True   # KA5c: ausdrückliche Bestätigung am PC (nur lokal)
    return browser_cfg_ergaenzen(cfg, bot,
                                 _json_datei(os.path.join(os.environ.get("LOCALAPPDATA") or "", "Google", "Chrome", "User Data", "Local State")))


def _cfg_roh(ordner):
    return _json_datei(os.path.join(ordner, "ki_helfer_config.json"))


def _cfg_aus(c):
    """Werte aus der Datei (ohne KA5-Fertigbau). KB3: zonen erweitern erlaubte_aktionen/erlaubte_browser (nur lokal, kaputt = eng)."""
    zonen = K.zonen_lesen(c.get("zonen"))
    # alte Schlüssel zählen als Zone (damit die Schnittmenge mit dem Backend auch für sie gilt): tippen über erlaubte_aktionen, normales Chrome
    # über erlaubte_browser
    if {"tippen", "taste"} & set(K.erlaubte_aktionen_lesen(c.get("erlaubte_aktionen"))) and "tippen" not in zonen:
        zonen = zonen + ("tippen",)
    if "browser_fremd" in K.erlaubte_browser_lesen(c.get("erlaubte_browser")) and "browser_normal" not in zonen:
        zonen = zonen + ("browser_normal",)
    akt, br_roh = K.zonen_anwenden(zonen, K.erlaubte_aktionen_lesen(c.get("erlaubte_aktionen")), c.get("erlaubte_browser"))
    return {"zonen": zonen,
            # (a): nur für lokale Proben gegen eine Attrappe (backend localhost) — sonst zählt nur die Backend-Liste
            "probe_ohne_backend": c.get("probe_ohne_backend") is True
            and str(c.get("backend") or "").startswith(("http://127.0.0.1", "http://localhost")),
            # KB3 programme: nur Programme aus dieser lokalen Liste (Standard: Editor); dateien: nur unter diesen Wurzel-Ordnern
            "programme": K.programme_lesen(c.get("programme")) if "programme" in zonen else {},
            # KB3 shell: nur benannte Befehle aus dieser lokalen Liste (keine freie Befehlszeile)
            "befehle": K.befehle_lesen(c.get("befehle"), K.datei_wurzeln_lesen(c.get("datei_wurzeln"))) if "shell" in zonen else {},
            "installer": K.installer_lesen(c.get("installer"), K.datei_wurzeln_lesen(c.get("datei_wurzeln"))) if "installer" in zonen else {},   # KB3 Zone 3
            "datei_wurzeln": K.datei_wurzeln_lesen(c.get("datei_wurzeln"), None, (c.get("mt5_ordner") or r"C:\mt5-copier",))
            if ("dateien" in zonen or "programme" in zonen) else (),
            "sperr_titel": [str(x) for x in c.get("sperr_titel") or [] if str(x).strip()],
            "sperr_muster": [str(x) for x in c.get("sperr_muster") or [] if str(x).strip()],
            "sperr_prozesse": [str(x) for x in c.get("sperr_prozesse") or [] if str(x).strip()],
            # KA3e: Erlaubnisliste der Aktions-Typen NUR aus dieser lokalen Datei (das Backend kann sie nicht aufweiten); Standard Version 0/Probe
            "erlaubte_aktionen": akt,
            "puls_nachlauf_s": K.nachlauf_lesen(c.get("puls_nachlauf_s")),   # KB2
            # KA5: Browser-Freigabe NUR aus dieser lokalen Datei (Standard nur KI-Chrome; "browser_fremd" = normales Chrome des Benutzers, nur mit
            # chrome_profil, nie Puls-/Reader-Profil) — unten in cfg_lesen fertig gebaut
            "erlaubte_browser": K.erlaubte_browser_lesen(br_roh), "_erlaubte_browser_roh": br_roh,
            "_chrome_profil_roh": c.get("chrome_profil"),
            # Prüfer-Stopp 2fd022e2 S2: Erlaubnisliste der Domains im normalen Chrome (Standard leer = nichts); Prophos/lokal/Handel fallen heraus
            "erlaubte_domains": K.erlaubte_domains_lesen(c.get("erlaubte_domains")),
            "gesperrte_tasten": list(K.GESPERRTE_TASTEN_FEST) + [str(x) for x in c.get("gesperrte_tasten") or [] if str(x).strip()],
            "mt5_ordner": c.get("mt5_ordner") or r"C:\mt5-copier",
            # Prüfer-Hinweis 6: der PC-Schlüssel geht nur an Railway oder an eine LOKALE Attrappe — nie an eine andere https-Adresse aus der Datei
            "backend": c.get("backend") if str(c.get("backend") or "").startswith(("http://127.0.0.1", "http://localhost")) else BACKEND}


def _echt_pruefen(pfad, wurzeln, nie, muss_da_sein=False):
    """KB3-Gegenblick 2: den ECHTEN Pfad prüfen — realpath (löst Junctions/Symlinks und auf Windows 8.3-Kurznamen auf) noch einmal gegen die Regeln,
    und kein Teil des Weges darf selbst ein Link/Reparse-Punkt sein."""
    echt = os.path.realpath(pfad)
    ok, g = K.pfad_erlaubt(echt, wurzeln, None, nie)
    if not ok:
        raise Abbruch("aktion_ungueltig", "echter Pfad: " + g)
    teil = os.path.abspath(pfad)
    while True:
        if os.path.lexists(teil):
            try:
                st = os.lstat(teil)
            except OSError:
                raise Abbruch("aktion_ungueltig", "Pfad nicht lesbar")
            if os.path.islink(teil) or (getattr(st, "st_file_attributes", 0) & 0x400):   # FILE_ATTRIBUTE_REPARSE_POINT (Junction)
                raise Abbruch("aktion_ungueltig", "Pfad enthält einen Link/eine Junction — nie")
        obere = os.path.dirname(teil)
        if obere == teil:
            break
        teil = obere
    if muss_da_sein and not os.path.exists(echt):
        raise Abbruch("aktion_ungueltig", "Pfad gibt es nicht")
    return echt


def installer_kopieren(pfad):
    """Gegenblick Zone 3 Stopp 1: Setup in einen frischen, nur dem Helfer gehörenden Ordner kopieren (%LOCALAPPDATA%\\Prophos\\ki-installer\\<zufall>).
    → Pfad der Kopie oder '' (Datei fehlt/Link)."""
    import secrets
    import shutil
    try:
        if os.path.islink(pfad) or not os.path.isfile(pfad):
            return ""
        basis = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Prophos", "ki-installer", secrets.token_hex(8))
        os.makedirs(basis, exist_ok=False)
        ziel = os.path.join(basis, os.path.basename(pfad))
        with open(pfad, "rb") as fq, open(ziel, "xb") as fz:
            shutil.copyfileobj(fq, fz)
        return ziel
    except OSError:
        return ""


def installer_aufraeumen(kopie):
    import shutil
    if kopie:
        shutil.rmtree(os.path.dirname(kopie), ignore_errors=True)


def installer_fingerabdruck(pfad):
    """KB3 installer: SHA-256 der ECHTEN Datei (realpath) — '' wenn nicht lesbar."""
    import hashlib
    try:
        h = hashlib.sha256()
        with open(os.path.realpath(pfad), "rb") as f:
            for teil in iter(lambda: f.read(1024 * 1024), b""):
                h.update(teil)
        return h.hexdigest()
    except OSError:
        return ""


def _naechster_echt(pfad, wurzeln, nie):
    """Prüfer-KANN (a461e195): vor makedirs den nächsten VORHANDENEN übergeordneten Ordner am echten Pfad prüfen — eine Junction mitten im Weg
    darf nicht erst Ordner außerhalb der Wurzel anlegen."""
    p = os.path.abspath(pfad)
    while not os.path.exists(p):
        obere = os.path.dirname(p)
        if obere == p:
            raise Abbruch("aktion_ungueltig", "kein vorhandener Ordner im Weg")
        p = obere
    _echt_pruefen(p, wurzeln, nie, True)


def datei_ausfuehren(aktion, wurzeln, nie=()):
    """KB3 Zone dateien (nach helfer_kern.datei_pruefen): Datei-Aktion ausführen → kurzer Ergebnistext. Jeder Pfad zusätzlich über den echten Pfad
    geprüft (_echt_pruefen). kopieren nur einzelne Dateien mit harmloser Endung, exklusiv angelegt (nie überschreiben, kein Rennen); entpacken je
    Eintrag selbst (geprüfter Name = geschriebener Name, exklusiv, ≤ 2000 Einträge/500 MB); ordner_anlegen; auflisten (≤ 200 Namen)."""
    import shutil
    import zipfile
    ok, g = K.datei_pruefen(aktion, wurzeln, None, nie)
    if not ok:
        raise Abbruch("aktion_ungueltig", g)
    op, q, z = str(aktion.get("op")).strip().lower(), str(aktion.get("quelle") or "").strip().strip('"'), str(aktion.get("ziel") or "").strip().strip('"')
    if op == "auflisten":
        q = _echt_pruefen(q, wurzeln, nie, True)
        if not os.path.isdir(q):
            raise Abbruch("aktion_ungueltig", "datei auflisten: kein Ordner")
        namen = sorted(os.listdir(q))[:200]
        return "\n".join(n + ("/" if os.path.isdir(os.path.join(q, n)) else "") for n in namen) or "(leer)"
    if op == "ordner_anlegen":
        _naechster_echt(z, wurzeln, nie)   # Prüfer-KANN: erst den nächsten vorhandenen Ordner prüfen, dann anlegen
        os.makedirs(z, exist_ok=True)
        _echt_pruefen(z, wurzeln, nie, True)
        return f"Ordner da: {os.path.basename(z)}"
    if op == "kopieren":
        q = _echt_pruefen(q, wurzeln, nie, True)
        if not os.path.isfile(q):
            raise Abbruch("aktion_ungueltig", "datei kopieren: Quelle ist keine Datei (Ordner werden nicht kopiert)")
        ziel = os.path.join(z, os.path.basename(q)) if os.path.isdir(z) else z
        ok, g = K.pfad_erlaubt(ziel, wurzeln, None, nie)
        if not ok or not K.name_harmlos(ziel, K.DATEI_ENDUNGEN_ZIP):
            raise Abbruch("aktion_ungueltig", "datei kopieren: Ziel " + (g or "ohne harmlose Endung"))
        _echt_pruefen(os.path.dirname(os.path.abspath(ziel)), wurzeln, nie, True)
        try:
            with open(q, "rb") as fq, open(ziel, "xb") as fz:   # exklusiv: nie überschreiben, auch keinen toten Link am Ziel beschreiben
                shutil.copyfileobj(fq, fz)
        except FileExistsError:
            raise Abbruch("aktion_ungueltig", "datei kopieren: Ziel gibt es schon (nie überschreiben)")
        return f"kopiert: {os.path.basename(q)}"
    if op == "entpacken":
        q = _echt_pruefen(q, wurzeln, nie, True)
        with zipfile.ZipFile(q) as zf:
            infos = zf.infolist()
            ok, g = K.zip_mitglieder_ok([i.filename for i in infos], z, wurzeln, None, nie)
            if not ok:
                raise Abbruch("aktion_ungueltig", "datei entpacken: " + g)
            if len(infos) > 2000 or sum(i.file_size for i in infos) > 500 * 1024 * 1024:
                raise Abbruch("aktion_ungueltig", "datei entpacken: zu groß (> 2000 Einträge / 500 MB)")
            if any((i.external_attr >> 16) & 0o170000 == 0o120000 for i in infos):
                raise Abbruch("aktion_ungueltig", "datei entpacken: Zip enthält Links — nie")
            _naechster_echt(z, wurzeln, nie)
            os.makedirs(z, exist_ok=True)
            _echt_pruefen(z, wurzeln, nie, True)
            n_ = 0
            for i in infos:
                teile = [t_ for t_ in i.filename.replace("\\", "/").split("/") if t_]
                ziel = os.path.join(z, *teile)
                if i.filename.endswith("/"):
                    _naechster_echt(ziel, wurzeln, nie)
                    os.makedirs(ziel, exist_ok=True)
                    _echt_pruefen(ziel, wurzeln, nie, True)
                    continue
                _naechster_echt(os.path.dirname(ziel), wurzeln, nie)
                os.makedirs(os.path.dirname(ziel), exist_ok=True)
                _echt_pruefen(os.path.dirname(ziel), wurzeln, nie, True)
                try:
                    with zf.open(i) as fq, open(ziel, "xb") as fz:
                        shutil.copyfileobj(fq, fz)
                except FileExistsError:
                    raise Abbruch("aktion_ungueltig", f"datei entpacken: {i.filename[:60]} gibt es schon (nie überschreiben)")
                n_ += 1
        return f"entpackt: {n_} Dateien"
    raise Abbruch("aktion_ungueltig", "datei: unbekannte op")


# ── Helfer ──────────────────────────────────────────────────────────────────
class Abbruch(Exception):
    def __init__(self, code, grund):
        super().__init__(grund)
        self.code, self.grund = code, grund


class Helfer:
    """Eine Schleife, ein Vorgang zur Zeit. io = Windows (windows_io) oder Attrappe im Test."""

    def __init__(self, io, netz, pc_id, cfg, log, ordner, uhr=time.time, schlaf=time.sleep, rnd=None):
        self.io, self.netz, self.pc_id, self.log, self.ordner = io, netz, pc_id, log, ordner
        self.cfg_lokal = cfg   # (a) lokale Einstellung; wirksam ist self.cfg = Schnittmenge mit zonen_backend (bis zur ersten Antwort nur browser_eigen)
        self.cfg = K.cfg_effektiv(cfg, None, cfg.get("probe_ohne_backend"))
        self.uhr, self.schlaf, self.rnd = uhr, schlaf, rnd or random.Random()
        # KT1 (03.12.2026): eine „Hand“ wie bei Puls — Tempo, Haltezeiten, Zögern gewürfelt, je Auftrag fest (nach Pause neu)
        self.hand, self._hand_auftrag, self._hand_zuletzt = K.hand_wuerfeln(self.rnd), None, self.uhr()
        self.frei, self.frei_grund, self.frei_at = False, "noch nicht gefragt", None
        self.foto = None                              # {b, h} des zuletzt gelieferten Fotos
        self.bild = None
        self.mensch_bis = 0.0
        self._mensch_letzt = 0.0
        self._weiter_bis, self._weiter_melden = 0.0, False   # KH1: „Weiter“ im Statusfenster — Frist zum Maus-Wegnehmen, Meldung ans Backend
        self.weiter_ereignis = threading.Event()             # KH1: setzt der Knopf im Statusfenster (Fenster-Thread), abgeholt in _weiter_pruefen
        self._zustand, self._anz_aktion, self._anz_grund = "wartet", None, None
        self.auftrag_stand = None   # 0.9.42: "aktiv" | "braucht" | "" vom Backend (abholen); None = altes Backend → Badge wie bis 0.9.41
        self.status = K.status_zeile("wartet")
        self.stop_grund = None
        self._knopf_unten = None
        self._ziel = None
        self._vorn_h = 0
        self._puls_bis = 0.0
        self._browser_stand = None
        self.schritte = 0
        self.autostart = False      # KE1: vom Panel gestartet (--autostart) — nur solche Helfer stoppt/erneuert das Panel
        self._leer_n = 0            # KE1: Takte hintereinander ohne Schritt (Neustart nur im Leerlauf)
        self._status_at = 0.0

    def _ende_lesen(self):
        """KE1: Wunsch des Panels aus ENDE_DATEI → 'stopp' | 'neustart' | ''."""
        try:
            with open(os.path.join(self.ordner, ENDE_DATEI), "r", encoding="utf-8") as f:
                w = f.read().strip().lower()
            return w if w in ("stopp", "neustart") else ""
        except OSError:
            return ""

    def status_schreiben(self, jetzt=None):
        """KE1: Zustand für das Panel (Herzschlag /admin/ki/status, Neustart nur im Leerlauf). Höchstens alle STATUS_TAKT_S; Fehler egal."""
        jetzt = jetzt or self.uhr()
        if jetzt - self._status_at < STATUS_TAKT_S:
            return
        self._status_at = jetzt
        d = {"version": K.VERSION, "pid": os.getpid(), "zustand": str(self.status)[:80], "at": time.time(), "leer": self._leer_n >= 2,
             "autostart": self.autostart is True}
        try:
            ziel = os.path.join(self.ordner, STATUS_DATEI)
            with open(ziel + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(ziel + ".tmp", ziel)
        except OSError:
            pass

    # Zustand
    def _maus_aufnehmen(self, sekunden):
        """0.9.20 (Finn 03.12.2026: „ich möchte selber Linien zeichnen … daraus ein eigenes Muster“): die echte Mausbahn des Menschen mitlesen
        (Zeit ms, x, y, linke Taste) und ans Backend schicken. Reines Lesen — der Helfer gibt in dieser Zeit selbst keine Eingabe."""
        try:
            dauer = max(5.0, min(120.0, float(sekunden)))
        except (TypeError, ValueError):
            dauer = 60.0
        t0, punkte, letzter, n_status = time.monotonic(), [], None, -1
        while True:
            t = time.monotonic() - t0
            if t >= dauer:
                break
            rest = int(dauer - t)
            if rest // 5 != n_status:                                   # Fenster oben rechts alle 5 s nachziehen
                n_status = rest // 5
                self._status("arbeitet", auftrag=f"nimmt deine Maus auf — zeichne in Paint (noch {rest} s)")
                try:
                    self.status_schreiben()
                except Exception:
                    pass
            try:
                x, y = self.io.cursor()
                k = 1 if self.io.maustaste_unten() else 0
            except Exception:
                break
            p = (x, y, k)
            if p != letzter:                                            # Stillstand nicht speichern (Zeit steckt im nächsten Punkt)
                punkte.append([int(t * 1000), int(x), int(y), k])
                letzter = p
            time.sleep(0.008)
        bild = self.bild or {}
        try:
            self.netz.post("/ki/helfer/maus", {"pc_id": self.pc_id, "sekunden": dauer, "bildschirm": {"b": bild.get("b"), "h": bild.get("h")},
                                               "punkte": punkte[:20000]})
            self.log(f"Maus-Aufnahme hochgeladen ({len(punkte)} Punkte)")
        except Exception as e:
            self.log(f"Maus-Aufnahme nicht hochgeladen: {e}")
        self.mensch_bis = 0.0                                            # die eigene Aufnahme soll keine lange Mensch-Pause hinterlassen

    def _status(self, zustand, auftrag=None, grund=None, aktion=None):
        z = K.status_zeile(zustand, auftrag, grund)
        self._zustand, self._anz_aktion, self._anz_grund = zustand, aktion, grund   # KH1: Grundlage für anzeige_jetzt
        if z != self.status:
            self.status = z
            self.log(z)
            try:
                self.io.konsolen_titel(z)
            except Exception:
                pass

    def anzeige_jetzt(self):
        """KH1: was das Statusfenster gerade zeigt — jedes Mal frisch berechnet (kein Hängenbleiben auf „Weiter in 1 s“).
        0.9.22 (03.12.2026, Finn: „immer aktuell“): die Sekunden der Mensch-Pause kommen live aus der letzten echten Eingabe — vorher zog nur
        der Takt (alle 8–15 s) mensch_bis nach, das Fenster stand solange auf „Mensch am PC“ ohne Sekunden. Nur Anzeige, ändert nichts."""
        jetzt = self.uhr()
        if self._weiter_bis > jetzt:
            return K.anzeige_zustand(None, weiter_in=self._weiter_bis - jetzt)
        noch = None
        if self._zustand == "mensch":
            bis = self.mensch_bis
            try:
                m = self.io.mensch_at()
                if m and m > self._mensch_letzt and m > self._weiter_bis:
                    bis = max(bis, m + sum(K.MENSCH_PAUSE_S) / 2.0)
            except Exception:
                pass
            noch = bis - jetzt
        d = K.anzeige_zustand(self._zustand, self._anz_aktion, self._anz_grund, noch_s=noch)
        d["auftrag"] = self.auftrag_stand   # 0.9.42: Badge zeigt den Auftrag als Ganzes (arbeitet · Pause · braucht dich · kein Auftrag)
        return d

    def _weiter_pruefen(self):
        """KH1: Knopf „Weiter“ gedrückt, während wegen Mensch am PC pausiert ist → nach gestreuter Frist (WEITER_FRIST_S) weitermachen.
        Eingaben bis zum Ende der Frist (der Klick selbst, Maus wegnehmen) zählen nicht als Mensch; danach gilt die Erkennung wieder voll.
        Beim nächsten Abholen meldet der Helfer mensch_weiter: true. Gedrückt ohne Mensch-Pause → ignoriert. → True, wenn übernommen."""
        if not self.weiter_ereignis.is_set():
            return False
        self.weiter_ereignis.clear()
        if not (self.mensch_bis > self.uhr()):
            return False
        self._weiter_bis = self.uhr() + K.gestreut(K.WEITER_FRIST_S, self.rnd)
        self.mensch_bis = self._weiter_bis
        self._mensch_letzt = max(self._mensch_letzt, self.io.mensch_at() or 0.0)
        self._weiter_melden = True
        self.log("Weiter gedrückt — Pause endet nach kurzer Frist")
        return True

    def not_aus(self):
        if self.io.not_aus():
            return "Not-Aus-Taste"
        if self._ende_lesen() == "stopp":
            return "Panel: Stopp (Backend oder lokal ausgeschaltet)"
        try:
            if self.io.wache_tot():
                return "Eingabe-Haken von Windows abgehängt — Mensch-Erkennung und Not-Aus-Taste fehlen, Helfer stoppt (neu starten)"
        except Exception:
            return "Eingabe-Haken nicht prüfbar"
        heim = os.path.expanduser("~")
        for o in (self.ordner, os.path.join(heim, "Desktop"), os.path.join(heim, "OneDrive", "Desktop"),   # OneDrive leitet den Schreibtisch oft um
                  os.path.join(heim, "OneDrive", "Schreibtisch")):
            if os.path.exists(os.path.join(o, STOP_DATEI)):
                return f"Stopp-Datei {STOP_DATEI}"
        return None

    def _puls_laeuft(self):
        """KB2: Puls/Echo arbeitet (Vorrang-Signal, Panel-Tür, Sperren) → Nachlauf merken; im Nachlauf gilt der PC weiter als belegt. → (läuft, grund)"""
        va = getattr(self.io, "vorrang_an", None)                       # KB2d: ohne ki_vorrang.json {"vorrang": true} sieht Puls den Helfer nicht → nie Eingaben
        if va is not None:
            try:
                an = va() is True
            except Exception:
                an = False
            if not an:
                return True, "KB2-Vorrang am PC aus (ki_vorrang.json {\"vorrang\": true} fehlt) — Puls sähe den Helfer nicht"
        laeuft, grund = self.io.puls_laeuft()
        jetzt = self.uhr()
        if laeuft:
            self._puls_bis = max(self._puls_bis, jetzt + K.gestreut(self.cfg.get("puls_nachlauf_s") or K.PULS_NACHLAUF_S, self.rnd))
            return True, grund
        if jetzt < self._puls_bis:
            return True, f"Nachlauf nach Puls-Lauf (noch {int(self._puls_bis - jetzt)} s)"
        return False, ""

    def _mensch_seit(self, t0):
        return self.io.mensch_at() > t0

    def _mensch_nachziehen(self):
        """Jede neue echte Eingabe am PC verlängert die Pause: mensch_bis = letzte Eingabe + gestreute Pause (je Eingabe einmal gewürfelt)."""
        m = self.io.mensch_at()
        if m and m > self._mensch_letzt and m <= self._weiter_bis:      # KH1: in der Weiter-Frist (Klick, Maus wegnehmen) kein Mensch
            self._mensch_letzt = m
            return
        if m and m > self._mensch_letzt:
            self._mensch_letzt = m
            self.mensch_bis = max(self.mensch_bis, m + K.gestreut(K.MENSCH_PAUSE_S, self.rnd))

    def _loslassen(self):
        if self._knopf_unten:
            try:
                self.io.knopf(self._knopf_unten, False)
            except Exception:
                pass
            self._knopf_unten = None

    def lage(self, aktion):
        """Momentaufnahme für helfer_kern.sperre_entscheid."""
        self._mensch_nachziehen()
        l = {"frei": self.frei, "frei_grund": self.frei_grund, "frei_at": self.frei_at, "not_aus": bool(self.not_aus()),
             "gesperrt_bildschirm": self.io.bildschirm_gesperrt(), "mensch_bis": self.mensch_bis}
        typ = (aktion or {}).get("typ")
        if typ not in ("foto", "warten", "zwischenablage"):
            l["puls_laeuft"], l["puls_grund"] = self._puls_laeuft()
            l["titel_vorn"], l["prozess_vorn"], l["art_vorn"] = self.io.fenster_vorn()
            if l["art_vorn"] == "browser_fremd":   # KA5: Fenster-Kennung, Profil und Adresse des aktiven Tabs im normalen Chrome
                l["hwnd_vorn"], l["profil_vorn"] = self._kennung_vorn()
                l["puls_eigen"] = self._puls_eigen()
                l["adresse_vorn"] = self._adresse(("browser_fremd",))
            if typ in K.MIT_KOORDINATEN and self.foto and self.bild:
                try:
                    px, py = K.foto_zu_bildschirm(aktion["x"], aktion["y"], self.foto, self.bild)
                    l["titel_ziel"], l["prozess_ziel"], l["art_ziel"] = self.io.fenster_bei(px, py)
                    l["hwnd_ziel"] = self._kennung_bei(px, py)[0]
                    l["popup_besitzer"] = self._popup_besitzer(px, py)   # KL1: Autovorschlag-Popup gehört zum Fenster vorn
                    l["inhalt_ziel"] = self._inhalt_bei(px, py)          # ATC1: Seiten-Inhalt (True) oder Chrome-Oberfläche (False), unklar None
                    if l.get("art_vorn") == "browser_fremd" and K.login_klick(l.get("adresse_vorn"), typ):   # Prüfer-Folgepunkt KL1: Passwort-Auge
                        l["passwort_nahe"] = self._passwort_nahe(px, py)
                except (ValueError, KeyError):
                    pass
            if typ in ("tippen", "taste"):
                if l.get("art_vorn") == "browser_fremd":
                    l["inhalte_vorn"] = self._inhalte_vorn()             # ATC1b: Seitenleiste (MetaMask) offen?
                l["passwortfeld"] = self.io.passwortfeld()
                l["fokus"] = self.io.fokus_art()
        return l

    def _handels_pruefen(self, px=None, py=None, aktion=None, passwort=False, fremd_adresse=True):
        """UNMITTELBAR vor JEDEM Eingabe-Ereignis (Klick, jede Taste, jedes Zeichen, Mausrad, Adresse öffnen):
        Panel/Puls arbeitet (S1) · Handels-Fenster bzw. Puls-Chrome/fremder Browser vorn oder unter dem Ziel (S2) · Passwortfeld (W1)."""
        laeuft, grund = self._puls_laeuft()
        if laeuft:
            raise Abbruch("puls", f"Puls/Panel arbeitet ({grund}) — direkt vor der Eingabe erkannt, abgebrochen")
        if K.ATLAS_FREI:                                                # Finn 03.12.2026: nur der Puls-Vorrang bleibt — dazu gehört: kein
            if (aktion or {}).get("typ") != "url_oeffnen" and getattr(self, "_akt_typ", None) != "url_oeffnen" and not getattr(self, "_oeffnet", False):   # Klick/Tippen in ein Handelsfenster
                tv, pv, av = self.io.fenster_vorn()                     # (Vorfall 04:04:58 UTC, Plan f1ce094e)
                # 0.9.30: mit Ziel zählt das Fenster UNTER dem Ziel, ohne Ziel (Tippen/Tasten/Rad) das Fenster vorn — s. sperre_entscheid
                if px is not None:
                    tz, pz, az = self.io.fenster_bei(px, py)
                    g = K.handel_vorrang(tz, pz, self._cfg_jetzt(), az)
                else:
                    g = K.handel_vorrang(tv, pv, self._cfg_jetzt(), av)
                if g:
                    raise Abbruch("puls", g.replace(" vorn", "") + " ist das Ziel — dort gibt Atlas nichts ein, nichts geklickt/getippt")
                if K.falsches_chrome(az if px is not None else av):   # 0.9.16: Leerlauf-Puls-Chrome — nicht hineinklicken, aber auch nicht warten
                    raise Abbruch("falsches_chrome", K.FALSCHES_CHROME_TEXT)
            return
        tv, pv, av = self.io.fenster_vorn()
        if not str(tv or "").strip() and not str(pv or "").strip():
            raise Abbruch("fenster_unbekannt", "Vordergrundfenster nicht feststellbar — nichts geklickt/getippt")
        cfg_j = self._cfg_jetzt()
        # ATC1: Atlas-Chrome am PROFIL des Fensters (nie am Tab-Titel) — dann sperrt ein Handels-/Prophos-Tabtitel nicht das ganze Fenster
        hv, pv_ = self._kennung_vorn() if av == "browser_fremd" else (None, "")
        atlas_v = av == "browser_fremd" and K.ist_atlas(pv_, cfg_j)
        code, g = K.fenster_sperre(tv, pv, cfg_j, av, atlas=atlas_v, nur_oeffnen=(aktion or {}).get("typ") == "url_oeffnen")
        az, hz = None, None
        if not code and px is not None:
            tz, pz, az = self.io.fenster_bei(px, py)
            hz = self._kennung_bei(px, py)[0] if "browser_fremd" in (av, az) else None
            code, g = K.fenster_sperre(tz, pz, cfg_j, az, atlas=atlas_v and az == "browser_fremd" and hz is not None and hz == hv)
        tasten = (aktion or {}).get("tasten")
        if not code and K.atlas_taste(tasten) and K.taste_gesperrt(tasten) and not atlas_v:
            code, g = "taste_gesperrt", f"Kombination {tasten} nur im Chrome-Profil „Atlas“"
        if not code and "browser_fremd" in (av, az):                   # KA5: normales Chrome — Fenster, Profil, Adresse unmittelbar vor der Eingabe
            adr_ = self._adresse(("browser_fremd",))
            typ_ = (aktion or {}).get("typ") or getattr(self, "_akt_typ", None)
            code, g = K.fremd_fenster_pruefen({"art_vorn": av, "art_ziel": az, "hwnd_vorn": hv, "profil_vorn": pv_, "puls_eigen": self._puls_eigen(),
                                               "hwnd_ziel": hz,
                                               "popup_besitzer": self._popup_besitzer(px, py) if px is not None else None,
                                               "inhalt_ziel": self._inhalt_bei(px, py) if (px is not None and atlas_v) else None,
                                               "inhalte_vorn": self._inhalte_vorn() if (atlas_v and typ_ in ("tippen", "taste")) else None,
                                               "passwort_nahe": self._passwort_nahe(px, py) if (px is not None and K.login_klick(adr_, typ_)) else None,
                                               "adresse_vorn": adr_}, self.cfg, mit_adresse=fremd_adresse,
                                              typ=typ_,   # KL1: Anmeldeseite nur für Klicks
                                              tasten=tasten)
        if code:                                                        # handelsfenster | shell | system | dateidialog | domain_nicht_erlaubt
            raise Abbruch(code, g + " — direkt vor der Eingabe erkannt, nichts geklickt/getippt")
        if passwort:
            ok, code, grund = K.passwort_entscheid(self.io.passwortfeld(), self.io.fokus_art(), aktion)
            if not ok:
                raise Abbruch(code, grund + " — nichts getippt")

    # Aktionen
    def _pruef_waehrend(self, t0, soll=None):
        g = self.not_aus()
        if g:
            raise Abbruch("not_aus", g)
        # KB2: Vorrang für Puls/Echo — vor JEDEM einzelnen Eingabe-Ereignis (jeder Bahnpunkt, jede Taste, jedes Zeichen)
        if self.io.puls_kommt():
            self._puls_bis = self.uhr() + K.gestreut(self.cfg.get("puls_nachlauf_s") or K.PULS_NACHLAUF_S, self.rnd)
            raise Abbruch("puls", "Puls/Echo kommt (Vorrang-Signal) — Eingabe sofort losgelassen")
        if self._vorn_h and self.io.vorn_hwnd() not in (0, self._vorn_h):
            raise Abbruch("vordergrund_gewechselt", "Vordergrundfenster hat gewechselt — Eingabe losgelassen, nichts wiederhergestellt")
        if self._mensch_seit(t0) or (soll is not None and K.mensch_erkannt(soll, self.io.cursor())):
            raise Abbruch("mensch", "Mensch am PC — Aktion abgebrochen")

    def _hand_fuer(self, schritt):
        """KT1: neue Hand für einen neuen Auftrag (auftrag_id im Schritt, falls Prophos sie mitgibt) oder nach HAND_NEU_NACH_S ohne Schritt."""
        aid = (schritt or {}).get("auftrag_id")
        if (aid and aid != self._hand_auftrag) or self.uhr() - self._hand_zuletzt > K.HAND_NEU_NACH_S:
            self.hand = K.hand_wuerfeln(self.rnd)
        self._hand_auftrag, self._hand_zuletzt = aid or self._hand_auftrag, self.uhr()

    def _zeichen(self, c, halte, mod_abstand):
        """KT1: io.zeichen mit Haltezeit, wenn das io sie annimmt (windows_io); ältere/Test-io bekommen nur das Zeichen."""
        if getattr(self, "_zeichen_mit_takt", None) is None:
            try:
                import inspect
                self._zeichen_mit_takt = "halte" in inspect.signature(self.io.zeichen).parameters
            except (TypeError, ValueError):
                self._zeichen_mit_takt = False
        if self._zeichen_mit_takt:
            self.io.zeichen(c, halte=halte, mod_abstand=mod_abstand)
        else:
            self.io.zeichen(c)

    def _bewegen(self, px, py, t0, ziehen=False):
        start = self.io.cursor()
        ziel = K.ziel_streuen(px, py, self.bild, self.rnd)
        for x, y, pause in K.bahn_begrenzen(K.mausbahn(start, ziel, self.rnd, ziehen=ziehen), self.bild):
            self.io.maus_auf(x, y, self.bild)
            self.schlaf(pause * self.hand["tempo"])                    # KT1: Bahn im Tempo der Hand
            self._pruef_waehrend(t0, (x, y))
        return ziel

    def _klick(self, art, t0, doppelt=False):
        # KT1: Takt wie Puls — angekommen, zögern (klick_zoegern), Taste klick_haltezeit unten, Doppelklick mit doppelklick_abstand
        self.schlaf(K.klick_zoegern(self.rnd, self.hand))
        self._pruef_waehrend(t0)
        self._handels_pruefen(*self.io.cursor())                        # Fenster unter der echten Mausposition, jetzt
        for i in range(2 if doppelt else 1):
            if i:
                self._handels_pruefen(*self.io.cursor())                # auch vor dem zweiten Klick eines Doppelklicks
            self._knopf_unten = art
            self.io.knopf(art, True)
            self.schlaf(K.klick_haltezeit(self.rnd, self.hand))
            self.io.knopf(art, False)
            self._knopf_unten = None
            if doppelt and i == 0:
                self.schlaf(K.doppelklick_abstand(self.rnd, self.hand))

    def ausfuehren(self, aktion):
        typ, t0 = aktion["typ"], self.uhr()
        self._akt_typ = typ                                             # KL1: für Prüfungen ohne aktion (Klick, Rad) — Typ des laufenden Schritts
        self._ziel, self._text = None, ""
        # KB2: Vordergrund zu Beginn merken — url_oeffnen/programm_starten bringen absichtlich ein neues Fenster nach vorn, dort kein Vergleich
        self._vorn_h = 0 if typ in ("foto", "warten", "zwischenablage", "url_oeffnen", "programm_starten", "datei", "befehl_ausfuehren", "pc_neustart", "pc_herunterfahren") else self.io.vorn_hwnd()
        if typ == "foto":
            return
        if typ == "zwischenablage":   # 0.9.38 (Finn 03.12.2026): nur lesen — Atlas hat vorher selbst markiert + Strg+C gedrückt
            self._text = self.io.zwischenablage_text() or "(Zwischenablage leer — erst markieren und Strg+C)"
            return
        if typ == "warten":
            ende = t0 + float(aktion["sekunden"])
            while self.uhr() < ende:
                self.schlaf(min(0.5, max(0.0, ende - self.uhr())))
                if self.not_aus():
                    raise Abbruch("not_aus", self.not_aus())
            return
        if typ == "url_oeffnen" and K.ATLAS_FREI and self.cfg.get("atlas_profil"):
            # Finn 03.12.2026 („Einfach nur einen neuen Tab öffnen … schon sieben Mal gesagt“): steht das Atlas-Chrome vorn, wird KEIN Chrome gestartet —
            # neuer Tab (Strg+T), Adresse tippen, Enter, alles im selben Fenster. Nur wenn es nicht vorn steht, holt der Startbefehl es nach vorn.
            _tv, _pv, av_ = self.io.fenster_vorn()
            if av_ == "browser_fremd" and K.ist_atlas(self._kennung_vorn()[1], self.cfg):
                u_ = str(aktion.get("text") or aktion.get("url"))
                self._oeffnet = True                                    # neuer Tab im Atlas-Chrome: zählt als „Adresse öffnen“, nicht als Eingabe ins Fenster
                try:
                    for a_ in ({"typ": "taste", "tasten": "ctrl+t"}, {"typ": "tippen", "text": u_}, {"typ": "taste", "tasten": "enter"}):
                        self.ausfuehren(a_)
                        self.schlaf(self.rnd.uniform(0.35, 0.8))
                finally:
                    self._oeffnet = False
                self._akt_typ = "url_oeffnen"
                return
        if typ == "url_oeffnen":
            self._handels_pruefen(fremd_adresse=False)                  # tippt nicht ins Fenster; Ziel-Adresse prüft url_ziel_pruefen
            u_ = str(aktion.get("text") or aktion.get("url"))
            ziel_ = K.url_ziel(self.cfg.get("erlaubte_browser"))
            code, g = K.url_ziel_pruefen(u_, ziel_, self.cfg.get("erlaubte_domains"),
                                         atlas=ziel_ == "browser_fremd" and bool(self.cfg.get("atlas_profil")) and self.cfg.get("chrome_profil") == self.cfg.get("atlas_profil"))
            if code and not K.ATLAS_FREI:
                raise Abbruch(code, g)
            if not K.ATLAS_FREI and K.url_ziel(self.cfg.get("erlaubte_browser")) == "browser_fremd" and self.cfg.get("puls_eigen_noetig") \
                    and not (self.cfg.get("puls_im_eigenen_chrome") is True or self._puls_eigen()):   # KA5c: Default nur mit Puls im eigenen Chrome
                raise Abbruch("handelsfenster", "Profil default nur, wenn das Puls-Chrome im eigenen Datenordner läuft — Adresse nicht geöffnet")
            self.io.url_oeffnen(str(aktion.get("text") or aktion.get("url")), K.url_ziel(self.cfg.get("erlaubte_browser")),
                                self.cfg.get("chrome_profil_start") or self.cfg.get("chrome_profil") or "")
            return
        if typ == "programm_starten":   # KB3 programme: nur aus der lokalen Liste, feste Befehlszeile (Programm + höchstens eine erlaubte Datei)
            if "programme" not in (self.cfg.get("zonen") or ()):
                raise Abbruch("aktion_nicht_erlaubt", "Zone programme ist auf diesem PC nicht offen")
            try:
                befehl = K.programm_befehl(aktion.get("name"), aktion.get("datei"), self.cfg.get("programme"), self.cfg.get("datei_wurzeln"))
                if len(befehl) > 1:   # Datei-Argument: echten Pfad prüfen (Junction/Kurzname)
                    befehl[1] = _echt_pruefen(befehl[1], self.cfg.get("datei_wurzeln"), (self.cfg.get("mt5_ordner") or r"C:\mt5-copier",), True)
            except ValueError as e:
                raise Abbruch("aktion_ungueltig", str(e))
            laeuft_, grund_ = self._puls_laeuft()                       # 0.9.30: Programm-Start gibt nichts ins Fenster vorn ein — nur Puls selbst sperrt
            if laeuft_:
                raise Abbruch("puls", f"Puls/Panel arbeitet ({grund_}) — Programm nicht gestartet")
            if len(befehl) > 1:   # S1 zu b32c0172: nur selbst geöffnete Dateien dürfen danach im Programm-Fenster bedient werden
                self.cfg.setdefault("geoeffnete_dateien", [])
                self.cfg["geoeffnete_dateien"] = (list(self.cfg["geoeffnete_dateien"]) + [os.path.basename(befehl[1]).lower()])[-20:]
            self.io.programm_starten(befehl)
            self._text = f"gestartet: {aktion.get('name')}"
            return
        if typ == "befehl_ausfuehren":   # KB3 shell: nur benannte Befehle aus der lokalen Liste, feste Argumente
            if "shell" not in (self.cfg.get("zonen") or ()):
                raise Abbruch("aktion_nicht_erlaubt", "Zone shell ist auf diesem PC nicht offen")
            try:
                argv, ordner_b, sek = K.befehl_argv(aktion.get("name"), self.cfg.get("befehle"))
            except ValueError as e:
                raise Abbruch("aktion_ungueltig", str(e))
            self._rest_pruefen(sek, aktion.get("name"))
            self._handels_pruefen()
            self._befehl_t0 = self.io.mensch_at() or 0
            rc, aus = self.io.befehl_ausfuehren(argv, ordner_b, sek, self._befehl_stopp)
            self._text = f"Befehl {aktion.get('name')}: Rückgabe {rc}\n{K.ausgabe_schwaerzen(aus, 2500)}"   # W2: geschwärzt
            if rc is None:
                raise Abbruch("not_aus" if self.not_aus() else "fehler", f"Befehl {aktion.get('name')} abgebrochen (Not-Aus/Zeitlimit {sek} s)")
            return
        if typ == "installer_starten":   # KB3 installer: lokale Liste, fester Fingerabdruck, nur mit Backend-Ruhe
            if "installer" not in (self.cfg.get("zonen") or ()):
                raise Abbruch("aktion_nicht_erlaubt", "Zone installer ist auf diesem PC nicht offen")
            if not self._ruhe_frisch():
                raise Abbruch("keine_ruhe", "Prophos meldet keine Ruhe (neustart_erlaubt fehlt) — kein Setup")
            try:
                argv, datei_i, sha, sek = K.installer_argv(aktion.get("name"), self.cfg.get("installer"))
            except ValueError as e:
                raise Abbruch("aktion_ungueltig", str(e))
            self._rest_pruefen(sek, aktion.get("name"))
            # Gegenblick Zone 3 Stopp 1 + Wichtig 1: Setup in einen EIGENEN, frischen Ordner kopieren, die KOPIE hashen und die KOPIE starten — keine
            # Nachbar-Dateien (DLL-Hijacking), kein Tausch zwischen Prüfung und Start
            kopie = installer_kopieren(datei_i)
            try:
                if not kopie or installer_fingerabdruck(kopie) != sha:
                    raise Abbruch("aktion_ungueltig", f"Installer {aktion.get('name')}: Fingerabdruck stimmt nicht (Datei fehlt oder wurde ausgetauscht) — nicht gestartet")
                argv = [kopie if x == datei_i else x for x in argv]
                log_pfad = os.path.join(os.path.dirname(kopie), "msi.log")
                ist_msi = datei_i.lower().endswith(".msi")
                if ist_msi:
                    argv = argv + ["/l*v", log_pfad]
                self._handels_pruefen()
                vor_s = self._schnappschuss()   # Prüfer-KANN: was ändert das Setup an Run-Schlüsseln, Autostart, Diensten?
                rc, aus = self.io.befehl_ausfuehren(argv, os.path.dirname(kopie), sek, self._installer_stopp, uac_pruefen=True)
                aenderungen = K.schnappschuss_diff(vor_s, self._schnappschuss())
                code, txt = K.installer_rc_code(rc, ist_msi)
                log_rest = ""
                if ist_msi and os.path.exists(log_pfad):
                    with open(log_pfad, "r", encoding="utf-16", errors="replace") as f_log:
                        log_rest = f_log.read()[-3000:]
                self._text = (f"Installer {aktion.get('name')}: {txt} (Rückgabe {rc})\nÄnderungen:\n{K.ausgabe_schwaerzen(aenderungen, 1200)}\n"
                              f"{K.ausgabe_schwaerzen(str(aus or '') + log_rest, 1500)}")
                if code:
                    raise Abbruch("not_aus" if (rc is None and self.not_aus()) else code, f"Installer {aktion.get('name')}: {txt}")
            finally:
                installer_aufraeumen(kopie)
            try:   # Gegenblick Wichtig 4: hat das Setup ein Handels-Programm geöffnet? → melden statt still weiterarbeiten
                self._handels_pruefen()
            except Abbruch as e:
                raise Abbruch("handelsfenster", f"Nach dem Setup ist ein gesperrtes Fenster offen: {e}")
            return
        if typ in ("pc_neustart", "pc_herunterfahren"):   # KB3 system: nur mit lokaler Zone UND frischer Backend-Ruhe
            if "system" not in (self.cfg.get("zonen") or ()):
                raise Abbruch("aktion_nicht_erlaubt", "Zone system ist auf diesem PC nicht offen")
            if not self._ruhe_frisch():
                raise Abbruch("keine_ruhe", "Prophos meldet keine Ruhe (neustart_erlaubt fehlt) — kein Neustart/Herunterfahren")
            self._handels_pruefen()   # W3: Handels-Fenster/Puls/Panel unmittelbar vor dem Auslösen
            if self._neustart_stoerung(self.uhr() - K.NEUSTART_MENSCH_FENSTER_S):   # Mensch in den letzten 60 s / Puls / Panel / Not-Aus
                raise Abbruch("puls", "Panel/Puls arbeitet oder Mensch am PC (letzte 60 s) — kein Neustart/Herunterfahren")
            self._befehl_t0 = self.uhr()
            self.io.system_befehl(K.system_befehl(typ))
            self._neustart_wache(typ)
            self._text = f"{typ}: ausgelöst (Windows führt ihn nach 60 s aus)"
            return
        if typ == "datei":   # KB3 dateien: nur unter datei_wurzeln, nie ausführbaren Code schreiben
            if "dateien" not in (self.cfg.get("zonen") or ()):
                raise Abbruch("aktion_nicht_erlaubt", "Zone dateien ist auf diesem PC nicht offen")
            self._text = datei_ausfuehren(aktion, self.cfg.get("datei_wurzeln"), (self.cfg.get("mt5_ordner") or r"C:\mt5-copier",))
            return
        if typ == "tippen":
            # KT1: Takt der Hand wie Puls (tipp_takt je Zeichen, tasten_takt für Haltezeit/Umschalter) — Prüfungen je Zeichen unverändert
            text_t = str(aktion["text"])
            abst, halt = K.tipp_takt(len(text_t), self.rnd, self.hand), K.tasten_takt(len(text_t), self.rnd, self.hand)
            rest = K.FREI_TIPPEN_MAX_S - (self.uhr() - (self.frei_at or 0))
            if K.tipp_dauer_vorab(abst, halt) > rest:   # Prüfer-Stopp e6aa1425 (b): nie halb getippter Text — VOR dem ersten Zeichen abbrechen
                raise Abbruch("frei_alt", f"Tippen bräuchte ~{K.tipp_dauer_vorab(abst, halt):.0f} s, Freigabe reicht nur noch {max(0.0, rest):.0f} s — "
                                          "neu abholen (kürzerer Text oder frische Freigabe)")
            for i, c in enumerate(text_t):
                self._pruef_waehrend(t0)
                # vor JEDEM Zeichen: Puls/Panel + Fenster; das Passwortfeld beim ersten und dann alle 8 Zeichen (UI Automation ist teurer)
                self._handels_pruefen(aktion=aktion, passwort=(i % 8 == 0))
                if self.uhr() - (self.frei_at or 0) > K.FREI_TIPPEN_MAX_S:
                    raise Abbruch("frei_alt", f"Tippen dauert länger als {K.FREI_TIPPEN_MAX_S:g} s seit der Freigabe — Rest in einem neuen Schritt")
                self._zeichen(c, halt[i][0], halt[i][1])
                self.schlaf(abst[i])
            return
        if typ == "taste":
            # KA3e: tasten als Folge („ctrl+a Delete“) oder Liste (eine Kombination), menge = Wiederholungen — jede Kombination und jede
            # einzelne Taste wieder geprüft (Sperrgrund, Fenster vorn, Puls, Passwort)
            for _ in range(int(aktion.get("menge") or 1)):
                for kombi in K.tasten_folge(aktion["tasten"]):
                    g = K.taste_sperrgrund(kombi, K.gesperrte_tasten_fuer(kombi, self.cfg))   # ATC1: Strg+T/Tab nur Atlas (Fenster: _handels_pruefen)
                    if g and not K.ATLAS_FREI:
                        raise Abbruch("taste_gesperrt", g)
                    mods, haupt = K.taste_zerlegen(kombi)
                    vks = [K.VK[m] for m in mods] + [K.VK[haupt]]
                    einzeln = dict(aktion, tasten=kombi)
                    gedrueckt = []
                    takt_k = K.tasten_takt(len(vks), self.rnd, self.hand)   # KT1: Haltezeit/Abstand wie Puls (_tasten_gestreut)
                    try:
                        for j, vk in enumerate(vks):
                            self._pruef_waehrend(t0)
                            self._handels_pruefen(aktion=einzeln, passwort=K.taste_schreibt(einzeln))   # vor JEDER Taste
                            self.io.taste_unten_oben(vk, True)
                            gedrueckt.append(vk)
                            self.schlaf(takt_k[j][0] if j == len(vks) - 1 else takt_k[j][1])
                    finally:
                        for vk in reversed(gedrueckt):
                            self.io.taste_unten_oben(vk, False)
                            self.schlaf(self.rnd.uniform(0.02, 0.06) * self.hand["tempo"])
                    self.schlaf(takt_k[-1][1] + self.rnd.uniform(0.05, 0.15))
            return
        if typ == "scrollen" and aktion.get("x") is None and aktion.get("y") is None:
            self._scrollen(aktion, t0)                                  # ohne x/y: an der Mausposition (wie ki_speicher)
            return
        px, py = K.foto_zu_bildschirm(aktion["x"], aktion["y"], self.foto, self.bild)
        self._ziel = self._bewegen(px, py, t0)
        if typ == "klick":
            self._klick("links", t0)
        elif typ == "doppelklick":
            self._klick("links", t0, doppelt=True)
        elif typ == "rechtsklick":
            self._klick("rechts", t0)
        elif typ == "ziehen":   # 0.9.17: Taste unten, dieselbe Mausbahn wie jede Bewegung zum Endpunkt, Taste hoch
            self.schlaf(K.klick_zoegern(self.rnd, self.hand))
            self._pruef_waehrend(t0)
            self._handels_pruefen(*self.io.cursor())
            px2, py2 = K.foto_zu_bildschirm(aktion["x2"], aktion["y2"], self.foto, self.bild)
            self._knopf_unten = "links"
            self.io.knopf("links", True)
            try:
                self.schlaf(K.klick_haltezeit(self.rnd, self.hand))
                self._ziel = self._bewegen(px2, py2, t0, ziehen=True)
                self.schlaf(K.klick_haltezeit(self.rnd, self.hand))
            finally:
                self.io.knopf("links", False)                           # nie mit gedrückter Taste aussteigen (auch bei Abbruch mitten im Ziehen)
                self._knopf_unten = None
        elif typ == "scrollen":
            self._scrollen(aktion, t0)

    def _scrollen(self, aktion, t0):
        m = int(aktion.get("menge", -3))
        for _ in range(abs(m)):
            self._pruef_waehrend(t0)
            self._handels_pruefen(*self.io.cursor())                    # Mausrad über einer Order-Maske ändert Lots — vor JEDEM Rad-Schritt
            self.io.rad(1 if m > 0 else -1)
            self.schlaf(self.rnd.uniform(0.05, 0.14))

    # Melden
    def _melden(self, schritt_id, ok, fehler="", code="", mit_foto=True):
        body = {"schritt_id": schritt_id, "pc_id": self.pc_id, "ok": bool(ok), "fehler": str(fehler or "")[:300], "code": code or "",
                "bildschirm": {"b": (self.bild or {}).get("b"), "h": (self.bild or {}).get("h")},
                # KB3: offene Zonen (lokal) + Namen der Programme — der Kopf bietet neue Werkzeuge nur an, wenn die Zone hier offen ist
                # Slave 1 (KC1): „zonen“ = LOKALE Liste (Backend speichert sie als zonen_helfer und gibt dem Kopf nur die Schnittmenge);
                # zonen_wirksam = was der Helfer selbst gerade zulässt (lokal ∩ zonen_backend)
                "zonen": list(self.cfg_lokal.get("zonen") or K.STANDARD_ZONEN), "zonen_wirksam": list(self.cfg.get("zonen") or K.STANDARD_ZONEN),
                "programme": sorted((self.cfg.get("programme") or {}).keys()),
                "befehle": sorted((self.cfg.get("befehle") or {}).keys()), "neustart_erlaubt": getattr(self, "neustart_erlaubt", False) is True,
                "installer": sorted((self.cfg.get("installer") or {}).keys()),
                "programm_prozesse": sorted({K.os_basis(p) for p in (self.cfg.get("programme") or {}).values()})}
        if ok and getattr(self, "_text", ""):
            body["ergebnis_text"] = str(self._text)[:3000]   # KB3: Ergebnis von datei auflisten/programm_starten (eigenes Feld, nicht „text“ = Bildschirm)
        if mit_foto:
            try:
                # Tempo (Finn 03.12.2026 („Foto machen, Analyse, Ausführung … dauert aktuell sehr, sehr lange“; gemessen Auftrag 0292ae24 am PC von Chris: ~7 s je Schritt, ~16 s Anlauf)): nach „foto“ hat sich nichts geändert, nach „warten“ wurde schon gewartet → sofort fotografieren
                ruhig = getattr(self, "_typ_jetzt", "") not in ("foto", "warten")
                if ruhig:
                    self.schlaf(K.gestreut(K.NACH_AKTION_S, self.rnd))
                t_f = time.monotonic()
                daten, typ, groesse = self.io.foto(self.bild)
                self._foto_ms = int((time.monotonic() - t_f) * 1000)
                # Tempo (Finn 03.12.2026; Auftrag 6c86e43b am PC von Chris: 6 von 18 Schritten waren reines „warten“ der KI, weil das Foto vor der
                # fertigen Seite kam — jedes kostet 2–3 s plus einen ganzen Zug): der Helfer wartet selbst, bis zwei Fotos hintereinander gleich sind
                # (Seite steht), höchstens RUHE_MAX_S. Ein Foto kostet ~0,16 s. Dauer-Animationen laufen in die Obergrenze.
                # 0.9.36: Vergleich nach Bildzeilen (K.foto_ruhig) — der Bytes-Vergleich war wegen des pulsierenden Badges und der Uhr nie gleich
                # (Auftrag d3d8d131: jeder Klick wartete ~3 s). JPEG/unlesbar → gar kein Ruhe-Warten (lieber schnell als blind 3 s).
                zeilen = K.foto_zeilen(daten) if ruhig else None
                if zeilen:
                    ende = time.monotonic() + K.gestreut(K.RUHE_MAX_S, self.rnd)
                    while time.monotonic() < ende:
                        self.schlaf(K.gestreut(K.RUHE_TAKT_S, self.rnd))
                        d2, typ2, g2 = self.io.foto(self.bild)
                        z2 = K.foto_zeilen(d2)
                        gleich = K.foto_ruhig(zeilen, z2)
                        daten, typ, groesse, zeilen = d2, typ2, g2, z2
                        if gleich or not z2:
                            break
                self.foto = groesse
                body.update(foto_b64=base64.b64encode(daten).decode("ascii"), foto_typ=typ, foto=groesse)
            except Exception as e:
                body["foto_fehler"] = f"{type(e).__name__}: {e}"[:200]
        # KA3b (Kopf verlangt es in JEDER Meldung, ohne fenster stoppt er): fenster + prozess vorn, fenster_ziel unter dem letzten Zielpunkt
        # (sonst unter der Maus), fokus = Art des fokussierten Elements. Leere Werte, wenn nicht lesbar — der Kopf entscheidet fail-closed.
        for feld, wert in (("fenster", lambda: self.io.fenster_vorn()), ("ziel", lambda: self.io.fenster_bei(*(self._ziel or self.io.cursor()))),
                           ("fokus", lambda: self.io.fokus_art())):
            try:
                v = wert()
            except Exception:
                v = ("", "", "") if feld != "fokus" else ""
            if feld != "fokus":
                v = tuple(v or ()) + ("", "", "")
            if feld == "fenster":
                body["fenster"], body["prozess"], body["fenster_art"] = str(v[0] or "")[:200], str(v[1] or "")[:80], str(v[2] or "")[:20]
                body["fenster_titel"] = body["fenster"]                 # alter Name (Attrappe/Slave 1)
            elif feld == "ziel":
                body["fenster_ziel"], body["prozess_ziel"], body["ziel_art"] = str(v[0] or "")[:200], str(v[1] or "")[:80], str(v[2] or "")[:20]
            else:
                body["fokus"] = str(v or "")[:40]
        # KA3d (Pflicht des Kopfs im Browser): agent_fenster nur True, wenn vorn UND unter dem Ziel das eigene KI-Chrome liegt;
        # adresse = Adressleiste des KI-Chrome (sonst ''). Unklar → False bzw. '' — der Kopf entscheidet fail-closed.
        body["agent_fenster"] = K.agent_fenster_wert(body.get("fenster_art"), body.get("ziel_art"))
        # KA5: browser_erlaubt = vorn UND unter dem Ziel ein lokal freigegebenes Browser-Fenster (KI-Chrome oder, per Einstellung, normales Chrome)
        body["browser_erlaubt"] = K.browser_freigabe_wert(body.get("fenster_art"), body.get("prozess"), body.get("ziel_art"), body.get("prozess_ziel"),
                                                          self.cfg.get("erlaubte_browser") or K.STANDARD_BROWSER)
        body["adresse"] = self._adresse(("ki_browser", "browser_fremd")) if (body["agent_fenster"] or body["browser_erlaubt"]) else ""
        body["atlas_chrome"] = False
        if body["browser_erlaubt"] and body.get("fenster_art") == "browser_fremd":   # Gegenblick 2/3: nur wenn Fenster, Profil und Adresse passen
            hv, pv_ = self._kennung_vorn()
            pz = self._ziel or self.io.cursor()
            # ATC1: im Atlas-Chrome zählen hier nur Fenster + Profil (ein Chart-Tab vorn sperrt nicht Tab-Leiste/Lesezeichen) — den Inhalt prüft der
            # Helfer vor jeder Eingabe an der Adresse; der Kopf bekommt atlas_chrome = True und die Adresse
            atlas_ = K.ist_atlas(pv_, self.cfg)
            if K.fremd_fenster_pruefen({"art_vorn": "browser_fremd", "art_ziel": body.get("ziel_art"), "hwnd_vorn": hv, "profil_vorn": pv_, "puls_eigen": self._puls_eigen(),
                                        "hwnd_ziel": self._kennung_bei(*pz)[0], "popup_besitzer": self._popup_besitzer(*pz),
                                        "adresse_vorn": body["adresse"]}, self.cfg, mit_adresse=not atlas_, typ="klick")[0]:   # KL1: Anmeldeseite zählt (nur Klicks)
                body["browser_erlaubt"] = False
            else:
                body["atlas_chrome"] = atlas_
        antwort = self.netz.post("/ki/helfer/melden", body)
        self._frei_merken(antwort)
        return antwort

    def _puls_eigen(self):
        """KA5c: läuft das Puls-Chrome als eigener Prozess mit eigenem Datenordner? Fehler → False (fail-closed)."""
        try:
            return K.puls_eigen_erkannt(self.io.browser_fenster())
        except Exception:
            return False

    def _befehl_stopp(self):
        """Gegenblick Wichtig 4: laufender Befehl endet bei Not-Aus, Puls/Panel-Arbeit oder Mensch am PC (alle ~0,5 s geprüft)."""
        if self.not_aus():
            return True
        try:
            if self.io.puls_laeuft()[0]:
                return True
        except Exception:
            return True
        return (self.io.mensch_at() or 0) > getattr(self, "_befehl_t0", 0)

    def _zonen_setzen(self, backend_liste):
        """(a) wirksame Einstellung neu: lokal ∩ Backend-Liste (geöffnete Dateien bleiben gemerkt)."""
        geo = self.cfg.get("geoeffnete_dateien")
        self.cfg = K.cfg_effektiv(self.cfg_lokal, backend_liste, self.cfg_lokal.get("probe_ohne_backend"))
        if geo:
            self.cfg["geoeffnete_dateien"] = geo

    def _rest_pruefen(self, sekunden, name):
        """W1: ein langer Befehl braucht genug Rest im freien Fenster (frei_bis vom Backend) — sonst nicht starten."""
        from datetime import datetime, timezone
        rest = K.rest_sekunden(getattr(self, "frei_bis", None), datetime.now(timezone.utc))
        if rest is None:   # Prüfer-KANN zu fced2bfc: ohne gemeldetes Fensterende nicht starten (fail-closed)
            raise Abbruch("gesperrt", f"{name}: Prophos meldet kein Ende des freien Fensters (frei_bis fehlt) — nicht gestartet")
        if rest < float(sekunden) + 30:
            raise Abbruch("gesperrt", f"{name}: freies Fenster reicht nicht ({int(rest)} s Rest < {int(sekunden)} s Laufzeit) — später")

    def _neustart_stoerung(self, seit):
        """W3: Not-Aus, Mensch am PC SEIT dem Zeitpunkt seit, Puls oder Panel (/api/beschaeftigt über puls_laeuft) → True. Fehler beim Prüfen = Störung.
        Prüfer-Hinweis zu fced2bfc: vorher wurde mit einem alten Startwert verglichen — jede frühere Berührung des PCs hätte jeden Neustart verhindert."""
        if self.not_aus():
            return True
        try:
            if self.io.puls_laeuft()[0]:
                return True
        except Exception:
            return True
        return (self.io.mensch_at() or 0) > seit

    def _neustart_wache(self, typ):
        """W3: im Vorlauf jede Sekunde prüfen; bei Störung sofort shutdown /a und abbrechen. Letzte Prüfung bei 50 s."""
        t0 = self.uhr()
        while self.uhr() - t0 < K.NEUSTART_LETZTE_PRUEFUNG_S:
            if self._neustart_stoerung(self._befehl_t0):   # jede Eingabe NACH dem Auslösen
                try:
                    self.io.system_befehl(list(K.SHUTDOWN_ABBRUCH))
                finally:
                    raise Abbruch("not_aus" if self.not_aus() else "puls", f"{typ} abgebrochen (shutdown /a): Mensch/Puls/Panel/Not-Aus im Vorlauf")
            self.schlaf(1.0)

    def _schnappschuss(self):
        try:
            return self.io.system_schnappschuss()
        except Exception:
            return {}

    def _installer_stopp(self):
        """Gegenblick Zone 3 Wichtig 2: beim Setup zählt ein Mensch NICHT als Abbruch (Finn bestätigt evtl. am PC) — nur Not-Aus und Puls/Panel."""
        if self.not_aus():
            return True
        try:
            return bool(self.io.puls_laeuft()[0])
        except Exception:
            return True

    def _cfg_jetzt(self):
        """KB3: Einstellung zum Zeitpunkt der Prüfung (shell_frei ist nicht gebaut — Vollzugriff braucht Finns Entscheidung)."""
        return self.cfg

    def _ruhe_frisch(self):
        return getattr(self, "neustart_erlaubt", False) is True and self.frei_at is not None and 0 <= self.uhr() - float(self.frei_at) <= K.FREI_MAX_ALTER_S

    def _kennung_vorn(self):
        """KA5: (Fenster-Kennung, Chrome-Profil) des Vordergrundfensters; Fehler → (None, '')."""
        try:
            return self.io.kennung_vorn()
        except Exception:
            return None, ""

    def _inhalte_vorn(self):
        """ATC1b: Zahl sichtbarer Seiten-Inhalte im Vordergrundfenster; Fehler/fehlt → None (Tippen dann gesperrt)."""
        f = getattr(self.io, "inhalte_vorn", None)
        try:
            return f() if callable(f) else None
        except Exception:
            return None

    def _passwort_nahe(self, px, py):
        """Prüfer-Folgepunkt KL1: Klick in/neben einem Passwortfeld (UIA)? True/False, None = nicht lesbar (zählt wie True)."""
        f = getattr(self.io, "passwort_rechtecke", None)
        try:
            return K.klick_nahe_passwort(px, py, f(px, py)) if callable(f) else None
        except Exception:
            return None

    def _inhalt_bei(self, px, py):
        """ATC1: Punkt im Seiten-Inhalt (True), auf der Chrome-Oberfläche (False) oder unklar (None — zählt wie Inhalt)."""
        f = getattr(self.io, "inhalt_bei", None)
        try:
            return f(px, py) if callable(f) else None
        except Exception:
            return None

    def _popup_besitzer(self, px, py):
        f = getattr(self.io, "popup_besitzer_bei", None)
        try:
            return f(px, py) if callable(f) else None
        except Exception:
            return None

    def _kennung_bei(self, px, py):
        try:
            return self.io.kennung_bei(px, py)
        except Exception:
            return None, ""

    def _adresse(self, arten):
        """Adresse des aktiven Tabs, nur wenn das Vordergrundfenster eine dieser Browser-Arten ist; Fehler/unlesbar → ''."""
        try:
            return K.adresse_bereinigen(self.io.adresse(arten))
        except Exception:
            return ""

    def _frei_merken(self, antwort):
        self.frei = (antwort or {}).get("frei") is True
        # KB3 Zone 2: Backend meldet ausdrücklich Ruhe (kein laufender Plan/offener Hedge/Start im Vorlauf) — nur echtes true, nur zusammen mit frei
        self.neustart_erlaubt = self.frei and (antwort or {}).get("neustart_erlaubt") is True
        self.frei_bis = (antwort or {}).get("frei_bis") if self.frei else None   # W1: Ende des freien Fensters (Backend)
        self.frei_grund = (antwort or {}).get("grund") or ("" if self.frei else "frei: false")
        self.frei_at = self.uhr()
        if not self.frei:
            self._loslassen()

    # Ein Takt
    def takt(self):
        """Einmal abholen und höchstens einen Schritt ausführen. → Wartezeit bis zum nächsten Takt (s) oder None = beenden."""
        g = self.not_aus()
        if g:
            self.stop_grund = g
            self._loslassen()
            self._status("aus", grund=g)
            if g == "Not-Aus-Taste":                                    # KE1: Not-Aus hält auch den Autostart aus (bis ein Mensch die Datei löscht)
                try:
                    with open(os.path.join(self.ordner, STOP_DATEI), "w", encoding="utf-8") as f:
                        f.write("Not-Aus-Taste\n")
                except OSError:
                    pass
            self._status_at = 0.0
            self.status_schreiben()
            return None
        if self._leer_n >= 2 and self._ende_lesen() == "neustart":     # KE1: neue Version — nur im Leerlauf, nie mitten in einer Schrittfolge
            self.stop_grund = "Panel: neue Version — Neustart im Leerlauf"
            self._status("aus", grund=self.stop_grund)
            self._status_at = 0.0
            self.status_schreiben()
            return None
        self.status_schreiben()
        self.bild = self.io.bildschirm()
        try:
            body_a = {"pc_id": self.pc_id, "helfer_version": K.VERSION, "bildschirm": {"b": self.bild["b"], "h": self.bild["h"]}}
            if self._weiter_melden:                                     # KH1: Finn hat „Weiter“ gedrückt — Backend soll die Mensch-Pause beenden
                body_a["mensch_weiter"] = True
            elif self.mensch_bis > self.uhr():                          # KH1: Pause wegen Mensch am PC, Sekunden bis zum Weitermachen
                body_a["pause"] = {"grund": "mensch", "noch_s": round(self.mensch_bis - self.uhr())}
            antwort = self.netz.post("/ki/helfer/abholen", body_a)
            self._weiter_melden = False
        except Exception as e:
            self._zonen_setzen(None)   # (a) Backend nicht erreichbar → nur browser_eigen
            self._status("fehler", grund=str(e))
            return K.gestreut(K.ABHOLEN_FEHLER_S, self.rnd)
        self._zonen_setzen((antwort or {}).get("zonen_backend"))
        st_ = (antwort or {}).get("auftrag_stand")   # None = Backend konnte nicht lesen oder ist älter → altes Badge-Bild
        self.auftrag_stand = st_ if st_ in ("aktiv", "braucht", "") else None
        self._frei_merken(antwort)
        self._browser_loggen()
        if (antwort or {}).get("maus_aufnahme"):                       # 0.9.20: Finn zeichnet selbst — nur mitlesen, keine Eingabe
            self._maus_aufnehmen((antwort or {}).get("maus_aufnahme"))
            return 1.0
        schritt = (antwort or {}).get("schritt")
        antwort_auftrag = (antwort or {}).get("auftrag_laeuft") is True
        self._leer_n = 0 if (schritt or antwort_auftrag) else self._leer_n + 1
        if not self.frei:
            self._status("gesperrt", grund=self.frei_grund)
            return K.gestreut(K.ABHOLEN_LEERLAUF_S, self.rnd)
        if not schritt:
            self._mensch_nachziehen()
            # KA3c-Auflage 3a: im Leerlauf sichtbar „gesperrt“, solange Puls/Panel arbeitet (Panel-Tür). KH1 (Gegenblick): Puls VOR Mensch —
            # bei Puls hat Puls Vorrang, dort kein „Weiter“-Knopf
            try:
                laeuft, grund = self._puls_laeuft()
            except Exception as e:
                laeuft, grund = True, f"nicht prüfbar ({type(e).__name__})"
            if laeuft:
                self._status("gesperrt", grund="Puls/Panel: " + str(grund or "")[:50])
            elif self.mensch_bis > self.uhr():
                self._status("mensch")
            elif antwort_auftrag:
                # Finn 03.12.2026: solange ein Auftrag läuft (auch wenn der Kopf gerade denkt oder nur ein Foto ansieht), zeigt das Fenster „arbeitet“
                self._status("denkt", auftrag="KI wertet aus …")
                return K.gestreut(K.ABHOLEN_NACH_SCHRITT_S, self.rnd)
            else:
                self._status("wartet")
            return K.gestreut(K.ABHOLEN_LEERLAUF_S, self.rnd)
        sid, aktion = schritt.get("id"), schritt.get("aktion") or {}
        self._typ_jetzt, self._foto_ms, t_s = str(aktion.get("typ") or ""), 0, time.monotonic()   # Tempo-Messung je Schritt (03.12.2026)
        self._hand_fuer(schritt)
        self._status("arbeitet", auftrag=f"{sid} · {aktion.get('typ')}", aktion=aktion)
        ok, code, grund = K.aktion_entscheid(aktion, self.foto, self.cfg)   # KA3e: lokale Erlaubnisliste, dann Form/Tasten
        if not ok:
            self.log(f"Schritt {sid} verweigert ({code}): {grund}")
            self._melden_sicher(sid, False, grund, code, True)
            return K.gestreut(K.ABHOLEN_NACH_SCHRITT_S, self.rnd)
        ok, code, grund = K.sperre_entscheid(self.lage(aktion), aktion, self.uhr(), self._cfg_jetzt())
        if not ok:
            self.log(f"Schritt {sid} gesperrt ({code}): {grund}")
            self._melden_sicher(sid, False, grund, code, code in ("handelsfenster", "shell", "system", "dateidialog", "fenster_unbekannt", "passwort", "frei_alt"))
            if code == "mensch":
                self._status("mensch")
            return K.gestreut(K.ABHOLEN_LEERLAUF_S if code in ("mensch", "puls", "bildschirm_gesperrt") else K.ABHOLEN_NACH_SCHRITT_S, self.rnd)
        try:
            if aktion.get("typ") in ("foto", "warten", "zwischenablage", "befehl_ausfuehren", "datei", "installer_starten"):   # keine Eingaben → ohne Eingabe-Sperre (Gegenblick Wichtig 4)
                self.ausfuehren(aktion)
            else:
                with self.io.eingabe_sperre() as sp:
                    if not getattr(sp, "ok", True):
                        raise Abbruch("puls", "Eingabe-Sperre nicht in 2 s frei (Puls hält sie) — keine Eingabe")
                    self.ausfuehren(aktion)
            self.schritte += 1
            t_a = time.monotonic()
            self._melden_sicher(sid, True, "", "", True)
            # Zeiten je Schritt (Finn 03.12.2026, Tempo): Aktion (Prüfungen + Mausbahn) · Melden (Warten vor dem Foto + Foto + Hochladen), davon Foto
            self.log(f"Schritt {sid} ok: {self._kurz(aktion)} · Zeiten: Aktion {int((t_a - t_s) * 1000)} ms · Melden {int((time.monotonic() - t_a) * 1000)} ms (Foto {self._foto_ms} ms)")
        except Abbruch as a:
            self._loslassen()
            if a.code == "mensch":
                self.mensch_bis = self.uhr() + K.gestreut(K.MENSCH_PAUSE_S, self.rnd)
                self._status("mensch")
            self.log(f"Schritt {sid} abgebrochen ({a.code}): {a.grund}")
            self._melden_sicher(sid, False, a.grund, a.code, a.code in ("handelsfenster", "shell", "system", "dateidialog", "fenster_unbekannt", "passwort"))
        except Exception as e:
            self._loslassen()
            self.log(f"Schritt {sid} Fehler: {type(e).__name__}: {e}")
            self._melden_sicher(sid, False, f"{type(e).__name__}: {e}", "fehler", True)
        return K.gestreut(K.ABHOLEN_NACH_SCHRITT_S, self.rnd)

    def _melden_sicher(self, sid, ok, fehler, code, mit_foto):
        try:
            self._melden(sid, ok, fehler, code, mit_foto)
        except Exception as e:
            self.frei, self.frei_at, self.neustart_erlaubt = False, self.uhr(), False   # Gegenblick Klein 9
            self._status("fehler", grund=f"Melden: {e}")

    def _browser_loggen(self):
        """KA3c-Auflage 3b: welches Chrome hält der Helfer für das Puls-Chrome, welches für das KI-Chrome? Beim Start und bei jeder Änderung ins Log."""
        try:
            liste = self.io.browser_fenster()
        except Exception as e:
            liste = [("unbekannt", "", f"Liste nicht lesbar ({type(e).__name__})")]
        stand = sorted((str(a), str(p).lower()) for a, p, _ in liste)
        if stand != self._browser_stand:
            self._browser_stand = stand
            self.log(K.browser_liste_text(liste))

    @staticmethod
    def _kurz(a):
        t = a.get("typ")
        if t == "tippen":
            return f"tippen ({len(a.get('text') or '')} Zeichen)"            # Text nie ins Log
        if t in K.MIT_KOORDINATEN:
            return f"{t} @{a.get('x')},{a.get('y')}"
        return t + (f" {a.get('tasten')}" if t == "taste" else "")

    def lauf(self, max_takte=None):
        n = 0
        while max_takte is None or n < max_takte:
            n += 1
            warte = self.takt()
            if warte is None:
                return self.stop_grund
            ende = self.uhr() + warte
            while self.uhr() < ende:                                    # gestreut warten, Not-Aus bleibt wach
                self.schlaf(min(0.5, max(0.0, ende - self.uhr())))
                if self.not_aus():
                    break
                if self._weiter_pruefen():                              # KH1: nach der Frist gleich abholen (nicht erst nach 8–15 s)
                    ende = self._weiter_bis
        return None


# ── Windows-Anbindung ───────────────────────────────────────────────────────
class WindowsIO:
    def __init__(self, mt5_ordner):
        import windows_io as W
        self.W, self.mt5_ordner = W, mt5_ordner
        self.dpi = W.dpi_bewusst()
        self.wache = W.Wache()
        self.wache.starten()
        W.ki_mutex_anlegen()                                            # KB2: Mutex existiert ab jetzt = „es gibt einen Helfer“ (für Puls/Echo)


    def bildschirm(self): return self.W.bildschirm()
    def maustaste_unten(self): return self.W.maustaste_unten()
    def foto(self, bild): return self.W.foto(bild)
    def titel_vorn(self): return self.W.titel_vorn()
    def titel_bei(self, x, y): return self.W.titel_bei(x, y)
    def fenster_vorn(self): return self.W.fenster_vorn()
    def fenster_bei(self, x, y): return self.W.fenster_bei(x, y)
    def fokus_art(self): return self.W.fokus_art()
    def adresse(self, arten=("ki_browser",)): return self.W.adresse_browser(arten)
    def browser_fenster(self): return self.W.browser_fenster()
    def bildschirm_gesperrt(self): return self.W.bildschirm_gesperrt()
    def zwischenablage_text(self): return self.W.zwischenablage_text()   # 0.9.39: fehlte in 0.9.38 (Test 03.12.2026: AttributeError)
    def puls_laeuft(self): return self.W.puls_laeuft(self.mt5_ordner)
    def vorrang_an(self): return self.W.vorrang_an(self.mt5_ordner)
    def eingabe_sperre(self): return self.W.EingabeSperre()
    def puls_kommt(self): return self.W.puls_kommt()
    def vorn_hwnd(self): return self.W.vorn_hwnd()
    def wache_tot(self): return self.wache.tot()
    def passwortfeld(self): return self.W.passwortfeld_im_fokus()
    def cursor(self): return self.W.cursor()
    def maus_auf(self, x, y, bild): self.W.maus_auf(x, y, bild)
    def knopf(self, art, unten): self.W.knopf(art, unten)
    def taste_unten_oben(self, vk, unten): self.W.taste_unten_oben(vk, unten)
    def zeichen(self, c, halte=None, mod_abstand=None): self.W.zeichen(c, halte=halte, mod_abstand=mod_abstand)
    def rad(self, m): self.W.rad(m)
    def url_oeffnen(self, u, ziel="ki_browser", profil=""): self.W.url_oeffnen(u, ziel, profil)
    def programm_starten(self, befehl): self.W.programm_starten(befehl)
    def befehl_ausfuehren(self, argv, ordner, sekunden, stopp, uac_pruefen=False): return self.W.befehl_ausfuehren(argv, ordner, sekunden, stopp, uac_pruefen)
    def system_befehl(self, argv): self.W.system_befehl(argv)
    def system_schnappschuss(self): return self.W.system_schnappschuss()
    def kennung_vorn(self): return self.W.kennung_vorn()
    def kennung_bei(self, x, y): return self.W.kennung_bei(x, y)
    def popup_besitzer_bei(self, x, y): return self.W.popup_besitzer_bei(x, y)
    def inhalt_bei(self, x, y): return self.W.inhalt_bei(x, y)
    def inhalte_vorn(self): return self.W.inhalte_vorn()
    def passwort_rechtecke(self, x, y): return self.W.passwort_rechtecke(x, y)
    def mensch_at(self): return self.wache.mensch_at
    def not_aus(self): return self.wache.not_aus
    def konsolen_titel(self, t): self.W.konsolen_titel(t)



def einzeln_sicher():
    """Nur ein Helfer je PC (benannte Sperre). → Handle oder None, wenn schon einer läuft."""
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k.CreateMutexW(None, True, "Local\\ProphosKiHelfer")
    if ctypes.get_last_error() == 183:                                  # ERROR_ALREADY_EXISTS
        return None
    return h


def statusfenster(helfer, faden):
    """Kleines rundes Badge, immer im Vordergrund, mit der Maus verschiebbar. Ohne tkinter: nur der Konsolentitel."""
    try:
        import tkinter as tk
    except ImportError:
        faden.join()
        return
    w = tk.Tk()
    w.title("Atlas-Helfer")   # ohne „Prophos“ im Titel: stand das Fenster vorn, hielt die Prophos-Fenster-Regel es für Prophos (Auftrag 90b5aac2, 03.12.2026)
    w.attributes("-topmost", True)
    w.resizable(False, False)
    # BADGE 0.9.28 (03.12.2026, Finn: „ist immer irgendwo im Weg … überdeckt Sachen, z. B. in der Taskleiste … was ganz Kleines, was man hinziehen
    # kann, wo es nicht stört … wo ich immer die Information habe: was wird gerade gemacht, wer ist gerade aktiv. Vielleicht so ein rundes Badge“;
    # Entwurf demo/atlas-badge.html, von Finn freigegeben). Statt der Leiste (0.9.25) ein Kreis von 40 px: Symbol in der Mitte = was gerade
    # passiert, Ring in Zustandsfarbe (pulsiert nur, solange Atlas wirklich arbeitet oder dich braucht), kleiner Punkt unten rechts = wer dran
    # ist (A Atlas · P Puls · M Mensch). Fährt die Maus drüber, klappt eine schmale Fahne mit dem bisherigen Text, „Weiter“ (nur Mensch-Pause)
    # und ✕ (Stopp) aus — zur freien Seite. Symbole sind gezeichnet, keine Emojis: Tk zeigt Emojis unter Windows nicht verlässlich an.
    # Verschiebbar am Kreis, der Platz wird gemerkt (fenster_pos.json, Marke form=badge — ein alter Leisten-Platz gilt nicht mehr).
    w.overrideredirect(True)
    LEER = "#010203"                      # Schlüsselfarbe: unter Windows durchsichtig (runde Form), sonst fast schwarz
    try:
        w.attributes("-transparentcolor", LEER)
    except Exception:
        pass
    w.configure(bg=LEER)
    FARBE = {"gelb": "#F2A900", "grau": "#9AA5AD", "gruen": "#1E9E4A", "rot": "#D93025", "blau": "#3B82F6", "violett": "#8B5CF6"}
    G, R0 = 52, 20                        # Feldgröße, Kreisradius (40 px Kreis + Platz für den Puls-Ring)
    M = G // 2
    feld = tk.Canvas(w, width=G, height=G, bg=LEER, highlightthickness=0, bd=0, cursor="fleur")
    fahne = tk.Frame(w, bg="#FFFFFF", padx=8, pady=3, highlightthickness=1, highlightbackground="#C9CED3")
    lab = tk.Label(fahne, text="Atlas", font=("Segoe UI Semibold", 8), bg="#FFFFFF", fg="#111")
    lab.pack(side="left")
    unter = tk.Label(fahne, text="", font=("Segoe UI", 8), bg="#FFFFFF", fg="#555")
    unter.pack(side="left")
    schliessen = tk.Label(fahne, text="✕", font=("Segoe UI", 7), bg="#FFFFFF", fg="#9AA5AD", padx=4, cursor="hand2")
    schliessen.pack(side="right")
    knopf = tk.Button(fahne, text="Weiter", font=("Segoe UI Semibold", 7), command=helfer.weiter_ereignis.set, relief="flat", bd=0,
                      bg="#111111", fg="#FFFFFF", activebackground="#333333", activeforeground="#FFFFFF", padx=6, pady=0, cursor="hand2")
    pos_datei = os.path.join(HIER, "fenster_pos.json")
    sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
    platz = {"x": sw - G - 8, "y": int(sh * 0.4), "zieh": None, "offen": False, "links": True}   # x/y = linke obere Ecke des Kreis-Felds
    try:
        with open(pos_datei, encoding="utf-8") as f:
            p_ = json.load(f)
        if p_.get("form") == "badge" and isinstance(p_.get("x"), int) and isinstance(p_.get("y"), int) and 0 <= p_["x"] <= sw - G and 0 <= p_["y"] <= sh - G:
            platz["x"], platz["y"] = p_["x"], p_["y"]
    except Exception:
        pass

    def setzen():
        """Fenster so legen, dass der Kreis an seinem Platz bleibt — die Fahne klappt zur Bildschirmmitte hin (Kreis rechts → Fahne links)."""
        platz["links"] = platz["x"] + M > sw // 2
        feld.pack_forget()
        fahne.pack_forget()
        if platz["offen"]:
            if platz["links"]:
                fahne.pack(side="left", padx=(0, 2))
                feld.pack(side="left")
            else:
                feld.pack(side="left")
                fahne.pack(side="left", padx=(2, 0))
        else:
            feld.pack(side="left")
        w.update_idletasks()
        fw = (w.winfo_reqwidth() - G) if platz["offen"] else 0
        w.geometry(f"+{max(0, platz['x'] - (fw if platz['links'] else 0))}+{platz['y']}")

    def zieh_start(e):
        platz["zieh"] = (e.x_root - platz["x"], e.y_root - platz["y"])

    def zieh(e):
        if platz["zieh"]:
            platz["x"] = max(0, min(sw - G, e.x_root - platz["zieh"][0]))
            platz["y"] = max(0, min(sh - G, e.y_root - platz["zieh"][1]))
            if platz["offen"]:
                platz["offen"] = False
                setzen()
            else:
                w.geometry(f"+{platz['x']}+{platz['y']}")

    def zieh_ende(_e):
        if platz["zieh"]:
            try:
                with open(pos_datei, "w", encoding="utf-8") as f:
                    json.dump({"form": "badge", "x": int(platz["x"]), "y": int(platz["y"])}, f)
            except OSError:
                pass
        platz["zieh"] = None
    feld.bind("<Button-1>", zieh_start)
    feld.bind("<B1-Motion>", zieh)
    feld.bind("<ButtonRelease-1>", zieh_ende)
    setzen()
    try:   # KH1 (Gegenblick): Klick auf das Fenster/den Knopf aktiviert es NICHT (WS_EX_NOACTIVATE) — sonst stünde python.exe vorn und jeder
        import ctypes   # folgende Schritt würde als „Shell-Werkzeug vorn“ verweigert
        u32_ = ctypes.windll.user32
        hw = u32_.GetParent(w.winfo_id()) or w.winfo_id()
        u32_.SetWindowLongW(hw, -20, u32_.GetWindowLongW(hw, -20) | 0x08000000 | 0x00000080)   # GWL_EXSTYLE |= WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW (kein Taskleisten-Eintrag)
    except Exception:
        pass

    def zu():
        try:
            with open(os.path.join(HIER, STOP_DATEI), "w", encoding="utf-8") as f:
                f.write("Statusfenster geschlossen\n")
        except OSError:
            pass
        w.destroy()
    schliessen.bind("<Button-1>", lambda _e: zu())

    def bild_von(d):
        """Anzeige (anzeige_jetzt: punkt + „Kopf — Detail“) → (Symbol, Ringfarbe, wer, pulsiert). Nur Anzeige, keine Logik."""
        t = str(d.get("text") or "")
        st = d.get("auftrag")
        # 0.9.42 (Finn 04.12.2026, Badge mit dem „A“: „wann Atlas gerade arbeitet und wann Pause ist“): kennt das Backend den Auftrag, entscheidet
        # ER über die Farbe — grün pulsiert = Atlas arbeitet am Auftrag, gelb ruhig = Auftrag läuft, wartet aber gerade (Puls-Vorrang, Mensch,
        # Wartezeit), rot = hält an/braucht dich, grau = kein Auftrag (auch wenn Puls gerade handelt). Vorher: bei Puls-Vorrang blau „P“ mitten
        # im Auftrag, ohne Auftrag gelb „pausiert“. Not-Aus (aus) und Backend weg (rot) bleiben wie gehabt.
        if st in ("aktiv", "braucht", "") and not t.startswith("aus") and d.get("farbe") != "rot":
            wer = "P" if "Puls" in t else ("M" if ("Mensch am PC" in t or "gleich weiter" in t) else "A")
            if st == "braucht":
                return "frage", "rot", "A", True
            if st == "aktiv":
                if t.startswith("arbeitet"):
                    return ("foto" if "macht ein Foto" in t else "ki" if "KI wertet aus" in t else "tut"), "gruen", "A", True
                return "pause", "gelb", wer, True   # 0.9.43 (Finn 04.12.2026: „so lang, wie der Auftrag läuft, blinkt er“): Pause pulsiert weiter, nur gelb
            return ("puls" if wer == "P" else "leer"), "grau", wer, False
        if "KI wertet aus" in t:
            return "ki", "violett", "A", True
        if "macht ein Foto" in t:
            return "foto", "gruen", "A", True
        if t.startswith("arbeitet"):
            return "tut", "gruen", "A", True
        if "Puls arbeitet" in t:   # 0.9.42: „pausiert — Puls arbeitet“ ist eine Pause (gelb), nicht blau
            return "pause", "gelb", "P", False
        if "Mensch am PC" in t or "gleich weiter" in t:
            return "mensch", "gelb", "M", False
        if t.startswith("braucht dich"):
            return "frage", "rot", "M", True
        if t.startswith("aus"):
            return "stopp", "rot", "A", False
        if t.startswith("pausiert"):
            return "pause", "gelb", "A", False
        return "leer", "grau", "A", False

    def symbol(art, f):
        """Symbol in der Kreismitte zeichnen (Farbe f) — einfache Formen statt Emojis."""
        c = feld
        if art == "foto":      # Kamera
            c.create_rectangle(M - 9, M - 5, M + 9, M + 7, outline=f, width=2)
            c.create_rectangle(M - 4, M - 8, M + 2, M - 5, outline=f, fill=f)
            c.create_oval(M - 4, M - 3, M + 4, M + 5, outline=f, width=2)
        elif art == "ki":      # drei Punkte = denkt
            for dx in (-7, 0, 7):
                c.create_oval(M + dx - 2, M - 2, M + dx + 2, M + 2, outline=f, fill=f)
        elif art == "tut":     # Mauszeiger
            c.create_polygon(M - 5, M - 9, M - 5, M + 7, M - 1, M + 3, M + 3, M + 10, M + 6, M + 8, M + 2, M + 2, M + 8, M + 2, outline=f, fill=f)
        elif art == "puls":    # Blitz
            c.create_polygon(M + 2, M - 10, M - 6, M + 1, M - 1, M + 1, M - 3, M + 10, M + 6, M - 2, M + 1, M - 2, outline=f, fill=f)
        elif art == "mensch":  # Kopf + Schultern
            c.create_oval(M - 4, M - 9, M + 4, M - 1, outline=f, fill=f)
            c.create_arc(M - 9, M + 1, M + 9, M + 17, start=0, extent=180, outline=f, fill=f)
        elif art == "frage":
            c.create_text(M, M, text="?", font=("Segoe UI Semibold", 15), fill=f)
        elif art == "stopp":   # Quadrat
            c.create_rectangle(M - 6, M - 6, M + 6, M + 6, outline=f, fill=f)
        elif art == "pause":   # zwei Balken
            c.create_rectangle(M - 6, M - 7, M - 2, M + 7, outline=f, fill=f)
            c.create_rectangle(M + 2, M - 7, M + 6, M + 7, outline=f, fill=f)
        else:                  # Leerlauf
            c.create_text(M, M, text="zz", font=("Segoe UI Semibold", 10), fill=f)

    letzt = {"key": None, "takt": 0, "fahne": None}

    def zeichnen(art, farbe, wer, puls_an):
        f = FARBE.get(farbe, FARBE["grau"])
        feld.delete("all")
        if puls_an and letzt["takt"] % 8 < 4:                       # Puls-Ring: halbe Sekunde an, halbe aus (Takt 125 ms)
            feld.create_oval(M - R0 - 4, M - R0 - 4, M + R0 + 4, M + R0 + 4, outline=f, width=1)
        feld.create_oval(M - R0, M - R0, M + R0, M + R0, outline=f, width=3, fill="#FFFFFF")
        symbol(art, f if art != "leer" else "#6B7682")
        feld.create_oval(M + 7, M + 7, M + 23, M + 23, outline="#FFFFFF", width=2, fill="#111111")   # wer ist dran
        feld.create_text(M + 15, M + 15, text=wer, font=("Segoe UI Semibold", 7), fill="#FFFFFF")

    def neu():
        letzt["takt"] += 1
        d = helfer.anzeige_jetzt()
        art, farbe, wer, puls_an = bild_von(d)
        zeichnen(art, farbe, wer, puls_an)
        kopf, _, detail = str(d.get("text") or helfer.status).partition(" — ")
        # Fahne: offen, solange die Maus über dem Fenster steht (alle 125 ms geprüft — robuster als Enter/Leave über Kind-Elemente);
        # bei „braucht dich“ von selbst offen, sonst nie von selbst (soll nichts überdecken)
        try:
            px, py = w.winfo_pointerxy()
            drueber = w.winfo_rootx() <= px < w.winfo_rootx() + w.winfo_width() and w.winfo_rooty() <= py < w.winfo_rooty() + w.winfo_height()
        except Exception:
            drueber = False
        soll = (drueber or art == "frage") and not platz["zieh"]
        key = (kopf, detail, bool(d.get("knopf")))
        if soll and key != letzt["fahne"]:
            lab.config(text=("Atlas " + kopf)[:30])
            unter.config(text=(" · " + detail[:60]) if detail else "")
            if d.get("knopf"):
                if not knopf.winfo_ismapped():
                    knopf.pack(side="right", padx=(6, 0))
            elif knopf.winfo_ismapped():
                knopf.pack_forget()
        if soll != platz["offen"] or (soll and key != letzt["fahne"]):
            platz["offen"] = soll
            letzt["fahne"] = key if soll else None
            setzen()
        if not faden.is_alive():
            w.destroy()
            return
        w.after(125, neu)   # 8×/s: Sekunden laufen sichtbar mit, Fahne reagiert ohne spürbare Verzögerung
    w.protocol("WM_DELETE_WINDOW", zu)
    neu()
    w.mainloop()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Prophos KI-Helfer (Version 0)")
    ap.add_argument("--backend", help="nur für die lokale Attrappe, z. B. http://127.0.0.1:8799")
    ap.add_argument("--ohne-fenster", action="store_true")
    ap.add_argument("--autostart", action="store_true", help="vom Panel gestartet (KE1) — nur solche Helfer stoppt/erneuert das Panel")
    a = ap.parse_args(argv)
    log = Log(HIER)
    cfg = cfg_lesen(HIER)
    if sys.platform != "win32":
        log("Der Helfer läuft nur unter Windows (am Mac: Selbsttest tools/selftest_ka3_pc_helfer.py).")
        return 2
    if einzeln_sicher() is None:
        log("Es läuft schon ein KI-Helfer auf diesem PC — dieser endet.")
        return 3
    if a.autostart and os.path.exists(os.path.join(HIER, STOP_DATEI)):
        log("Autostart, aber Stopp-Datei liegt — bleibt aus (Datei löschen = wieder an).")   # KE1: lokaler Stopp hält den Autostart aus
        return 5
    for f in ((STOP_DATEI,) if not a.autostart else ()) + (ENDE_DATEI,):  # alter Stopp vom letzten Mal (von Hand) / alter Panel-Wunsch
        try:
            os.remove(os.path.join(HIER, f))
        except OSError:
            pass
    try:
        pc, tok = zugang_lesen(cfg["mt5_ordner"])
    except ValueError as e:
        log(str(e))
        return 4
    io = WindowsIO(cfg["mt5_ordner"])
    netz = Netz(a.backend or cfg["backend"], tok)
    h = Helfer(io, netz, pc, cfg, log, HIER)
    h.autostart = bool(a.autostart)
    log(f"KI-Helfer {K.VERSION} startet · PC {pc} · DPI {io.dpi} · Bildschirm {io.bildschirm()} · erlaubt: {', '.join(cfg['erlaubte_aktionen'])} · Browser: {', '.join(cfg['erlaubte_browser'])}"
        + (f" ({cfg['browser_hinweis']})" if cfg.get("browser_hinweis") else ""))
    faden = threading.Thread(target=h.lauf, name="helfer", daemon=True)
    faden.start()
    if a.ohne_fenster:
        faden.join()
    else:
        statusfenster(h, faden)
        faden.join(timeout=5)
    log("KI-Helfer beendet: " + str(h.stop_grund or "Fenster geschlossen"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

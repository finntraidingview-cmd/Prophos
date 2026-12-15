#!/usr/bin/env python3
"""
Auto-Provisionierung: neues MASTER-Terminal per Knopfdruck (13.08.2026, Neubau).

Der manuelle Ablauf (Ordner klonen, einloggen, EA kompilieren, InpFileName
setzen, Config anlegen) hat beim zweiten Master ~30 Minuten gedauert und ist
fehleranfaellig — genau die Handgriffe, die hier wegfallen. Ziel-Fluss im Panel:
Name + Login + Passwort + Server eintippen, "Fertig", Karte erscheint.

ARCHITEKTUR (bewusst anders als der erste Anlauf, der in addc1e8 entfernt wurde):
  · Geklont wird das MASTER-Vorlage-Terminal. Das HEDGE-Terminal bleibt das
    eine, gemeinsame — check_fleet() in copier.py erzwingt das.
  · magic / comment_prefix / snapshot_file vergibt dieses Modul fortlaufend
    selbst — die Werte KOENNEN nicht mehr kollidieren (die Audit-Funde 1/2/21/22
    entstanden alle durch von Hand kopierte Configs).
  · Es wird die kompilierte .ex5 aus dem Vorlage-Terminal kopiert — auf dem
    neuen Terminal muss nie der MetaEditor geoeffnet werden.

PASSWORT-HALTUNG (die eine heikle Stelle, deshalb ausfuehrlich):
  Das Passwort wird NIRGENDS dauerhaft gespeichert. Es laeuft genau einen Weg:
  Formular (nur im Speicher) -> transiente Start-Datei fuer terminal64.exe
  (/config, offizieller MT5-Mechanismus) -> MT5 loggt sich ein und speichert
  die Zugangsdaten selbst verschluesselt in SEINEM Datenordner (wie beim
  manuellen Login mit 'Zugangsdaten speichern'). Die Start-Datei wird im
  finally-Block geloescht — auch im Fehlerfall. Kein Log, keine Config, kein
  Git-Objekt enthaelt das Passwort; die Job-Anzeige im Panel zeigt es nie.

Reine Logik (laeuft auch auf dem Mac, siehe selftest.py) ist von den
Windows-Aktionen getrennt.
"""

import json
import os
import re
import shutil
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# Muss zu copier.py/panel.py passen — dort entscheidet dieses Muster, ob eine
# Datei als Instanz erkannt wird.
CONFIG_RE = re.compile(r"config(?:[-_][A-Za-z0-9]{1,24})?\.json", re.I)
NAME_RE = re.compile(r"[A-Za-z0-9]{1,24}")

EA_NAME = "ProphosHedgeReader"
MAGIC_BASE = 770000
STARTUP_SYMBOL = "EURUSD"   # existiert bei allen relevanten Brokern
# GT3 (25.11.2026, Goat Funded Trader): Broker mit Symbol-Endung („NAS100.x“, also auch „EURUSD.x“) haben KEIN „EURUSD“ — das [StartUp]-Chart ging
# nicht auf, das Lese-EA nie, kein Snapshot → Provisionierung brach ab (Kill + Neustart, Finn: „loggt nach ein paar Minuten aus“), keine Config.
# Start-Symbol je Firma: das Firmen-Symbol aus firm_specs (vom Tab mitgeschickt) → Kandidaten EURUSD+Endung, dann das Firmen-Symbol selbst.
# Ohne Endung (NAS100, TECH100, MNQ, leer — alle Firmen bis heute) bleibt es bei EURUSD, bitgleich.
_SYMBOL_OK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._#+!\-]{0,31}$")
_SYMBOL_ENDUNG_RE = re.compile(r"^[A-Za-z0-9]+([._#][A-Za-z0-9._#+!\-]*)$")


def symbol_endung(symbol):
    """REIN (testbar, GT3): Endung eines Broker-Symbols ab dem ersten '.', '_' oder '#' („NAS100.x“ → „.x“), sonst ''."""
    s = str(symbol or "").strip()
    m = _SYMBOL_ENDUNG_RE.match(s) if _SYMBOL_OK_RE.match(s) else None
    return m.group(1) if m else ""


def startup_symbole(firmen_symbol):
    """REIN (testbar, GT3): Start-Symbole für das [StartUp]-Chart in Reihenfolge. Ohne Endung → [EURUSD] (wie bisher);
    mit Endung → [EURUSD<Endung>, Firmen-Symbol] (GFT: EURUSD.x, NAS100.x). Ungültiges Zeichen → wie ohne Endung."""
    s = str(firmen_symbol or "").strip()
    e = symbol_endung(s)
    if not e:
        return [STARTUP_SYMBOL]
    return list(dict.fromkeys([STARTUP_SYMBOL + e, s]))


def startup_symbol_cfg(cfg):
    """GT3: Start-Symbol einer Instanz-Config (Feld startup_symbol, von der Provisionierung geschrieben), sonst EURUSD."""
    s = str((cfg or {}).get("startup_symbol") or "").strip()
    return s if _SYMBOL_OK_RE.match(s) else STARTUP_SYMBOL
STARTUP_PERIOD = "H1"
# Kodierung der selbst geschriebenen Startdateien: SCHLICHTER ASCII-TEXT.
# Erster Live-Test 14.08.2026: mit UTF-16 (BOM) hat das Terminal die /config-ini
# ignoriert — kein Login-Versuch im Journal. Die funktionierenden Praxis-Beispiele
# schreiben plain text; MT5s eigene UTF-16-Dateien sind die, die es SELBST erzeugt.
INI_ENCODING = "ascii"
SET_ENCODING = "ascii"

ORIGIN_FILE = "origin.txt"


class ProvisionError(Exception):
    """Fehler mit Klartext fuer die Panel-Anzeige."""


# ---------------------------------------------------------------- reine Logik

def name_ok(name):
    return bool(NAME_RE.fullmatch(name or ""))


def used_values(folder):
    """Was in der Flotte (inkl. Vorlagen) schon vergeben ist. Die Vorlagen
    zaehlen bewusst mit: config.example.json traegt magic 770001, und eine
    Kollision mit einer Vorlage waere genauso toedlich wie mit einer Instanz."""
    magics, snapshots, prefixes = set(), set(), set()
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith(".json") or not fn.lower().startswith("config"):
            continue
        try:
            with open(os.path.join(folder, fn), "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(cfg.get("magic"), int):
            magics.add(cfg["magic"])
        if cfg.get("snapshot_file"):
            snapshots.add(str(cfg["snapshot_file"]).lower())
        if cfg.get("comment_prefix"):
            prefixes.add(str(cfg["comment_prefix"]))
    return magics, snapshots, prefixes


# magic_base pro PC (27.08.2026, Finns Ansage "ein Fusion-Konto fuer alle wegen
# der Marge"): teilen sich MEHRERE PCs dasselbe Hedge-Konto, MUSS jeder PC seine
# magics in einem EIGENEN Block vergeben — sonst sieht der Copier des einen PCs
# die Hedges des anderen als eigene (gleiche magic) und schliesst sie weg (der
# teuerste Audit-Fund, PC-uebergreifend). Ein PC = ein 1000er-Block:
#   770000 (Default/erster PC) · 771000 … 778000, danach 760000 … 769000,
#   seit MF1 (18.11.2026) danach 750000, 751000 … 759000
#   (779000er = Umzugs-Reservat, s. MAGIC_UMZUG in copier.py)
# Der ganze Bereich bleibt in der Magic-Familie 750000-779999 (FAMILIE_MIN/MAX
# im Copier — 11.09.2026 nach UNTEN auf 760000 erweitert, weil die 7 Bestands-
# PCs 770000-776000 belegt hatten; 18.11.2026 nochmal nach UNTEN auf 750000,
# weil 760000-778000 voll waren; Bestand und Reservat blieben so unangetastet.
# 75xxxx-Bloecke erst vergeben, wenn ALLE PCs den Copier mit FAMILIE_MIN
# 750000 laufen haben — ein alter Copier haelt sie sonst fuer fremd),
# fremde PCs loesen also weiterhin keinen Fehlalarm aus. Fehlt der Wert
# in der Config, gilt MAGIC_BASE (770000) — Bestands-PCs bleiben unveraendert.
def next_magic(magics, base=MAGIC_BASE):
    n = base + 1
    while n in magics:
        n += 1
    return n


def prefix_for(magic, taken, base=MAGIC_BASE):
    """P2, P3, P4 … ('PH' gehoert dem ersten Master des Blocks). Der Copier sucht
    den Token als Praefix '<prefix>-<identifier>'; 'P2-' faengt nicht mit 'PH-'
    an, die Praefixe sind also trennscharf. Der Praefix darf pro PC wieder bei
    PH anfangen — die magic ist der Primaerfilter, an dem der Copier fremde
    PC-Bloecke schon vorher aussortiert."""
    idx = magic - base
    cand = "PH" if idx <= 1 else f"P{idx}"
    while cand in taken:
        idx += 1
        cand = f"P{idx}"
    return cand


def alloc_identity(folder, name, magic_base=MAGIC_BASE):
    """Eindeutige Kennwerte fuer den neuen Master — vergeben, nicht getippt.
    magic_base verschiebt den Nummernblock dieses PCs (s.o.)."""
    magics, snapshots, prefixes = used_values(folder)
    magic = next_magic(magics, magic_base)
    prefix = prefix_for(magic, prefixes, magic_base)
    snapshot = f"prophos_master_{name.lower()}.csv"
    if snapshot in snapshots:
        raise ProvisionError(f"snapshot_file '{snapshot}' ist schon vergeben — Name aendern.")
    return {"magic": magic, "prefix": prefix, "snapshot": snapshot}


def build_login_ini(login, password, server):
    """Transiente Startdatei: NUR fuer den Erststart, wird danach geloescht.
    KeepPrivate=1 ist Pflicht (Recherche 13.08.2026): damit speichert MT5 die
    Zugangsdaten verschluesselt in seiner eigenen Konto-Datenbank und verbindet
    bei jedem spaeteren Normalstart automatisch — ohne die Zeile hinge das am
    UI-Haekchen, dessen Default nirgends zugesichert ist."""
    return (f"[Common]\nLogin={login}\nPassword={password}\nServer={server}\n"
            f"KeepPrivate=1\n"
            # Algo-Handel beim Start erzwingen (25.08.2026, Finns Fund: der
            # Taskkill der Heilung verliert den Knopf-Zustand manchmal — das
            # Terminal kam mit Algo AUS hoch und der Trade-Start-Check blockte).
            "[Experts]\nEnabled=1\nAllowLiveTrading=1\n")


def build_experts_ini():
    """MI1 (25.11.2026): Start-ini fuer Konten mit Sonderzeichen in den Zugangsdaten — NUR der
    Algo-Handel-Block (wie in build_login_ini), KEIN [Common]-Login: der Login laeuft danach ueber
    die MetaTrader5-Python-API (panel._mi1_api_login). Reines ASCII, keine Zugangsdaten."""
    return "[Experts]\nEnabled=1\nAllowLiveTrading=1\n"


def build_startup_ini(expert=EA_NAME, symbol=STARTUP_SYMBOL, period=STARTUP_PERIOD,
                      preset=None):
    """Zweite Startdatei: haengt das EA auf einen Chart. Enthaelt KEINE
    Zugangsdaten — MT5 verbindet sich von selbst wieder mit dem letzten Konto."""
    lines = ["[StartUp]", f"Expert={expert}", f"Symbol={symbol}", f"Period={period}"]
    if preset:
        lines.append(f"ExpertParameters={preset}")
    # Algo-Handel erzwingen — gleicher Grund wie in build_login_ini (25.08.2026)
    lines += ["[Experts]", "Enabled=1", "AllowLiveTrading=1"]
    return "\n".join(lines) + "\n"


def build_preset(snapshot_file, timer_ms=200):
    return f"InpFileName={snapshot_file}\nInpTimerMs={timer_ms}\n"


def build_master_config(base, *, name, master_login, terminal_path, ident, server=""):
    """Neue Instanz-Config aus der bestehenden config.json abgeleitet — Hedge-
    Felder bleiben identisch (check_fleet erzwingt das), Master-Felder neu.
    Kein mode-Feld mehr (25.08.2026, Modus-Ausbau): der Copier sendet immer
    echt; ein geerbtes mode aus der Basis wird bewusst NICHT uebernommen.
    master_server dient kuenftigen Provisionierungen als Quelle fuer die
    richtige Server-Liste (The5ers-Fall 14.08.2026)."""
    cfg = {k: v for k, v in base.items() if not k.startswith("_") and k != "mode"}
    cfg["master_expected_login"] = int(master_login)
    cfg["master_terminal_path"] = terminal_path
    cfg["master_server"] = server
    cfg["snapshot_file"] = ident["snapshot"]
    cfg["magic"] = ident["magic"]
    cfg["comment_prefix"] = ident["prefix"]
    cfg["_provisioned"] = f"automatisch angelegt fuer '{name}'"
    return cfg


def servers_dat_names(path):
    """Alle Servernamen-Kandidaten aus einer servers.dat: UTF-16-LE-Textläufe
    (MT5 speichert Strings so). Best effort — liefert auch anderen Text der
    Datei mit, aber fuer den Abgleich unten reicht das voellig."""
    try:
        with open(path, "rb") as f:
            blob = f.read()
    except OSError:
        return set()
    return {m.group().decode("utf-16-le")
            for m in re.finditer(rb"(?:[\x20-\x7e]\x00){4,64}", blob)}


def _server_norm(s):
    return re.sub(r"\s+", "", str(s or "")).casefold()


def resolve_server_name(path, server):
    """Exakte Schreibweise des Servernamens aus der servers.dat aufloesen.
    Anlass (14.08.2026, FundedNext): die Zugangsdaten-Mail schreibt
    'FundedNext-Server2', der echte Server heisst 'FundedNext-Server 2' —
    der ini-Login sucht dann einen Server, den es woertlich nicht gibt.
    Verglichen wird ohne Leerzeichen/Gross-Klein; zurueck kommt der Name
    EXAKT so, wie er in der Liste steht (None = nicht drin)."""
    want = _server_norm(server)
    if not want:
        return None
    for name in servers_dat_names(path):
        if _server_norm(name) == want:
            return name
    return None


def servers_dat_contains(path, server):
    """Steht der Servername in dieser servers.dat? Best-effort-Byte-Suche
    (MT5 speichert Strings als UTF-16-LE; UTF-8 als Fallback mitgeprueft).
    Damit wird beim Einlegen der Server-Liste nicht mehr GERATEN (frischer
    vs. wiederverwendeter Datenordner), sondern GEPRUEFT — Fund 15.08.2026:
    die Standard-Liste des Erststarts kennt keine Prop-Broker, und ein
    Wiederholungslauf behielt sie stur, weil sie 'vorhanden' war."""
    try:
        with open(path, "rb") as f:
            blob = f.read()
    except OSError:
        return False
    s = (server or "").strip()
    if not s:
        return False
    return s.encode("utf-16-le") in blob or s.encode("utf-8") in blob


def servers_dat_master_source(folder, server, root=None):
    """servers.dat eines BESTEHENDEN Master-Terminals mit DEMSELBEN Server.
    Diese Quelle ist Gold: das Terminal verbindet sich nachweislich mit genau
    diesem Server, seine Liste kennt ihn also sicher — egal ob wir die
    (verschluesselte) Datei lesen koennen oder nicht. Vergleich tolerant
    (ohne Leerzeichen/Gross-Klein), wegen der Tippfehler-Mails."""
    want = _server_norm(server)
    root = root or terminals_root()
    if not want:
        return None
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith(".json") or not fn.lower().startswith("config"):
            continue
        try:
            with open(os.path.join(folder, fn), "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            continue
        if _server_norm(cfg.get("master_server", "")) != want:
            continue
        tp = cfg.get("master_terminal_path")
        if not tp:
            continue
        dd = data_dir_for(os.path.dirname(tp), root)
        if dd and os.path.exists(os.path.join(dd, "config", "servers.dat")):
            return os.path.join(dd, "config", "servers.dat")
    return None


def servers_dat_source(folder, server, template_data, root=None):
    """Welche servers.dat bekommt der Klon? 1. bestehender Master mit demselben
    Server, 2. sonst die Vorlage. Rueckgabe: Pfad oder None."""
    p = servers_dat_master_source(folder, server, root)
    if p:
        return p
    p = os.path.join(template_data, "config", "servers.dat")
    return p if os.path.exists(p) else None


def server_name_variants(server):
    """Schreibweisen-Varianten fuer den Journal-Probelauf: Zugangsdaten-Mails
    schreiben Servernamen mit angehaengter Ziffer gern falsch
    ('FundedNext-Server2' vs. echt 'FundedNext-Server 2'). Da servers.dat in
    neueren MT5-Builds nicht zuverlaessig lesbar ist (verschluesselt), wird
    nicht geraten, sondern die Variante LIVE gegen das Journal probiert."""
    s = (server or "").strip()
    out = []
    m = re.match(r"^(.*[A-Za-z])[ ]?(\d+)$", s)
    if m:
        for cand in (f"{m.group(1)} {m.group(2)}", f"{m.group(1)}{m.group(2)}"):
            if cand != s and cand not in out:
                out.append(cand)
    return out


def config_login(path):
    """master_expected_login einer config-Datei, 0 wenn unlesbar/leer."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return int(json.load(f).get("master_expected_login") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def config_file_for_login(folder, login):
    """Dateiname der Instanz-Config, die diesen Master-Login schon fuehrt —
    None, wenn keine. Vorlagen (config.json/config.vorlage.json/config.example.json)
    zaehlen nicht: sie tragen keinen echten Master."""
    for fn in sorted(os.listdir(folder)):
        low = fn.lower()
        if not (low.startswith("config-") and low.endswith(".json")):
            continue
        if config_login(os.path.join(folder, fn)) == int(login):
            return fn
    return None


def plan_checks(folder, name, login, server, template_exe):
    """Alle Vorbedingungen VOR dem ersten Schreibzugriff. Liste von Problemen."""
    problems = []
    if not name_ok(name):
        problems.append("Name: 1-24 Zeichen A-Z/a-z/0-9, keine Binde-/Leerzeichen "
                        "(sonst erkennt der Copier die Config nicht).")
    try:
        if int(login) <= 0:
            problems.append("Login muss eine Kontonummer sein.")
    except (TypeError, ValueError):
        problems.append(f"Login '{login}' ist keine Zahl.")
    if not (server or "").strip():
        problems.append("Server fehlt (z.B. FusionMarkets-Demo).")
    # Doppelt-Pruefung in zwei Richtungen (19.10.2026, Marcos FTMO-Fall): der
    # Kurzname wird aus dem Prophos-Kontonamen gebaut, und „100k → Phase 1" (FTMO)
    # ergab denselben Slug wie das FundedNext-Konto „100k Phase 1" — die Meldung
    # „bereits angelegt" war falsch, das FTMO-Konto gab es im Echo gar nicht.
    # Deshalb: gleicher Name + GLEICHER Login = wirklich schon da; gleicher Name
    # + anderer Login = Name vergeben, anderen Namen waehlen; und ein Login, der
    # schon unter anderem Namen laeuft, wird ebenfalls gemeldet.
    try:
        _login_int = int(login)
    except (TypeError, ValueError):
        _login_int = 0
    if name_ok(name):
        cfg_path = os.path.join(folder, f"config-{name}.json")
        if os.path.exists(cfg_path):
            _other = config_login(cfg_path)
            if _other and _login_int and _other != _login_int:
                problems.append(f"Name '{name}' ist auf diesem PC schon vergeben "
                                f"(config-{name}.json gehoert Login {_other}) — "
                                f"anderen Namen waehlen, z.B. mit Kontonummer.")
            else:
                problems.append(f"config-{name}.json existiert schon — Account ist bereits angelegt.")
    if _login_int:
        _vorhanden = config_file_for_login(folder, _login_int)
        if _vorhanden and _vorhanden != f"config-{name}.json":
            problems.append(f"Login {login} ist auf diesem PC schon angelegt ({_vorhanden}).")
    if not template_exe or os.path.basename(template_exe).lower() != "terminal64.exe":
        problems.append("Vorlage muss eine terminal64.exe sein (master_terminal_path in config.json bzw. config.vorlage.json).")
    elif not os.path.exists(template_exe):
        problems.append(f"Vorlage nicht gefunden: {template_exe}")
    # Basis darf auch die reine Vorlage sein (config.vorlage.json, 15.08.2026 —
    # Finns Von-Null-Test: alle Accounts inkl. config.json geloescht).
    if not any(os.path.exists(os.path.join(folder, fn))
               for fn in ("config.json", "config.vorlage.json")):
        problems.append("Weder config.json noch config.vorlage.json da — daraus "
                        "werden Hedge-Felder und Vorlage-Terminal uebernommen.")
    return problems


# ------------------------------------------------------- Windows-Hilfsfunktionen

def terminals_root(appdata=None):
    appdata = appdata or os.environ.get("APPDATA")
    return os.path.join(appdata, "MetaQuotes", "Terminal") if appdata else None


def read_origin(data_dir):
    """Installationspfad, zu dem dieser Datenordner gehoert (origin.txt, UTF-16)."""
    p = os.path.join(data_dir, ORIGIN_FILE)
    for enc in ("utf-16", "utf-8"):
        try:
            with open(p, "r", encoding=enc, errors="strict") as f:
                return f.read().strip().lstrip("﻿")
        except (OSError, UnicodeError):
            continue
    return None


def map_installs(root):
    """{normalisierter Installationspfad: Datenordner} — Zuordnung ueber
    origin.txt, den Hash im Ordnernamen kann man nicht ausrechnen."""
    out = {}
    if not root or not os.path.isdir(root):
        return out
    for entry in sorted(os.listdir(root)):
        if entry.lower() == "common":
            continue
        data_dir = os.path.join(root, entry)
        if not os.path.isdir(data_dir):
            continue
        origin = read_origin(data_dir)
        if origin:
            out[os.path.normcase(os.path.normpath(origin))] = data_dir
    return out


def data_dir_for(install_dir, root=None):
    root = root or terminals_root()
    return map_installs(root).get(os.path.normcase(os.path.normpath(install_dir)))


def _read_journals(data_dir):
    """[(pfad, text)] der Terminal-Journale von gestern und heute
    (<Datenordner>\\logs\\JJJJMMTT.log, Mitternachts-Rollover abgedeckt).
    Kodierung strikt durchprobieren — errors='replace' beim ersten Versuch
    wuerde eine ANSI-Datei still zu Zeichensalat dekodieren."""
    import datetime as _dt
    logs = os.path.join(data_dir, "logs")
    out = []
    for d in (1, 0):
        day = (_dt.date.today() - _dt.timedelta(days=d)).strftime("%Y%m%d")
        p = os.path.join(logs, day + ".log")
        if not os.path.exists(p):
            continue
        # Kodierung anhand der BYTES entscheiden statt durchprobieren: liest man
        # die Datei, waehrend MT5 gerade schreibt, kann ein halbes UTF-16-Zeichen
        # am Ende haengen — striktes Dekodieren kippte dann auf cp1252 und machte
        # den Text zu NUL-durchsetztem Salat, in dem "authorized" unauffindbar
        # war (Heisenbug beim The5e-Rerun 14.08.2026). errors='replace' auf der
        # RICHTIGEN Kodierung macht aus dem halben Zeichen nur ein '?' am Ende.
        try:
            with open(p, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if raw.startswith(b"\xff\xfe") or b"\x00" in raw[:200]:
            text = raw.decode("utf-16-le", errors="replace").lstrip("﻿")
        else:
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = raw.decode("cp1252", errors="replace")
        # Sicherheitsnetz: NUL-Reste nie in die Suche lassen.
        out.append((p, text.replace("\x00", "")))
    return out


def journal_baseline(data_dir):
    """Lesezeichen VOR einer Aktion setzen: {datei: bisherige Textlaenge}.
    Alles davor ist Vergangenheit und darf die Auswertung nicht beeinflussen —
    beim The5e-Rerun (14.08.2026) fand die Pruefung sonst die alten
    authorized/failed-Zeilen der manuellen Versuche von vorhin."""
    return {p: len(t) for p, t in _read_journals(data_dir)}


def _journal_text(data_dir, baseline=None):
    baseline = baseline or {}
    return "\n".join(t[baseline.get(p, 0):] for p, t in _read_journals(data_dir))


def _journal_says(data_dir, needles, baseline=None):
    low = _journal_text(data_dir, baseline).lower()
    for n in needles:
        if n.lower() in low:
            return n
    return None


def _journal_tail(data_dir, baseline=None, n=6):
    lines = [l.strip() for l in _journal_text(data_dir, baseline).splitlines() if l.strip()]
    return " | ".join(lines[-n:]) if lines else "(Journal leer)"


def terminal_pids(install_dir):
    """PIDs laufender terminal64.exe DIESER Installation (leer = laeuft nicht).

    Drei Wege, der erste der trifft gewinnt (24.09.2026, Finn: 'bei manchen PCs
    wird immer wieder das Echo-Slave-Terminal in den Vordergrund geholt'):
    bis heute lief das NUR ueber `wmic` — und wmic gibt es auf frisch
    installierten Windows 11 (24H2+) nicht mehr. Dort lieferte die Funktion
    IMMER [] : der Copier hielt das laufende Hedge-Terminal fuer nicht
    gestartet und startete es bei jedem Prozessstart ein zweites Mal (MT5
    reisst dann das laufende Fenster nach vorn), und die Vordergrund-Rueckgabe
    in copier.py fand kein Terminal-Fenster, dem sie etwas haette zurueckgeben
    koennen. Deshalb jetzt: 1. Win32-API (Toolhelp-Snapshot + Prozess-Pfad, ohne
    Subprozess, ohne Adminrechte), 2. wmic (alte Windows), 3. PowerShell/CIM.
    None aus einem Weg heisst 'konnte nicht pruefen' — dann der naechste."""
    for weg in (_pids_per_winapi, _pids_per_wmic, _pids_per_powershell):
        pids = weg(install_dir)
        if pids is not None:
            return pids
    return []


def _exe_normiert(install_dir):
    return os.path.normcase(os.path.normpath(
        os.path.join(os.path.abspath(install_dir), "terminal64.exe")))


def _pids_per_winapi(install_dir):
    """Toolhelp-Snapshot aller Prozesse, Name terminal64.exe, dann der volle
    Pfad per QueryFullProcessImageNameW (PROCESS_QUERY_LIMITED_INFORMATION —
    reicht auch fuer Prozesse mit hoeheren Rechten). None = kein Windows oder
    API-Fehler; ein Prozess, dessen Pfad nicht lesbar ist, zaehlt nicht."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        import ctypes.wintypes as wt
        k32 = ctypes.windll.kernel32
        # Handles sind 64 Bit — ohne restype schneidet ctypes sie auf int (32 Bit) ab.
        k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
        k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD),
                        ("th32ProcessID", wt.DWORD),
                        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                        ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                        ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

        snap = k32.CreateToolhelp32Snapshot(0x2, 0)        # TH32CS_SNAPPROCESS
        if snap == ctypes.c_void_p(-1).value or not snap:
            return None
        want = _exe_normiert(install_dir)
        out = []
        try:
            pe = PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = k32.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                if pe.szExeFile.lower() == "terminal64.exe":
                    pfad = prozess_pfad(pe.th32ProcessID)
                    if pfad and os.path.normcase(os.path.normpath(pfad)) == want:
                        out.append(int(pe.th32ProcessID))
                ok = k32.Process32NextW(snap, ctypes.byref(pe))
        finally:
            k32.CloseHandle(snap)
        return out
    except Exception:
        return None


def prozess_pfad(pid):
    """Voller Exe-Pfad eines Prozesses (Windows) oder None."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        import ctypes.wintypes as wt
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = ctypes.c_void_p
        k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wt.DWORD, ctypes.c_wchar_p,
                                                   ctypes.POINTER(wt.DWORD)]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k32.OpenProcess(0x1000, False, int(pid))       # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            buf = ctypes.create_unicode_buffer(1024)
            n = wt.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                return buf.value
            return None
        finally:
            k32.CloseHandle(h)
    except Exception:
        return None


def _pids_per_wmic(install_dir):
    exe = os.path.join(install_dir, "terminal64.exe").replace("\\", "\\\\")
    try:
        r = subprocess.run(["wmic", "process", "where",
                            f"ExecutablePath='{exe}'", "get", "ProcessId"],
                           capture_output=True, text=True, errors="replace", timeout=30)
    except Exception:
        return None                                       # wmic fehlt (Win 11 24H2+) o.ae.
    if r.returncode != 0 and not (r.stdout or "").strip():
        return None
    return [int(t) for t in (r.stdout or "").split() if t.isdigit()]


def _pids_per_powershell(install_dir):
    script = ("$ErrorActionPreference='SilentlyContinue';"
              "Get-CimInstance Win32_Process -Filter \"Name='terminal64.exe'\" | "
              "ForEach-Object { \"$($_.ProcessId)|$($_.ExecutablePath)\" }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                           capture_output=True, text=True, errors="replace", timeout=40)
    except Exception:
        return None
    return pids_aus_ps_zeilen(r.stdout or "", install_dir)


def pids_aus_ps_zeilen(text, install_dir):
    """'pid|pfad'-Zeilen (PowerShell-Weg) → PIDs dieser Installation. Rein."""
    want = _exe_normiert(install_dir)
    out = []
    for zeile in text.splitlines():
        pid, _, pfad = zeile.strip().partition("|")
        pid = pid.strip()
        if pid.isdigit() and pfad and os.path.normcase(os.path.normpath(pfad.strip())) == want:
            out.append(int(pid))
    return out


def _kill_terminal_at(install_dir):
    """Beendet ein evtl. noch laufendes Terminal DIESER Installation (z.B. Rest
    eines vorherigen Fehlversuchs)."""
    for pid in terminal_pids(install_dir):
        _taskkill(pid)


def _taskkill(pid, grace_s=15):
    """Terminal beenden: erst hoeflich (WM_CLOSE), nach Ablauf hart."""
    subprocess.run(["taskkill", "/PID", str(pid)], capture_output=True)
    t0 = time.time()
    while time.time() - t0 < grace_s:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, errors="replace")
        if str(pid) not in (r.stdout or ""):
            return
        time.sleep(1)
    subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
    time.sleep(2)


def uac_haken_entfernen():
    """Entfernt den "Als Administrator ausfuehren"-Haken aller terminal64.exe.

    09.09.2026, Finns Fund am PC: startet Echo ein Terminal frisch, kam
    "relativ oft" die Benutzerkontensteuerung ("Client Terminal AVX2",
    MetaQuotes) und Finn musste von Hand auf Ja druecken. Von UNS kommt keine
    Admin-Anforderung — alle Terminal-Starts hier, in panel.py und copier.py
    sind nackte Popen. Der Prompt entsteht durch den Kompatibilitaets-Haken
    an der Exe, der als RUNASADMIN-Wert in der Registry liegt
    (AppCompatFlags\\Layers — pro Benutzer in HKCU, "fuer alle Benutzer" in
    HKLM). Selbst auf Ja druecken kann KEIN Programm: das UAC-Fenster lebt
    auf dem Secure Desktop, von dem User-Prozesse ausgesperrt sind
    (bewusstes Windows-Design, sonst wuerde sich Software selbst Rechte
    erteilen). Deshalb raeumt dieser Lauf die URSACHE weg — bei jedem Start,
    fuer ALLE Terminals auf einmal, damit Finn nicht pro Installation von
    Hand in die Exe-Eigenschaften muss. MT5 braucht keine Adminrechte (die
    Installationen liegen in benutzer-schreibbaren Ordnern wie C:\\MT5-...).
    Nebeneffekt: ein nicht mehr erhoehtes MT5 blockt auch die Tastatur des
    Puls nicht mehr (UIPI laesst Eingaben von unten nach oben nicht durch).
    Idempotent und still, solange kein Haken gesetzt ist. HKLM ist ohne
    Adminrechte nicht schreibbar — so ein Eintrag wird BENANNT statt still
    geschluckt, dann ist genau EIN Handgriff noetig statt Raetselraten.
    """
    if os.name != "nt":
        return
    import winreg
    layers = r"Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"
    admin_flags = {"RUNASADMIN", "ELEVATECREATEPROCESS"}
    for wurzel, hive in ((winreg.HKEY_CURRENT_USER, "HKCU"),
                         (winreg.HKEY_LOCAL_MACHINE, "HKLM")):
        try:
            funde = []
            try:
                with winreg.OpenKey(wurzel, layers) as k:
                    i = 0
                    while True:
                        try:
                            name, wert, typ = winreg.EnumValue(k, i)
                        except OSError:
                            break
                        i += 1
                        if typ == winreg.REG_SZ and name.lower().endswith("terminal64.exe"):
                            rest = [t for t in wert.split() if t.upper() not in admin_flags]
                            if rest != wert.split():
                                funde.append((name, rest))
            except OSError:
                continue  # Layers-Schluessel existiert nicht = nie ein Haken gesetzt
            for name, rest in funde:
                try:
                    with winreg.OpenKey(wurzel, layers, 0, winreg.KEY_SET_VALUE) as k:
                        # Bleibt nur das "~" der Kompatibilitaets-Seite uebrig,
                        # ist der ganze Eintrag gegenstandslos -> loeschen.
                        if rest and rest != ["~"]:
                            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, " ".join(rest))
                        else:
                            winreg.DeleteValue(k, name)
                    print(f"[uac] Admin-Haken entfernt: {name}", flush=True)
                except OSError:
                    print(f"[uac] Haken in {hive} braucht Adminrechte — einmal von Hand: "
                          f"Rechtsklick {name} > Eigenschaften > Kompatibilitaet > "
                          f"'Als Administrator ausfuehren' abwaehlen (Knopf 'fuer alle "
                          f"Benutzer aendern').", flush=True)
        except Exception as e:
            # Darf einen Start NIE verhindern — schlimmstenfalls bleibt der
            # Haken und Finn drueckt wie bisher selbst auf Ja.
            print(f"[uac] Pruefung uebersprungen ({type(e).__name__}: {e})", flush=True)


# ------------------------------------------------------------ MT5-Update still

# 01.10.2026, Finns Screenshot: wieder Benutzerkontensteuerung "Client
# Terminal AVX2" — diesmal NICHT das Admin-Haekchen (das raeumt
# uac_haken_entfernen weg), sondern der MT5-Updater: Programmpfad
# "<Datenordner>\liveupdate\terminal64.exe /updateadmin /path:C:\MT5-...".
# Hat MetaQuotes einen neuen Build, liegt er nach dem Download im
# liveupdate-Ordner, und beim naechsten Start will das Terminal ihn ERHOEHT
# einspielen — einmal pro Terminal und pro Build. Ordnerrechte sind es nicht:
# Finns Schreibtest am selben Tag lief durch (Authentifizierte Benutzer: M),
# MT5 fragt trotzdem. Wegklicken kann es kein Programm (Secure Desktop).
#
# Der Weg ohne Abfrage (von Finn ausdruecklich freigegeben): eine geplante
# Aufgabe "mit hoechsten Rechten", EINMAL pro PC angelegt (das ist die letzte
# Ja-Abfrage, Windows vergibt Adminrechte nur so). Danach darf der Benutzer
# sie per schtasks /run ohne Abfrage starten. Echo spielt so jeden neuen Build
# im Leerlauf selbst ein, BEVOR ein Trade das Terminal startet — beim Start
# ist dann nichts mehr zu tun.
#
# Damit die Aufgabe kein Einfallstor fuer beliebige Software wird: ihr Skript
# liegt in einem Ordner, den nur Admins aendern duerfen, und es startet NUR
# eine MetaQuotes-signierte liveupdate\terminal64.exe, NUR fuer Ordner
# X:\MT5-..., NUR wenn dort Echos Merker prophos-update.lock liegt, das
# Terminal nicht laeuft und der Build wirklich neuer ist.
MT5_UPDATE_TASK = "Prophos MT5-Update"
UPDATE_LOCK = "prophos-update.lock"
# re.I (15.12.2026): map_installs liefert normcase-Pfade „c:\mt5-…“ — ohne re.I traf update_ausstehend() nie eine Installation (Befund MU1)
_MT5_ORDNER_RE = re.compile(r'^[A-Za-z]:\\MT5-[^\\/:*?"<>|]+$', re.I)
_PAKET_RE = re.compile(r"^[a-z0-9_]+\.(\d{3,6})$", re.I)   # liveupdate\mt5clw64.6410 usw. (wie panel._PAKET_RE)

# Inhalt der Aufgabe. Jede Aenderung hier loest auf jedem PC eine neue
# Einrichtung (= eine Ja-Abfrage) aus — nur aendern, wenn es sein muss.
_MT5_UPDATE_PS = r"""# Prophos MT5-Update - angelegt von Echo (mt5-copier/provision.py).
# Laeuft erhoeht als geplante Aufgabe, spielt neue MT5-Builds ohne UAC-Abfrage ein.
$ErrorActionPreference = 'Continue'
$d = Join-Path $env:ProgramData 'Prophos\mt5-update'
$log = Join-Path $d 'mt5-update.log'
function L($t) { Add-Content -LiteralPath $log -Value ((Get-Date -Format s) + ' ' + $t) }
function V($p) { $i = (Get-Item -LiteralPath $p).VersionInfo; [version]('{0}.{1}.{2}.{3}' -f $i.FileMajorPart, $i.FileMinorPart, $i.FileBuildPart, $i.FilePrivatePart) }
$root = Join-Path $env:APPDATA 'MetaQuotes\Terminal'
foreach ($dd in Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue) {
  try {
    $o = Join-Path $dd.FullName 'origin.txt'
    if (-not (Test-Path -LiteralPath $o)) { continue }
    $inst = ((Get-Content -LiteralPath $o -Raw) -replace '^\uFEFF', '').Trim()
    if ($inst -notmatch '^[A-Za-z]:\\MT5-[^\\/:*?"<>|]+$') { continue }
    if (-not (Test-Path -LiteralPath (Join-Path $inst 'prophos-update.lock'))) { continue }
    $exe = Join-Path $inst 'terminal64.exe'
    $upd = Join-Path $dd.FullName 'liveupdate\terminal64.exe'
    if (-not (Test-Path -LiteralPath $exe) -or -not (Test-Path -LiteralPath $upd)) { continue }
    $alt = V $exe; $neu = V $upd
    # 15.12.2026: MetaQuotes legt neue Builds als Pakete liveupdate\mt5clw64.<Build> ab, der Updater ist die ALTE Exe
    $pak = 0
    foreach ($f in Get-ChildItem -LiteralPath (Join-Path $dd.FullName 'liveupdate') -File -ErrorAction SilentlyContinue) {
      if ($f.Name -match '^[a-z0-9_]+\.(\d{3,6})$') { $b = [int]$Matches[1]; if ($b -gt $pak) { $pak = $b } }
    }
    if (($neu -le $alt) -and ($pak -le $alt.Revision)) { continue }
    $sig = Get-AuthenticodeSignature -LiteralPath $upd
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'MetaQuotes') { L "ABGELEHNT $inst Signatur $($sig.Status)"; continue }
    if (Get-Process terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe }) { L "UEBERSPRUNGEN $inst laeuft"; continue }
    $t0 = Get-Date
    $p = Start-Process -FilePath $upd -ArgumentList ('/updateadmin /path:"' + $inst + '"') -PassThru
    $p | Wait-Process -Timeout 300 -ErrorAction SilentlyContinue
    # Startet der Updater danach selbst ein Terminal, liefe es ERHOEHT und
    # ausserhalb von Echo (Puls kaeme nicht an die Tastatur) - beenden, Echo
    # startet es beim naechsten Trade normal.
    Get-Process terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe -and $_.StartTime -ge $t0 } | Stop-Process -Force
    L "OK $inst $alt -> $(V $exe)"
  } catch { L "FEHLER $($dd.Name) $($_.Exception.Message)" }
}
"""


def _update_dir():
    return os.path.join(os.environ.get("ProgramData") or r"C:\ProgramData",
                        "Prophos", "mt5-update")


def ist_mt5_ordner(install_dir):
    """Nur X:\\MT5-... — dieselbe Regel wie im Aufgaben-Skript. Rein."""
    return bool(_MT5_ORDNER_RE.match(install_dir or ""))


def build_neuer(alt, neu):
    """Versions-Tupel: liegt im liveupdate-Ordner ein NEUERER Build? Rein.
    Nie zurueck auf einen aelteren Rest im liveupdate-Ordner."""
    return bool(alt and neu and tuple(neu) > tuple(alt))


def _datei_version(path):
    """(a, b, c, d) aus der Versions-Ressource einer Exe, sonst None."""
    if os.name != "nt" or not os.path.isfile(path):
        return None
    try:
        import ctypes
        from ctypes import wintypes
        ver = ctypes.windll.version
        n = ver.GetFileVersionInfoSizeW(path, None)
        if not n:
            return None
        buf = ctypes.create_string_buffer(n)
        if not ver.GetFileVersionInfoW(path, 0, n, buf):
            return None
        ptr, ln = ctypes.c_void_p(), wintypes.UINT()
        if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(ln)):
            return None

        class _Fix(ctypes.Structure):  # Anfang von VS_FIXEDFILEINFO
            _fields_ = [(k, wintypes.DWORD) for k in ("sig", "struc", "ms", "ls")]
        f = ctypes.cast(ptr, ctypes.POINTER(_Fix)).contents
        return (f.ms >> 16, f.ms & 0xFFFF, f.ls >> 16, f.ls & 0xFFFF)
    except Exception:
        return None


def update_ausstehend(installs=None):
    """[(install_dir, alt, neu)] — Terminals, fuer die MetaQuotes schon einen
    neueren Build in den liveupdate-Ordner gelegt hat."""
    if os.name != "nt":
        return []
    if installs is None:
        installs = map_installs(terminals_root())
    out = []
    for inst, data_dir in installs.items():
        if not ist_mt5_ordner(inst):
            continue
        alt = _datei_version(os.path.join(inst, "terminal64.exe"))
        neu = _datei_version(os.path.join(data_dir, "liveupdate", "terminal64.exe"))
        # 15.12.2026 (Chris pc-c19p2l: 16 Windows-Abfragen für Build 6410): der neue Build liegt als Paket mt5clw64.<Build> im
        # liveupdate-Ordner, nicht als neuere Exe — das Paket zählt als „wartet“ (Versions-Tupel = installiert mit Paket-Build)
        pak = paket_build(data_dir)
        if alt and pak and pak > alt[3] and not build_neuer(alt[:3] + (pak,), neu):
            neu = tuple(alt[:3]) + (pak,)
        if build_neuer(alt, neu):
            out.append((inst, alt, neu))
    return out


def liveupdate_parken(install_dir):
    """UP2b (15.12.2026): vor einem Terminal-Start außerhalb des Panels (Copier-Hedge): neuere Build-Pakete + Updater nach
    <Datenordner>\\liveupdate-geparkt — sonst will MT5 beim Start per UAC einspielen. Gleiche Regel wie panel.liveupdate_parken.
    → Anzahl verschobener Dateien; ohne Windows 0, wirft nie."""
    if os.name != "nt" or not ist_mt5_ordner(install_dir or ""):
        return 0
    try:
        inst = os.path.normcase(os.path.normpath(os.path.abspath(install_dir)))
        dd = map_installs(terminals_root()).get(inst)
        v = _datei_version(os.path.join(install_dir, "terminal64.exe"))
        lu = os.path.join(dd or "", "liveupdate")
        if not dd or not v or not os.path.isdir(lu) or terminal_pids(install_dir):
            return 0
        if os.path.exists(os.path.join(install_dir, UPDATE_LOCK)):
            return 0   # stilles Update läuft gerade
        namen = os.listdir(lu)
        neu = [f for f in namen if (m := _PAKET_RE.match(f)) and int(m.group(1)) > v[3]]
        if not neu:
            return 0
        ziel = os.path.join(dd, "liveupdate-geparkt")
        os.makedirs(ziel, exist_ok=True)
        n = 0
        for f in neu + [f for f in namen if f.lower() == "terminal64.exe"]:
            try:
                os.replace(os.path.join(lu, f), os.path.join(ziel, f))
                n += 1
            except OSError:
                pass
        return n
    except Exception:
        return 0


def paket_build(data_dir):
    """Höchster Build eines MetaQuotes-Pakets (mt5clw64.6410 …) im liveupdate-Ordner, sonst None. Nur listdir, wirft nie."""
    try:
        b = [int(m.group(1)) for f in os.listdir(os.path.join(data_dir or "", "liveupdate")) if (m := _PAKET_RE.match(f))]
        return max(b) if b else None
    except Exception:
        return None


def _run_still(cmd, timeout=30):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def update_aufgabe_ok():
    """Aufgabe angelegt UND ihr Skript ist der aktuelle Stand?"""
    if os.name != "nt":
        return False
    try:
        with open(os.path.join(_update_dir(), "mt5-update.ps1"), encoding="utf-8-sig") as f:
            ist = f.read().replace("\r\n", "\n")
        if ist != _MT5_UPDATE_PS:
            return False
        return _run_still(["schtasks", "/Query", "/TN", MT5_UPDATE_TASK]).returncode == 0
    except Exception:
        return False


def setup_ps():
    """Einrichtungs-Skript (laeuft EINMAL erhoeht): Ordner nur fuer Admins
    schreibbar (SIDs statt Namen — deutsches Windows heisst 'Administratoren'),
    Skript hinein, Aufgabe als dieser Benutzer mit hoechsten Rechten. Rein."""
    import base64
    b64 = base64.b64encode(_MT5_UPDATE_PS.encode("utf-8")).decode("ascii")
    return (
        "$d = Join-Path $env:ProgramData 'Prophos\\mt5-update'\n"
        "New-Item -ItemType Directory -Force -Path $d | Out-Null\n"
        "icacls $d /setowner '*S-1-5-32-544' /T /C /Q | Out-Null\n"
        "icacls $d /inheritance:r /grant:r '*S-1-5-32-544:(OI)(CI)F' "
        "'*S-1-5-18:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' /T /C /Q | Out-Null\n"
        "[IO.File]::WriteAllText((Join-Path $d 'mt5-update.ps1'), "
        f"[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64}')))\n"
        "$a = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "
        "('-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"' + "
        "(Join-Path $d 'mt5-update.ps1') + '\"')\n"
        "$p = New-ScheduledTaskPrincipal -UserId \"$env:USERDOMAIN\\$env:USERNAME\" "
        "-LogonType Interactive -RunLevel Highest\n"
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries "
        "-DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew "
        "-ExecutionTimeLimit (New-TimeSpan -Minutes 30)\n"
        f"Register-ScheduledTask -TaskName '{MT5_UPDATE_TASK}' -Action $a "
        "-Principal $p -Settings $s -Force | Out-Null\n"
    )


def update_aufgabe_einrichten(warte_s=180):
    """Legt die Aufgabe an — EINE Ja-Abfrage ("Windows PowerShell"). True,
    sobald sie steht; False bei Nein/Zeitablauf (dann bleibt alles wie bisher)."""
    if os.name != "nt":
        return False
    import base64
    import ctypes
    enc = base64.b64encode(setup_ps().encode("utf-16-le")).decode("ascii")
    rc = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", "powershell.exe",
        f"-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -EncodedCommand {enc}",
        None, 0)
    if rc <= 32:
        return False  # Nein geklickt oder Start fehlgeschlagen
    ende = time.time() + warte_s
    while time.time() < ende:
        if update_aufgabe_ok():
            return True
        time.sleep(3)
    return False


def update_abwarten(install_dir, max_s=300):
    """Vor jedem Terminal-Start: laeuft fuer DIESE Installation gerade das
    stille Update, kurz warten (sonst startet die halb ersetzte Exe). Ein
    Merker aelter als 10 min ist ein Rest (Panel-Absturz) und zaehlt nicht."""
    lock = os.path.join(install_dir, UPDATE_LOCK)
    ende = time.time() + max_s
    while time.time() < ende:
        try:
            if time.time() - os.path.getmtime(lock) > 600:
                return
        except OSError:
            return
        time.sleep(2)


def mt5_updates_einspielen(ausstehend=None, max_s=420):
    """Spielt alle ausstehenden Builds still ein (nur Terminals, die nicht
    laufen). Gibt die neuen Log-Zeilen der Aufgabe zurueck. Voraussetzung:
    update_aufgabe_ok()."""
    if ausstehend is None:
        ausstehend = update_ausstehend()
    ziel = [(i, a, n) for i, a, n in ausstehend if not terminal_pids(i)]
    if not ziel:
        return []
    log = os.path.join(_update_dir(), "mt5-update.log")
    try:
        vorher = os.path.getsize(log)
    except OSError:
        vorher = 0
    locks = []
    try:
        for inst, _, _ in ziel:
            p = os.path.join(inst, UPDATE_LOCK)
            with open(p, "w") as f:
                f.write(str(os.getpid()))
            locks.append(p)
        if _run_still(["schtasks", "/Run", "/TN", MT5_UPDATE_TASK]).returncode != 0:
            return ["schtasks /Run fehlgeschlagen"]
        ende = time.time() + max_s
        offen = list(ziel)
        while offen and time.time() < ende:
            time.sleep(5)
            offen = [(i, a, n) for i, a, n in offen
                     if build_neuer(_datei_version(os.path.join(i, "terminal64.exe")), n)]
        time.sleep(5)  # die Aufgabe schreibt ihre Log-Zeile nach dem Updater
    finally:
        for p in locks:
            try:
                os.remove(p)
            except OSError:
                pass
    try:
        with open(log, encoding="utf-8-sig", errors="replace") as f:
            f.seek(vorher)
            return [z.strip() for z in f.read().splitlines() if z.strip()]
    except OSError:
        return []


# ------------------------------------------------------------------- der Job

def run_provision(*, name, login, password, server, template_exe,
                  folder=HERE, report=lambda step, state, note=None: None,
                  owner=None, display=None, magic_base=MAGIC_BASE, startup_symbols=None):
    """Fuehrt die komplette Provisionierung aus. `report(step, state, note)`
    meldet Fortschritt ans Panel ('running' | 'done' | 'error').

    Schritte:
      pruefen -> klonen -> erststart+login -> ea -> neustart -> config
    """
    def step(key):
        report(key, "running")

    # ── 1. pruefen ──────────────────────────────────────────────────────────
    step("pruefen")
    problems = plan_checks(folder, name, login, server, template_exe)
    if os.name != "nt":
        problems.append("Provisionierung laeuft nur auf dem Windows-PC.")
    template_install = os.path.dirname(os.path.abspath(template_exe or ""))
    target_install = os.path.join(os.path.dirname(template_install), f"MT5-{name}")
    # Ein vorhandener Zielordner OHNE fertige Config ist der Rest eines
    # Fehlversuchs — wiederverwenden statt abbrechen, damit "nochmal Fertig
    # druecken" der natuerliche Retry ist (14.08.2026).
    reuse = os.path.exists(target_install)
    root = terminals_root()
    tpl_data = data_dir_for(template_install, root) if not problems else None
    ex5 = os.path.join(tpl_data, "MQL5", "Experts", EA_NAME + ".ex5") if tpl_data else None
    if not problems:
        if not tpl_data:
            problems.append(f"Kein Datenordner fuer die Vorlage {template_install} gefunden — "
                            f"das Vorlage-Terminal muss einmal gelaufen sein.")
        elif not os.path.exists(ex5):
            problems.append(f"Kompiliertes EA fehlt: {ex5} — im Vorlage-Terminal einmal "
                            f"den MetaEditor oeffnen und {EA_NAME} kompilieren.")
    if problems:
        raise ProvisionError(" · ".join(problems))
    ident = alloc_identity(folder, name, magic_base)
    report("pruefen", "done", f"magic {ident['magic']} · {ident['snapshot']}")

    # ── 2. klonen ───────────────────────────────────────────────────────────
    step("klonen")
    if not reuse:
        # .log-Dateien auslassen — die haelt das laufende Vorlage-Terminal offen.
        shutil.copytree(template_install, target_install,
                        ignore=shutil.ignore_patterns("*.log"))
        # Falls die Vorlage je im portable-Modus lief, laegen Konten/Configs IM
        # Installationsordner und der Klon wuerde sie erben — vorsorglich raus
        # (Recherche-Stolperfalle 5; bei normalen Installationen existieren die
        # Ordner dort gar nicht).
        for sub in ("Config", "logs", "Bases"):
            shutil.rmtree(os.path.join(target_install, sub), ignore_errors=True)
    target_exe = os.path.join(target_install, "terminal64.exe")
    if not os.path.exists(target_exe):
        raise ProvisionError(f"Klon unvollstaendig — {target_exe} fehlt. Ordner "
                             f"{target_install} am PC loeschen und neu versuchen.")
    report("klonen", "done", target_install + (" (wiederverwendet)" if reuse else ""))

    # ── 3. Nackter Erststart: nur den Datenordner anlegen ───────────────────
    # Ein Login ist hier noch gar nicht moeglich: der frische Klon hat eine
    # LEERE Server-Liste, und die Startdatei sucht den Servernamen nur in
    # servers.dat nach (kein Live-Broker-Scan wie im Dialog). Das war der
    # zweite Fehlversuch am 14.08.2026 — Terminal las die ini, blieb aber
    # netzwerk-still stehen.
    step("login")
    # Rest eines Fehlversuchs? Ein laufendes Terminal derselben Installation
    # wuerde jeden weiteren Start schlucken (Fenster kommt nur nach vorn).
    _kill_terminal_at(target_install)
    # Merken, ob der Datenordner schon existierte (Wiederholungslauf) — nur
    # dann darf eine unlesbar-hand-gelernte servers.dat geschont werden.
    data_existed_before = data_dir_for(target_install, root) is not None
    proc = subprocess.Popen([target_exe], cwd=target_install)
    new_data = None
    t0 = time.time()
    while time.time() - t0 < 120:
        new_data = data_dir_for(target_install, root)
        if new_data:
            break
        time.sleep(2)
    if not new_data:
        raise ProvisionError("Datenordner des neuen Terminals ist nach 120 s nicht "
                             "aufgetaucht — Terminal-Fenster am PC pruefen.")
    time.sleep(3)
    _taskkill(proc.pid)
    report("login", "done", "Datenordner angelegt")

    # ── 4. Server-Liste + EA + Preset einlegen ──────────────────────────────
    # servers.dat der Vorlage enthaelt nur die bekannten Broker-Server (keine
    # Zugangsdaten) — damit kann die Startdatei den Servernamen aufloesen.
    step("ea")
    target_servers = os.path.join(new_data, "config", "servers.dat")
    # WICHTIG (Regression-Lehre 15.08.2026): servers.dat ist in neueren
    # MT5-Builds NICHT zuverlaessig lesbar (verschluesselt) — das Kopieren darf
    # deshalb NIE davon abhaengen, ob wir den Namen darin wiederfinden. Regeln:
    # 1. Quelle von einem BESTEHENDEN Master desselben Servers → IMMER kopieren
    #    (das Terminal verbindet nachweislich; besser geht nicht — auch im
    #    Wiederholungslauf, dort ersetzt es hoechstens Gleichwertiges).
    # 2. Sonst, frischer Datenordner → Vorlagen-Liste kopieren (die Standard-
    #    Liste des Erststarts kennt keine Prop-Broker).
    # 3. Sonst (Wiederholungslauf ohne Master-Quelle) → behalten: hier kann
    #    eine hand-gelernte Liste liegen, die wir nicht lesen koennen.
    # Die Schreibweisen-Korrektur passiert NICHT hier (unlesbare Datei),
    # sondern in Schritt 5 live gegen das Journal (server_name_variants).
    src_master = servers_dat_master_source(folder, server, root)
    if src_master:
        os.makedirs(os.path.join(new_data, "config"), exist_ok=True)
        shutil.copy2(src_master, target_servers)
        servers_note = f"servers.dat von bestehendem {server}-Terminal kopiert"
    elif not data_existed_before:
        src = servers_dat_source(folder, server, tpl_data, root)
        if src:
            os.makedirs(os.path.join(new_data, "config"), exist_ok=True)
            shutil.copy2(src, target_servers)
            servers_note = "servers.dat der Vorlage kopiert"
        elif os.path.exists(target_servers):
            servers_note = (f"keine Quelle fuer {server} — Standard-Liste bleibt "
                            f"(ggf. einmalig im Terminal Broker suchen)")
        else:
            raise ProvisionError("Keine servers.dat gefunden — Vorlage-Terminal einmal "
                                 "starten und wieder schliessen.")
    elif os.path.exists(target_servers):
        servers_note = "servers.dat behalten (Wiederholungslauf — evtl. hand-gelernt)"
    else:
        src = servers_dat_source(folder, server, tpl_data, root)
        if not src:
            raise ProvisionError("Keine servers.dat gefunden — Vorlage-Terminal einmal "
                                 "starten und wieder schliessen.")
        os.makedirs(os.path.join(new_data, "config"), exist_ok=True)
        shutil.copy2(src, target_servers)
        servers_note = "servers.dat der Vorlage kopiert"
    # Bonus: ist die Liste doch lesbar, exakte Schreibweise direkt uebernehmen.
    _r = resolve_server_name(target_servers, server)
    if _r and _r != server:
        servers_note += f" · Servername korrigiert: '{server}' -> '{_r}'"
        server = _r
    experts = os.path.join(new_data, "MQL5", "Experts")
    presets = os.path.join(new_data, "MQL5", "Presets")
    os.makedirs(experts, exist_ok=True)
    os.makedirs(presets, exist_ok=True)
    shutil.copy2(ex5, os.path.join(experts, EA_NAME + ".ex5"))
    preset_name = f"prophos-{name}.set"
    with open(os.path.join(presets, preset_name), "w", encoding=SET_ENCODING) as f:
        f.write(build_preset(ident["snapshot"]))
    report("ea", "done", f"{servers_note} + {EA_NAME}.ex5 + {preset_name}")

    # ── 5. Start mit Login + EA in EINER Startdatei ─────────────────────────
    # Die kombinierte ini ([Common]-Login mit KeepPrivate=1 + [StartUp]-EA) ist
    # der EINZIGE Ort, an dem das Passwort die Software verlaesst — finally
    # garantiert die Loeschung. Danach: MT5 speichert die Zugangsdaten selbst
    # verschluesselt, der EA bleibt per Chart-Persistenz dauerhaft. Ein
    # weiterer Start mit der ini haengte das EA auf einen ZWEITEN Chart —
    # deshalb wird sie geloescht.
    step("neustart")
    start_ini = os.path.join(target_install, "prophos-start.ini")
    retry_ini = os.path.join(target_install, "prophos-retry.ini")
    # Lesezeichen im Journal + alten Snapshot entfernen: bei einem Rerun duerfen
    # weder alte authorized/failed-Zeilen noch eine liegengebliebene
    # Snapshot-Datei des vorigen Versuchs als frischer Erfolg zaehlen.
    jbase = journal_baseline(new_data)
    common = os.path.join(os.environ.get("APPDATA", ""), "MetaQuotes", "Terminal",
                          "Common", "Files")
    snap_path = os.path.join(common, ident["snapshot"])
    try:
        os.remove(snap_path)
    except OSError:
        pass

    def _wait_snapshot(seconds):
        t0 = time.time()
        while time.time() - t0 < seconds:
            if os.path.exists(snap_path):
                return True
            time.sleep(2)
        return os.path.exists(snap_path)

    def _snapshot_login_ok():
        """Staerkster Erfolgs-Beweis (15.08.2026): die Snapshot-Datei traegt die
        Kontonummer im Header — fliesst sie mit DIESEM Login, ist eingeloggt UND
        EA aktiv bewiesen. Noetig, weil der Login auch schon im Vorstart
        passieren kann (MT5 verbindet mit gespeicherten Zugangsdaten sofort);
        das Journal-Lesezeichen liegt dann DANACH und der reine Journal-Warter
        wartete auf einen Login, der laengst da war."""
        try:
            with open(snap_path, "r", encoding="utf-8", errors="ignore") as f:
                head = (f.readline() or "").strip().split(";")
            return len(head) >= 4 and head[0] == "PROPHOS1" and head[3] == str(login)
        except OSError:
            return False

    # GT3: Start-Symbole je Firma (Tab → Panel); ohne Angabe genau EURUSD wie bisher. symbol_ok = das Symbol, mit dem der Snapshot kam
    sym_liste = [s for s in (startup_symbols or []) if _SYMBOL_OK_RE.match(str(s or ""))] or [STARTUP_SYMBOL]
    symbol_ok = sym_liste[0]
    try:
        with open(start_ini, "w", encoding=INI_ENCODING) as f:
            f.write(build_login_ini(login, password, server) + "\n"
                    + build_startup_ini(symbol=sym_liste[0], preset=preset_name))
        subprocess.Popen([target_exe, f"/config:{start_ini}"], cwd=target_install)
        # Erst den Login im Journal verifizieren. Beim ERSTEN Konto eines neuen
        # Brokers kann die Startdatei den Servernamen nicht aufloesen — MT5
        # oeffnet dann den vorausgefuellten Login-Dialog (The5ers-Fall
        # 14.08.2026). Deshalb: nach 45 s den Hinweis anzeigen und geduldig
        # weiterwarten — EIN OK-Klick des Nutzers macht den Rest, und der
        # Server ist danach dauerhaft gelernt.
        verdict = None
        t0 = time.time()
        hinted = False
        variant_tried = False
        while time.time() - t0 < 240:
            if _snapshot_login_ok():
                # Snapshot mit richtigem Login fliesst = Login + EA bewiesen —
                # unabhaengig davon, wann das Journal den Login verbucht hat.
                verdict = "authorized"
                break
            verdict = _journal_says(new_data, ["authorization failed", "invalid account",
                                               "authorized"], jbase)
            if verdict:
                break
            if not hinted and time.time() - t0 > 45:
                hinted = True
                report("neustart", "running",
                       "Login-Fenster im neuen Terminal? OK klicken. Verbindet es "
                       "trotzdem nicht (ganz neuer Broker): Rechtsklick auf 'Konten' "
                       "→ 'Handelskonto eroeffnen' → Broker suchen (z.B. FundedNext) "
                       "→ dann Login. Nur beim ALLERERSTEN Konto eines Brokers noetig "
                       "— danach lernt das System den Broker dauerhaft.")
            # Namens-Varianten-Probelauf (15.08.2026, FundedNext-Fall): kommt
            # nach 60 s GAR KEINE Auth-Zeile, hat MT5 den Servernamen sehr
            # wahrscheinlich nicht aufgeloest (Tippfehler-Mail: 'X-Server2'
            # statt 'X-Server 2'). Da servers.dat nicht lesbar ist, wird die
            # Variante LIVE probiert: Terminal neu mit korrigiertem Namen.
            if (verdict is None and not variant_tried and time.time() - t0 > 60
                    and server_name_variants(server)):
                variant_tried = True  # genau EIN Versuch — sonst Flip-Flop der Schreibweisen
                cand = server_name_variants(server)[0]
                report("neustart", "running",
                       f"Servername '{server}' wird nicht aufgeloest — probiere "
                       f"Schreibweise '{cand}' …")
                _kill_terminal_at(target_install)
                server = cand
                jbase = journal_baseline(new_data)
                with open(start_ini, "w", encoding=INI_ENCODING) as f:
                    f.write(build_login_ini(login, password, server) + "\n"
                            + build_startup_ini(symbol=sym_liste[0], preset=preset_name))
                subprocess.Popen([target_exe, f"/config:{start_ini}"], cwd=target_install)
                t0 = time.time()  # Wartefenster fuer die Variante neu starten
                hinted = False
            time.sleep(3)
        if verdict != "authorized":
            raise ProvisionError(
                f"Login nicht bestaetigt ({verdict or 'kein Journal-Eintrag in 4 min'}) — "
                f"Kontonummer/Passwort/Servername pruefen. Bei einem ganz neuen Broker: "
                f"im Terminal Rechtsklick auf 'Konten' → 'Handelskonto eroeffnen' → "
                f"Broker suchen, einloggen (Passwort speichern ✓), dann hier nochmal "
                f"'Fertig' druecken — der Rest laeuft dann automatisch durch. "
                f"Journal: {_journal_tail(new_data, jbase)}")
        # … dann der Snapshot: der Beweis, dass auch das EA laeuft — der
        # staerkste Check, den es gibt: unser eigenes EA schreibt ihn.
        if not _wait_snapshot(60):
            # Live getroffen 14.08.2026 (The5ers-Lauf): das frische Terminal hat
            # sich beim Einrichten per LiveUpdate selbst neu gestartet ("full
            # recompilation has been started" im Journal) und den [StartUp]-EA
            # dabei verworfen ("loaded successfully" → "removed"). Heilung:
            # Terminal neu starten und den EA ein zweites Mal aufziehen.
            # GT3 (25.11.2026): die Retry-ini traegt den Login MIT Passwort (wie die Start-ini, wird im finally geloescht) — vorher ohne:
            # war das Passwort beim Hand-Login im Dialog nicht gespeichert, stand das Terminal nach dem Kill ausgeloggt da (GFT, Finn:
            # „loggt nach ein paar Minuten aus“). Dazu je weiterem Start-Symbol ein Anlauf (GFT: EURUSD.x, dann NAS100.x); ohne weiteres
            # Symbol genau ein zweiter Anlauf mit demselben wie bisher.
            weiter = sym_liste[1:] or [sym_liste[0]]
            geschafft = False
            for i, sym in enumerate(weiter, 1):
                report("neustart", "running", f"EA fehlt (Terminal-Update/Chart {symbol_ok} fehlt?) — Anlauf {i + 1} mit Chart {sym}")
                _kill_terminal_at(target_install)
                with open(retry_ini, "w", encoding=INI_ENCODING) as f:
                    f.write(build_login_ini(login, password, server) + "\n"
                            + build_startup_ini(symbol=sym, preset=preset_name))
                subprocess.Popen([target_exe, f"/config:{retry_ini}"], cwd=target_install)
                if _wait_snapshot(90):
                    symbol_ok, geschafft = sym, True
                    break
            if not geschafft:
                raise ProvisionError(
                    f"Login ok, aber Snapshot {ident['snapshot']} kam auch im zweiten "
                    f"Anlauf nicht — im neuen Terminal Reiter 'Experten' pruefen "
                    f"(Chart {' / '.join(dict.fromkeys(sym_liste))} in der Marktuebersicht?). "
                    f"Journal: {_journal_tail(new_data, jbase)}")
    finally:
        for p in (start_ini, retry_ini):
            try:
                os.remove(p)
            except OSError:
                pass
    report("neustart", "done", "Login bestaetigt · Snapshot fliesst · Startdateien geloescht")

    # ── 6. Config anlegen — der laufende Copier nimmt sie binnen 5 s auf ────
    step("config")
    # Basis: config.json (klassisch) ODER config.vorlage.json (reine Vorlage,
    # kein Account — Finns Von-Null-Test 15.08.2026, bei dem alle Accounts
    # inkl. config.json geloescht waren und die Provisionierung ins Leere griff).
    base = None
    for base_name in ("config.json", "config.vorlage.json"):
        try:
            with open(os.path.join(folder, base_name), "r", encoding="utf-8") as f:
                base = json.load(f)
            break
        except (OSError, ValueError):
            continue
    if not isinstance(base, dict) or not base:
        raise ProvisionError(
            "Keine Vorlage gefunden: config.json oder config.vorlage.json mit den "
            "Hedge-Feldern (hedge_terminal_path, hedge_expected_login) und "
            "master_terminal_path anlegen.")
    # Hedge-Felder aus der LEBENDEN Flotte erben, nicht aus der Vorlage
    # (26.08.2026, Finns Bug vom Vorabend: die Vorlage trug noch ein altes
    # Hedge-Konto — der frisch provisionierte Account brach die Flotten-
    # Pruefung und der Copier stand in der Neustart-Schleife). Existierende
    # Instanzen sind die aktuellere Wahrheit: check_fleet erzwingt ohnehin,
    # dass alle identisch sind. Die Vorlage bleibt nur der Von-Null-Fall.
    for _fn in sorted(os.listdir(folder)):
        if not CONFIG_RE.fullmatch(_fn):
            continue
        try:
            with open(os.path.join(folder, _fn), "r", encoding="utf-8") as f:
                _inst = json.load(f)
        except (OSError, ValueError):
            continue
        if _inst.get("hedge_expected_login"):
            base = dict(base)
            base["hedge_expected_login"] = _inst["hedge_expected_login"]
            if _inst.get("hedge_terminal_path"):
                base["hedge_terminal_path"] = _inst["hedge_terminal_path"]
            break
    cfg = build_master_config(base, name=name, master_login=login,
                              terminal_path=target_exe, ident=ident, server=server)
    # Besitzer-Stempel (15.08.2026): kommt die Provisionierung aus Prophos, traegt
    # die Config die User-ID der eingeloggten Person — das Frontend blendet fremde
    # Instanzen aus (jede Person sieht nur ihre eigenen Accounts, wie bei Duplikum).
    # Identitaetsfeld: steht bewusst NICHT in der Panel-Schreib-Whitelist.
    if owner:
        cfg["prophos_owner"] = owner
    # Anzeigename mit Leerzeichen (15.08.2026) — intern laeuft ueberall der Slug
    if display:
        cfg["display_name"] = display
    # GT3: Start-Symbol merken, mit dem das EA lief — die Heilung (panel.py) zieht das EA darauf wieder auf; EURUSD = kein Feld (bitgleich)
    if symbol_ok != STARTUP_SYMBOL:
        cfg["startup_symbol"] = symbol_ok
    cfg_path = os.path.join(folder, f"config-{name}.json")
    tmp = cfg_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, cfg_path)
    report("config", "done", os.path.basename(cfg_path))
    return {"config": os.path.basename(cfg_path), **ident}

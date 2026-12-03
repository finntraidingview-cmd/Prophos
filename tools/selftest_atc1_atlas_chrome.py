#!/usr/bin/env python3
"""Selbsttest ATC1 (03.12.2026, Finn: Chrome-Profil „Atlas“ — „hier darf er alles bedienen“).

Anlass: Atlas-Auftrag 05:33 „Braucht dich“ — „Handels-/Order-Fenster (NQ1! … - Google Chrome)“: ein TradingView-Tab vorn sperrte am Fenstertitel das
ganze normale Chrome. Soll: Atlas erkennt sein Chrome am PROFIL „Atlas“ (Local State, Relaunch-Befehl), nie am Tab-Titel; dort Oberfläche (Tab-Leiste,
Lesezeichen), Strg+T / Strg+Tab frei; Inhalt gesperrt für Handel/Chart, Prophos/lokal, chrome:// (Passwort-Manager), Erweiterungen/Wallets, Geld.
Puls-Chrome (Port 9333) bleibt ganz tabu.
Aufruf:  python3 tools/selftest_atc1_atlas_chrome.py"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "pc-helfer"))
sys.path.insert(0, os.path.join(HIER, ".."))
import helfer_kern as K  # noqa: E402
import ki_helfer as KH  # noqa: E402
import ki_kopf as KK  # noqa: E402

FEHLER = []


def check(ok, name):
    print(("✓ " if ok else "✗ ") + name)
    if not ok:
        FEHLER.append(name)


F = ("ki_browser", "browser_fremd")
PROFILE = {"Default": "Finn", "Profile 3": "Atlas", "Profile 5": "Reader"}
CFG = {"erlaubte_browser": F, "chrome_profil": "profile 3", "atlas_profil": "profile 3", "chrome_tabu": {"default", "profile 5"}, "erlaubte_domains": (),
       "erlaubte_aktionen": K.STANDARD_ERLAUBT + ("tippen", "taste")}
TV = "de.tradingview.com/chart/abc"
TV_TITEL = "NQ1! 27,238.75 ▼ −1.18% Nicht benannt - Google Chrome"


def lage(adresse=TV, titel=TV_TITEL, hz=11, inhalt=False, profil="Profile 3", popup=None, art="browser_fremd"):
    return {"frei": True, "frei_at": 100.0, "titel_vorn": titel, "prozess_vorn": "chrome.exe", "art_vorn": art,
            "titel_ziel": titel, "prozess_ziel": "chrome.exe", "art_ziel": art, "adresse_vorn": adresse, "hwnd_vorn": 11, "hwnd_ziel": hz,
            "profil_vorn": profil, "popup_besitzer": popup, "inhalt_ziel": inhalt, "fokus": "edit", "passwortfeld": False,
            "passwort_nahe": False, "inhalte_vorn": 1}   # Standard: ein sichtbarer Inhalt (keine Seitenleiste);: UIA fand kein Passwortfeld am Klickpunkt (Riegel eigens in t_passwort_riegel)


def ok_(a, l=None, cfg=CFG):
    return K.sperre_entscheid(l or lage(), a, 101.0, cfg)


KL = {"typ": "klick", "x": 5, "y": 5}


def t_profil():
    check(K.atlas_profil_finden(PROFILE, {"default"}) == "profile 3", "Profil „Atlas“ aus Local State → Verzeichnis profile 3")
    check(K.atlas_profil_finden({"Profile 3": "Atlas", "Profile 4": " atlas "}, ()) == "", "zwei Profile „Atlas“ → keins (nicht eindeutig)")
    check(K.atlas_profil_finden({"Profile 5": "Atlas"}, {"profile 5"}) == "", "Atlas-Profil, das Puls/Reader gehört (tabu) → keins")
    check(K.atlas_profil_finden({"Profile 3": "Atlas-Test"}, ()) == "" and K.atlas_profil_finden({}, ()) == "", "nur genau „Atlas“, Local State leer → keins")
    e, p, tabu, h = K.browser_freigabe_bauen(["browser_fremd"], "Default", {}, PROFILE)
    check(p == "profile 3" and "browser_fremd" in e and "Atlas" in h, "Freigabe: Profil „Atlas“ geht vor chrome_profil (Default)")
    e, p, tabu, h = K.browser_freigabe_bauen(None, "Atlas", {}, PROFILE)
    check(p == "" and "browser_fremd" not in e, "ohne Zone/erlaubte_browser bleibt das normale Chrome zu — auch mit Atlas-Profil")
    cfg = KH.browser_cfg_ergaenzen({"_erlaubte_browser_roh": ["browser_fremd"], "_chrome_profil_roh": None}, [{}],
                                   {"profile": {"info_cache": {d: {"name": n} for d, n in PROFILE.items()}}})
    check(cfg["atlas_profil"] == "profile 3" and cfg["chrome_profil"] == "profile 3", "ki_helfer.browser_cfg_ergaenzen setzt atlas_profil")
    cfg2 = KH.browser_cfg_ergaenzen({"_erlaubte_browser_roh": ["browser_fremd"], "_chrome_profil_roh": "Profile 2"}, [{}],
                                    {"profile": {"info_cache": {"Profile 2": {"name": "Arbeit"}}}})
    check(cfg2["atlas_profil"] == "" and cfg2["chrome_profil"] == "profile 2", "ohne Profil „Atlas“: alter KA5-Weg (chrome_profil + Domain-Liste), kein Atlas")
    eff = K.cfg_effektiv(dict(cfg, zonen=("browser_eigen", "browser_normal")), ["tippen"], False)
    check(eff["atlas_profil"] == "" and "browser_fremd" not in eff["erlaubte_browser"], "Backend ohne browser_normal → auch kein Atlas-Chrome")
    eff = K.cfg_effektiv(dict(cfg, zonen=("browser_eigen", "browser_normal")), ["browser_normal"], False)
    check(eff["atlas_profil"] == "profile 3", "Zone browser_normal wirksam → Atlas-Chrome bleibt")
    check(K.ist_atlas("Profile 3", CFG) and not K.ist_atlas("", CFG) and not K.ist_atlas("Profile 3", {}) and not K.ist_atlas("Default", CFG),
          "ist_atlas: nur das Atlas-Verzeichnis, leer/unlesbar nie")


def t_oberflaeche():
    check(ok_(KL)[0] is True, "Anlass: TradingView-Tab vorn, Klick auf Lesezeichen-/Tab-Leiste (kein Inhalt) im Atlas-Chrome → erlaubt")
    check(ok_({"typ": "scrollen", "x": 5, "y": 5, "menge": 1})[0] is True and ok_({"typ": "rechtsklick", "x": 5, "y": 5})[0] is True,
          "Oberfläche: Scrollen/Rechtsklick auf der Tab-Leiste erlaubt")
    r = ok_(KL, lage(inhalt=True))
    check(r[0] is False and r[1] == "domain_nicht_erlaubt" and "Chart" in r[2], "Klick IN den TradingView-Chart → gesperrt (braucht_finn, nicht warten)")
    check(ok_(KL, lage(inhalt=None))[1] == "domain_nicht_erlaubt", "Inhalt/Oberfläche unklar (None) → wie Inhalt → gesperrt")
    check(ok_({"typ": "scrollen", "x": 5, "y": 5, "menge": 1}, lage(inhalt=True))[1] == "domain_nicht_erlaubt", "Mausrad über dem Chart → gesperrt")
    for adr, was in (("localhost:5000/prophos.html", "Prophos lokal"), ("prophos.pages.dev/", "Prophos Pages"), ("127.0.0.1:8770/", "Panel"),
                     ("chrome://password-manager/passwords", "Passwort-Manager"), ("chrome-extension://nkbihfbeogaeaoehlefnkodbefgpgknn/home.html", "MetaMask"),
                     ("passwords.google.com/", "Google-Passwörter"), ("www.paypal.com/myaccount", "PayPal"), ("checkout.stripe.com/c/pay/x", "Stripe"),
                     ("app.fundednext.com/checkout", "Kasse"), ("app.fundednext.com/payouts", "Payout"), ("app.metamask.io/", "MetaMask-Seite"),
                     ("pay.google.com/", "Google Pay"), ("www.coinbase.com/", "Coinbase"), ("topstepx.com/trade", "TopstepX")):
        check(ok_(KL, lage(adresse=adr, titel="x", inhalt=True))[0] is False, f"Inhalt gesperrt: {was}")
    check(ok_(KL, lage(adresse="www.google.com/search?q=prophos", titel="prophos - Google Suche", inhalt=True))[0] is True,
          "Titel mit „Prophos“ auf einer normalen Seite sperrt im Atlas-Chrome nicht (Adresse entscheidet)")
    check(ok_(KL, lage(adresse="app.fundednext.com/dashboard", titel="FundedNext", inhalt=True))[0] is True,
          "Inhalt einer normalen Seite (ohne Domain-Liste) im Atlas-Chrome → erlaubt")
    check(ok_({"typ": "tippen", "text": "abc"}, lage(adresse="app.fundednext.com/dashboard", titel="FundedNext", inhalt=True))[0] is True
          and ok_({"typ": "tippen", "text": "abc"})[1] == "domain_nicht_erlaubt",
          "Tippen: normale Seite ja, auf dem Chart-Tab nie")
    check(ok_(KL, lage(adresse="app.fundednext.com/login", titel="Login", inhalt=True))[0] is True
          and ok_({"typ": "tippen", "text": "a"}, lage(adresse="app.fundednext.com/login", titel="Login", inhalt=True))[1] == "domain_nicht_erlaubt",
          "KL1 bleibt: Anmeldeseite nur klicken, nie tippen")


def t_fenster():
    check(ok_(KL, lage(profil="Default"))[1] == "handelsfenster", "anderes Profil (Default) mit Chart-Tab → wie bisher gesperrt")
    check(ok_(KL, lage(profil=""))[1] == "handelsfenster", "Profil unlesbar → gesperrt (fail-closed)")
    check(ok_(KL, lage(art="puls_chrome"))[1] == "handelsfenster", "Puls-Chrome (Port 9333) → ganz gesperrt")
    check(ok_(KL, lage(hz=99))[1] == "handelsfenster", "Ziel in einem anderen Chrome-Fenster → gesperrt")
    check(ok_(KL, lage(hz=99, popup=11, adresse="app.fundednext.com/dashboard", titel="x"))[1] == "handelsfenster",
          "Popup (Menü/Erweiterung/Download-Blase) außerhalb einer Anmeldeseite → gesperrt")
    check(ok_(KL, lage(hz=99, popup=11, adresse="app.fundednext.com/login", titel="Login"))[0] is True,
          "KL1-Autovorschlag-Popup auf der Anmeldeseite → erlaubt (einziger Passwort-Klick)")
    check(ok_(KL, lage(titel="MetaMask"))[1] == "domain_nicht_erlaubt" and ok_(KL, lage(titel="Phantom Wallet"))[1] == "domain_nicht_erlaubt",
          "Wallet-Fenster (Titel) → gesperrt, auch auf der Oberfläche")
    cfg_alt = dict(CFG, atlas_profil="", erlaubte_domains=("fundednext.com",))
    check(ok_(KL, cfg=cfg_alt)[1] == "handelsfenster", "ohne Atlas-Profil (alter KA5-Weg): Chart-Titel sperrt weiter das Fenster")
    check(ok_(KL, lage(adresse="app.tradeify.co/", titel="x", inhalt=True), cfg=cfg_alt)[1] != "domain_nicht_erlaubt",
          "AT3: alter KA5-Weg — Domain-Liste sperrt nicht mehr")


def t_tasten():
    for t in ("ctrl+t", "ctrl+tab", "ctrl+shift+tab", "strg+t"):
        a = {"typ": "taste", "tasten": t}
        check(K.aktion_entscheid(a, None, CFG)[0] is True and ok_(a, lage(inhalt=True))[0] is True, f"{t} im Atlas-Chrome (Chart-Tab vorn) → erlaubt")
    a = {"typ": "taste", "tasten": "ctrl+t"}
    check(K.aktion_entscheid(a, None, dict(CFG, atlas_profil=""))[1] == "taste_gesperrt", "Strg+T ohne Atlas-Profil → gesperrt wie bisher")
    check(ok_(a, lage(profil="Default"))[1] in ("taste_gesperrt", "handelsfenster"), "Strg+T in einem anderen Profil → gesperrt")
    check(ok_(a, dict(lage(), art_vorn="kein_browser", prozess_vorn="notepad.exe", titel_vorn="Unbenannt - Editor", art_ziel=None,
                       titel_ziel="", prozess_ziel=""))[1] == "taste_gesperrt", "Strg+T im Editor → gesperrt")
    cfg_l = dict(CFG, gesperrte_tasten=list(K.GESPERRTE_TASTEN_FEST) + ["ctrl+t"])
    check(K.aktion_entscheid(a, None, cfg_l)[1] == "taste_gesperrt", "lokal zusätzlich gesperrtes Strg+T bleibt gesperrt")
    for t in ("ctrl+n", "ctrl+l", "alt+d", "ctrl+shift+n", "shift+b", "alt+s"):
        check(K.aktion_entscheid({"typ": "taste", "tasten": t}, None, CFG)[1] == "taste_gesperrt", f"{t} bleibt im Atlas-Chrome gesperrt")
    check(ok_({"typ": "taste", "tasten": "enter"})[1] == "domain_nicht_erlaubt", "Enter auf dem Chart-Tab → gesperrt (geht an die Seite)")
    check(K.atlas_taste("Ctrl+Tab") and K.atlas_taste("strg+umschalt+tab") and not K.atlas_taste("ctrl+w") and not K.atlas_taste("quatsch+x"),
          "atlas_taste erkennt nur Strg+T / Strg+Tab / Strg+Umschalt+Tab")


def t_url():
    check(K.url_ziel_pruefen("https://app.fundednext.com/", "browser_fremd", (), atlas=True)[0] == "", "url_oeffnen im Atlas-Chrome: Seite ohne Domain-Liste geht")
    for u in ("https://www.paypal.com/", "https://prophos.pages.dev/", "https://passwords.google.com/", "https://checkout.example.com/x"):
        check(K.url_ziel_pruefen(u, "browser_fremd", (), atlas=True)[0] == "domain_nicht_erlaubt", f"url_oeffnen im Atlas-Chrome: {u} → nie")
    check(K.url_ziel_pruefen("https://app.fundednext.com/", "browser_fremd", (), atlas=False) == ("", ""), "AT3: ohne Atlas keine Domain-Liste mehr")
    check(K.url_befehl("chrome.exe", "https://x.com", "browser_fremd", "C:\\ki", "profile 3")[1] == "--profile-directory=profile 3",
          "url_oeffnen öffnet im Atlas-Profil (--profile-directory)")


def t_inhalt_rechnung():
    R = [(0, 120, 1000, 800)]
    check(K.punkt_im_inhalt(500, 500, R) is True and K.punkt_im_inhalt(500, 60, R) is False, "Punkt im Seiten-Inhalt / auf der Leiste")
    check(K.punkt_im_inhalt(5, 5, []) is None and K.punkt_im_inhalt(5, 5, None) is None and K.punkt_im_inhalt(5, 5, [(0, 0, 0, 0)]) is None,
          "keine Inhalts-Fenster gefunden → unklar (zählt wie Inhalt)")
    q = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    ib = q[q.index("def inhalt_bei"):]
    ib = ib[:ib.index("\n\n\ndef ")]
    check("Chrome_RenderWidgetHostHWND" in ib and "EnumChildWindows" in ib and "IsWindowVisible" in ib and "punkt_im_inhalt" in ib,
          "windows_io.inhalt_bei: sichtbare Inhalts-Fenster des Chrome-Fensters unter dem Punkt")


class _IO:
    def __init__(self, titel=TV_TITEL, profil="Profile 3", inhalt=False, adresse=TV, hz=11):
        self.titel, self.profil, self.inhalt, self.adr, self.hz = titel, profil, inhalt, adresse, hz

    def fenster_vorn(self): return self.titel, "chrome.exe", "browser_fremd"
    def fenster_bei(self, x, y): return self.titel, "chrome.exe", "browser_fremd"
    def kennung_vorn(self): return 11, self.profil
    def kennung_bei(self, x, y): return self.hz, self.profil
    def popup_besitzer_bei(self, x, y): return None
    def inhalt_bei(self, x, y): return self.inhalt
    def inhalte_vorn(self): return getattr(self, "n_inhalte", 1)
    def adresse(self, arten): return self.adr
    def browser_fenster(self): return [("puls_chrome", "chrome.exe", "x")]
    def passwortfeld(self): return False
    def fokus_art(self): return "edit"


def _helfer(io, cfg=CFG):
    h = KH.Helfer.__new__(KH.Helfer)
    h.io, h.cfg = io, dict(cfg)
    h._puls_laeuft = lambda: (False, "")
    return h


def _vor_eingabe(io, aktion, px=5, py=5, cfg=CFG):
    try:
        _helfer(io, cfg)._handels_pruefen(px, py, aktion=aktion)
        return ""
    except KH.Abbruch as e:
        return e.code


def t_helfer_vor_jeder_eingabe():
    check(_vor_eingabe(_IO(), KL) == "", "Helfer unmittelbar vor dem Klick: Chart-Tab vorn, Klick auf die Lesezeichen-Leiste → frei")
    check(_vor_eingabe(_IO(inhalt=True), KL) == "domain_nicht_erlaubt", "Helfer: Klick in den Chart → abgebrochen")
    check(_vor_eingabe(_IO(inhalt=None), KL) == "domain_nicht_erlaubt", "Helfer: Inhalt unklar → abgebrochen")
    check(_vor_eingabe(_IO(profil="Default"), KL) == "handelsfenster", "Helfer: anderes Profil mit Chart-Titel → abgebrochen")
    check(_vor_eingabe(_IO(hz=42), KL) == "handelsfenster", "Helfer: Ziel in anderem Fenster → abgebrochen")
    check(_vor_eingabe(_IO(inhalt=True), {"typ": "taste", "tasten": "ctrl+t"}, None, None) == "", "Helfer vor Strg+T (Chart-Tab vorn) → frei")
    check(_vor_eingabe(_IO(profil="Default", titel="Google - Google Chrome", adresse="www.google.com/"), {"typ": "taste", "tasten": "ctrl+t"}, None, None)
          == "taste_gesperrt", "Helfer vor Strg+T in fremdem Profil → gesperrt")
    check(_vor_eingabe(_IO(inhalt=True), {"typ": "taste", "tasten": "enter"}, None, None) == "domain_nicht_erlaubt", "Helfer vor Enter auf dem Chart → gesperrt")
    check(K.taste_sperrgrund("ctrl+t", K.gesperrte_tasten_fuer("ctrl+t", CFG)) == ""
          and K.taste_sperrgrund("ctrl+t", K.gesperrte_tasten_fuer("ctrl+t", dict(CFG, atlas_profil=""))) != "",
          "Tasten-Schleife: Strg+T nur mit Atlas-Profil aus der festen Liste")


def t_passwort_riegel():
    """Prüfer-Folgepunkt KL1 (03.12.2026): auf der Anmeldeseite kein Klick in/neben ein Passwortfeld (Auge zeigt Klartext im Foto)."""
    PW = [(100, 300, 500, 340)]
    check(K.klick_nahe_passwort(300, 320, PW) is True and K.klick_nahe_passwort(540, 320, PW) is True,
          "Klick ins Passwortfeld bzw. aufs Auge rechts daneben → nah")
    check(K.klick_nahe_passwort(300, 400, PW) is False and K.klick_nahe_passwort(300, 250, PW) is False and K.klick_nahe_passwort(620, 320, PW) is False,
          "„Weiter“ darunter, E-Mail-Feld darüber, weit rechts → nicht nah")
    check(K.klick_nahe_passwort(300, 320, None) is None and K.klick_nahe_passwort(300, 320, []) is False, "UIA nicht lesbar → None; keine Passwortfelder → frei")
    LOG = "app.fundednext.com/login"
    base = lage(adresse=LOG, titel="Login", inhalt=True)
    check(ok_(KL, dict(base, passwort_nahe=False))[0] is True, "Anmeldeseite: Klick weit weg vom Passwortfeld → erlaubt")
    check(ok_(KL, dict(base, passwort_nahe=True))[1] == "domain_nicht_erlaubt", "Anmeldeseite: Klick aufs Auge/ins Passwortfeld → gesperrt")
    check(ok_(KL, dict(base, passwort_nahe=None))[1] == "domain_nicht_erlaubt", "Anmeldeseite: UIA unlesbar → Klick gesperrt (fail-closed)")
    check(ok_({"typ": "maus_bewegen", "x": 5, "y": 5}, dict(base, passwort_nahe=None))[0] is True, "Maus bewegen bleibt (kein Klick)")
    check(ok_(KL, dict(lage(adresse="app.fundednext.com/dashboard", titel="x", inhalt=True), passwort_nahe=None))[0] is True,
          "außerhalb einer Anmeldeseite gilt der Riegel nicht")
    check(ok_(KL, dict(base, hwnd_ziel=99, popup_besitzer=11, passwort_nahe=False))[0] is True, "Autovorschlag-Popup (kein Passwortfeld darin) → erlaubt")

    class _IOpw(_IO):
        def __init__(self, rechtecke):
            super().__init__(titel="Login", adresse=LOG, inhalt=True)
            self.r = rechtecke

        def passwort_rechtecke(self, x, y):
            if self.r == "fehler":
                raise RuntimeError("UIA")
            return self.r
    check(_vor_eingabe(_IOpw([(0, 0, 10, 10)]), KL) == "domain_nicht_erlaubt", "Helfer vor dem Klick: Punkt im Passwortfeld → abgebrochen")
    check(_vor_eingabe(_IOpw([(200, 200, 300, 220)]), KL) == "", "Helfer vor dem Klick: Passwortfeld woanders → frei")
    check(_vor_eingabe(_IOpw("fehler"), KL) == "domain_nicht_erlaubt" and _vor_eingabe(_IOpw(None), KL) == "domain_nicht_erlaubt",
          "Helfer vor dem Klick: UIA-Fehler/None → abgebrochen")
    q = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    pr = q[q.index("def passwort_rechtecke"):q.index("def inhalt_bei")]
    check("30019" in pr and "FindAll(4" in pr and "CurrentIsPassword" in pr and "tagPOINT" in pr, "windows_io.passwort_rechtecke: UIA IsPassword im ganzen Fenster")


def t_gegenblick():
    """Gegenblick ATC1 (frischer Blick 03.12.2026): Lücken nach dem ersten Wurf."""
    for u in ("chrome://password-manager/passwords", "chrome-extension://nkbihfbeogaeaoehlefnkodbefgpgknn/home.html", "file:///C:/pc-helfer/ki_helfer_config.json",
              "data:text/html,x", "javascript:alert(1)", "https://www.tradingview.com/chart/", "https://www.okx.com/", "https://app.uniswap.org/"):
        check(K.url_ziel_pruefen(u, "browser_fremd", (), atlas=True)[0] == "domain_nicht_erlaubt", f"Gegenblick 1/4: url_oeffnen {u[:40]} im Atlas-Chrome → nie")
    check(K.punkt_im_inhalt(300, 500, [(0, 120, 500, 800), (500, 120, 1000, 800)]) == "mehrdeutig"
          and K.punkt_im_inhalt(300, 60, [(0, 120, 500, 800), (500, 120, 1000, 800)]) is False,
          "Gegenblick 2: geteilte Ansicht (zwei Inhalte) → Klick im Inhalt unklar; Leiste bleibt Oberfläche")
    check(ok_(KL, lage(inhalt="mehrdeutig", adresse="www.google.com/", titel="Google"))[1] == "domain_nicht_erlaubt"
          and ok_({"typ": "scrollen", "x": 5, "y": 5, "menge": 1}, lage(inhalt="mehrdeutig", adresse="www.google.com/", titel="Google"))[1] == "domain_nicht_erlaubt",
          "Gegenblick 2: geteilte Ansicht — Klick/Scrollen im Inhalt gesperrt, auch wenn der gelesene Tab harmlos ist")
    for adr in ("localhost:5000/prophos.html", "127.0.0.1:5000/", "prophos.pages.dev/"):
        check(ok_(KL, lage(adresse=adr, titel="Prophos", inhalt=False))[1] == "domain_nicht_erlaubt",
              f"Gegenblick 3: aktiver Tab {adr} — auch Tab-Leiste/Neu laden/Schließen gesperrt")
        check(ok_({"typ": "taste", "tasten": "ctrl+tab"}, lage(adresse=adr, titel="Prophos", inhalt=True))[0] is True,
              f"Gegenblick 3: von {adr} weg mit Strg+Tab geht")
    check(not KK.atlas_frei({"typ": "taste", "tasten": "ctrl+shift+t"}, {"atlas_chrome": True, "browser_erlaubt": True, "fenster_art": "browser_fremd",
                                                                          "prozess": "chrome.exe", "prozess_ziel": "chrome.exe", "ziel_art": "browser_fremd"})
          and not K.atlas_taste("ctrl+shift+t"), "Gegenblick 5: Strg+Umschalt+T (geschlossenen Tab zurück) ist keine Atlas-Taste")


def t_seitenleiste():
    """ATC1b (Finn-Foto 09:55: MetaMask-Seitenleiste mit Guthaben im Atlas-Chrome offen)."""
    FN = lage(adresse="app.fundednext.com/dashboard", titel="FundedNext", inhalt=True)
    T = {"typ": "tippen", "text": "abc"}
    check(ok_(T, FN)[0] is True, "eine Ansicht: Tippen auf FundedNext erlaubt")
    check(ok_(T, dict(FN, inhalte_vorn=2))[1] == "domain_nicht_erlaubt" and "MetaMask" in ok_(T, dict(FN, inhalte_vorn=2))[2],
          "Seitenleiste offen → Tippen gesperrt (Fokus könnte in MetaMask liegen)")
    check(ok_({"typ": "taste", "tasten": "enter"}, dict(FN, inhalte_vorn=2))[1] == "domain_nicht_erlaubt", "Seitenleiste offen → Enter gesperrt")
    check(ok_(T, dict(FN, inhalte_vorn=None))[1] == "domain_nicht_erlaubt", "Zahl der Inhalte unlesbar → Tippen gesperrt")
    check(ok_({"typ": "taste", "tasten": "ctrl+tab"}, dict(FN, inhalte_vorn=2))[0] is True, "Seitenleiste offen → Strg+Tab geht weiter")
    check(ok_(KL, dict(FN, inhalt_ziel="mehrdeutig"))[1] == "domain_nicht_erlaubt", "Seitenleiste offen → Klick in Tab oder Seitenleiste gesperrt")
    check(ok_(KL, dict(FN, inhalt_ziel=False))[0] is True, "Seitenleiste offen → Lesezeichen-/Tab-Leiste bleibt klickbar")
    io = _IO(titel="FundedNext", adresse="app.fundednext.com/dashboard", inhalt=True)
    io.n_inhalte = 2
    check(_vor_eingabe(io, T, None, None) == "domain_nicht_erlaubt", "Helfer vor jedem Zeichen: Seitenleiste offen → abgebrochen")
    io.n_inhalte = 1
    check(_vor_eingabe(io, T, None, None) == "", "Helfer vor jedem Zeichen: keine Seitenleiste → frei")
    q = open(os.path.join(HIER, "..", "pc-helfer", "windows_io.py"), encoding="utf-8").read()
    iv = q[q.index("def inhalte_vorn"):q.index("def inhalt_bei")]
    check("GetForegroundWindow" in iv and "Chrome_RenderWidgetHostHWND" in iv and "IsWindowVisible" in iv, "windows_io.inhalte_vorn zählt sichtbare Inhalte")


def t_kopf():
    NC = {"fenster": TV_TITEL, "prozess": "chrome.exe", "fenster_ziel": TV_TITEL, "prozess_ziel": "chrome.exe", "fokus": "edit", "adresse": "https://" + TV,
          "agent_fenster": False, "fenster_art": "browser_fremd", "ziel_art": "browser_fremd", "browser_erlaubt": True, "atlas_chrome": True}
    E = {"fundednext.com"}
    check(KK.pruefe_aktion(KL, NC, "Klick auf das Lesezeichen FundedNext in der Lesezeichen-Leiste", E)[0] is None,
          "Kopf: Atlas-Chrome, Chart-Tab vorn, Klick aufs Lesezeichen → geht an den Helfer")
    check(KK.pruefe_aktion({"typ": "taste", "tasten": "ctrl+t"}, NC, "Neuen Tab öffnen", E)[0] is None
          and KK.pruefe_aktion({"typ": "taste", "tasten": "ctrl+tab"}, dict(NC, fokus="adressleiste"), "Zum nächsten Tab", E)[0] is None,
          "Kopf: Strg+T / Strg+Tab im Atlas-Chrome (auch mit Fokus in der Adressleiste nach Strg+T)")
    check(KK.pruefe_aktion({"typ": "taste", "tasten": "ctrl+n"}, NC, "Neues Fenster", E)[0] is not None
          and KK.pruefe_aktion({"typ": "taste", "tasten": "ctrl+l"}, NC, "Adressleiste", E)[0] is not None,
          "Kopf: Strg+N / Strg+L bleiben gesperrt")
    check(KK.pruefe_aktion({"typ": "tippen", "text": "abc"}, NC, "Text eingeben", E)[0] == "braucht_finn", "Kopf: Tippen auf dem Chart-Tab → braucht_finn")
    check(KK.pruefe_aktion({"typ": "taste", "tasten": "enter"}, NC, "Enter", E)[0] == "braucht_finn", "Kopf: Enter auf dem Chart-Tab → braucht_finn")
    for was, l_ in (("ohne atlas_chrome", dict(NC, atlas_chrome=False)), ("atlas_chrome ohne browser_erlaubt", dict(NC, browser_erlaubt=False)),
                    ("Ziel Puls-Chrome", dict(NC, ziel_art="puls_chrome")), ("Edge", dict(NC, prozess="msedge.exe", prozess_ziel="msedge.exe"))):
        check(KK.pruefe_aktion(KL, l_, "Klick auf das Lesezeichen", E)[0] == "braucht_finn", f"Kopf: {was} → Chart-Titel sperrt weiter (braucht_finn)")
    check(KK.pruefe_aktion(KL, dict(NC, adresse="https://checkout.stripe.com/pay/x"), "Klick", E)[0] == "braucht_finn",
          "Kopf: Zahlungsseite vorn → auch im Atlas-Chrome braucht_finn")
    check(KK.pruefe_aktion(KL, NC, "Klick auf Kaufen", E)[0] == "braucht_finn", "Kopf: Kauf-Begründung → braucht_finn")
    nach = dict(NC, adresse="https://app.fundednext.com/dashboard")
    check(KK.navigation_pruefen(KL, NC, dict(NC, adresse="https://www.tradingview.com/chart/"), E) == ""
          and KK.navigation_pruefen(KL, nach, dict(NC, adresse="https://de.tradingview.com/chart/x"), E) == "",
          "Kopf: Tab-Wechsel zum Chart im Atlas-Chrome ist keine verbotene Navigation")
    check(KK.navigation_pruefen(KL, nach, dict(NC, adresse="https://checkout.stripe.com/pay/x"), E) != "", "Kopf: Lesezeichen → Kasse → zurück + braucht_finn")
    for x in ("http://localhost:5000/prophos.html", "localhost:5000/", "https://prophos.pages.dev/", "chrome://password-manager/passwords",
              "chrome://settings/passwords", "chrome://settings/", "chrome-extension://nkbihfbeogaeaoehlefnkodbefgpgknn/home.html",
              "file:///C:/pc-helfer/ki_helfer_config.json", "https://passwords.google.com/"):
        check(KK.navigation_pruefen(KL, nach, dict(NC, adresse=x), E) != "", f"Prüfer-Stopp 395c6f12: Lesezeichen → {x[:40]} → zurück + braucht_finn")
    check(KK.navigation_pruefen(KL, nach, dict(NC, adresse="chrome://newtab/"), E) == ""
          and KK.navigation_pruefen(KL, nach, dict(NC, adresse="https://app.fundednext.com/accounts"), E) == "",
          "Prüfer-Stopp 395c6f12: neuer Tab und normale Web-Seite bleiben frei")
    check(KK.navigation_pruefen(KL, dict(nach, atlas_chrome=False), dict(NC, adresse="https://de.tradingview.com/chart/x"), E) != "",
          "Kopf ohne Atlas: Navigation zum Chart wie bisher verboten")
    src = open(os.path.join(HIER, "..", "ki_speicher.py"), encoding="utf-8").read()
    app = open(os.path.join(HIER, "..", "app.py"), encoding="utf-8").read()
    check('"atlas_chrome"' in src[src.index("LAGE_FELDER"):src.index("LAGE_FELDER") + 400]
          and '"atlas_chrome": b.get("atlas_chrome") is True and b.get("browser_erlaubt") is True' in app,
          "Backend reicht atlas_chrome durch (nur echtes True und nur mit browser_erlaubt)")


if __name__ == "__main__":
    t_profil()
    t_oberflaeche()
    t_fenster()
    t_tasten()
    t_url()
    t_inhalt_rechnung()
    t_helfer_vor_jeder_eingabe()
    t_passwort_riegel()
    t_gegenblick()
    t_seitenleiste()
    t_kopf()
    print()
    print("ALLES GRÜN" if not FEHLER else f"{len(FEHLER)} ROT: " + " | ".join(FEHLER))
    sys.exit(1 if FEHLER else 0)

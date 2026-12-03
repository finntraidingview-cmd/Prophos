"""Selbsttest AT2 (03.12.2026): feste Firmen-Adressliste im KI-Kopf — Firma aus kontext ODER Auftragstext → erlaubte Domains + Start-Adresse.
Anlass: Finn-Auftrag „öffne fundednext …“ mit kontext {} → „Erlaubte Adressen: keine“ → braucht_finn."""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
os.environ.pop("ANTHROPIC_API_KEY", None)
import ki_kopf as K  # noqa: E402

fehler = 0


def check(ok, name):
    global fehler
    print(("OK   " if ok else "FEHL ") + name)
    if not ok:
        fehler += 1


FINN = ("Hi öffen fundednext die propfirm und loggo dich ein falls du nicht eingeloggt bis muss du einmalmauf die email feld drücken")
check(K.erlaubte_domains({}, FINN) == {"fundednext.com"}, "Finn-Auftrag ohne kontext → fundednext.com")
check(K.auftrag_firma({}, FINN) == "FundedNext", "Firma aus Auftragstext")
check(K.start_adressen({}, FINN) == [("FundedNext", "https://app.fundednext.com/")], "Start-Adresse FundedNext")
check(K.erlaubte_domains({"firma": "funded next"}) == {"fundednext.com"}, "kontext „funded next“ (zweiter Finn-Auftrag)")
check(K.firmen_im_text("geh in Funded Next Futures rein") == ["FundedNext Futures"], "längster Treffer zuerst")
check(K.firmen_im_text("FNF 50k und FTMO Futures") == ["FundedNext Futures", "FTMO Futures"], "FNF + FTMO Futures")
check(K.firmen_im_text("the 5%ers Konto") == ["The5%ers"] and K.firmen_im_text("The5%ers") == ["The5%ers"], "The5%ers beide Schreibweisen")
check(K.firmen_im_text("Blue Guardian, Apex, Lucid, FundingPips, Alpha Futures, Tradeify") ==
      ["Blue Guardian", "Apex Trader", "Lucid Trading", "FundingPips", "Alpha Future", "Tradeify"], "Liste mehrerer Firmen")
check(K.firmen_im_text("Alpha Capital Group") == [], "Alpha Capital ist nicht Alpha Futures")
check(K.firmen_im_text("ftmosomething apexx") == [], "kein Teilwort-Treffer")
check(K.auftrag_firma({}, "FTMO und Tradeify vergleichen") == "", "zwei Firmen → keine eindeutige Firma (Wissen)")
check(K.erlaubte_domains({}, "FTMO und Tradeify vergleichen") == {"ftmo.com", "tradeify.co"}, "zwei Firmen → beide Domains")
check(K.auftrag_firma({"firma": "Tradeify"}, "öffne FTMO") == "Tradeify", "kontext.firma hat Vorrang bei der Firma")
check(K.erlaubte_domains({"firma": "Tradeify Live"}) == {"tradeify.co"}, "„Tradeify Live“ wie früher startswith")
check(K.erlaubte_domains({"firma": "Tradeify", "erlaubte_domains": ["help.tradeify.co"]}) == {"tradeify.co", "help.tradeify.co"}, "kontext-Domains bleiben")
check(K.erlaubte_domains({"firma": "Fusion Markets"}) == set() and K.erlaubte_domains({}, "Topstep") == {"topstep.com"}, "Broker ohne Eintrag, Topstep-Portal")
check(K.erlaubte_domains({"firma": "TradeifyLive"}) == {"tradeify.co"} and K.erlaubte_domains({"firma": "FundedNextFutures2"}) == {"fundednext.com"},
      "zusammengeschrieben wie altes startswith")
check(K.auftrag_firma({}, "Prüfe den Fusion-Hedge bei Tradeify") == "Tradeify", "Fusion (Broker) zählt nicht als zweite Firma")
check(K.erlaubte_domains({}, "mach was am PC") == set() and K.start_adressen({}, None) == [], "ohne Firma → keine")
# Domains: keine Handels-/Zahl-Domain, Start-Adresse liegt in der eigenen Domain, jede Firma existiert in KI_FIRMEN
for f, (doms, start) in K.FIRMEN_ADRESSEN.items():
    check(f in K.KI_FIRMEN and K.url_erlaubt(start, doms) and not any(K._domain_in(d, K.HANDELS_DOMAINS + K.ZAHL_DOMAINS) for d in doms),
          f"Liste {f}: Start in eigener Domain, keine Handels-/Zahl-Domain")
check(not K.url_erlaubt("https://topstepx.com/", K.erlaubte_domains({}, "Topstep")), "topstepx.com bleibt draußen")
print("FEHLER:", fehler)
sys.exit(1 if fehler else 0)

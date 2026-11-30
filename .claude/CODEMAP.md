# CODEMAP — Prophos

Automatisch erzeugt von `.claude/codemap.sh`. Nicht von Hand pflegen —
nach Aenderungen neu erzeugen: `bash .claude/codemap.sh`

> Zweck: direkt in den richtigen Zeilenbereich springen, statt eine
> 20.000-Zeilen-Datei mit mehrdeutigen grep-Treffern zu durchsuchen.
> Lesen z.B. mit `sed -n '13159,13400p' prophos.html` oder Read(offset/limit).

---

## prophos.html — Grobstruktur (104613 Zeilen)

| Bereich | Zeilen | Umfang |
|---|---|---|
| CSS (Hauptblock) | 58–9533 | 9476 |
| HTML-Markup (Views + Modals) | 9534–16940 | 7407 |
| **JS-Modul** (ein `<script type="module">`) | **16941–102598** | **85658** |
| Rest (CSS-/JS-Nachtrag) | 102599–104613 | 2015 |

## prophos.html — JS-Sektionen (16941–102598)

Sortiert nach Zeilennummer. "bis" ist der Beginn der naechsten Sektion.

| Zeilen | Umfang | Sektion |
|---|---|---|
| 16985–17017 | 33 | VIEW SWITCHER |
| 17018–17074 | 57 | BOOT |
| 17075–17659 | 585 | USER HYDRATION |
| 17660–17679 | 20 | LOGIN SCREEN SWITCHING (login / signup / reset) |
| 17680–17705 | 26 | BANNERS |
| 17706–17728 | 23 | LOGIN |
| 17729–17761 | 33 | SIGNUP |
| 17762–17786 | 25 | RESET |
| 17787–17806 | 20 | LOGOUT |
| 17807–17822 | 16 | USER DROPDOWN |
| 17823–27407 | 9585 | DASHBOARD TABS |
| 27408–27461 | 54 | HEDGE COSMOS SCROLL (Overview-Hero) |
| 27462–27795 | 334 | MOBILE SIDEBAR |
| 27796–27803 | 8 | DASHBOARD MOUNT |
| 27804–28072 | 269 | TOPSTEP MIRROR — TSX CONNECTION |
| 28073–28378 | 306 | DUPLIKUM CONNECTION |
| 28379–28643 | 265 | LOT RECHNER ⇢ DUPLIKIUM PUSH |
| 28644–29127 | 484 | TRADE-PLAN MODAL ⇢ DUPLIKIUM PUSH |
| 29128–29550 | 423 | DUPLIKUM LINKING (lokal) |
| 29551–32009 | 2459 | ENDE MT5-COPIER LINKING |
| 32010–34450 | 2441 | ENDE MT5-ROUTE |
| 34451–39943 | 5493 | ENDE ORBIT V2 |
| 39944–42807 | 2864 | ENDE FUSION-GEGENHEDGE |
| 42808–46763 | 3956 | ENDE MARKT LIVE |
| 46764–46894 | 131 | ENDE WINNING DAYS LIVE TRADES |
| 46895–47344 | 450 | ENDE DUP-ROUTE LIVE-LOTS |
| 47345–49434 | 2090 | DUPLIKUM AUTO-REFRESH |
| 49435–49524 | 90 | TRADE-COMPLETE: Status-Optionen |
| 49525–50027 | 503 | NACHFOLGER-WIZARD |
| 50028–50043 | 16 | ARCHIV-FILTER |
| 50044–54591 | 4548 | ACCOUNTS — SUPABASE CRUD |
| 54592–55905 | 1314 | BULK ADD ACCOUNTS |
| 55906–55909 | 4 | END BULK ADD |
| 55910–56727 | 818 | TOPSTEP MIRROR — PAIR MAPPING |
| 56728–56787 | 60 | OVERVIEW & SIDEBAR HELPERS |
| 56788–57695 | 908 | ACCOUNTS — SUB-TABS, TSX-LISTE, VERLINKEN, SYNC |
| 57696–57843 | 148 | LOT RECHNER |
| 57844–87248 | 29405 | TRADE PLANS |
| 87249–88726 | 1478 | FINANZEN |
| 88727–101993 | 13267 | INITIAL LOAD: Accounts aus Supabase nach Login |
| 101994–102156 | 163 | HANDELS-WÜRFEL |
| 102157–102249 | 93 | RANGE-WÜRFEL |
| 102250–102598 | 349 | SUPPORT-CHAT „LOTSE“ |

### Benannte Bloecke (Kopfzeilen `/* ══ TITEL … ══ */` und `/* TITEL (Datum …`)

Seit 10/2026 beginnen neue Bereiche mit einer Kopfzeile in Grossbuchstaben (Box-Zeichen ══ oder Titel + Klammer),
z.B. START-FEHLER & NEU EINPLANEN, TRADE-PLANER-SEITE, MANUELLE ARBEIT. "bis" = naechster benannter Block oder ENDE-Marke.

| Zeilen | Block |
|---|---|
| 16969–17146 | TRADEIFY CFD |
| 17147–17235 | ZWEITER TAB BEIM ID-WECHSEL |
| 17236–17241 | SPEICHER VOLL |
| 17242–17302 | PUFFER SIND CACHE |
| 17303–17354 | PUFFER BLEIBEN DRAUSSEN |
| 17355–17364 | EINMAL AUFRÄUMEN |
| 17365–17369 | KEIN PUFFER WÄHREND DES WECHSELS |
| 17370–17433 | MESSUNG ID-WECHSEL |
| 17434–17447 | NUR LOKAL ABMELDEN |
| 17448–17578 | ARCHIV DER ZIEL-ID VOR DEM NEULADEN |
| 17579–17853 | ID-UMSCHALTER NACH UNTERNEHMEN |
| 17854–17965 | PLANER-MODUS |
| 17966–29272 | SEITENLEISTE AUSGEBLENDET |
| 29273–29594 | LINKS NICHT NUR BEIM BOOT |
| 29595–29746 | PC-RUHIG |
| 29747–29793 | GEISTER-PLÄNE |
| 29794–29808 | BERUHIGEN |
| 29809–29992 | EH3-1 HEDGE-BUCHUNG ABWARTEN |
| 29993–30257 | UNTERBROCHENEN ECHO-V2-START ÜBERNEHMEN |
| 30258–30267 | V2-WEGE |
| 30268–30323 | PULS FÜR TOPSTEP |
| 30324–30347 | NOVA OHNE SL/TP |
| 30348–30432 | FEHLERFOTO ANSEHEN |
| 30433–30450 | MODELL-NAMEN |
| 30451–30568 | WEG-SYMBOLE |
| 30569–30592 | PC-NAMEN |
| 30593–30997 | PC-KENNUNG VOM PANEL |
| 30998–31018 | FIRMEN-SCHLÜSSEL FÜR DEN RICHTUNGSSCHUTZ |
| 31019–31809 | FLOTTEN-ZEILEN SCHLANK |
| 31810–32122 | ECHO V2 |
| 32123–32128 | LIVE-ADD-ON |
| 32129–32255 | LETZTE BALANCE JE KONTO FÜR PULS |
| 32256–32329 | RÜCK-LOGIN INS BIG-TRADE-KONTO |
| 32330–32336 | MERKER ÜBERLEBT DAS NEULADEN |
| 32337–32460 | PRIO-WECHSEL AUFS HANDY |
| 32461–32500 | HEIMWEG DIREKT NACH DEM ORDER-BEWEIS |
| 32501–32574 | HEIMWEG AN RAILWAY |
| 32575–32597 | HEIM-WACHE |
| 32598–32612 | WACHE-GRUND IM HEIMWEG-ALARM |
| 32613–32622 | ERST LESEN, DANN HEIM |
| 32623–32740 | KEIN ALARM-SPAM |
| 32741–32855 | TV-KONTEN LESEN |
| 32856–32913 | PA1 „GEKAUFT" |
| 32914–32945 | USERSCRIPT-UPDATE: TV-TAB NEU LADEN |
| 32946–32976 | ZWEI SCRIPTS, EIN WEG |
| 32977–33169 | TAMPERMONKEY EINMAL JE PC |
| 33170–33270 | TOPSTEPX-HAND-POSITIONEN FÜR DEN RICHTUNGSSCHUTZ |
| 33271–33320 | GEKÜRZTE KENNUNG ORDNET KEINE BALANCE ZU |
| 33321–33326 | MT5-BALANCE DAUERHAFT AM KONTO |
| 33327–33430 | SERVERNAME WIE BEWIESEN |
| 33431–33504 | MT5-BALANCE JETZT LESEN |
| 33505–33539 | BALANCE NACH JEDEM ECHO-TRADE |
| 33540–33622 | CLAIM NUR FRISCH |
| 33623–33628 | BALANCE JETZT LESEN |
| 33629–33799 | WARTESCHLANGE FÜR BALANCE-LESUNGEN |
| 33800–33871 | TOPSTEP V2 START-BASELINE AUS DER ORDER-ANTWORT |
| 33872–34191 | ORBIT V2 START-BASELINE AUS DER ORDER-ANTWORT |
| 34192–34298 | BALANCE-SPRUNG |
| 34299–34517 | P&L NACH DEM TRADE — DREI QUELLEN |
| 34518–34615 | P/L-EINGABE |
| 34616–34642 | KEINE MESS-BASELINE |
| 34643–34667 | MASTER-ENDE-STEMPEL |
| 34668–34746 | EXIT-FILL-STEMPEL |
| 34747–34808 | KEIN SPÄTER HEDGE VON SELBST |
| 34809–34854 | LIQUIDATIONS-LEVEL STATT MASTER-SL |
| 34855–35020 | LOTS-DECKEL |
| 35021–35038 | DAILY LOSS AM FUSION-HEDGE |
| 35039–35160 | DL2-SCHALTER |
| 35161–35542 | TX4 TOPSTEP-TAGESLIMIT |
| 35543–35559 | HAND SCHNELLER |
| 35560–35600 | GRUND ECHT |
| 35601–35677 | FUSION-P&L ÜBER ALLE VERSUCHE |
| 35678–35707 | PUFFER OHNE ECHTEN FILL |
| 35708–35734 | TICKET-WEG NUR MIT BEWEIS |
| 35735–35745 | RING ALS BEWEIS NUR MIT DEAL |
| 35746–35865 | P&L-NACHFRAGE NUR MIT BELEG |
| 35866–35925 | NACHZÜGLER NACH READER-ENDE |
| 35926–36127 | HEDGE VON HAND ZU, MASTER LAUT PROPHOS OFFEN |
| 36128–36166 | EINSTIEG AUS DEM PULS-FILL NACHTRAGEN |
| 36167–36237 | FRÜHER FUSION-HEDGE |
| 36238–36253 | PULS-ENDLESUNG |
| 36254–36268 | LOGIN-BREMSE |
| 36269–36335 | SPÄT-LESUNG |
| 36336–36351 | KONTO WEG |
| 36352–36598 | KONTO NICHT ERREICHBAR |
| 36599–36604 | SCHRITT DER TOPSTEP-KETTE |
| 36605–36685 | TRADES PRO TAG |
| 36686–36739 | FOLGETRADE |
| 36740–37144 | KONTO-BEFUND PERSISTIEREN |
| 37145–37276 | NOVA-ENDLESUNG AUS DEM TOPSTEPX-AUGE |
| 37277–37282 | DEMO-ENDE |
| 37283–37432 | HANDSTART-EINSTIEG |
| 37433–37616 | ERLEDIGT SCHNELLER |
| 37617–37821 | AUSSCHLAG-SCHUTZ |
| 37822–37861 | FEED-PUFFER FÜR DEN KLICKZEITPUNKT |
| 37862–37916 | TERMINAL-LEVEL AM ECHTEN TRADINGVIEW-FILL |
| 37917–38052 | HEDGE-REGELN VOR DEM RECHNEN |
| 38053–38062 | READER-STAND FÜR DEN HEDGE-WÄCHTER |
| 38063–38094 | GEKÜRZTE UND ANGEKLEBTE KONTOTEXTE IM READER |
| 38095–38126 | NUR TRADINGVIEW-AKTIONEN ENTWERTEN DEN BELEG |
| 38127–38186 | PLAN-POSITION ALS HEIM-BEWEIS |
| 38187–38290 | GEKÜRZTE KENNUNG FÜRS READER-ENDE |
| 38291–38309 | UMSCHALTER-BALANCE FÜRS KURZ-ENDE |
| 38310–38487 | BALANCE NUR NOCH NACHKONTROLLE |
| 38488–38494 | SCHNELL-WÄCHTER |
| 38495–38521 | SICHT ÜBER NEULADEN |
| 38522–38531 | WARUM SCHLIESST DER READER NICHT |
| 38532–38562 | HEDGE-SCHNELLER |
| 38563–38630 | SCHALTER |
| 38631–38814 | SCHLUSS EINFACH |
| 38815–38826 | TOPSTEPX-SCHNELL-WÄCHTER |
| 38827–38849 | SCHLIESSEN SO SCHNELL WIE DAS STARTEN |
| 38850–38858 | TOPSTEPX AUSGELOGGT |
| 38859–38985 | AUGE BLIND |
| 38986–39071 | USERSCRIPT NICHT IM PULS-CHROME-MODUS |
| 39072–39122 | NV3 SOFORT-SCHLUSS ÜBER DAS AUGE |
| 39123–39225 | NV3 PLAN-ENDE NACH DEM PANEL-SCHLUSS |
| 39226–39285 | MASTER LAUT READER |
| 39286–39315 | END-BALANCE AUS DEM USERSCRIPT |
| 39316–39395 | LIQ AUS DEM RADAR FÜR BIG TRADES OHNE MASTER-SL |
| 39396–39767 | RÜCKKEHR-WACHE |
| 39768–40457 | MASTER-WEG-SCHUTZ SICHTBAR |
| 40458–40485 | EINSTIEGS-MARKER JE LAUFENDEM WINNING DAY |
| 40486–40634 | POSITIONS-ZONEN WIE IN TRADINGVIEW |
| 40635–40720 | BETRETEN |
| 40721–40736 | KANÄLE NUR, WO SIE GEBRAUCHT WERDEN |
| 40737–40805 | PC-TAB BRAUCHT DEN LIVE-KURS |
| 40806–40933 | EINE NACHRICHT JE UPSERT |
| 40934–40994 | FEED-DIAGNOSE |
| 40995–40999 | PLAN HEUTE NACHT |
| 41000–41079 | SICHT WIE IM FARMER |
| 41080–41141 | WÜRFEL VOM MAC NACHZIEHEN |
| 41142–41249 | HEDGE-SICHT JE ZEILE |
| 41250–41332 | INLINE-BEARBEITUNG |
| 41333–41355 | PLAN NEU ANLEGEN |
| 41356–41378 | BALANCE JE KONTO |
| 41379–41500 | ZEITSTRAHL |
| 41501–41720 | GEPLANTE WINNING DAYS ALS PLANER-ZEILEN |
| 41721–41727 | ZUM ABHAKEN |
| 41728–42046 | ENDLESUNG SICHTBAR |
| 42047–42183 | MARKT-WOCHENENDE |
| 42184–42186 | ECHTER TP AUS TV |
| 42187–42828 | ECHTER ENTRY AUS TV |
| 42829–42967 | ECHO IM RADAR |
| 42968–43012 | PC-TAB-LEBENSZEICHEN JE ID |
| 43013–43252 | PC-TABS IM ADMIN |
| 43253–43275 | ABHAKEN OHNE ZURÜCKSPRINGEN |
| 43276–43420 | ABHAK-RÜCKMELDUNG |
| 43421–43458 | LIVE-P&L DES MASTER-KONTOS |
| 43459–43560 | SPANNE |
| 43561–43639 | HANDARBEIT |
| 43640–43678 | LETZTER GUTER BESTANDEN-STAND |
| 43679–43906 | ZIEL-TAG FÜR EIGENE KONTEN NACHZIEHEN |
| 43907–43958 | LÄUFT LIVE |
| 43959–43964 | WARTET |
| 43965–44040 | TOPSTEP-TAG |
| 44041–44052 | LESUNG VERLOREN |
| 44053–44080 | ZU LAUT KURS-FEED |
| 44081–44122 | HERKUNFT IM RADAR |
| 44123–44216 | KONTO-PAAR |
| 44217–44221 | BLOW ERKENNEN |
| 44222–44241 | TOPSTEP-BLOW OHNE ENDLESUNG |
| 44242–44290 | GEBLOWT AM TAGESENDE DER TAGESTEILUNG |
| 44291–44452 | APEX-EVAL-SOFTBREACH |
| 44453–44631 | WAHRSCHEINLICH BESTANDEN · NICHT MEHR IM DROPDOWN |
| 44632–44651 | BESTANDEN-FLAG |
| 44652–44691 | FUNDED CFD AM ZIEL |
| 44692–44794 | NOTIZ JE KONTO IN REVIEW |
| 44795–44805 | REST ZURÜCK IM PLANER |
| 44806–44850 | BESTANDEN-DATUM |
| 44851–44872 | HEUTE GETRADET |
| 44873–44914 | ZEITSTRAHL STATT NUR KONTO-ZAHL |
| 44915–44944 | ANSEHEN |
| 44945–44982 | JETZT SCHLIESSEN |
| 44983–45065 | MANUELLE ARBEIT |
| 45066–45071 | EIN KLICK BEIM ABHAKEN |
| 45072–45083 | ECHTE LESUNG AM TP SCHLÄGT DIE DEMO |
| 45084–45208 | RN1 NIE GESTARTET NICHT IM RADAR |
| 45209–45275 | VORMERKEN STATT POPUP |
| 45276–45283 | EIN KONTO NUR EINMAL IM RADAR |
| 45284–45340 | VORIGEN TRADE ABHAKEN, SOBALD DER REST-TRADE DA IST |
| 45341–45448 | RB3 SAMMEL-ABHAKEN JE GRUPPE |
| 45449–45640 | POLAR IM RADAR |
| 45641–46676 | SCHLIESSWEG — Rechnung je gehedgtem Trade |
| 46677–48088 | RADAR-STATISTIK |
| 48089–49160 | SUPABASE-DIÄT |
| 49161–49338 | ARCHIV NACH ID-WECHSEL |
| 49339–49354 | ENTARCHIVIEREN ÜBERALL |
| 49355–49390 | ARCHIVIEREN MIT CLOUD-ABGLEICH |
| 49391–49547 | OFFENE TABS |
| 49548–49588 | ADD-ONS IM NAMEN |
| 49589–49593 | MAX DRAWDOWN OHNE WERT AM VORGÄNGER |
| 49594–50222 | IMMER MIT MAX DD |
| 50223–50265 | STRIKING FÜR APEX |
| 50266–50432 | RTP TOPSTEP |
| 50433–50470 | KONTO-ZIELE |
| 50471–50479 | WP1 PAYOUT-URTEIL BEIM ABHAKEN |
| 50480–50559 | WP4 PAYOUT-CHECKLISTE |
| 50560–50782 | AB1 ZIEL-STAND |
| 50783–50794 | ABHAK-STRAHL |
| 50795–50813 | NUR FUNDED-PLANER |
| 50814–50864 | AP8 SOFORT ZU |
| 50865–50892 | ZAHLEN ZÄHLEN MIT |
| 50893–51105 | BALANCE DIESES TRADES |
| 51106–51569 | WP2 KONFETTI BEI WAITING FOR PAYOUT |
| 51570–51732 | „Was noch geparkt werden soll" — die eigene Sicht auf den Kaufplan |
| 51733–51745 | AUTO-PLANER-CHIP |
| 51746–51782 | GRUND KURZ |
| 51783–51890 | ADD-ONS |
| 51891–51913 | KONTO DEAKTIVIERT |
| 51914–51927 | RECOVERER-CHIP |
| 51928–51952 | RECOVERER AM PLAN |
| 51953–51982 | ZUFALLS-SL AM PLAN |
| 51983–52208 | SL1-NACHZUG |
| 52209–52220 | GEWINNTAGE VON HAND |
| 52221–52374 | ST2 STRIKING-GEWINNTAGE IN DER PAYOUT-ZEILE |
| 52375–52578 | LOGIN-ORT VOR DEM SIGNAL |
| 52579–53263 | KONTOWERT-SPALTE |
| 53264–53984 | MAX DRAWDOWN VORSCHLAGEN |
| 53985–54101 | ZD1 ZUSATZ ALS AUSWAHL |
| 54102–54357 | LABEL-ZEILEN |
| 54358–57010 | ECHO NACH DER BULK-ANLAGE |
| 57011–57121 | NEWS-REGEL FUNDED CFD |
| 57122–57878 | NEWS-FENSTER: FOMC JEDER STUFE |
| 57879–58631 | LÖSCHEN ÜBERLEBT DAS NEULADEN |
| 58632–58702 | SCHRITT STATT ART |
| 58703–58737 | TROTZDEM STARTEN |
| 58738–58911 | KONTO-SPERRE VOR JEDEM START |
| 58912–59193 | KARTE EINZEILIG |
| 59194–59251 | GEPLANTE TRADES FÜR POLAR |
| 59252 | ENDE GEPLANTE TRADES FÜR POLAR |
| 59833–59836 | OFFEN WIE DAS RADAR |
| 59837–61470 | PULS-ZEILE JE TRADE |
| 61471–61482 | ECHO V2 — Trade-Start ohne Hedge |
| 61483–61504 | FINAL-URTEIL ECHO V2 |
| 61505–61536 | FZ1/FZ2 ZIEL-TRADE DES FUNDED-CFD-PLANERS |
| 61537–61841 | CFD-CHALLENGE NIE ALS ECHO V2 |
| 61842–61848 | ECHO-FENSTER VOR DER ORDER |
| 61849–61916 | ECHO-TEMPO ALS EINSTELLUNG |
| 61917–61959 | FENSTER ZURÜCKNEHMEN |
| 61960–63111 | SCHARF-BEWEIS IM BOT |
| 63112–63767 | RISIKO MASTER BEI WINNING DAY |
| 63768–64322 | NUR LAUFENDE ZÄHLEN |
| 64323–64592 | REMOTE-TRADE-SIGNALE |
| 64593–64660 | KONTO WEG BEIM START |
| 64661–64837 | URTEIL AUS DEM LETZTEN TRADE |
| 64838–64888 | TESTKONTEN OHNE GEBLOWT-AUGE |
| 64889–65839 | FIRMEN-ABSTAND VOR JEDEM START |
| 65840–65867 | ECHO-V2-CHECKS NACHEINANDER |
| 65868–65887 | AUTO-START-WARTESCHLANGE |
| 65888–66601 | TROTZDEM STARTEN IM AUTO-START-FENSTER |
| 66602–66778 | V2 SCHLIESSEN |
| 66779–67081 | PULS-ERGEBNISSE ÜBERNEHMEN |
| 67082 | ENDE V2 SCHLIESSEN |
| 67197–67758 | CLAIMS DIESES TABS MERKEN |
| 67759–67768 | LEERLAUF-TAKT DES EMPFÄNGERS |
| 67769–67868 | SUPABASE-DIÄT |
| 67869 | ENDE REMOTE-TRADE-SIGNALE |
| 67871–68107 | BENACHRICHTIGUNGEN AUFS HANDY |
| 68108–68143 | ALARME FÜR DIE MASTER-IDS |
| 68144 | ENDE BENACHRICHTIGUNGEN AUFS HANDY |
| 68146–68462 | AUTO-CLOSE VOR MARKET CLOSE |
| 68463–68735 | ZUFALLS-SCHLUSS |
| 68736–69141 | ABGLEICH MASTER ↔ HEDGE |
| 69142–69315 | GEPLANTE STARTZEIT |
| 69316–69338 | APEX-WD BESTÄTIGEN |
| 69339–69377 | HAND- UND FERN-START |
| 69378–69385 | NÄCHSTER PULS-EINSATZ |
| 69386–69574 | PULS LÄUFT GERADE |
| 69575–69679 | COUNTDOWN |
| 69680–69687 | SLAVE-VORPRÜFUNG VOR DEM WD-START |
| 69688–69710 | FUSION-MARGE |
| 69711–69782 | AUSGLEICH DURCH DIE GEGENRICHTUNG |
| 69783–69920 | VORPRÜFLISTE |
| 69921–69938 | RICHTUNG AM START |
| 69939–69951 | FUNDED-CFD-ECHO DREHT WIE EIN WD |
| 69952–70019 | START-SPERRE SICHTBAR |
| 70020–70131 | INDEX-PAUSE AM START |
| 70132–70206 | EIN FINALER TRADEIFY JE ID |
| 70207–70241 | ZWEI WAAGEN AM START |
| 70242–70403 | WAAGE-DECKEL BEI HAND-STARTS |
| 70404–70484 | START-FEHLER & NEU EINPLANEN |
| 70485–70784 | NUR UNGELÖSTE FEHLSTARTS ZEIGEN |
| 70785–70809 | NACHKONTROLLE STILLER CLAIM |
| 70810–70897 | STILLER CLAIM AUF ALLEN PULS-WEGEN |
| 70898–70936 | ENDLESUNG UNKLARER ECHO-PLÄNE ÜBER DIE DEALS |
| 70937–70985 | VERGLEICHS-BALANCE |
| 70986–71160 | UNKLAR-START AM SCHWESTERKONTO SCHNELL KLÄREN |
| 71161–71349 | NIE GELAUFEN AUF ORBIT/TOPSTEP |
| 71350–71479 | F-A KONTO-VORFLUG |
| 71480–71504 | PULS-SPUR AM PLAN |
| 71505 | ENDE START-FEHLER |
| 71507–71586 | STARTZEIT-WARTESCHLANGE |
| 71587–71628 | POLAR MANUELL |
| 71629–71696 | CLAIM MIT ART |
| 71697–71814 | WARTE-GRUND JE PLAN |
| 71815–71829 | ECHO-VORLAUF |
| 71830–72144 | VORWÄRMEN |
| 72145 | ENDE GEPLANTE STARTZEIT |
| 72147–72154 | AUTO-PLANER |
| 72155–72764 | LADEFEHLER SICHTBAR |
| 72765–72776 | EIN SCHALTER |
| 72777–72785 | HT ECHO-HEDGE B2 |
| 72786–72795 | APEX-CHALLENGE-WD-HEDGE |
| 72796–72994 | FINALER TRADEIFY MIT GEGENHEDGE |
| 72995 | ENDE AUTO-PLANER |
| 72997–73038 | TRADE-PLANER-SEITE |
| 73039–73196 | VERLAUF IN € |
| 73197–73210 | CHALLENGE-PLANER SCHLANK |
| 73211–73257 | NEUE HEDGE-TRADES BESTÄTIGEN |
| 73258–73276 | ECHO-HEDGE-VORSCHAU |
| 73277–73618 | ZU BESTÄTIGEN, ZWEI PAARE |
| 73619–73688 | HEUTE JE KLASSE UND FIRMA |
| 73689–73707 | ZWEI WAAGEN |
| 73708–73717 | ZEITSTRAHL V2 |
| 73718–73845 | PILLEN STATT KÜRZEL |
| 73846–73920 | NETTO-CHART |
| 73921–73982 | RISIKO NACH PUNKTEN |
| 73983–74046 | CHART-UMSCHALTER |
| 74047–74206 | KASTEN AM TRADE |
| 74207–74249 | TW2 HAND ÜBERSTIMMT DEN PAUSE-TAG |
| 74250–74268 | HEUTE JE ID |
| 74269–74310 | BRAUCHT DICH |
| 74311–74487 | WAS TUN |
| 74488–74515 | ZIEL ERREICHT RAUS |
| 74516–74965 | LOTS-DECKEL |
| 74966–75103 | BRAUCHT DICH NEU |
| 75104–75199 | RECHTE FÜR FREMDE VORSCHLÄGE |
| 75200–75289 | HYPO-P&L |
| 75290–75396 | HEUTE BEENDET |
| 75397–75457 | HYPO-P&L-CHART |
| 75458–75526 | BEENDET · BILANZ DES RECHNERS |
| 75527–75768 | FIRMEN-FILTER |
| 75769–75898 | MINI-POPUP TP · SL · GRÖSSE |
| 75899–75975 | STARTZEIT ÄNDERN |
| 75976–75990 | HYPO-BILANZ |
| 75991–76007 | KERZEN FÜR DEN HYPO-P&L-VERLAUF |
| 76008–76404 | BOOT-CACHE DER PLANER-SEITE |
| 76405 | ENDE TRADE-PLANER-SEITE |
| 76413 | ENDE AUTO-CLOSE |
| 77224–77387 | ADMIN → TRADE PLANEN FÜR EINE ANDERE ID |
| 77388–77534 | EIGENE AUSWAHLLISTE |
| 77535–77647 | BEARBEITEN |
| 77648–77749 | POLAR STARTEN |
| 77750–77904 | LIVE-ABLAUF |
| 77905–77928 | PRÜF-TABELLE |
| 77929–77933 | CROSSCHECK |
| 77934–78184 | WENIGER TEXT |
| 78185–78295 | POLAR-VORRANG |
| 78296–78300 | POLAR-BANNER |
| 78301–78512 | START VERSCHOBEN |
| 78513–79639 | WINNING-DAY-FUSION-HEDGE IN DEN GESAMTKOSTEN |
| 79640–79678 | CHALLENGES MIT HEDGE |
| 79679–79797 | FUTURES VORPLANEN |
| 79798–79859 | TRADEIFY LIVE |
| 79860–79954 | REST VON HAND MIT HEDGE |
| 79955–79986 | TOPSTEP EXPRESS |
| 79987–80032 | KONTOGRÖSSE FÜR DIE ANZEIGE |
| 80033–80106 | RECOVERER |
| 80107–80478 | RC5 RECOVERY-TP VOR DEM START |
| 80479 | ENDE FUTURES VORPLANEN |
| 80481–80582 | WINNING-DAY-FARMER |
| 80583–80592 | ZEITFENSTER STATT TAKT |
| 80593–80638 | TAGESLAUF |
| 80639–80688 | RICHTUNG ÜBERNEHMEN |
| 80689–80742 | BÜNDEL JE ID GEWÜRFELT |
| 80743–80750 | RICHTUNG JE KONTO |
| 80751–80805 | REIN RECHNEND |
| 80806–80890 | BLÖCKE PER DRAG & DROP |
| 80891–80949 | WÜRFEL JE KONTO |
| 80950–80957 | RISIKO-RECHNUNG WIE DAS FORMULAR |
| 80958–80996 | PUNKTWERT AUS DEM PLAN-SYMBOL |
| 80997–81140 | RECOVERER-ALTPLAN |
| 81141–81148 | SCHREIB-WÄCHTER FÜR OFFENE TABELLEN |
| 81149–81166 | VERWALTER BEARBEITET SEINE GRUPPE |
| 81167–81187 | ANZEIGE NUR DIE GEWÄHLTE ADMIN-SICHT |
| 81188–81200 | HEUTE SCHON GETRADET |
| 81201–81336 | PAYOUT OFFEN AUCH VON HAND |
| 81337–81360 | WD AUTOMATISCH DRIN |
| 81361–81424 | UNTERNEHMEN HABEN NICHTS GEGENEINANDER |
| 81425–81967 | STARTZEIT NIE ZURÜCKZIEHEN |
| 81968–82102 | FRISCH AUS DEM KONTO |
| 82103–82148 | PAYOUT-REGELN JE FIRMA |
| 82149–82419 | RECOVERER IN DER APEX-FIRMA |
| 82420–82524 | ZUFALLS-SL JE WD-TRADE |
| 82525–82611 | ZUFALLS-SL IM RÜCKFALL DES PC-TABS |
| 82612–82717 | ZIEL ERREICHT SICHTBAR |
| 82718–82807 | ID OHNE NEU-WÜRFELN EINPLANEN |
| 82808–82911 | WARTESCHLANGE |
| 82912–82963 | RICHTUNG PER KLICK |
| 82964–83036 | WD-ÜBERSICHT |
| 83037–83370 | WD-ZEILE VON HAND |
| 83371–83676 | ÜBERBLICK |
| 83677–83760 | WINNING DAYS IM GUESTLY-GERÜST |
| 83761–84451 | HEUTE NICHT DRIN |
| 84452–84651 | PLANER-RECHTE |
| 84652–84716 | RISIKO MASTER FÜR ALLE WD-KONTEN |
| 84717 | ENDE WINNING-DAY-FARMER |
| 84719–84837 | WD-ANBAU |
| 84838 | ENDE WD-ANBAU |
| 84846–85240 | ERSTER PAYOUT-TERMIN BEIM ANLEGEN |
| 85241–85285 | PAYOUT AB |
| 85286–86780 | HEUTE TRADEN |
| 86781–88165 | BALANCE-VORTRAG |
| 88166–88753 | KONTO-AUSWAHL NACH PROP-FIRMA |
| 88754–88808 | PLAN-PUFFER GEDECKELT |
| 88809–88817 | MAIL-REITER |
| 88818–89176 | MÜLL-FILTER |
| 89177 | ENDE MAIL-REITER |
| 89179–89196 | ADMIN → MAIL |
| 89197–89500 | KONTEN AUS MAIL |
| 89501–89519 | SCHABLONE IM MODAL |
| 89520–89562 | MEHRERE SCHABLONEN |
| 89563–89725 | NEUE KONTEN AUS TRADINGVIEW · NOCH ZU BESTÄTIGEN |
| 89726–89758 | EIN KLICK |
| 89759–90085 | RÜCKGÄNGIG NACH EIN-KLICK |
| 90086–90264 | BOOT LÄDT NICHT DOPPELT |
| 90265–90401 | ALLE SYNC-SCHLÜSSEL IN EINER ABFRAGE |
| 90402–93405 | ARCHIV NUR ALS ÄNDERUNG HOCHLADEN |
| 93406–94682 | GEKÜRZTE KENNUNG ÜBER DIE ERWARTETE BALANCE BESTÄTIGT |
| 94683–94724 | BRÜCKEN-SCHUTZ |
| 94725–94745 | READER-DIREKTFEED |
| 94746–95584 | CODE-SCHLÜSSEL FÜRS PANEL |
| 95585–95592 | ADMIN „TRADE-PLANER" |
| 95593–95602 | NOTES-GEDÄCHTNIS |
| 95603–95615 | ADMIN-SICHT ERZWINGEN |
| 95616–95699 | PLANER-SCHNELL |
| 95700–95736 | BESTÄTIGEN OHNE WARTEN |
| 95737–95820 | RICHTUNG PER KLICK |
| 95821–95837 | ID-SICHT |
| 95838–95848 | KONTOART CFD · FUTURES |
| 95849–95938 | FUNDED FUTURES · FUNDED CFD |
| 95939–95943 | ZU BESTÄTIGEN IM FIRMEN-BLOCK-DESIGN |
| 95944–95998 | DREI GRUPPEN |
| 95999–96206 | WD-KARTEN |
| 96207–96318 | ID-DETAIL |
| 96319–96390 | GRUPPEN-PLANER |
| 96391–96412 | GUESTLY-DESIGN CHALLENGE-PLANER |
| 96413–96626 | HEUTE NICHT DRIN IN JEDEM PLANER |
| 96627–96681 | PLANER · ALLE FIRMEN |
| 96682–96801 | P&L VON HEUTE |
| 96802–96844 | CHALLENGE-VERLAUF |
| 96845–96919 | NUR EINE LINIE |
| 96920–96991 | FINAL-ANZEIGE |
| 96992–97010 | FUNDED CFD |
| 97011–97016 | FUNDED CFD ENTWURF |
| 97017–97606 | FUNDED-CFD-REGELN |
| 97607–97628 | WAITING FOR PAYOUT |
| 97629–97681 | PAYOUTS AUF DEM WEG |
| 97682–97798 | NEU AUF WAITING FOR PAYOUT |
| 97799–98075 | NEWS-KACHEL |
| 98076–98101 | KONTRAKTE-ZEILEN FREI |
| 98102–98105 | WENIG TEXT |
| 98106–98760 | WIE DIE WD-EINSTELLUNGEN |
| 98761–98772 | BOT-SCHALTER IM ADMIN-REITER |
| 98773–98793 | LIVE-P&L IM ADMIN-REITER |
| 98794–98808 | SICHT-WÄCHTER |
| 98809–98827 | FUNDED-PLANER IM SELBEN REITER |
| 98828–99093 | FUNDED CFD ALS DRITTE QUELLE |
| 99094–99137 | EINSTELLUNGEN CHALLENGE-PLANER |
| 99138–99153 | ORBIT PRIO 2 |
| 99154–99384 | REGEL JE UNTERNEHMEN |
| 99385–99842 | TRADES PRO TAG |
| 99843 | ENDE ADMIN „TRADE-PLANER" |
| 100100–100250 | FIRMEN-ADD-ONS AM TACHO |
| 100251–102598 | MP2 TOTAL |

### Untersektionen in den grossen Bloecken

Die Sektion "INITIAL LOAD" ist ein Sammelblock — hier stecken mehrere eigenstaendige Bereiche:

| ab Zeile | Block |
|---|---|
| 47539 | LIVE TRADES — Aggregator für TopstepX + MetaApi + Duplikium |
| 48048 | AUTO TRADE TRACKER — simpel via getSlaveOrders |
| 48616 | MULTI-PROFIL-WÄCHTER — Trade-Ende auch für die NICHT aktiven Profile |
| 49040 | DASHBOARD — TODO-LISTE + RECENT TRADES |
| 49145 | ACCOUNT-ARCHIV & NACHFOLGER-CHAIN |
| 90184 | SUPABASE-SYNC für localStorage-Daten |
| 90517 | LOT-KALIBRIERUNG — Vergleichs-Trades zur Referenz-Firma |
| 91000 | FX-Kurs USD/EUR |
| 91191 | JOURNAL — Tägliche Trading-Notizen |
| 91485 | AI ADVISOR v2 — Chat-basierter Advisor mit Knowledge-Editor |
| 91849 | AI ADVISOR v5 — Conversations + Persistent Memory |
| 92111 | AI ADVISOR — TABS & FIRM RULES MANAGEMENT |

## prophos.html — Views und Modals (9534–16940)

Jede `section.view` ist ein Tab im Dashboard. `modal-bg` sind die Overlays.

| Zeile | Element |
|---|---|
| 10077 | view: **overview** |
| 10190 | view: **accounts** |
| 10566 | modal: linkTopstepModal |
| 10607 | view: **topstep** |
| 10704 | view: **calc** |
| 10832 | view: **trades** |
| 11021 | modal: tpVorplanModal |
| 11116 | modal: tplBestModal |
| 11132 | modal: apKontoModal |
| 11143 | modal: handModal |
| 11152 | modal: apProbeModal |
| 11174 | modal: tpOrderModal |
| 11256 | modal: tradePlanModal |
| 11662 | modal: polarModal |
| 11756 | modal: polarCheckModal |
| 11790 | modal: tradeCompleteModal |
| 11927 | modal: successorModal |
| 12079 | modal: blownSummaryModal |
| 12116 | modal: tpPreflightModal |
| 12148 | modal: vcModal |
| 12184 | view: **risk** |
| 12202 | view: **advisor** |
| 12315 | modal: advisor-firm-modal |
| 12378 | modal: advisor-kb-modal |
| 12392 | modal: advisor-memory-modal |
| 12406 | modal: advisor-extract-modal |
| 12420 | view: **payouts** |
| 12672 | modal: finModal |
| 12774 | modal: admReceiveModal |
| 12807 | modal: admAnfrageModal |
| 12837 | modal: finReceiveModal |
| 12868 | modal: finSettleModal |
| 12916 | view: **analytics** |
| 12934 | view: **journal** |
| 13022 | view: **account-detail** |
| 13072 | view: **livetrades** |
| 13105 | modal: linkDupModal |
| 13146 | modal: linkMt5Modal |
| 13187 | view: **managed** |
| 13278 | modal: mgSettleModal |
| 13325 | view: **notes** |
| 13345 | view: **mail** |
| 13378 | view: **news** |
| 13418 | view: **propbaum** |
| 13449 | view: **tplaner** |
| 13471 | view: **vorrat** |
| 13491 | view: **wdlive** |
| 13524 | view: **firmen** |
| 13570 | view: **markt** |
| 13640 | view: **mt5copier** |
| 13719 | view: **echoplus** |
| 13762 | modal: mtcAddModal |
| 13816 | view: **kasse** |
| 15883 | modal: walKommModal |
| 15929 | view: **settings** |
| 16096 | modal: customFirmModal |
| 16246 | modal: mwdErledigtModal |
| 16331 | modal: addAccountModal |
| 16719 | modal: recovererModal |
| 16737 | modal: credModal |
| 16754 | modal: bulkAddModal |

## app.py — Routen (58782 Zeilen)

| Zeile | Route |
|---|---|
| 48 | `"/version", methods=["GET"]` |
| 123 | `"/news/calendar", methods=["GET", "OPTIONS"]` |
| 232 | `"/markt/futures", methods=["GET", "OPTIONS"]` |
| 409 | `"/"` |
| 453 | `"/mt5-copier/VERSION", methods=["GET"]` |
| 495 | `"/api/<path:path>", methods=["GET","POST","OPTIONS"]` |
| 509 | `"/ma/<path:path>", methods=["GET","POST","OPTIONS"]` |
| 551 | `"/copier/<path:path>", methods=["GET","POST","OPTIONS"]` |
| 655 | `"/local/restart-stack", methods=["POST", "OPTIONS"]` |
| 721 | `"/duplikum/connect", methods=["POST","OPTIONS"]` |
| 859 | `"/duplikum/session", methods=["GET", "OPTIONS"]` |
| 900 | `"/duplikum/<path:path>", methods=["GET","POST","OPTIONS"]` |
| 1057 | `"/duplikum/refresh", methods=["POST","OPTIONS"]` |
| 1095 | `"/duplikum/disconnect", methods=["POST","OPTIONS"]` |
| 1311 | `"/mirror/start", methods=["POST","OPTIONS"]` |
| 1319 | `"/mirror/stop", methods=["POST","OPTIONS"]` |
| 1334 | `"/mirror/status", methods=["GET"]` |
| 1433 | `"/mirror/diagnose", methods=["POST", "OPTIONS", "GET"]` |
| 2757 | `"/debug/account", methods=["POST","OPTIONS"]` |
| 3742 | `"/admin/id-gruppe", methods=["POST", "OPTIONS"]` |
| 5568 | `"/alarm/heimweg", methods=["POST", "OPTIONS"]` |
| 5624 | `"/alarm/userscript-update", methods=["POST", "OPTIONS"]` |
| 5760 | `"/alarm/userscript-frei", methods=["GET", "OPTIONS"]` |
| 5823 | `"/pc/update-spur", methods=["POST"]` |
| 5853 | `"/pc/tab-heil-spur", methods=["POST"]` |
| 5944 | `"/pc/uac-spur", methods=["POST"]` |
| 5991 | `"/alarm/backup-check", methods=["POST"]` |
| 6014 | `"/alarm/stand", methods=["GET", "POST", "OPTIONS"]` |
| 6039 | `"/push/vapid-public", methods=["GET", "OPTIONS"]` |
| 6053 | `"/push/subscribe", methods=["POST", "OPTIONS"]` |
| 6085 | `"/push/unsubscribe", methods=["POST", "OPTIONS"]` |
| 6109 | `"/push/geraete", methods=["GET", "OPTIONS"]` |
| 6127 | `"/push/send", methods=["POST", "OPTIONS"]` |
| 6158 | `"/konto-weg/melden", methods=["POST", "OPTIONS"]` |
| 6213 | `"/sw.js", methods=["GET"]` |
| 9543 | `"/admin/overview", methods=["GET", "OPTIONS"]` |
| 9852 | `"/admin/kapitel", methods=["GET", "OPTIONS"]` |
| 10039 | `"/admin/prop-baum", methods=["GET", "POST", "OPTIONS"]` |
| 10179 | `"/admin/auftrag", methods=["GET", "OPTIONS"]` |
| 10454 | `"/admin/vorrat", methods=["GET", "POST", "OPTIONS"]` |
| 10597 | `"/admin/muster-portfolio", methods=["GET", "OPTIONS"]` |
| 12977 | `"/admin/vorrat/lauf", methods=["GET", "OPTIONS"]` |
| 13006 | `"/admin/vorrat/ki", methods=["POST", "OPTIONS"]` |
| 13385 | `"/admin/rechnung-daten", methods=["GET", "OPTIONS"]` |
| 13405 | `"/admin/rechnung", methods=["POST", "OPTIONS"]` |
| 13466 | `"/admin/rechnungen", methods=["GET", "OPTIONS"]` |
| 13482 | `"/admin/rechnung-pdf", methods=["GET", "OPTIONS"]` |
| 13612 | `"/admin/acc-plan", methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"]` |
| 15257 | `"/admin/wd-heute", methods=["GET", "OPTIONS"]` |
| 16738 | `"/admin/live-trades", methods=["GET", "OPTIONS"]` |
| 18039 | `"/alarm/wd-regeln", methods=["POST", "OPTIONS"]` |
| 18068 | `"/alarm/recoverer", methods=["POST", "OPTIONS"]` |
| 18108 | `"/wd-zyklus", methods=["GET", "OPTIONS"]` |
| 18325 | `"/admin/pc-stand", methods=["GET", "OPTIONS"]` |
| 18397 | `"/pc-namen", methods=["GET", "OPTIONS"]` |
| 18629 | `"/admin/handarbeit", methods=["GET", "OPTIONS"]` |
| 19057 | `"/wd-sicht", methods=["GET", "OPTIONS"]` |
| 19071 | `"/admin/wd-plaene", methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"]` |
| 20163 | `"/admin/payout-calc", methods=["PATCH", "OPTIONS"]` |
| 20274 | `"/admin/payout-erhalten", methods=["PATCH", "OPTIONS"]` |
| 20411 | `"/admin/payout-approved", methods=["PATCH", "OPTIONS"]` |
| 20507 | `"/admin/payout-notiz", methods=["PATCH", "OPTIONS"]` |
| 20568 | `"/admin/kasse-notiz", methods=["PATCH", "OPTIONS"]` |
| 20662 | `"/admin/payout-anfragen", methods=["POST", "OPTIONS"]` |
| 20775 | `"/watcher/status", methods=["GET", "OPTIONS"]` |
| 20809 | `"/health", methods=["GET", "OPTIONS"]` |
| 21155 | `"/admin/kompass", methods=["GET", "OPTIONS"]` |
| 21970 | `"/reader-wacht/status", methods=["GET", "OPTIONS"]` |
| 22057 | `"/puls-diagnose/<pc_id>", methods=["POST", "OPTIONS"]` |
| 22159 | `"/puls-fehlerbild/<pc_id>", methods=["POST"]` |
| 22196 | `"/puls-fehlerbild-status/<pc_id>", methods=["POST"]` |
| 22214 | `"/admin/puls-fehlerbild", methods=["GET", "OPTIONS"]` |
| 22240 | `"/puls-fehlerbild-datei", methods=["GET"]` |
| 22311 | `"/reader-diagnose/<kennung>", methods=["POST", "OPTIONS"]` |
| 22445 | `"/reader-feed-token", methods=["POST", "OPTIONS"]` |
| 22548 | `"/code/backend-wahl", methods=["GET"]` |
| 22561 | `"/code/stand", methods=["GET"]` |
| 23286 | `"/admin/puls-heim", methods=["GET", "OPTIONS"]` |
| 23308 | `"/admin/zweit-frei", methods=["GET", "OPTIONS"]` |
| 23409 | `"/richtung/frei", methods=["POST"]` |
| 23539 | `"/mail/eingang", methods=["POST"]` |
| 23955 | `"/admin/payout-mail-dryrun", methods=["GET", "OPTIONS"]` |
| 24098 | `"/admin/mail", methods=["GET", "PATCH", "OPTIONS"]` |
| 24239 | `"/ht/payouts.csv", methods=["GET"]` |
| 24402 | `"/admin/konto-anlegen", methods=["POST", "OPTIONS"]` |
| 24652 | `"/admin/plan-konto", methods=["GET", "OPTIONS"]` |
| 24666 | `"/admin/plan-anlegen", methods=["POST", "OPTIONS"]` |
| 24748 | `"/admin/konto-mails", methods=["GET", "OPTIONS"]` |
| 24917 | `"/konto-mails/mein", methods=["GET", "OPTIONS"]` |
| 24941 | `"/konto-verwerfen", methods=["POST", "OPTIONS"]` |
| 25003 | `"/konto-rueckgaengig", methods=["POST", "OPTIONS"]` |
| 25043 | `"/konto-reset-bestaetigen", methods=["POST", "OPTIONS"]` |
| 25145 | `"/admin/mail/<int:mid>", methods=["GET", "OPTIONS"]` |
| 25165 | `"/code/datei/<path:pfad>", methods=["GET"]` |
| 25264 | `"/admin/pc-tab-auftrag", methods=["GET", "POST", "OPTIONS"]` |
| 25297 | `"/pc/tab-auftrag-quittung", methods=["POST"]` |
| 25468 | `"/code/tab-stand/<pc>", methods=["GET"]` |
| 25543 | `"/reader-kurs", methods=["POST", "OPTIONS"]` |
| 25636 | `"/reader/tv-konten", methods=["POST", "OPTIONS"]` |
| 25678 | `"/admin/tv-konten-pcs", methods=["GET", "POST", "OPTIONS"]` |
| 25735 | `"/admin/tv-konten", methods=["GET", "OPTIONS"]` |
| 25912 | `"/pc/tv-konten-auftrag", methods=["GET", "OPTIONS"]` |
| 26026 | `"/pc/tv-konten-auftrag/erledigt", methods=["POST", "OPTIONS"]` |
| 26086 | `"/tv-konten/mein", methods=["GET", "PATCH", "OPTIONS"]` |
| 26117 | `"/tv-konten/ignorieren", methods=["POST", "OPTIONS"]` |
| 26218 | `"/konto/abo-kuendigen", methods=["GET", "POST", "OPTIONS"]` |
| 26916 | `"/konto-suche", methods=["GET", "POST", "OPTIONS"]` |
| 27003 | `"/konto-suche/zurueck", methods=["POST", "OPTIONS"]` |
| 27094 | `"/konto-suche/nachfolger", methods=["GET", "OPTIONS"]` |
| 27180 | `"/admin/konten-pruefen", methods=["POST", "OPTIONS"]` |
| 27263 | `"/admin/bulk-vorlagen", methods=["POST", "OPTIONS"]` |
| 27392 | `"/admin/konto-balance-lesen", methods=["POST", "OPTIONS"]` |
| 27503 | `"/puls-inventar/<pc_id>", methods=["POST", "OPTIONS"]` |
| 27639 | `"/puls-regel/<pc_id>", methods=["GET", "OPTIONS"]` |
| 27714 | `"/puls-ergebnis/<pc_id>", methods=["POST", "OPTIONS"]` |
| 27761 | `"/puls-augen/<pc_id>", methods=["POST", "OPTIONS"]` |
| 30894 | `"/admin/kontowerte", methods=["GET", "OPTIONS"]` |
| 31027 | `"/admin/hypo-bilanz", methods=["GET", "OPTIONS"]` |
| 31461 | `"/admin/auto-plan/verlauf-eur", methods=["GET", "OPTIONS"]` |
| 31942 | `"/account/entarchivieren", methods=["POST", "OPTIONS"]` |
| 32449 | `"/admin/planer-rechte", methods=["GET", "OPTIONS"]` |
| 36705 | `"/admin/auto-plan/lots-ok", methods=["POST", "OPTIONS"]` |
| 36763 | `"/alarm/lots-deckel", methods=["POST", "OPTIONS"]` |
| 37043 | `"/admin/auto-plan/hedge-freigabe", methods=["GET", "POST", "OPTIONS"]` |
| 43814 | `"/konto/dd-vorschlag", methods=["GET", "OPTIONS"]` |
| 43832 | `"/admin/auto-plan/delta", methods=["GET", "OPTIONS"]` |
| 43918 | `"/admin/auto-plan/ausgleichen", methods=["POST", "OPTIONS"]` |
| 43941 | `"/admin/auto-plan/ids", methods=["GET", "POST", "OPTIONS"]` |
| 44105 | `"/admin/gruppen-plan", methods=["GET", "POST", "OPTIONS"]` |
| 44497 | `"/admin/auto-plan/plan", methods=["POST", "OPTIONS"]` |
| 44746 | `"/admin/auto-plan/start-protokoll", methods=["POST", "OPTIONS"]` |
| 44781 | `"/admin/auto-plan/waage-start", methods=["POST", "OPTIONS"]` |
| 44838 | `"/admin/auto-plan/ausgleich-einstellung", methods=["POST", "OPTIONS"]` |
| 45293 | `"/admin/auto-plan/einstellungen", methods=["GET", "OPTIONS"]` |
| 45385 | `"/admin/auto-plan/kernwert", methods=["POST", "OPTIONS"]` |
| 45523 | `"/admin/auto-plan/modell", methods=["POST", "OPTIONS"]` |
| 45650 | `"/admin/auto-plan/konten-stand", methods=["GET", "OPTIONS"]` |
| 45710 | `"/admin/auto-plan/nicht-drin", methods=["GET", "OPTIONS"]` |
| 45776 | `"/admin/auto-plan/konto-consistency", methods=["POST", "OPTIONS"]` |
| 46534 | `"/konto-ziele", methods=["GET", "OPTIONS"]` |
| 46638 | `"/admin/auto-plan/ablaufwert", methods=["POST", "OPTIONS"]` |
| 47111 | `"/admin/handel-wuerfel", methods=["GET", "POST", "OPTIONS"]` |
| 47251 | `"/admin/handel-wuerfel/hand", methods=["POST", "OPTIONS"]` |
| 47641 | `"/admin/range-wuerfel", methods=["GET", "POST", "OPTIONS"]` |
| 49339 | `"/admin/ziel-wache-jetzt", methods=["POST", "OPTIONS"]` |
| 50989 | `"/doktor/auftraege", methods=["GET"]` |
| 51012 | `"/doktor/auftrag/start", methods=["POST"]` |
| 51033 | `"/doktor/auftrag/ergebnis", methods=["POST"]` |
| 53851 | `"/admin/funded-plan", methods=["GET", "OPTIONS"]` |
| 54071 | `"/admin/funded-plan/bestaetigen", methods=["POST", "OPTIONS"]` |
| 54076 | `"/admin/funded-plan/zurueck", methods=["POST", "OPTIONS"]` |
| 54081 | `"/admin/funded-plan/loeschen", methods=["POST", "OPTIONS"]` |
| 54101 | `"/admin/funded-plan/planen", methods=["POST", "OPTIONS"]` |
| 54136 | `"/admin/funded-plan/ids", methods=["POST", "OPTIONS"]` |
| 54526 | `"/admin/funded-plan/regeln", methods=["POST", "OPTIONS"]` |
| 57237 | `"/admin/funded-cfd-plan", methods=["GET", "OPTIONS"]` |
| 57332 | `"/admin/funded-cfd-plan/bestaetigen", methods=["POST", "OPTIONS"]` |
| 57337 | `"/admin/funded-cfd-plan/zurueck", methods=["POST", "OPTIONS"]` |
| 57342 | `"/admin/funded-cfd-plan/loeschen", methods=["POST", "OPTIONS"]` |
| 57347 | `"/admin/funded-cfd-plan/waiting-zurueck", methods=["POST", "OPTIONS"]` |
| 57404 | `"/admin/funded-cfd-plan/einstellung", methods=["POST", "OPTIONS"]` |
| 57430 | `"/admin/funded-cfd-plan/regel", methods=["POST", "OPTIONS"]` |
| 57488 | `"/admin/funded-cfd-plan/planen", methods=["POST", "OPTIONS"]` |
| 57609 | `"/admin/auto-plan/bestaetigen", methods=["POST", "OPTIONS"]` |
| 57614 | `"/admin/auto-plan/zurueck", methods=["POST", "OPTIONS"]` |
| 57619 | `"/admin/auto-plan/loeschen", methods=["POST", "OPTIONS"]` |
| 57624 | `"/admin/auto-plan", methods=["GET", "POST", "OPTIONS"]` |
| 58042 | `"/admin/liquide", methods=["GET", "OPTIONS"]` |
| 58050 | `"/admin/liquide/abruf", methods=["POST", "OPTIONS"]` |
| 58065 | `"/admin/liquide/sheet", methods=["POST", "OPTIONS"]` |
| 58092 | `"/admin/liquide/sheet/aktiv", methods=["POST", "OPTIONS"]` |
| 58111 | `"/admin/liquide/kunde", methods=["POST", "OPTIONS"]` |
| 58236 | `"/admin/kunden-zahlungen", methods=["GET", "OPTIONS"]` |
| 58244 | `"/admin/kunden-zahlungen/buchen", methods=["POST", "OPTIONS"]` |
| 58268 | `"/admin/kunden-zahlungen/aktiv", methods=["POST", "OPTIONS"]` |

## app.py — Sektionen

| Zeile | Sektion |
|---|---|
| 22 | signalrcore-Hotfixes (21.07.2026, beide im Live-Test nachgewiesen) |
| 60 | Forex-Factory News-Kalender (öffentlicher Wochen-Feed, gecacht) |
| 168 | Futures-Kurse NQ / MNQ (30.08.2026, Finns Wunsch „NQ-Live-Stand ablesen") |
| 343 | Kurz-Cache + Single-Flight für Duplikum-LESE-Endpoints (22.07.2026) |
| 444 | Frontend-Version für den Build-Wächter (25.09.2026, Koordination: PC-Tabs liefen tagelang auf altem Stand — Mikes |
| 494 | TopstepX Proxy |
| 508 | MetaApi Proxy |
| 533 | MT5-Copier Panel-Proxy (Etappe 3, 15.08.2026) |
| 628 | Stack-Neustart per Knopf (15.08.2026, Finns Wunsch) |
| 720 | Duplikium Connect (Basic Auth → Token) |
| 818 | Duplikium Session-Handout (25.08.2026) |
| 899 | Duplikium Generic Proxy |
| 1104 | Token Refresh |
| 1165 | Sessions überleben einen Backend-Neustart (17.09.2026) |
| 1310 | Mirror Control |
| 1357 | Mirror-Diagnose: Wer killt den Stream? (08.09.2026) |
| 1460 | Mirror Logic (Polling) TSX → MT5 |
| 1591 | TSX → MT5 Mirror, Echtzeit (SignalR statt Polling, 20.07.2026) |
| 2278 | NOTFALL-SL/TP für den Topstep-Mirror (17.09.2026) |
| 2530 | MT5 → TopstepX Mirror |
| 2852 | Duplikum-Rate-Budget (06.08.2026) |
| 3281 | Kurz-Caches für Login-Prüfung & Co. (01.10.2026, SUPABASE-DIÄT B) |
| 3395 | ADMIN-GRUPPEN (08.10.2026, Finn ~22:45 Dubai: „Emin bekommt seine Freunde als eigene IDs bei sich unter Admin … Ich sage in |
| 6833 | Statuswechsel-Wache fuer die Handy-Meldungen (23.09.2026) |
| 7804 | Gemessene Hedge-Quote aus der Hedge-Ära (24.09.2026, Finn zum Kontrafakt-Panel: „Es macht |
| 13841 | WD-SL-WÜRFEL (WS1a, Finn 09.11.2026 abends „bau das Ganze“; Anlass: Rally zur Eröffnung, 4 Winning Days zerbröselt) |
| 14472 | Farmer auf V2 (24.09.2026, Vollumstieg auf Kapitel „Ohne Hedge") |
| 14632 | Winning Days des Tages — Übersicht unter dem Markt-Chart (25.09.2026, Koordinations-Runde) |
| 17261 | RECOVERER: Apex-Winning-Days nach Verlusttag im Payout-Zyklus (02.11.2026, Finn 04:30 „ja, bauen"; Konstrukt |
| 18938 | PA1 APPROVED (Finn 12.11.2026 ~20:05 Dubai: „Oft werden Payouts aber approved, und es dauert noch 3–4 Tage, bis sie wirklich geschickt werden … Bei |
| 20802 | /health (01.10.2026, AUSFALL-BREMSE): Railway hing am 30.09. mit, weil jeder Aufruf auf Supabase wartete; /version liest alle |
| 20942 | Auswertung (23.09.2026, Finn: „pack die Daten mal in Prophos, is der Bot von meinem Bruder, will |
| 21726 | USERSCRIPT-VERSION-WACHE (29.10.2026, Finn 05:20: „dass das Tampermonkey-Script immer automatisch und schneller aktualisiert wird"; |
| 22485 | CODE-QUELLE (07.10.2026, Finn: „man kann Prophos ja jetzt klauen" → Repo privat; Finn im Chat: „Code-Auslieferung über |
| 22519 | MINI-BACKEND JE PC (PS1, 25.11.2026, Finn: „Das Wissen darf nicht auf dem PC liegen … erstmal nur der eine PC, an allen |
| 25774 | AUFTRÄGE „Konto-Liste lesen" (Finn 29.10.2026 03:25: „Jedes Mal, wenn eine Konto-Mail reinkommt, wird im Zufallsintervall 5 Minuten bis |
| 27521 | PULS-AUGEN über CDP (29.09.2026, Etappe E0, Finns Go) |
| 27657 | PULS-ERGEBNISSE (29.09.2026, Finns Live-Test 15:49–15:50 UTC, Plan 5ab15b24) |
| 29401 | KONTOWERT (06.10.2026, Finn: „das ist eins zu eins, wie es mit Gegenhedgen ist, und das ist eins zu eins der Betrag, |
| 30693 | KONTOWERT-SPALTE (07.10.2026, Finn: Kontowert ist seine neue Kennzahl — jedes Konto zeigt ihn in der normalen |
| 32124 | PROBELAUF ÜBER ALLE IDS (07.10.2026, Finn 04:08 dt: „Kannst du mal zum Test alle IDs einfach als geplant reinpacken, sodass ich |
| 34305 | FUSION €/PUNKT AUS DEM ECHTEN KURS (EU1 06.11.2026, Befund OV1 S5) |
| 39210 | SZENARIO-KURVE (08.10.2026, Finn 05:26 Dubai, Admin „Long 202 € · Short 376 € · Netto −174 € short", kurz davor +333: „Der Bot muss |
| 51723 | FF2 „PUMP IN 2 TRADES“ (Finn 11.11.2026 ~01:50–02:33 Dubai, Tradeify 150k: „Hochpumpen in einem einzigen Tag, weil danach das End of Day Draw anzieht … zu |
| 53480 | TS2 TOPSTEP IM PUMP-MODELL (Finn 11.11.2026 20:35/21:12: „Topstep kommt genau wie bei Tradeify, ganz genau alles gleich“; Befund TS1 side-session-notes |
| 54417 | WINNING DAY JE FIRMA (E2b, 04.11.2026, Finn ~19:15 Dubai zum Foto der Einstellungen: „Vielleicht noch hinzufügen: Was ist ein Winning Day?“ — nach |
| 58129 | WIEDERKEHRENDE BUCHUNGEN (14.10.2026, Finn: „unter Finanzen manuell einbuchen und recurring auswählen — jeden Monat am 2. zieht |
| 58453 | Duplikum Auto-Connect + proaktiver Refresh (überlebt Restarts) |
| 58488 | Lokaler Selbst-Update-Watcher (15.08.2026, Etappe 3 MT5-Route) |

---

_Erzeugt aus prophos.html (104613 Zeilen) und app.py._

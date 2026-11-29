# FZ4 — Funded-Planer-Karte: „101.859 → 101.905 · Rest 46“ neben TP +695 $

30.11.2026 · Slave Terminal 3 · Konto: Striking-Konto 100k Funded CFD (ID und Firma siehe Auftrag), Supabase nur gelesen.

## Urteil
**(c) Plan richtig, Balken irreführend.** Der Trade ist ein Gewinntag-Trade (Tag 5 von 7), sein TP 695 $ liegt in der Striking-Spanne 550–750 $. Der Balken zeigte daneben das Zyklus-Ziel, das fast erreicht ist. Kein falscher Plan, nichts am Plan geändert.

## Belege
- **Plan** (`trade_plans`, geplant 29.11. 21:36 UTC, bestätigt): BUY 0,28 Lot, TP 695 $, SL 721 $, `tp_art: gewinntag`, Gewinntage 4/7, Striking (SL-Deckel 826 $, Verlustgrenze 950 $), Hedge 2.000 € · 1,23 Lot (TP-Seite −139 €, SL-Seite +144 €). Notiz: „Gewinn 1.859 $ → Ziel 101.903 $ · TP gewinntag · Gewinntage 4/7 · … noch 3 Gewinntage · Ziel fest“.
- **Start** `start_um` 2026-11-30 00:29:04 UTC = 04:29 Dubai = **07:29 Bangkok** (die Karte zeigt die Uhr des Macs).
- **101.859** = letzte Lesung 101.858,74 $ (`tv_balance`, Nachlesung nach dem Trade vom 25.11. 04:51 UTC; seitdem kein Trade auf dem Konto).
- **101.905** = festes Zyklus-Ziel 101.903 $ (`accounts.fcp_ziel.usd = 1903`, gewürfelt am 16.11., Bereich ab 101.250), im Frontend auf 5 $ geglättet (`prophos.html` Zeilen-Notiz: `Math.round((Balance + Rest) / 5) * 5`). Kein Puffer im Backend. **Rest 46** = 101.905 − 101.859.
- **+695 / −721** = `master_tp` / `master_sl` des Plans; die €-Werte daneben sind die Fusion-Seite.
- **Warum TP über das Ziel hinaus:** `app.py` `fcp_konto_rechnen` (~55815–55870): solange Gewinntage fehlen (`gt_offen`), wird immer ein Gewinntag-TP gewürfelt (Striking 100k: Mindest-Tag 500 $, TP 550–750 $), der Rest bis zum Ziel wird dabei nicht angesehen. Kommentare dort: „auch wenn das Ziel schon erreicht ist — ohne die Tage kein Payout“. „Waiting for Payout“ gibt es erst bei 7/7 Tagen (`fcp_ziel_echt`), nicht bei Balance ≥ Ziel. Passt zu Finns Regel „Striking macht immer über 500“.
- Die bisherigen 5 Trades des Kontos liefen genauso (TP 553–732 $, je „Final: gewinntag“).

## Fix (nur Anzeige, `prophos.html`, Funded-Planer CFD → `zeile()`)
Gewinntag-Trade mit TP über dem Rest: Balken zeigt jetzt „Balance → Balance + TP“ (vorhandener Modus `zielTp`, wie Winning Day/Polar) → **„101.859 → 102.554 · Rest 695“**, Stufe „Gewinntag 5/7 — TP dieses Trades, Zyklus-Ziel 101.903 $ liegt darunter“ (Zähler nur, wenn die Route `gewinntage` mitgibt — bei Vorschlägen ja, bei bestätigten Plänen heute nicht). Ziel-/Rest-Trades unverändert („101.859 → 101.905 · Rest 46“ bleibt dort richtig).
Geprüft: jscheck OK, Boot ohne Modul-Fehler, Fall per `_fdpStub` eingespielt (beide Zeilen wie oben). Kein Screenshot: die Karte liegt ohne Login hinter der Anmeldeseite.

## Nebenbefund (nicht angefasst)
`echoV2Final` (`prophos.html` ~59762) prüft „TP ≥ Rest bis Ziel“ vor „Gewinntag“. Dieser Trade reist deshalb als `final: pass` statt `gewinntag` zum Bot. Für die Order ist das gleich (der Bot zieht bei beiden nur den TP am Fill nach, `order_bot.py` 378/416), nur der Text in der Puls-Spur lautet „TP 695 $ ≥ Rest 44 $ bis Ziel“. Vorschlag: Gewinntag vor den Rest-Vergleich ziehen — Order-Pfad, also mit Prüfer.

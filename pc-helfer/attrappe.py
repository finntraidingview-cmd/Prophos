"""Lokale Attrappe der Backend-Türen /ki/helfer/abholen und /ki/helfer/melden (KA3) — bis Slave 1 die echten Türen in app.py hat.

Nur Standardbibliothek. Startet auf 127.0.0.1 (nie nach außen). Prüft den Header X-Code-Token gegen den beim Start übergebenen Wert,
gibt Schritte aus einer Liste aus, merkt jede Meldung.

  python3 attrappe.py --port 8799 --token test --schritte schritte.json      (am PC: dann ki_helfer.py --backend http://127.0.0.1:8799)

schritte.json: [{"aktion": {"typ": "foto"}}, {"aktion": {"typ": "maus_bewegen", "x": 100, "y": 100}}, …] — ohne Klicks zum
Ausprobieren am PC (nur Foto + Mausbewegung), damit die Probe nichts auslöst.
"""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Attrappe:
    def __init__(self, token, schritte=None, frei=True, grund=""):
        self.token, self.frei, self.grund = token, frei, grund
        self.schritte = list(schritte or [])
        self.abgeholt, self.meldungen, self.abfragen, self.abgelehnt = [], [], [], 0
        self._n = 0
        self._lock = threading.Lock()
        self.frei_nach_melden = None          # Test: frei-Wert, den /melden antwortet (None = wie self.frei)
        self.server = None

    def _antwort(self, pfad, body):
        with self._lock:
            if pfad == "/ki/helfer/abholen":
                self.abfragen.append(body)
                if not self.frei or not self.schritte:
                    return {"frei": self.frei, "grund": self.grund, "schritt": None}
                s = self.schritte.pop(0)
                self._n += 1
                schritt = {"id": s.get("id") or f"s{self._n}", "aktion": s.get("aktion") or {}}
                if s.get("auftrag_id"):   # KT1: wie ein künftiges Backend, das die Auftrags-ID mitgibt (Hand je Auftrag)
                    schritt["auftrag_id"] = s["auftrag_id"]
                self.abgeholt.append(schritt)
                return {"frei": True, "grund": "", "schritt": schritt}
            if pfad == "/ki/helfer/melden":
                self.meldungen.append(body)
                f = self.frei if self.frei_nach_melden is None else self.frei_nach_melden
                return {"frei": f}
        return None

    def starten(self, port=0):
        a = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *x):
                pass

            def do_POST(self):
                if self.headers.get("X-Code-Token") != a.token:
                    a.abgelehnt += 1
                    self.send_response(401)
                    self.end_headers()
                    return
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                except ValueError:
                    self.send_response(400)
                    self.end_headers()
                    return
                r = a._antwort(self.path, body)
                if r is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                roh = json.dumps(r).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh)))
                self.end_headers()
                self.wfile.write(roh)

        self.server = ThreadingHTTPServer(("127.0.0.1", port), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self.server.server_address[1]

    def stoppen(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--token", help="ohne Angabe: aus code_token.txt im mt5-Ordner (Schlüssel nie auf die Befehlszeile tippen)")
    ap.add_argument("--mt5-ordner", default=r"C:\mt5-copier")
    ap.add_argument("--schritte", help="JSON-Datei mit Schritten")
    a = ap.parse_args()
    if not a.token:
        import os
        with open(os.path.join(a.mt5_ordner, "code_token.txt"), encoding="utf-8") as f:
            a.token = f.read().strip()
    schritte = json.load(open(a.schritte, encoding="utf-8")) if a.schritte else [{"aktion": {"typ": "foto"}}]
    att = Attrappe(a.token, schritte)
    port = att.starten(a.port)
    print(f"Attrappe läuft auf http://127.0.0.1:{port} — {len(schritte)} Schritt(e). Strg+C beendet.")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        att.stoppen()
        print(f"{len(att.meldungen)} Meldung(en) erhalten.")

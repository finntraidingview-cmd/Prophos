"""FM1 (02.12.2026, Prüfer-Stopp 9204c82e S1): Watchlist-Block aus augen.js in einem kleinen Schein-DOM mit jsc (JavaScriptCore, macOS) ausführen —
Stand auf origin/main gegen den neuen Stand. → dict je Fall {alt, neu} oder None, wenn jsc fehlt. Nur lesen, kein Browser."""
import json
import os
import subprocess
import tempfile

JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"

DOM = r"""
function N(tag, r, text, attrs, kinder) {
  var n = { tagName: tag, r: r, eigen: text || '', attrs: attrs || {}, children: kinder || [], parentElement: null };
  n.children.forEach(function (c) { c.parentElement = n; });
  Object.defineProperty(n, 'textContent', { get: function () { return n.eigen + n.children.map(function (c) { return c.textContent; }).join(''); } });
  n.getBoundingClientRect = function () { return { left: r[0], top: r[1], width: r[2], height: r[3], right: r[0] + r[2], bottom: r[1] + r[3] }; };
  n.getAttribute = function (k) { return Object.prototype.hasOwnProperty.call(n.attrs, k) ? n.attrs[k] : null; };
  n.alle = function () { var a = []; n.children.forEach(function (c) { a.push(c); a = a.concat(c.alle()); }); return a; };
  n.querySelectorAll = function (sel) {
    if (sel === '*') return n.alle();
    return n.alle().filter(function (e) { return e.getAttribute('data-symbol-short') !== null || e.getAttribute('data-symbol-full') !== null; });
  };
  n.closest = function (sel) { var z = n; while (z) { if (z.getAttribute('data-symbol-short') !== null || z.getAttribute('data-symbol-full') !== null) return z; z = z.parentElement; } return null; };
  n.contains = function (x) { while (x) { if (x === n) return true; x = x.parentElement; } return false; };
  return n;
}
function sichtbar(el) { var r = el.getBoundingClientRect(); return r.width >= 3 && r.height >= 3; }
function txt(el) { return String((el && el.textContent) || '').replace(/\s+/g, ' ').trim(); }
function rect(el) { var r = el.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; }
function alle(sel, w) { return Array.prototype.slice.call((w || document).querySelectorAll(sel)); }
"""


def _zeile(y, breite, sym, sym_text=None, attr_auf=None):
    """Zeile mit Symbol-Zelle + Kurs-Zelle. attr_auf: None | 'zeile' | 'zelle'."""
    a = {"data-symbol-short": sym, "data-symbol-full": "CME_MINI:" + sym}
    zelle = f"N('span', [2380, {y + 4}, {min(70, breite - 10)}, 20], {json.dumps(sym_text or sym)}, {json.dumps(a if attr_auf == 'zelle' else {})}, [])"
    kurs = f"N('span', [{2380 + min(70, breite - 10)}, {y + 4}, 40, 20], '21,345.50', {{}}, [])"
    return f"N('div', [2380, {y}, {breite}, 28], '', {json.dumps(a if attr_auf == 'zeile' else {})}, [{zelle}, {kurs}])"


FAELLE = {
    "breit_ohne_attr": dict(breite=300, zeilen=[("MNQ1!", None), ("NQ1!", None)], attr=None),
    "breit_mit_attr": dict(breite=300, zeilen=[("MNQ1!", None), ("NQ1!", None)], attr="zeile"),
    "breit_monate": dict(breite=300, zeilen=[("NQZ2026", None), ("MNQZ2026", None)], attr=None),
    "schmal_ohne_attr": dict(breite=100, zeilen=[("MNQ1!", None), ("NQ1!", None)], attr=None),
    "schmal_gekuerzt_attr_zelle": dict(breite=100, zeilen=[("MNQ1!", "MI…"), ("NQ1!", "NI…")], attr="zelle"),
    "schmal_gekuerzt_attr_zeile": dict(breite=100, zeilen=[("MNQ1!", "MI…"), ("NQ1!", "NI…")], attr="zeile"),
}


def _dom(fall):
    zeilen = ", ".join(_zeile(250 + 28 * i, fall["breite"], s, t, fall["attr"]) for i, (s, t) in enumerate(fall["zeilen"]))
    return (f"var body = N('div', [2380, 250, {fall['breite']}, {28 * len(fall['zeilen'])}], '', {{}}, [{zeilen}]);\n"
            f"var wlN = N('div', [2380, 240, {fall['breite']}, 400], '', {{'data-name': 'symbol-list-wrap'}}, [body]);\n"
            "var document = { querySelector: function (q) { return q.indexOf('symbol-list-wrap') >= 0 ? wlN : null; } };\n")


def _block(js):
    """Watchlist-Block aus augen.js (von „var watch = [“ bis vor „return { knopf:“), als Funktion, die {watchlist, watchlist_attr} zurückgibt."""
    a = js.index("    var watch = [")
    b = js.index("    return { knopf: k.el ? kurz(k.el")
    return ("function wlBlock() {\n" + js[a:b] + "\n return { watchlist: watch, watchlist_attr: (typeof watchAttr !== 'undefined') ? watchAttr : null };\n}\n")


def laufen(js_alt, js_neu):
    if not os.path.exists(JSC):
        return None
    aus = {}
    for name, fall in FAELLE.items():
        for teil, js in (("alt", js_alt), ("neu", js_neu)):
            prog = DOM + _dom(fall) + _block(js) + "print(JSON.stringify(wlBlock()));"
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
                f.write(prog)
            try:
                r = subprocess.run([JSC, f.name], capture_output=True, text=True, timeout=30)
            finally:
                os.unlink(f.name)
            if r.returncode != 0 or not r.stdout.strip():
                aus.setdefault(name, {})[teil] = {"fehler": (r.stderr or r.stdout)[:300]}
            else:
                aus.setdefault(name, {})[teil] = json.loads(r.stdout.strip().splitlines()[-1])
    return aus

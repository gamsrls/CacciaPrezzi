import glob
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def cartella(tmp_path, monkeypatch):
    monkeypatch.setenv("CACCIAPREZZI_HOME", str(tmp_path))
    monkeypatch.setenv("CACCIAPREZZI_SOLO_HTTP", "1")
    from cacciaprezzi import archivio
    archivio._locale.__dict__.clear()
    yield tmp_path


PAGINE = {}


class _Negozio(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        corpo = PAGINE.get(self.path.split("?")[0])
        if corpo is None:
            self.send_response(404); self.end_headers(); return
        b = corpo.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def scheda(titolo, prezzo, url):
    return f'<div class="card"><a href="{url}"><h3>{titolo}</h3></a><span class="price">{prezzo} €</span><p>{"x" * 40}</p></div>'


@pytest.fixture
def negozio(monkeypatch):
    """Tre siti finti: un negozio con schede, un comparatore con JSON-LD e un sito di annunci come Subito."""
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Negozio)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    riempitivo = "<!--" + "z" * 4000 + "-->"
    PAGINE.clear()
    PAGINE["/negozio"] = "<html><body>" + riempitivo + "".join([
        scheda("Apple Mac Studio M2 Pro 64GB 1TB", "2.399,00", "/p/1"),
        scheda("Mac Studio M2 Pro 164 GB", "1.100,00", "/p/2"),
        scheda("Mac mini M2 Pro 64 GB", "1.500,00", "/p/3"),
        scheda("Mac Studio M2 Max 64 GB", "2.900,00", "/p/4"),
        scheda("Cover per Mac Studio M2 Pro 64 GB", "19,90", "/p/5")]) + "</body></html>"
    ld = [{"@type": "Product", "name": f"Mac Studio M2 Pro 64 GB 512 GB {n}", "offers": {"price": str(p), "url": f"{base}/c/{n}"}} for n, p in
          (("alfa", 2290), ("beta", 2310), ("gamma", 2350))]
    PAGINE["/comparatore"] = "<html><head><script type='application/ld+json'>" + json.dumps({"@type": "ItemList", "itemListElement": ld}) + "</script></head><body>" + riempitivo + "</body></html>"
    dati = {"props": {"items": [
        {"subject": "Mac Studio M2 Pro", "body": "Vendo Mac Studio M2 Pro con 64 GB di RAM e SSD 1 TB, perfetto", "urls": {"default": f"{base}/a/1"},
         "features": {"/price": {"uri": "/price", "values": [{"key": "1990"}]}}},
        {"subject": "Mac Studio M2 Pro come nuovo", "body": "32 GB di RAM, disponibile anche versione 64 GB", "urls": {"default": f"{base}/a/2"},
         "features": {"/price": {"uri": "/price", "values": [{"key": "1700"}]}}},
        {"subject": "Mac Studio M2 Pro", "urls": {"default": f"{base}/a/3"}, "features": {"/price": {"uri": "/price", "values": [{"key": "2050"}]}}}]}}
    PAGINE["/annunci"] = "<html><body>" + riempitivo + f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(dati)}</script></body></html>'
    PAGINE["/a/3"] = '<html><head><meta name="description" content="Mac Studio M2 Pro, 64GB RAM unificata, 512 GB"></head><body>' + riempitivo + "</body></html>"
    from cacciaprezzi import siti
    finti = [siti.Sito("negozio", "Negozio Finto", base + "/negozio?q={q}"), siti.Sito("comparatore", "Comparatore Finto", base + "/comparatore?q={q}", tipo="comparatore"),
             siti.Sito("annunci", "Annunci Finti", base + "/annunci?q={q}", tipo="usato", lettore="subito")]
    monkeypatch.setattr(siti, "CATALOGO", finti)
    yield base
    srv.shutdown()


# ---------------------------------------------------------------- browser per le prove dell'interfaccia (portabile: CI, Mac, Linux)
def _percorso_chrome():
    env = os.environ.get("CHROME_PATH")
    if env and os.path.exists(env):
        return env
    trovati = sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome"))
    return trovati[-1] if trovati else None


def browser_disponibile() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return os.path.exists(p.chromium.executable_path) or bool(_percorso_chrome())
    except Exception:
        return False


def lancia(p):
    """Il Chromium di Playwright (`playwright install chromium`), o in mancanza un Chrome già presente (variabile CHROME_PATH)."""
    try:
        if os.path.exists(p.chromium.executable_path):
            return p.chromium.launch(args=["--no-sandbox"])
    except Exception:
        pass
    return p.chromium.launch(executable_path=_percorso_chrome(), args=["--no-sandbox"])

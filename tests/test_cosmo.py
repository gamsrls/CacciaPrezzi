import http.client
import json
import threading
import time

import pytest

from cacciaprezzi import archivio, classifica, giro, nucleo, testo
from cacciaprezzi.motore import Motore, motivo_blocco

Q = "Mac Studio M2 Pro 64 GB"


def test_regole_titolo_e_numeri():
    assert testo.esame_titolo(Q, "Apple Mac Studio M2 Pro 64GB 1TB") == dict(prodotto=[], specifiche=[])
    assert testo.esame_titolo(Q, "Mac Studio M2 Pro 164 GB") == dict(prodotto=[], specifiche=["64gb"])
    assert testo.esame_titolo(Q, "Mac mini M2 Pro") == dict(prodotto=["studio"], specifiche=["64gb"])
    assert testo.esame_titolo(Q, "MacStudio M2Pro 64 gb") == dict(prodotto=[], specifiche=[])
    assert testo.difetti_titolo(Q, "Mac Studio M2 Max Pro 64 GB") and testo.difetti_titolo(Q, "Cover Mac Studio M2 Pro 64 GB")
    assert testo.prezzi_nel_testo("1.200 € e € 2.195,10") == [1200.0, 2195.1]
    assert testo.prezzi_nel_testo("cleaner 1 $1,049.99", "USD") == [1049.99]
    assert testo.cerca_specifiche("con 64 GB di RAM", ["64gb"])[0] and not testo.cerca_specifiche("disponibile anche in versione 64 GB", ["64gb"])[0]


def test_blocchi():
    corpo = "<html><body>" + "x" * 300
    assert motivo_blocco(corpo + "captcha-delivery.com</body></html>", 200) == "DataDome"
    assert motivo_blocco(corpo + "</body></html>", 429) == "HTTP 429" and motivo_blocco(corpo + "ok</body></html>", 200) is None
    for f, atteso in (("tests/fixtures/idealo_blocco.html", "idealo: blocco"), ("tests/fixtures/trovaprezzi_datadome.html", "DataDome")):    # le pagine di blocco vere della 1.x
        assert motivo_blocco(open(f, encoding="utf-8").read(), 200) == atteso


def test_giro_completo_podio_descrizioni_e_scarti(negozio):
    rid = archivio.nuova_ricerca(Q, 7, 6, 2300, ["negozio", "comparatore", "annunci"], dict(esatta=True))
    cl = giro.esegui(rid, Motore(schede=3), log=lambda *a: None)
    prezzi = [(v["negozio"], v["totale"]) for v in cl["voci"]]
    # annuncio confermato dalla descrizione nei dati, annuncio confermato aprendo la pagina, negozio con 64GB nel titolo
    assert prezzi[0] == ("subito.it", 1990.0)
    assert ("negozio finto", 2399.0) not in prezzi and any(n.startswith("127.0.0.1") for n, _ in prezzi)
    assert cl["voci"][0]["frase"] and "64 GB" in cl["voci"][0]["frase"]
    motivi = {s["titolo"]: s["motivo"] for s in classifica.scartate(rid)}
    assert "164" in next(k for k in motivi if "164" in k) and "64gb" in motivi["Mac Studio M2 Pro 164 GB"]
    assert "studio" in motivi["Mac mini M2 Pro 64 GB"] and "pro" in motivi["Mac Studio M2 Max 64 GB"] and "accessorio" in motivi["Cover per Mac Studio M2 Pro 64 GB"]
    assert "alternativa" in motivi["Mac Studio M2 Pro come nuovo"]
    tipi = [e["tipo"] for e in archivio.eventi_dopo(0)]
    assert tipi[0] == "giro_inizio" and tipi.count("sito_parte") == 3 and tipi.count("sito_fine") == 3 and "descrizione" in tipi and "giro_fine" in tipi
    assert "allarme" in tipi                                     # 1990 è sotto il massimo di 2300


def test_pausa_dopo_blocco_e_riprova():
    archivio.registra_salute("x", "blocco", "DataDome")
    assert archivio.in_pausa("x")
    archivio.riprova_tutti()
    assert not archivio.in_pausa("x")


@pytest.fixture
def server(negozio):
    srv = nucleo.avvia(porta=0, log=lambda *a: None)
    yield srv
    srv.chiuso = True
    srv.shutdown()


def chiama(srv, metodo, percorso, corpo=None, intestazioni=None):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=20)
    h = {"Host": f"127.0.0.1:{srv.server_address[1]}"}
    h.update(intestazioni or {})
    c.request(metodo, percorso, body=json.dumps(corpo) if corpo is not None else None, headers=h)
    r = c.getresponse()
    return r.status, r.read(), r


def test_api_sicurezza_e_lancio(server):
    s, corpo, r = chiama(server, "GET", "/")
    assert s == 200 and server.token.encode() in corpo and "connect-src 'self'" in r.getheader("Content-Security-Policy")
    assert chiama(server, "POST", "/api/ricerche", {"prodotto": Q})[0] == 403                           # senza token
    assert chiama(server, "GET", "/api/universo", intestazioni={"Host": "evil.example"})[0] == 403        # DNS rebinding
    s, corpo, _ = chiama(server, "POST", "/api/ricerche", {"prodotto": Q, "giorni": 7, "ogni_ore": 6, "fonti": ["negozio", "comparatore", "annunci"]},
                         {"X-CP-Token": server.token})
    assert s == 201
    rid = json.loads(corpo)["id"]
    for _ in range(300):                 # i siti finti hanno lo stesso dominio: il ritmo per sito li mette in fila
        u = json.loads(chiama(server, "GET", "/api/universo")[1])
        if u["pianeti"] and u["pianeti"][0]["podio"] and not u["in_corso"]:
            break
        time.sleep(0.2)
    p = u["pianeti"][0]
    assert p["id"] == rid and p["podio"][0]["totale"] == 1990.0 and p["partecipanti"] >= 2
    d = json.loads(chiama(server, "GET", f"/api/ricerca/{rid}")[1])
    assert len(d["esiti"]) == 3 and d["scartate"]
    assert chiama(server, "POST", f"/api/ricerca/{rid}/ferma", {}, {"X-CP-Token": server.token})[0] == 200
    assert json.loads(chiama(server, "GET", f"/api/ricerca/{rid}")[1])["stato"] == "ferma"
    assert json.loads(chiama(server, "GET", "/api/medagliere")[1])["gare"] == 1


def test_flusso_sse(server):
    archivio.evento("prova", None, x=1)
    c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
    c.request("GET", "/api/flusso?dopo=0", headers={"Host": "127.0.0.1"})
    r = c.getresponse()
    assert r.getheader("Content-Type").startswith("text/event-stream")
    riga = b""
    while b"data:" not in riga:
        riga = r.fp.readline()
    assert json.loads(riga.split(b"data:", 1)[1])["tipo"] in ("prova",)


def test_rete_con_codice(negozio, monkeypatch):
    from cacciaprezzi import impostazioni
    nucleo.imposta_codice("cosmo-2026")
    impostazioni.salva({"rete": {"attiva": True}})
    srv = nucleo.avvia(porta=0, log=lambda *a: None, pianificatore_attivo=False)
    try:
        monkeypatch.setattr(nucleo.Gestore, "_locale", lambda self: False)
        h = {"Host": "cacciaprezzi.tail1234.ts.net"}
        assert chiama(srv, "GET", "/api/universo", intestazioni=h)[0] == 401
        assert b'cp-accesso" content="1"' in chiama(srv, "GET", "/", intestazioni=h)[1]
        assert chiama(srv, "POST", "/api/accedi", {"codice": "sbagliato"}, h)[0] == 401
        s, _, r = chiama(srv, "POST", "/api/accedi", {"codice": "cosmo-2026"}, h)
        cookie = r.getheader("Set-Cookie").split(";")[0]
        assert s == 200 and chiama(srv, "GET", "/api/universo", intestazioni={**h, "Cookie": cookie})[0] == 200
        assert chiama(srv, "GET", "/api/universo", intestazioni={"Host": "evil.com"})[0] == 403
    finally:
        srv.shutdown()

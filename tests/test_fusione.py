"""La fusione con la versione 1.x: catalogo, filtri, controlli, statistiche, Excel, pulizia, siti personali, aggiornamenti, migrazione."""
import io
import json
import sqlite3
import zipfile
from datetime import datetime, timedelta

import pytest

from cacciaprezzi import archivio, classifica, controlli, giro, impostazioni, migrazione, report, siti, statistiche, testo
from cacciaprezzi.eredita import aggiornamento
from cacciaprezzi.motore import Motore

Q = "Mac Studio M2 Pro 64 GB"


def test_catalogo_fuso_con_la_1x():
    t = siti.tutti()
    assert len(t) >= 200 and len({s.paese for s in t.values()}) >= 40
    for n in ("google", "trovaprezzi", "idealo", "amazon", "ebay", "subito", "facebook_marketplace"):
        assert n in t                                        # gli stessi nomi: le ricerche vecchie funzionano
    assert t["facebook_marketplace"].sperimentale and t["google"].lettore == "google" and t["amazon_us"].valuta == "USD" and not t["amazon_us"].ue
    assert "q=mac+studio" in t["google"].url("mac studio") and t["trovaprezzi"].lettore == "trovaprezzi"


def test_lettori_dedicati_della_1x_leggono_le_pagine():
    # eBay in HTML 'classico'
    ebay = ('<ul><li class="s-item"><div class="s-item__title">Apple Mac Studio M2 Pro 64GB</div><a class="s-item__link" href="https://www.ebay.it/itm/1?x=2"></a>'
            '<span class="s-item__price">EUR 1.999,00</span><span class="s-item__shipping">Spedizione gratuita</span></li></ul>')
    o = siti.leggi(siti.tutti()["ebay"], ebay + "<!--" + "z" * 4000 + "-->", "https://www.ebay.it/sch/i.html")
    assert o and o[0]["prezzo"] == 1999.0 and o[0]["spedizione"] == 0.0 and o[0]["url"] == "https://www.ebay.it/itm/1"


def test_filtri_completi():
    t = siti.tutti()
    base = dict(titolo="Apple Mac Studio M2 Pro 64GB", totale=2000.0, spedizione=0.0, condizione="nuovo", disponibilita=None)
    f = controlli.pulisci_filtri(dict(prezzo_min="2500", condizione="usato", area="it", spedizione_max="5", includi="garanzia", escludi="cover, rotto", fiducia_min=120,
                                      extra_ue="boh", esatta="si"))
    assert f["prezzo_min"] == 2500.0 and f["condizione"] == "usato" and f["escludi"] == ["cover", "rotto"] and f["fiducia_min"] == 0 and f["extra_ue"] == "con_stima" and f["esatta"] is True
    assert "sotto il prezzo minimo" in controlli.applica(base, f, t["amazon"])
    assert "condizione" in controlli.applica(base, dict(controlli.predefiniti(), condizione="usato"), t["amazon"])
    assert "fuori dall'Italia" in controlli.applica(base, dict(controlli.predefiniti(), area="it"), t["amazon_de"])
    assert "fuori dall'Unione" in controlli.applica(base, dict(controlli.predefiniti(), area="ue"), t["amazon_us"])
    assert "spedizione" in controlli.applica(dict(base, spedizione=9.9), dict(controlli.predefiniti(), spedizione_max=0), t["amazon"])
    assert "contiene" in controlli.applica(dict(base, titolo=base["titolo"] + " rotto"), dict(controlli.predefiniti(), escludi=["rotto"]), t["amazon"])
    assert "manca" in controlli.applica(base, dict(controlli.predefiniti(), includi=["garanzia"]), t["amazon"])
    assert "esaurito" in controlli.applica(dict(base, disponibilita="esaurito"), dict(controlli.predefiniti(), solo_disponibili=True), t["amazon"])
    assert controlli.applica(base, controlli.predefiniti(), t["amazon"]) == ""
    o = dict(prezzo=1000.0, totale=1000.0)
    controlli.stima_importazione(o, t["amazon_us"], 22)
    assert o["importazione"] == 220.0 and o["totale"] == 1220.0 and o["extra_ue"]
    assert controlli.riassunto(f)


def test_controlli_e_fiducia():
    t = siti.tutti()
    o = dict(url="https://x.it/1", totale=2000.0, spedizione=0.0, frase=None, verificata=True, valuta="EUR", condizione="nuovo")
    c, fid = controlli.controlli(o, t["amazon"], 2100.0, 2050.0, controlli.predefiniti())
    assert {x["nome"] for x in c} >= {"Corrispondenza", "Prezzo sul sito del negozio", "Spedizione", "Collegamento"} and fid >= 90
    o2 = dict(url="http://x.it/1", totale=500.0, spedizione=None, frase="…64 GB…", verificata=False, valuta="USD", prezzo_orig=540, condizione="usato", importazione=110.0)
    c2, fid2 = controlli.controlli(o2, t["amazon_us"], 2100.0, None, controlli.predefiniti())
    assert fid2 < fid and any(x["esito"] == "avviso" and "sotto il prezzo tipico" in x["dettaglio"] for x in c2) and any(x["nome"] == "Negozio fuori dall'UE" for x in c2)


def _giri(rid, giri_, base=2000.0):
    ora = datetime.now().replace(microsecond=0)
    for k, delta in enumerate(giri_):
        g = (ora - timedelta(hours=(len(giri_) - k) * 12)).isoformat()
        off = [dict(fonte="amazon", negozio=n, titolo=Q, prezzo=base + delta + i * 40, totale=base + delta + i * 40, url=f"https://{n}/p", valida=True, condizione="nuovo" if i % 2 else "usato", extra_ue=i == 2, fiducia=80)
               for i, n in enumerate(("a.it", "b.it", "c.com", "d.it"))]
        archivio.salva_giro(rid, g, off, [dict(fonte="amazon", esito="ok", offerte=4, migliore=base + delta)])


def test_statistiche_excel_csv_e_pulizia():
    rid = archivio.nuova_ricerca(Q, 30, 6, 1900, ["amazon"], controlli.predefiniti())
    _giri(rid, [200, 150, 100, 60, 20, 0, -30])
    s = statistiche.di_ricerca(rid)
    assert s["controlli"] == 7 and s["attuale"] == 1970.0 and s["record"] == 1970.0 and s["tendenza"]["euro_giorno"] < 0 and s["consiglio"]["tipo"] == "compra"
    assert s["tendenza"]["previsione_7g"] <= s["attuale"] * 1.25 and len(s["distribuzione"]) >= 1 and {x["nome"] for x in s["per_condizione"]} == {"nuovo", "usato"}
    assert {x["nome"] for x in s["ue"]} == {"Unione Europea", "Fuori dall'UE"}
    g = statistiche.generali()
    assert g["totale"] == 1 and g["con_prezzo"] == 1 and g["negozi_migliori"][0]["nome"] == "a.it"
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(report.excel(rid)))
    assert wb.sheetnames == ["Riepilogo", "Classifica", "Ultimo controllo", "Storico", "Siti"] and wb["Classifica"]["B2"].value == "a.it" and wb["Storico"].max_row == 8
    csv = report.csv_offerte(rid).decode("utf-8-sig")
    assert csv.startswith("controllo;valida;negozio") and csv.count("\n") >= 28
    # pulizia: le ricerche attive non si toccano mai; le concluse vecchie sì
    assert archivio.ricerche_vecchie(7) == []
    vecchia = archivio.nuova_ricerca("Vecchia", 1, 6, None, ["amazon"], {})
    con = archivio.connetti()
    con.execute("UPDATE ricerche SET creata=?, scadenza=?, ultimo_giro=?, stato='conclusa' WHERE id=?",
                ((datetime.now() - timedelta(days=90)).isoformat(),) * 2 + ((datetime.now() - timedelta(days=89)).isoformat(), vecchia))
    con.commit()
    assert [r["id"] for r in archivio.ricerche_vecchie(30)] == [vecchia] and archivio.elimina_vecchie(30) == 1 and archivio.ricerca(vecchia) is None and archivio.ricerca(rid) is not None


def test_siti_personali_e_importazione():
    s = siti.aggiungi_personale("Il mio negozio", "Il mio negozio", "https://www.negozio.it/cerca?q={q}")
    assert s.nome == "il_mio_negozio" and "il_mio_negozio" in siti.tutti() and siti.tutti()["il_mio_negozio"].personale
    for male in ("http://x.it/?q={q}", "https://x.it/senza-segnaposto", "https://localhost/?q={q}", "https://192.168.1.5/?q={q}", "https://sito.local/?q={q}"):
        with pytest.raises(ValueError):
            siti.aggiungi_personale("x", "x", male)
    siti.togli_personale("il_mio_negozio")
    assert "il_mio_negozio" not in siti.tutti()
    n, scarti = siti.importa_catalogo(json.dumps({"siti": [dict(nome="nuovo_sito", etichetta="Nuovo", modello="https://nuovo.it/s?q={q}", paese="de"), dict(nome="Brutto", modello="x")]}), "Mio Catalogo")
    assert n == 1 and scarti == ["Brutto"] and siti.tutti()["nuovo_sito"].paese == "de" and not siti.tutti()["nuovo_sito"].ue is False
    with pytest.raises(ValueError):
        siti.importa_catalogo("non json", "x")


def test_impostazioni_a_sezioni_compatibili_con_la_1x():
    (archivio.cartella() / "impostazioni.json").write_text(json.dumps({"aspetto": {"tema": "scuro", "accento": "indaco"}, "browser": {"schede": 6, "finestra": "fuori_schermo"},
                                                                       "orchestratore": {"sostituti": 4}, "notifiche": {"silenzio": "22-7"}, "ricerca": {"conferme_max": 99}}))
    v = impostazioni.carica()
    assert v["browser"]["schede"] == 6 and v["browser"]["modo"] == "invisibile" and v["orchestratore"]["sostituti"] == 4 and v["notifiche"]["silenzio"] == "22-7"
    assert v["aspetto"]["tema"] == "notte" and v["ricerca"]["conferme_max"] == 60                      # valore non ammesso: resta il predefinito
    assert impostazioni.salva({"aspetto": {"palette": "nova", "colore": "#FF8800"}, "ricerca": {"verifica_migliori": 5}})["aspetto"]["colore"] == "#ff8800"
    for male in ({"aspetto": {"palette": "arcobaleno"}}, {"browser": {"schede": 99}}, {"x": {"y": 1}}, {"notifiche": {"silenzio": "25-3"}}, {"aspetto": {"colore": "rosso"}}):
        with pytest.raises(ValueError):
            impostazioni.valida(male)
    assert sum(len(s["campi"]) for s in impostazioni.schema()) >= 38
    assert impostazioni.ripristina()["aspetto"]["palette"] == "cosmo"


def test_aggiornamento_da_zip_e_sicurezza():
    def zip_di(versione, extra=None):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("cacciaprezzi/prezzi.py", "# x")
            z.writestr("cacciaprezzi/cacciaprezzi/__init__.py", f'__version__ = "{versione}"\n')
            for k, v in (extra or {}).items():
                z.writestr(k, v)
        return b.getvalue()
    r = aggiornamento.esamina(zip_di("99.0.0"))
    assert r["piu_recente"] and r["versione"] == "99.0.0" and "prezzi.py" in r["file"]
    with pytest.raises(aggiornamento.ErroreAggiornamento):
        aggiornamento.esamina(b"non uno zip")
    with pytest.raises(aggiornamento.ErroreAggiornamento):
        aggiornamento.esamina(zip_di("2.0.0", {"cacciaprezzi/cacciaprezzi/../../fuori.py": "x"}))
    with pytest.raises(aggiornamento.ErroreAggiornamento):
        aggiornamento.esamina(zip_di("1.0.0") .replace(b"prezzi.py", b"altro.py"))


def test_migrazione_dalla_1x(tmp_path):
    db = sqlite3.connect(archivio.cartella() / "prezzi.db")
    db.executescript("""CREATE TABLE ricerche(id INTEGER PRIMARY KEY, query TEXT, creata TEXT, scadenza TEXT, ogni_ore REAL, prezzo_max REAL, fonti TEXT, ultimo_giro TEXT, stato TEXT, filtri TEXT);
      CREATE TABLE offerte(id INTEGER PRIMARY KEY, ricerca_id INT, giro TEXT, fonte TEXT, negozio TEXT, titolo TEXT, prezzo REAL, spedizione REAL, valuta TEXT, url TEXT, pertinenza REAL, affidabilita TEXT,
        gtin TEXT, disponibilita TEXT, prezzo_orig REAL, cambio REAL, extra_ue INT, importazione REAL, controlli TEXT, fiducia INT, condizione TEXT);
      CREATE TABLE esiti(ricerca_id INT, giro TEXT, fonte TEXT, esito TEXT, offerte INT, motore TEXT, migliore REAL);
      INSERT INTO ricerche VALUES(7,'Dyson V15','2026-11-01T10:00:00','2027-01-01T10:00:00',6,500,'amazon,google','2026-11-10T10:00:00','attiva','{"parole_esatte":true,"condizione":"nuovo","escludi":["cover"]}');
      INSERT INTO offerte(ricerca_id,giro,fonte,negozio,titolo,prezzo,spedizione,valuta,url,pertinenza,affidabilita,disponibilita,fiducia,condizione,importazione,extra_ue) VALUES
        (7,'2026-11-10T10:00:00','amazon','amazon.it','Dyson V15',480,0,'EUR','https://a.it/1',1.0,'verificata','disponibile',88,'nuovo',NULL,0),
        (7,'2026-11-10T10:00:00','amazon','amazon.com','Dyson V15',400,10,'USD','https://a.com/1',1.0,'media','',60,'nuovo',88.0,1),
        (7,'2026-11-10T10:00:00','google','x.it','Dyson cover',20,4,'EUR','https://x.it/2',0.3,'media','',50,'nuovo',NULL,0),
        (7,'2026-11-10T10:00:00','google','y.it','Dyson V15 anomalo',90,0,'EUR','https://y.it/2',1.0,'anomalo','',40,'nuovo',NULL,0);
      INSERT INTO esiti VALUES(7,'2026-11-10T10:00:00','amazon','ok',2,NULL,480);""")
    db.commit(); db.close()
    r = migrazione.importa()
    assert r["nuove"] == 1 and r["offerte"] == 4 and migrazione.importa()["nuove"] == 0                    # idempotente
    ric = archivio.tutte()[0]
    f = json.loads(ric["filtri"])
    assert ric["query"] == "Dyson V15" and ric["prezzo_max"] == 500 and f["esatta"] is True and f["escludi"] == ["cover"] and f["condizione"] == "nuovo"
    cl = classifica.di_ricerca(ric["id"])
    assert [(v["negozio"], v["totale"]) for v in cl["voci"]] == [("amazon.it", 480.0), ("amazon.com", 498.0)]    # 400 + 10 + 88 di IVA/dazi
    assert len(classifica.scartate(ric["id"])) == 2 and cl["voci"][0]["fiducia"] == 88


def test_orchestratore_sostituti_e_filtri_nel_giro(negozio, monkeypatch):
    """Un sito bloccato viene sostituito da uno dello stesso paese che funziona; un filtro scarta ma l'annuncio resta tra gli scartati."""
    base = negozio
    from cacciaprezzi.siti import Sito
    from cacciaprezzi import siti as S
    cat = [Sito("negozio", "Negozio Finto", base + "/negozio?q={q}"), Sito("bloccato", "Bloccato", base + "/bloccato?q={q}"), Sito("alternativo", "Alternativo", base + "/comparatore?q={q}", tipo="comparatore")]
    from tests.conftest import PAGINE
    PAGINE["/bloccato"] = "<html><body>captcha-delivery.com " + "x" * 400 + "</body></html>"
    monkeypatch.setattr(S, "CATALOGO", cat)
    archivio.registra_salute("alternativo", "ok")
    rid = archivio.nuova_ricerca(Q, 7, 6, None, ["negozio", "bloccato"], dict(controlli.predefiniti(), escludi=["gamma"]))
    cl = giro.esegui(rid, Motore(schede=2), log=lambda *a: None)
    tipi = [e["tipo"] for e in archivio.eventi_dopo(0)]
    assert "sostituti" in tipi and archivio.in_pausa("bloccato")
    assert any(e["sostituto"] for e in classifica.esiti_ultimo.__globals__["archivio"].connetti().execute("SELECT * FROM esiti WHERE ricerca_id=?", (rid,)).fetchall()) 
    nomi = {v["negozio"] for v in cl["voci"]}
    assert not any("gamma" in (v["titolo"] or "").lower() for v in cl["voci"])
    assert any("contiene «gamma»" in s["motivo"] for s in classifica.scartate(rid))
    assert all(v["fiducia"] and 5 <= v["fiducia"] <= 99 for v in cl["voci"])


def test_il_browser_di_base_non_ha_finestre(negozio):
    """Le ricerche non devono mai far aprire un browser: di base Chrome parte senza finestra (nemmeno con il vecchio «fuori_schermo» della 1.3)."""
    import asyncio
    m = Motore(schede=1)
    m.configura(impostazioni.carica())
    assert m.modo == "invisibile"
    m._avvia_ciclo()
    try:
        asyncio.run_coroutine_threadsafe(m._browser(), m._loop).result(60)
        pagina = m.browser(negozio + "/negozio?q=x")
        assert pagina.stato == 200
        async def agente():
            p = await m._contesto.new_page()
            try:
                return await p.evaluate("navigator.userAgent")
            finally:
                await p.close()
        ua = asyncio.run_coroutine_threadsafe(agente(), m._loop).result(30)
        assert "Headless" in ua                      # nessuna interfaccia grafica: né finestra né icona nel Dock
    finally:
        m.chiudi()


def test_connessione_chiusa_dal_browser_non_scrive_traceback(capsys):
    """Una connessione interrotta dal client (scheda chiusa, telefono che cambia rete) non è un errore da mostrare."""
    from cacciaprezzi import nucleo
    srv = nucleo.Server.__new__(nucleo.Server)
    try:
        raise ConnectionResetError(54, "Connection reset by peer")
    except ConnectionResetError:
        srv.handle_error(None, ("127.0.0.1", 1))
    assert "Traceback" not in capsys.readouterr().err

import os

import pytest

from cacciaprezzi import archivio, controlli, giro, impostazioni, nucleo
from cacciaprezzi.motore import Motore

from tests.conftest import browser_disponibile, lancia

pytestmark = pytest.mark.skipif(not browser_disponibile(), reason="Chromium non disponibile (playwright install chromium)")
sync_api = pytest.importorskip("playwright.sync_api")


def test_universo_schermate_impostazioni_e_filtri(negozio):
    rid = archivio.nuova_ricerca("Mac Studio M2 Pro 64 GB", 7, 6, 2300, ["negozio", "comparatore", "annunci"], controlli.predefiniti())
    giro.esegui(rid, Motore(schede=3), log=lambda *a: None)
    srv = nucleo.avvia(porta=0, log=lambda *a: None, pianificatore_attivo=False)
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    try:
        with sync_api.sync_playwright() as p:
            b = lancia(p)
            for w, h in ((1366, 860), (390, 844)):
                pg = b.new_page(viewport={"width": w, "height": h})
                errori = []
                pg.on("pageerror", lambda e: errori.append(str(e)))
                pg.on("console", lambda m: errori.append(m.text) if m.type == "error" else None)
                pg.goto(base)
                pg.locator(f'.pianeta[data-id="{rid}"]').wait_for()
                assert "1.990,00" in pg.locator(f'.pianeta[data-id="{rid}"] .etichetta').inner_text()
                # ---- missione: podio, tutte le offerte con i controlli di fiducia, analisi, scartati
                pg.locator(f'.pianeta[data-id="{rid}"]').click(force=True)
                pg.locator(".podio .p1 .medaglia.oro").wait_for()
                pg.wait_for_timeout(1300)
                sync_api.expect(pg.locator(".sat")).to_have_count(3)      # aspetta che il disegno si assesti (sotto carico può arrivare in due tempi)
                assert "1.990,00" in pg.locator(".prezzone .cifra").inner_text() and pg.locator(".scartate li").count() >= 4
                pg.locator("#missione table.tab, #missione .carta").first.wait_for()
                pg.locator("#missione .fiducia").first.click()
                pg.locator("#missione .controlli-lista li").first.wait_for()
                assert "Corrispondenza" in pg.locator("#missione .controlli-lista").inner_text()
                pg.locator("#missione .consiglio").wait_for()
                assert pg.locator("#missione a[href*='/excel']").count() == 1
                pg.locator("#missione button:has-text('Modifica')").click()
                pg.locator("#finestra [placeholder^='€ (vuoto']").fill("1800")
                pg.locator("#finestra button:has-text('Salva')").first.click()
                pg.wait_for_timeout(700)
                assert archivio.ricerca(rid)["prezzo_max"] == 1800
                pg.keyboard.press("Escape")
                assert pg.locator("#missione").is_hidden()
                # ---- tutte le schermate dal menu
                if w > 900:
                    for v in ("vetrina", "ricerche", "statistiche", "medagliere", "siti", "verifiche", "archivio", "impostazioni", "guida"):
                        pg.click(f'#dock a[data-v="{v}"]')
                        pg.locator("#schermata:not([hidden]) #sch-titolo").wait_for()
                        pg.locator("#sch-corpo > *").first.wait_for(state="attached")
                        assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), v
                    pg.goto(base + "#/vetrina"); pg.locator(".vscheda").first.wait_for()
                    assert "Mac Studio" in pg.locator(".vs-titolo").first.inner_text()
                    pg.goto(base + "#/ricerche"); pg.locator("#sch-corpo table.tab tbody tr").first.wait_for()
                    pg.fill("#sch-corpo input[type=search]", "zzz"); assert pg.locator("#sch-corpo table.tab").count() == 0
                    pg.goto(base + "#/statistiche"); pg.locator(".griglia-kpi").wait_for()
                    pg.select_option("#sch-corpo select", str(rid)); pg.locator("#sch-corpo .consiglio").wait_for()
                    pg.goto(base + "#/siti"); pg.locator(".scheda-sito").first.wait_for()
                    assert pg.locator(".scheda-sito").count() == 3                 # in questa prova il catalogo ha solo i 3 siti finti
                    pg.click("button:has-text('Aggiungi un sito')")
                    pg.fill("[aria-label='Nome del sito']", "Prova Negozio"); pg.fill("[aria-label='Indirizzo di ricerca']", "https://prova.example/s?q={q}")
                    pg.click("#finestra button:has-text('Aggiungi')"); pg.wait_for_timeout(700)
                    assert "prova_negozio" in nucleo.siti.tutti()
                    # ---- impostazioni: cambio palette e tema → si applicano subito e si salvano
                    pg.goto(base + "#/impostazioni/aspetto"); pg.locator(".palette").wait_for()
                    pg.click(".palette button:has-text('Nova')"); pg.wait_for_timeout(600)
                    assert pg.evaluate("document.documentElement.dataset.palette") == "nova" and impostazioni.v("aspetto", "palette") == "nova"
                    pg.select_option("select[aria-label='Tema']", label="Alba"); pg.wait_for_timeout(600)
                    assert pg.evaluate("document.documentElement.dataset.tema") == "alba" and impostazioni.v("aspetto", "tema") == "alba"
                    pg.click(".imp-menu button:has-text('Ricerca')"); pg.locator("select[aria-label='Descrizioni da leggere per controllo']").wait_for()
                    pg.select_option("select[aria-label='Descrizioni da leggere per controllo']", label="120"); pg.wait_for_timeout(600)
                    assert impostazioni.v("ricerca", "conferme_max") == 120
                    pg.locator(".riga-imp [aria-label^='Ripristina']").first.wait_for()                  # il ↺ compare solo accanto ai valori cambiati
                    pg.locator(".riga-imp [aria-label^='Ripristina']").first.click(); pg.wait_for_timeout(600)
                    assert impostazioni.v("ricerca", "conferme_max") == 60
                    impostazioni.ripristina()
                # ---- console: tutti i filtri e il lancio
                pg.goto(base + "#/")
                pg.locator("#schermata[hidden]").wait_for(state="attached")
                pg.click("#tab-nuova" if w <= 700 else "#apri-rotta")           # sul telefono i filtri stanno nel foglio «Nuova ricerca»
                for campo in ("#f-min", "#f-max", "#f-sped", "#f-fid", "#f-cond", "#f-area", "#f-extra", "#f-includi", "#f-escludi", "#f-siti-apri", "#f-esatta", "#f-descr", "#f-disp"):
                    assert pg.locator(campo).is_visible(), campo
                pg.fill("#prodotto", "Dyson V15 Detect")
                pg.fill("#f-escludi", "cover, rotto"); pg.select_option("#f-cond", "nuovo")
                pg.click("#lancia")
                pg.locator("#missione:not([hidden]) h2").wait_for()
                assert "Dyson V15 Detect" in pg.locator("#missione h2").inner_text()
                nuova = [r for r in archivio.tutte() if r["query"] == "Dyson V15 Detect"][0]
                import json
                f = json.loads(nuova["filtri"])
                assert f["condizione"] == "nuovo" and f["escludi"] == ["cover", "rotto"] and f["esatta"] is True and f["descrizione"] is True          # la ricerca esatta è accesa di base
                assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                assert not errori, errori
                pg.close()
                archivio.elimina(nuova["id"])
            b.close()
    finally:
        srv.chiuso = True
        srv.shutdown()

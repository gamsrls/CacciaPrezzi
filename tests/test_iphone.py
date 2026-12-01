"""L'interfaccia su iPhone: barra a schede, fogli dal basso, aree sicure (notch e Dynamic Island), bersagli da 44 punti, niente scroll laterale."""
import json

import pytest

from cacciaprezzi import archivio, controlli, giro, nucleo
from cacciaprezzi.motore import Motore
from tests.conftest import browser_disponibile, lancia

pytestmark = pytest.mark.skipif(not browser_disponibile(), reason="Chromium non disponibile (playwright install chromium)")
sync_api = pytest.importorskip("playwright.sync_api")
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
MODELLI = [(393, 852), (430, 932), (375, 667)]            # iPhone 15/16, 15 Pro Max/16 Pro Max, SE


def test_iphone(negozio):
    rid = archivio.nuova_ricerca("Mac Studio M2 Pro 64 GB", 7, 6, 2300, ["negozio", "comparatore", "annunci"], controlli.predefiniti())
    giro.esegui(rid, Motore(schede=3), log=lambda *a: None)
    srv = nucleo.avvia(porta=0, log=lambda *a: None, pianificatore_attivo=False)
    base = f"http://127.0.0.1:{srv.server_address[1]}/?sim=iphone"
    try:
        with sync_api.sync_playwright() as p:
            b = lancia(p)
            for w, h in MODELLI:
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=UA)
                pg = ctx.new_page()
                errori = []
                pg.on("pageerror", lambda e: errori.append(str(e)))
                pg.on("console", lambda m: errori.append(m.text) if m.type == "error" else None)
                pg.goto(base)
                pg.locator(f'.pianeta[data-id="{rid}"]').wait_for()
                # ---- barra a schede: visibile, in basso, sopra la barra di Home, bersagli da almeno 44 punti
                assert pg.locator("#tabbar").is_visible() and pg.locator("#dock").is_hidden()
                r = pg.locator("#tabbar").bounding_box()
                assert abs(r["y"] + r["height"] - h) <= 1 and r["height"] >= 50 + 34
                for el in pg.locator("#tabbar a, #tabbar button").all():
                    bb = el.bounding_box()
                    assert bb["width"] >= 44 and bb["height"] >= 44, el.inner_text()
                # ---- Dynamic Island: niente di importante nei primi 59 punti
                assert pg.locator(".marchio").bounding_box()["y"] >= 59
                # ---- i pianeti stanno tra la barra in alto e la barra a schede, e si toccano con il dito (≥ 44 punti)
                bb = pg.locator(f'.pianeta[data-id="{rid}"] .globo').bounding_box()
                assert bb["width"] >= 44 and r["y"] > bb["y"] + bb["height"] - 4
                # ---- «+» apre il foglio Nuova ricerca SOPRA al velo; tastiera: il campo è a 16px (niente zoom automatico di Safari)
                pg.tap("#tab-nuova")
                pg.locator("#console.aperto").wait_for()
                pg.wait_for_timeout(500)
                assert pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#prodotto')).fontSize)") >= 16
                for campo in ("#f-min", "#f-max", "#f-cond", "#f-area", "#f-esatta"):
                    assert pg.locator(campo).is_visible(), campo
                assert pg.evaluate("(() => { const e = document.elementFromPoint(innerWidth / 2, innerHeight - 40); return !!e.closest('#console'); })()")
                pg.fill("#prodotto", "Dyson V15 Detect")
                pg.tap("#lancia")
                pg.locator("#missione:not([hidden]) h2").wait_for()
                assert "Dyson V15 Detect" in pg.locator("#missione h2").inner_text()
                assert not pg.locator("#console").evaluate("e => e.classList.contains('aperto')")
                nuova = [x for x in archivio.tutte() if x["query"] == "Dyson V15 Detect"][0]
                assert json.loads(nuova["filtri"])["esatta"] is True
                archivio.elimina(nuova["id"])
                # ---- la missione è a tutto schermo, le offerte sono schede (non una tabella a 7 colonne)
                pg.goto(base + f"#/pianeta/{rid}")
                pg.locator(".podio .p1 .medaglia.oro").wait_for()
                pg.locator("#missione .carta").first.wait_for()
                assert pg.locator("#missione table.tab").count() == 0 and pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                pg.locator("#missione .fiducia").first.tap()
                pg.locator("#missione .controlli-lista li").first.wait_for()
                pg.keyboard.press("Escape")
                # ---- foglio «Altro» e navigazione
                pg.goto(base + "#/")
                pg.tap("#tab-altro")
                pg.locator("#altro.aperto").wait_for()
                pg.tap("#altro a[href='#/impostazioni']")
                pg.locator("#schermata:not([hidden]) .imp-menu").wait_for()
                assert pg.locator(".imp-menu button").count() >= 10 and pg.locator(".imp-corpo").count() == 0     # prima l'elenco, come in Impostazioni di iOS
                pg.tap(".imp-menu button:has-text('Aspetto')")
                pg.locator(".imp-indietro").wait_for()
                assert pg.locator(".palette").is_visible()
                pg.tap(".palette button:has-text('Nova')")
                pg.locator("html[data-palette='nova']").wait_for(state="attached")
                for rotta in ("vetrina", "ricerche", "statistiche", "siti", "verifiche", "archivio", "guida", "medagliere"):
                    pg.goto(base + "#/" + rotta)
                    pg.locator("#sch-corpo > *").first.wait_for(state="attached")
                    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (rotta, w)
                pg.goto(base + "#/ricerche")
                pg.locator("#sch-corpo .carta").first.wait_for()
                assert pg.locator("#sch-corpo table.tab").count() == 0
                assert not errori, errori
                ctx.close()
            b.close()
    finally:
        srv.chiuso = True
        srv.shutdown()

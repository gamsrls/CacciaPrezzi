"""Il motore: apre le pagine. Prima una richiesta semplice (per i siti che la accettano), poi un vero Chrome.

Un solo browser per tutto il nucleo, con più schede in parallelo e un ritmo «umano» per singolo sito. Chrome resta fuori dallo
schermo (solo se lo scegli) o, di base, senza nessuna finestra. Banner dei cookie: un clic su «Accetta». I CAPTCHA non si
risolvono e non si aggirano: il sito va in pausa e si riprova più tardi.
"""
from __future__ import annotations

import asyncio
import os
import random
import re
import shutil
import sys
import threading
import time
import urllib.request
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

from . import archivio

AGENTE = "Mozilla/5.0 (compatible; CacciaPrezzi/2.0; uso personale)"
from .eredita.blocchi import errore_di_rete, motivo_blocco, schermata_consenso  # riconoscitore collaudato nella 1.x (DataDome, Cloudflare, idealo, Amazon, Google…)
ACCETTA = r"""() => {
  const parole = /^(accetta|accetta tutt[io]|accetto|accept all|accept|alle akzeptieren|akzeptieren|tout accepter|accepter|aceptar|aceptar todo|ok|consenti|agree|i agree|allow all)$/i;
  for (const b of document.querySelectorAll('button, [role=button], a.button, input[type=submit]')) {
    const t = (b.innerText || b.value || '').trim();
    if (t && t.length < 30 && parole.test(t) && b.offsetParent !== null) { b.click(); return true; }
  }
  return false;
}"""


RIFIUTA = r"""() => {
  const parole = /^(rifiuta|rifiuta tutto|rifiuta tutti|solo necessari|solo essenziali|reject all|reject|decline|alle ablehnen|ablehnen|tout refuser|refuser|rechazar|rechazar todo)$/i;
  for (const b of document.querySelectorAll('button, [role=button], a.button, input[type=submit]')) {
    const t = (b.innerText || b.value || '').trim();
    if (t && t.length < 30 && parole.test(t) && b.offsetParent !== null) { b.click(); return true; }
  }
  return false;
}"""


@dataclass
class Pagina:
    url: str
    html: str
    stato: Optional[int] = None
    blocco: Optional[str] = None


def percorso_chrome() -> Optional[str]:
    candidati = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                 os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe")]
    for c in candidati:
        if os.path.exists(c):
            return c
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(n)
        if p:
            return p
    return os.environ.get("CHROMIUM_PATH") or None


class Motore:
    def __init__(self, schede: int = 4, log=print):
        self.schede, self.log = schede, log
        self.pausa, self.blocca, self.banner, self.popup, self.modo, self.chiudi_dopo = (3, 6), True, "accetta", True, "invisibile", 600
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._contesto = None
        self._pw = None
        self._sem = None
        self._ultimo: dict = {}
        self._lock = threading.Lock()
        self.ultimo_uso = time.time()

    def configura(self, cfg: dict):
        """Rilegge le impostazioni del browser (si applicano al controllo successivo; la finestra/modalità al riavvio del browser)."""
        b = cfg["browser"]
        self.schede, self.blocca, self.banner, self.popup = b["schede"], b["blocca_risorse"], b["banner"], b["chiudi_popup"]
        self.pausa = (min(b["pausa_min"], b["pausa_max"]), max(b["pausa_min"], b["pausa_max"]))
        self.chiudi_dopo = b["chiudi_dopo_min"] * 60
        if b["modo"] != self.modo and self._contesto is not None:
            self.chiudi()
        self.modo = b["modo"]

    # ---------------------------------------------------------------- richiesta semplice
    def http(self, url: str, timeout: float = 20) -> Pagina:
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "it-IT,it;q=0.9,en;q=0.6"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                html = r.read(4_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
                return Pagina(r.geturl(), html, r.status, motivo_blocco(html, r.status))
        except urllib.error.HTTPError as e:
            html = e.read(200_000).decode("utf-8", "replace") if e.fp else ""
            return Pagina(url, html, e.code, motivo_blocco(html, e.code) or f"HTTP {e.code}")

    # ---------------------------------------------------------------- browser
    def _avvia_ciclo(self):
        if self._loop:
            return
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True, name="browser")
        self._thread.start()

    async def _browser(self):
        if self._contesto is not None:
            return self._contesto
        from playwright.async_api import async_playwright
        self._pw = await async_playwright().start()
        # Di base NESSUNA finestra: le ricerche non devono mai far comparire un browser. Solo se lo scegli («Fuori schermo») parte un Chrome con finestra.
        visibile = self.modo == "fuori_schermo" and (sys.platform == "darwin" or os.name == "nt" or (sys.platform.startswith("linux") and bool(os.environ.get("DISPLAY"))))
        argomenti = ["--disable-notifications", "--deny-permission-prompts", "--no-first-run", "--no-default-browser-check",
                     "--disable-background-timer-throttling", "--disable-renderer-backgrounding"]
        if visibile:
            argomenti += ["--window-position=-32000,-32000", "--window-size=1280,900"]
        opz = dict(user_data_dir=str(archivio.cartella() / "profilo-browser"), headless=not visibile, args=argomenti,
                   locale="it-IT", viewport={"width": 1280, "height": 900})
        chrome = percorso_chrome()
        if chrome:
            opz["executable_path"] = chrome
        if sys.platform.startswith("linux") and os.geteuid() == 0:
            argomenti.append("--no-sandbox")
        self._contesto = await self._pw.chromium.launch_persistent_context(**opz)
        if self.blocca:
            await self._contesto.route(re.compile(r"\.(png|jpe?g|gif|webp|avif|mp4|webm|woff2?|ttf)(\?|$)", re.I), lambda r: r.abort())
        self._sem = asyncio.Semaphore(self.schede)
        return self._contesto

    async def _apri(self, url: str) -> Pagina:
        ctx = await self._browser()
        async with self._sem:
            pg = await ctx.new_page()
            pg.on("dialog", lambda d: asyncio.ensure_future(d.dismiss()))
            try:
                r = await pg.goto(url, wait_until="domcontentloaded", timeout=45000)
                await pg.wait_for_timeout(1800 + random.randint(0, 900))
                for _ in range(2 if self.popup else 0):
                    try:
                        if not await pg.evaluate(ACCETTA if self.banner == "accetta" else RIFIUTA):
                            break
                        await pg.wait_for_timeout(1300)
                    except Exception:
                        break
                html = await pg.content()
                rete = errore_di_rete(html, pg.url)
                if rete:
                    raise RuntimeError(f"sito non raggiungibile ({rete}): controlla la connessione")
                blocco = "consenso cookie non accettato" if schermata_consenso(html) else motivo_blocco(html, r.status if r else None)
                if blocco in ("Cloudflare",):            # «un attimo…»: spesso si sblocca da sola
                    for _ in range(6):
                        await pg.wait_for_timeout(2000)
                        html = await pg.content()
                        blocco = motivo_blocco(html, None)
                        if not blocco:
                            break
                if not blocco:
                    await pg.mouse.wheel(0, 2400)
                    await pg.wait_for_timeout(900)
                    html = await pg.content()
                return Pagina(pg.url, html, r.status if r else None, blocco)
            finally:
                await pg.close()

    def browser(self, url: str, timeout: float = 90) -> Pagina:
        self._avvia_ciclo()
        self.ultimo_uso = time.time()
        return asyncio.run_coroutine_threadsafe(self._apri(url), self._loop).result(timeout)

    def _turno(self, url: str):
        """Ritmo per sito: tra due pagine dello stesso dominio passano almeno 3-6 secondi."""
        dom = urlparse(url).netloc
        while True:
            with self._lock:
                attesa = self._ultimo.get(dom, 0) - time.time()
                if attesa <= 0:
                    self._ultimo[dom] = time.time() + random.uniform(*self.pausa)
                    return
            time.sleep(min(attesa, 1.0))

    def apri(self, url: str, prima_http: bool = False) -> Pagina:
        self._turno(url)
        if prima_http or os.environ.get("CACCIAPREZZI_SOLO_HTTP") == "1":
            try:
                p = self.http(url)
                if os.environ.get("CACCIAPREZZI_SOLO_HTTP") == "1" or (not p.blocco and len(p.html) > 3000):
                    return p
            except Exception as e:
                self.log(f"richiesta semplice non riuscita ({e}), uso il browser")
        return self.browser(url)

    def chiudi_se_inattivo(self, secondi: float = 0):
        """Il browser si chiude da solo dopo un po' senza lavoro (impostazione): niente Chrome acceso inutilmente."""
        secondi = secondi or self.chiudi_dopo
        if secondi and self._contesto is not None and time.time() - self.ultimo_uso > secondi:
            self.chiudi()

    def chiudi(self):
        if self._loop and self._contesto is not None:
            async def fine():
                try:
                    await self._contesto.close()
                    await self._pw.stop()
                except Exception:
                    pass
            try:
                asyncio.run_coroutine_threadsafe(fine(), self._loop).result(30)
            except Exception:
                pass
        self._contesto = None

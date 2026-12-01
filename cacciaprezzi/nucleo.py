"""Il NUCLEO: un solo processo sempre acceso che contiene tutto.

  ┌───────────── nucleo ─────────────┐
  │ pianificatore ──► giro ──► motore │──► siti
  │        │             │            │
  │        └──► flusso (eventi) ◄─────┘
  │                 │                 │
  │   server HTTP + SSE ──► interfaccia (si aggiorna da sola, senza ricaricare)
  └──────────────────────────────────┘

Niente pianificatori del sistema operativo da installare: finché il nucleo è acceso (Mac mini, NAS, PC) le ricerche vanno avanti.
L'interfaccia non chiede «ci sono novità?» ogni pochi secondi: riceve il flusso degli eventi (Server-Sent Events) in diretta.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import traceback
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse

from . import __version__, archivio, classifica, controlli, giro, impostazioni, migrazione, report, siti, statistiche
from .eredita import aggiornamento
from .eredita import valute as valute_1x
from .motore import Motore, percorso_chrome

WEB = Path(__file__).resolve().parent / "web"
PORTA = int(os.environ.get("CACCIAPREZZI_PORTA", "47615"))
STATICI = {"/cosmo.js": "text/javascript; charset=utf-8", "/schermate.js": "text/javascript; charset=utf-8", "/iphone.js": "text/javascript; charset=utf-8", "/icona-180.png": "image/png", "/favicon.svg": "image/svg+xml", "/icona.ico": "image/x-icon", "/icona.png": "image/png", "/cosmo.css": "text/css; charset=utf-8", "/icona.svg": "image/svg+xml",
           "/icona-192.png": "image/png", "/icona-512.png": "image/png", "/manifest.webmanifest": "application/manifest+json"}
DURATE = (1, 3, 7, 14, 30, 60)
TAILSCALE = (ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48"))


class Errore(Exception):
    def __init__(self, msg: str, codice: int = 400):
        super().__init__(msg)
        self.codice = codice


# ================================================================ pianificatore
class Pianificatore(threading.Thread):
    """Controlla ogni 15 secondi quali ricerche sono «in scadenza» e le esegue una alla volta (gentili con i siti)."""

    def __init__(self, log=print):
        super().__init__(daemon=True, name="pianificatore")
        self.log = log
        self.coda: "queue.Queue[int]" = queue.Queue()
        self.in_corso: Optional[int] = None
        self.ferma = threading.Event()
        self.motore = Motore(schede=impostazioni.v("browser", "schede"), log=log)
        self.motore.configura(impostazioni.carica())
        self._ultimo_allarme = archivio.ultimo_evento()
        self._manutenzione = 0.0

    def subito(self, rid: int):
        self.coda.put(rid)

    def _dovute(self):
        ora = datetime.now()
        for r in archivio.tutte():
            if r["stato"] != "attiva":
                continue
            if archivio.stato_effettivo(r, ora) == "conclusa":
                archivio.imposta_stato(r["id"], "conclusa")
                archivio.evento("conclusa", r["id"], query=r["query"])
                continue
            if not r["ultimo_giro"] or datetime.fromisoformat(r["ultimo_giro"]) + timedelta(hours=r["ogni_ore"]) <= ora:
                yield r["id"]

    def run(self):
        while not self.ferma.is_set():
            try:
                rid = None
                try:
                    rid = self.coda.get(timeout=15)
                except queue.Empty:
                    rid = next(self._dovute(), None)
                if rid is not None and archivio.ricerca(rid) is not None:
                    self.motore.configura(impostazioni.carica())
                    self.in_corso = rid
                    try:
                        giro.esegui(rid, self.motore, self.log)
                    except Exception as e:
                        archivio.evento("errore", rid, messaggio=f"{type(e).__name__}: {e}"[:300])
                        self.log(traceback.format_exc())
                    finally:
                        self.in_corso = None
                        archivio.evento("riposo", rid)
                self._notifiche()
                self.motore.chiudi_se_inattivo()
                if time.time() - self._manutenzione > 86400:
                    self._manutenzione = time.time()
                    archivio.manutenzione()
                    gg = impostazioni.v("archivio", "ritenzione_giorni")
                    if gg:
                        n = archivio.elimina_vecchie(gg)
                        if n:
                            archivio.evento("pulizia", None, ricerche=n)
            except Exception:
                self.log(traceback.format_exc())
                time.sleep(5)

    def _notifiche(self):
        nuovi = [e for e in archivio.eventi_dopo(self._ultimo_allarme, 500)]
        if nuovi:
            self._ultimo_allarme = nuovi[-1]["id"]
        n = impostazioni.carica()["notifiche"]
        if not n["attive"]:
            return
        for e in nuovi:
            if e["tipo"] == "allarme":
                d = e["dati"]
                if n["solo_sotto_massimo"] and d.get("solo_record"):
                    continue
                notifica("CacciaPrezzi 🚀", f"{d['query']}: {d['migliore']:.2f} € su {d['negozio']} ({d['motivo']})", n["suono"] and not in_silenzio(n["silenzio"]))


def in_silenzio(fascia: str, ora: Optional[int] = None) -> bool:
    a, b = (int(x) for x in fascia.split("-"))
    h = datetime.now().hour if ora is None else ora
    return a != b and ((a <= h < b) if a < b else (h >= a or h < b))


def notifica(titolo: str, testo: str, suono: bool = True):
    try:
        if sys.platform == "darwin":
            t = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.Popen(["osascript", "-e", f'display notification "{t(testo)}" with title "{t(titolo)}"' + (' sound name "Glass"' if suono else "")])
        elif os.name == "nt":
            subprocess.Popen(["powershell", "-NoProfile", "-Command", f"[console]::beep(880,200)"], creationflags=0x08000000)
    except Exception:
        pass


# ================================================================ dati per l'interfaccia
def _rete_file() -> Path:
    return archivio.cartella() / "rete.json"


def rete_cfg() -> dict:
    try:
        return json.loads(_rete_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def pubbliche() -> dict:
    return dict(valori=impostazioni.carica(), codice_impostato=bool(rete_cfg().get("hash")))


def universo(p: Pianificatore) -> dict:
    """Tutte le ricerche come pianeti: prezzo, podio, tendenza, prossimo controllo."""
    ora = datetime.now()
    pianeti = []
    for r in archivio.tutte():
        cl = classifica.di_ricerca(r["id"], limite=3)
        stato = archivio.stato_effettivo(r, ora)
        prossimo = None
        if stato == "attiva":
            prossimo = (datetime.fromisoformat(r["ultimo_giro"]) + timedelta(hours=r["ogni_ore"])).isoformat() if r["ultimo_giro"] else ora.isoformat()
        f = controlli.pulisci_filtri(json.loads(r["filtri"] or "{}"))
        pianeti.append(dict(id=r["id"], query=r["query"], stato=stato, creata=r["creata"], scadenza=r["scadenza"], ogni_ore=r["ogni_ore"],
                            prezzo_max=r["prezzo_max"], filtri=controlli.riassunto(f), siti=len([x for x in (r["fonti"] or "").split(",") if x]),
                            prossimo=prossimo, in_corso=p.in_corso == r["id"], podio=cl["voci"], mediana=cl["mediana"], record=cl["record"],
                            risparmio_pct=cl["risparmio_pct"], variazione_pct=cl["variazione_pct"], controlli=cl["controlli"],
                            partecipanti=cl["partecipanti"], serie=[s["minimo"] for s in cl["serie"]][-24:], nota=r["nota"],
                            sotto=bool(r["prezzo_max"] and cl["voci"] and cl["voci"][0]["totale"] <= r["prezzo_max"])))
    return dict(pianeti=pianeti, in_corso=p.in_corso, versione=__version__, ultimo_evento=archivio.ultimo_evento(), impostazioni=pubbliche(),
                prova=PROVA["stato"])


def elenco_siti() -> list:
    sal = archivio.salute()
    out = []
    for s in siti.tutti().values():
        h = sal.get(s.nome) or {}
        pausa = archivio.in_pausa(s.nome)
        out.append(dict(nome=s.nome, etichetta=s.etichetta, paese=s.paese, paese_nome=siti.PAESI.get(s.paese, s.paese), tipo=s.tipo, categoria=s.categoria,
                        valuta=s.valuta, ue=s.ue, sperimentale=s.sperimentale, personale=s.personale, dominio=s.dominio(), pausa=pausa,
                        ultimo_ok=h.get("ultimo_ok"), blocchi=h.get("blocchi", 0), nota=h.get("nota"),
                        stato="pausa" if pausa else (h.get("ultimo_esito") or "nuovo")))
    return out


def _numero(v, nome="Prezzo"):
    if v in (None, ""):
        return None
    try:
        v = float(str(v).replace(",", "."))
    except ValueError:
        raise Errore(f"{nome} non valido.")
    if not 0 < v < 1e7:
        raise Errore(f"{nome} non valido.")
    return v


def crea_ricerca(dati: dict, p: Pianificatore) -> int:
    prodotto = re.sub(r"\s+", " ", str(dati.get("prodotto") or "")).strip()
    if not 3 <= len(prodotto) <= 120:
        raise Errore("Scrivi il prodotto (da 3 a 120 caratteri).")
    giorni = dati.get("giorni", impostazioni.v("ricerca", "giorni"))
    if giorni not in DURATE:
        raise Errore("Durata non valida.")
    ogni = dati.get("ogni_ore", impostazioni.v("ricerca", "ogni_ore"))
    if not isinstance(ogni, (int, float)) or isinstance(ogni, bool) or not 1 <= ogni <= 48:
        raise Errore("Frequenza non valida (da 1 a 48 ore).")
    attive = len([r for r in archivio.tutte() if archivio.stato_effettivo(r) == "attiva"])
    if attive >= impostazioni.v("archivio", "max_ricerche_attive"):
        raise Errore(f"Hai già {attive} ricerche attive (il limite è nelle Impostazioni → Archivio): ferma o elimina qualcuna.")
    g = dict(dati.get("filtri") or {})
    g["prezzo_min"] = dati.get("prezzo_min", g.get("prezzo_min"))
    filtri = controlli.pulisci_filtri(g)
    cat = siti.tutti()
    fonti = [n for n in (dati.get("fonti") or [n for n, s in cat.items() if not s.sperimentale]) if n in cat]
    if not fonti:
        raise Errore("Scegli almeno un sito.")
    rid = archivio.nuova_ricerca(prodotto, giorni, float(ogni), _numero(dati.get("prezzo_max")), fonti, filtri)
    archivio.evento("nuova", rid, query=prodotto)
    p.subito(rid)
    return rid


def modifica_ricerca(rid: int, dati: dict):
    """Cambia l'avviso sotto il quale ti segnalo il prezzo, la frequenza e/o allunga la durata."""
    r = archivio.ricerca(rid)
    if r is None:
        raise Errore("Ricerca non trovata.", 404)
    con = archivio.connetti()
    if "prezzo_max" in dati:
        con.execute("UPDATE ricerche SET prezzo_max=? WHERE id=?", (_numero(dati["prezzo_max"]), rid))
    if "ogni_ore" in dati:
        o = dati["ogni_ore"]
        if not isinstance(o, (int, float)) or isinstance(o, bool) or not 1 <= o <= 48:
            raise Errore("Frequenza non valida (da 1 a 48 ore).")
        con.execute("UPDATE ricerche SET ogni_ore=? WHERE id=?", (float(o), rid))
    if dati.get("estendi_giorni"):
        if dati["estendi_giorni"] not in DURATE:
            raise Errore("Durata non valida.")
        base = max(datetime.fromisoformat(r["scadenza"]), datetime.now())
        con.execute("UPDATE ricerche SET scadenza=?, stato='attiva' WHERE id=?", ((base + timedelta(days=dati["estendi_giorni"])).replace(microsecond=0).isoformat(), rid))
    if "fonti" in dati:
        cat = siti.tutti()
        fonti = [n for n in dati["fonti"] if n in cat]
        if not fonti:
            raise Errore("Scegli almeno un sito.")
        con.execute("UPDATE ricerche SET fonti=? WHERE id=?", (",".join(fonti), rid))
    if "filtri" in dati:
        con.execute("UPDATE ricerche SET filtri=? WHERE id=?", (json.dumps(controlli.pulisci_filtri(dati["filtri"]), ensure_ascii=False), rid))
    con.commit()
    archivio.evento("modificata", rid)


def duplica_ricerca(rid: int, p: Pianificatore) -> int:
    r = archivio.ricerca(rid)
    if r is None:
        raise Errore("Ricerca non trovata.", 404)
    nuova = archivio.nuova_ricerca(r["query"], 7, r["ogni_ore"], r["prezzo_max"], (r["fonti"] or "").split(","), json.loads(r["filtri"] or "{}"))
    archivio.evento("nuova", nuova, query=r["query"])
    p.subito(nuova)
    return nuova


def dettaglio(rid: int) -> dict:
    r = archivio.ricerca(rid)
    if r is None:
        raise Errore("Ricerca non trovata.", 404)
    f = controlli.pulisci_filtri(json.loads(r["filtri"] or "{}"))
    return dict(id=rid, query=r["query"], stato=archivio.stato_effettivo(r), prezzo_max=r["prezzo_max"], filtri=f, filtri_testo=controlli.riassunto(f),
                fonti=[n for n in (r["fonti"] or "").split(",") if n], classifica=classifica.di_ricerca(rid), esiti=classifica.esiti_ultimo(rid),
                scartate=classifica.scartate(rid), offerte=classifica.offerte_ultimo(rid), ultimo_giro=r["ultimo_giro"], ogni_ore=r["ogni_ore"],
                scadenza=r["scadenza"], creata=r["creata"], nota=r["nota"])


# ---------------------------------------------------------------- prova dei siti
PROVA = dict(stato=None)
ESEMPI = {"elettronica": "televisore 55 pollici", "casa e bricolage": "trapano avvitatore", "moda": "scarpe da ginnastica", "generale": "aspirapolvere senza filo",
          "usato": "iphone 13", "comparatori": "aspirapolvere senza filo", "libri e media": "il nome della rosa", "sport": "scarpe da corsa"}


def prova_siti(p: Pianificatore, nomi: Optional[list] = None):
    """Una ricerca di esempio su ogni sito (o su quelli scelti), in background: dice quali funzionano davvero sul tuo computer."""
    if PROVA["stato"] and PROVA["stato"].get("in_corso"):
        raise Errore("Una prova è già in corso.", 409)
    cat = siti.tutti()
    scelti = [n for n in (nomi or list(cat)) if n in cat]
    PROVA["stato"] = dict(in_corso=True, fatti=0, totale=len(scelti), ok=0, blocchi=0, vuoti=0)

    def lavora(n):
        s = cat[n]
        try:
            pag = p.motore.apri(s.url(ESEMPI.get(s.categoria, "aspirapolvere senza filo")), s.prima_http)
            trovate = siti.leggi(s, pag.html, pag.url) if not pag.blocco or len(pag.html) > 30000 else []
            if pag.blocco and len(trovate) < 3:
                archivio.registra_salute(n, "blocco", pag.blocco)
                esito, nota = "blocco", pag.blocco
            elif trovate:
                archivio.registra_salute(n, "ok")
                esito, nota = "ok", f"{len(trovate)} annunci"
            else:
                archivio.registra_salute(n, "vuoto", "nessun annuncio letto")
                esito, nota = "vuoto", "nessun annuncio letto"
        except Exception as e:
            archivio.registra_salute(n, "errore", str(e)[:150])
            esito, nota = "errore", str(e)[:100]
        st = PROVA["stato"]
        st["fatti"] += 1
        st["ok"] += esito == "ok"
        st["blocchi"] += esito == "blocco"
        st["vuoti"] += esito in ("vuoto", "errore")
        archivio.evento("prova_sito", None, sito=n, esito=esito, nota=nota, fatti=st["fatti"], totale=st["totale"])

    def corsa():
        try:
            with ThreadPoolExecutor(max_workers=max(2, p.motore.schede)) as pool:
                list(pool.map(lavora, scelti))
        finally:
            PROVA["stato"]["in_corso"] = False
            archivio.evento("prova_fine", None, **{k: v for k, v in PROVA["stato"].items() if k != "in_corso"})
    threading.Thread(target=corsa, daemon=True, name="prova-siti").start()


# ---------------------------------------------------------------- pulizia, sistema, aggiornamenti
def anteprima_pulizia(giorni: int) -> dict:
    if giorni not in (7, 30, 90, 180, 365):
        raise Errore("Scegli 7, 30, 90, 180 o 365 giorni.")
    v = archivio.ricerche_vecchie(giorni)
    return dict(quante=len(v), ricerche=[dict(id=r["id"], query=r["query"], stato=archivio.stato_effettivo(r)) for r in v[:60]])


def diagnosi() -> dict:
    import platform
    ch = percorso_chrome()
    try:
        import shutil
        libero = shutil.disk_usage(archivio.cartella()).free
    except OSError:
        libero = None
    return dict(versione=__version__, sistema=f"{platform.system()} {platform.release()}", python=platform.python_version(), chrome=ch,
                cartella=str(archivio.cartella()), conteggi=archivio.conta(), disco_libero=libero, porta=PORTA, in_modalita_server=os.environ.get("CACCIAPREZZI_SERVER") == "1",
                vecchio_db=str(migrazione.vecchio_db()) if migrazione.vecchio_db() else None,
                cambi=valute_1x.info_cambi() if hasattr(valute_1x, "info_cambi") else {}, copie=[c.name for c in aggiornamento.copie()])


def riavvia_dopo(secondi: float = 1.5):
    def vai():
        time.sleep(secondi)
        try:
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except OSError:
            os._exit(0)                       # sotto launchd / Windows (avvio automatico) ripartirà da solo
    threading.Thread(target=vai, daemon=True).start()


# ================================================================ accesso da rete (telefono, Tailscale)
def _impronta(codice: str, sale: str, iterazioni: int = 200_000) -> str:
    return hashlib.pbkdf2_hmac("sha256", codice.encode("utf-8"), bytes.fromhex(sale), iterazioni).hex()


def imposta_codice(codice: str):
    codice = (codice or "").strip()
    if len(codice) < 6:
        raise Errore("Il codice deve avere almeno 6 caratteri.")
    if codice.isdigit() and len(set(codice)) <= 2:
        raise Errore("Il codice è troppo facile da indovinare.")
    sale = secrets.token_hex(16)
    cfg = rete_cfg()
    cfg.update(sale=sale, hash=_impronta(codice, sale), iterazioni=200_000, segreto=secrets.token_hex(32))
    archivio.cartella().mkdir(parents=True, exist_ok=True)
    _rete_file().write_text(json.dumps(cfg), encoding="utf-8")
    try:
        os.chmod(_rete_file(), 0o600)
    except OSError:
        pass


def ip_ammesso(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_loopback or a.is_private or a.is_link_local or any(a.version == n.version and a in n for n in TAILSCALE)



# ================================================================ server
class Gestore(BaseHTTPRequestHandler):
    server_version = "CacciaPrezzi"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    @property
    def nucleo(self) -> "Server":
        return self.server  # type: ignore

    def _sicurezza(self):
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                         "connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")

    def _invia(self, codice: int, corpo: bytes, tipo: str, extra: Optional[dict] = None):
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self._sicurezza()
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def _json(self, dati, codice: int = 200, extra: Optional[dict] = None):
        self._invia(codice, json.dumps(dati, ensure_ascii=False).encode(), "application/json; charset=utf-8", extra)

    # ---- chi può entrare
    def _locale(self) -> bool:
        return ipaddress.ip_address(self.client_address[0]).is_loopback

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        if host in ("127.0.0.1", "localhost", "::1"):
            return True
        if not self.nucleo.rete:
            return False
        if host.endswith(".ts.net") or host.endswith(".local") or host in self.nucleo.nomi:
            return True
        try:
            return ip_ammesso(host)
        except ValueError:
            return False

    def _cookie(self) -> Optional[str]:
        for parte in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = parte.strip().partition("=")
            if k == "cp_sessione":
                return v
        return None

    def _autorizzato(self) -> bool:
        if self._locale():
            return True
        d = rete_cfg()
        c = self._cookie()
        if not c or not d.get("segreto") or "." not in c:
            return False
        scade, firma = c.split(".", 1)
        atteso = hmac.new(d["segreto"].encode(), scade.encode(), "sha256").hexdigest()
        return hmac.compare_digest(atteso, firma) and scade.isdigit() and int(scade) > time.time()

    def _controlli(self, post: bool) -> bool:
        if not self._host_ok() or (not self._locale() and (not self.nucleo.rete or not ip_ammesso(self.client_address[0]))):
            self._json({"errore": "Indirizzo non ammesso."}, 403)
            return False
        if post:
            origine = self.headers.get("Origin")
            if origine and urlparse(origine).netloc.lower() != (self.headers.get("Host") or "").lower():
                self._json({"errore": "Origine non ammessa."}, 403)
                return False
            if self.headers.get("X-CP-Token") != self.nucleo.token and urlparse(self.path).path != "/api/accedi":
                self._json({"errore": "Pagina scaduta: ricarica."}, 403)
                return False
        return True

    def _corpo(self, massimo: int = 2_000_000) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > massimo:
            raise Errore("Richiesta troppo grande.")
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            raise Errore("Richiesta non valida.")
        return d if isinstance(d, dict) else {}

    def _grezzo(self, massimo: int = 40 * 1024 * 1024) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > massimo:
            raise Errore("File troppo grande.")
        return self.rfile.read(n)

    def _solo_locale(self):
        if not self._locale():
            raise Errore("Questa operazione si fa solo dal computer che ospita CacciaPrezzi.", 403)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self._controlli(False):
            return
        p = urlparse(self.path)
        percorso, q = p.path, parse_qs(p.query)
        try:
            m = re.fullmatch(r"/splash/([a-z0-9-]+)\.png", percorso)
            if m and (WEB / "splash" / f"{m.group(1)}.png").is_file():
                return self._invia(200, (WEB / "splash" / f"{m.group(1)}.png").read_bytes(), "image/png", {"Cache-Control": "max-age=86400"})
            if percorso in STATICI:
                return self._invia(200, (WEB / percorso.lstrip("/")).read_bytes(), STATICI[percorso], {"Cache-Control": "max-age=60"})
            if percorso == "/api/ping":
                return self._json(dict(app="cacciaprezzi", versione=__version__))
            if not self._autorizzato():
                if percorso in ("/", "/index.html"):
                    return self._pagina(accesso=True)
                return self._json({"errore": "Serve il codice di accesso."}, 401)
            if percorso in ("/", "/index.html"):
                return self._pagina()
            pian = self.nucleo.pianificatore
            if percorso == "/api/universo":
                return self._json(universo(pian))
            if percorso == "/api/siti":
                return self._json(dict(siti=elenco_siti(), prova=PROVA["stato"]))
            if percorso == "/api/medagliere":
                return self._json(classifica.medagliere())
            if percorso == "/api/statistiche":
                return self._json(statistiche.generali())
            if percorso == "/api/flusso":
                return self._flusso(q)
            if percorso == "/api/impostazioni":
                return self._json(dict(schema=impostazioni.schema(), palette=impostazioni.PALETTE, **pubbliche(), predefinite=impostazioni.predefinite(),
                                       diagnosi=diagnosi(), locale=self._locale()))
            if percorso == "/api/archivio/anteprima":
                try:
                    return self._json(anteprima_pulizia(int(q.get("giorni", ["30"])[0])))
                except ValueError:
                    raise Errore("Giorni non validi.")
            if percorso == "/api/cambi":
                return self._json(dict(cambi={k: round(1 / v, 4) for k, v in __import__("cacciaprezzi.valute", fromlist=["x"]).tassi().items() if v}))
            m = re.fullmatch(r"/api/ricerca/(\d+)(?:/(statistiche|excel|csv))?", percorso)
            if m:
                rid, cosa = int(m.group(1)), m.group(2)
                if archivio.ricerca(rid) is None:
                    raise Errore("Ricerca non trovata.", 404)
                if cosa == "statistiche":
                    return self._json(statistiche.di_ricerca(rid))
                if cosa in ("excel", "csv"):
                    base = report.nome_file(archivio.ricerca(rid)["query"])
                    corpo, tipo = (report.excel(rid), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") if cosa == "excel" else (report.csv_offerte(rid), "text/csv; charset=utf-8")
                    return self._invia(200, corpo, tipo, {"Content-Disposition": f'attachment; filename="{base}.{"xlsx" if cosa == "excel" else "csv"}"'})
                return self._json(dettaglio(rid))
            raise Errore("Non trovato.", 404)
        except Errore as e:
            self._json({"errore": str(e)}, e.codice)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            self._json({"errore": f"Errore interno: {type(e).__name__}"}, 500)

    def do_POST(self):
        if not self._controlli(True):
            return
        percorso = urlparse(self.path).path
        try:
            if percorso == "/api/aggiorna":
                if not self._autorizzato():
                    return self._json({"errore": "Serve il codice di accesso."}, 401)
                self._solo_locale()
                dati = self._grezzo()
                try:
                    if self.headers.get("X-Solo-Esame") == "1":
                        return self._json(aggiornamento.esamina(dati))
                    r = aggiornamento.applica(dati, consenti_precedente=self.headers.get("X-Consenti-Precedente") == "1")
                except aggiornamento.ErroreAggiornamento as e:
                    raise Errore(str(e))
                riavvia_dopo()
                return self._json(dict(ok=True, **r))
            dati = self._corpo()
            if percorso == "/api/accedi":
                return self._accedi(dati)
            if not self._autorizzato():
                return self._json({"errore": "Serve il codice di accesso."}, 401)
            pian = self.nucleo.pianificatore
            if percorso == "/api/ricerche":
                return self._json(dict(id=crea_ricerca(dati, pian)), 201)
            m = re.fullmatch(r"/api/ricerca/(\d+)/(controlla|ferma|riprendi|elimina|duplica|modifica)", percorso)
            if m:
                rid, azione = int(m.group(1)), m.group(2)
                if archivio.ricerca(rid) is None:
                    raise Errore("Ricerca non trovata.", 404)
                if azione == "duplica":
                    return self._json(dict(id=duplica_ricerca(rid, pian)), 201)
                if azione == "modifica":
                    modifica_ricerca(rid, dati)
                    return self._json(dict(ok=True))
                if azione == "controlla":
                    pian.subito(rid)
                elif azione == "ferma":
                    archivio.imposta_stato(rid, "ferma")
                elif azione == "riprendi":
                    archivio.imposta_stato(rid, "attiva")
                    pian.subito(rid)
                else:
                    archivio.elimina(rid)
                archivio.evento(azione, rid)
                return self._json(dict(ok=True))
            if percorso == "/api/siti/riprova":
                archivio.riprova_tutti()
                return self._json(dict(ok=True))
            m = re.fullmatch(r"/api/siti/([a-z0-9_]+)/riprova", percorso)
            if m:
                archivio.connetti().execute("UPDATE salute SET riprova_dopo=NULL, blocchi=0 WHERE fonte=?", (m.group(1),))
                archivio.connetti().commit()
                return self._json(dict(ok=True))
            if percorso == "/api/siti/prova":
                prova_siti(pian, dati.get("siti") if isinstance(dati.get("siti"), list) else None)
                return self._json(dict(ok=True, prova=PROVA["stato"]), 202)
            if percorso == "/api/siti/personale":
                try:
                    s = siti.aggiungi_personale(str(dati.get("nome") or ""), str(dati.get("etichetta") or ""), str(dati.get("modello") or ""))
                except ValueError as e:
                    raise Errore(str(e))
                return self._json(dict(ok=True, nome=s.nome), 201)
            m = re.fullmatch(r"/api/siti/([a-z0-9_]+)/elimina", percorso)
            if m:
                siti.togli_personale(m.group(1))
                return self._json(dict(ok=True))
            if percorso == "/api/siti/importa":
                try:
                    n, scarti = siti.importa_catalogo(str(dati.get("testo") or ""), re.sub(r"\.json$", "", str(dati.get("nome") or "importato")))
                except ValueError as e:
                    raise Errore(str(e))
                return self._json(dict(ok=True, aggiunti=n, scarti=scarti[:20]), 201)
            if percorso == "/api/impostazioni":
                try:
                    nuove = impostazioni.ripristina() if dati.get("ripristina") else impostazioni.salva(dati.get("modifiche") or {})
                except ValueError as e:
                    raise Errore(str(e))
                if "rete" in (dati.get("modifiche") or {}):
                    self._solo_locale()
                pian.motore.configura(nuove)
                return self._json(dict(ok=True, **pubbliche()))
            if percorso == "/api/rete/codice":
                self._solo_locale()
                imposta_codice(str(dati.get("codice") or ""))
                if dati.get("attiva"):
                    impostazioni.salva({"rete": {"attiva": True}})
                return self._json(dict(ok=True, **pubbliche()))
            if percorso == "/api/archivio/pulisci":
                g = dati.get("giorni")
                anteprima_pulizia(g)
                return self._json(dict(ok=True, eliminate=archivio.elimina_vecchie(g)))
            if percorso == "/api/migrazione/importa":
                self._solo_locale()
                return self._json(migrazione.importa())
            if percorso == "/api/ripristina-versione":
                self._solo_locale()
                try:
                    aggiornamento.ripristina()
                except Exception as e:
                    raise Errore(str(e))
                riavvia_dopo()
                return self._json(dict(ok=True))
            raise Errore("Non trovato.", 404)
        except Errore as e:
            self._json({"errore": str(e)}, e.codice)
        except Exception as e:
            self._json({"errore": f"Errore interno: {type(e).__name__}"}, 500)

    def _accedi(self, dati):
        d = rete_cfg()
        time.sleep(0.4)
        if not d.get("hash") or not hmac.compare_digest(_impronta(str(dati.get("codice", ""))[:200], d["sale"], int(d.get("iterazioni", 200_000))), d["hash"]):
            raise Errore("Codice sbagliato.", 401)
        scade = str(int(time.time()) + 90 * 86400)
        firma = hmac.new(d["segreto"].encode(), scade.encode(), "sha256").hexdigest()
        self._json(dict(ok=True), extra={"Set-Cookie": f"cp_sessione={scade}.{firma}; Path=/; Max-Age={90 * 86400}; HttpOnly; SameSite=Strict"})

    def _pagina(self, accesso: bool = False):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        html = html.replace("__TOKEN__", self.nucleo.token).replace("__VERSIONE__", __version__).replace("__ACCESSO__", "1" if accesso else "")
        self._invia(200, html.encode(), "text/html; charset=utf-8")

    def _flusso(self, q):
        """Server-Sent Events: ogni evento del nucleo arriva all'interfaccia appena accade."""
        try:
            ultimo = int(self.headers.get("Last-Event-ID") or q.get("dopo", ["0"])[0])
        except ValueError:
            ultimo = 0
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self._sicurezza()
        self.end_headers()
        self.close_connection = True
        silenzio = time.time()
        fine = time.time() + 3600
        while time.time() < fine and not self.nucleo.chiuso:
            eventi = archivio.eventi_dopo(ultimo, 100)
            for e in eventi:
                ultimo = e["id"]
                self.wfile.write(f"id: {e['id']}\nevent: cp\ndata: {json.dumps(e, ensure_ascii=False)}\n\n".encode())
            if eventi:
                silenzio = time.time()
            elif time.time() - silenzio > 15:
                self.wfile.write(b": battito\n\n")
                silenzio = time.time()
            self.wfile.flush()
            time.sleep(0.4)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, porta: int, rete: bool, pianificatore: Pianificatore):
        self.rete = rete
        self.token = secrets.token_urlsafe(24)
        self.pianificatore = pianificatore
        self.chiuso = False
        self.nomi = {x.strip().lower() for x in os.environ.get("CACCIAPREZZI_NOMI", "").split(",") if x.strip()}
        try:
            import socket
            n = socket.gethostname().lower()
            self.nomi |= {n, n.split(".")[0], n.split(".")[0] + ".local"}
        except OSError:
            pass
        super().__init__(("0.0.0.0" if rete else "127.0.0.1", porta), Gestore)

    def handle_error(self, request, client_address):
        # Un browser che chiude la scheda a metà richiesta non è un errore: niente traceback nel log.
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def avvia(porta: int = PORTA, log=print, pianificatore_attivo: bool = True) -> Server:
    if os.environ.get("CACCIAPREZZI_CODICE") and not rete_cfg().get("hash"):
        imposta_codice(os.environ["CACCIAPREZZI_CODICE"])
    rete = bool(impostazioni.v("rete", "attiva") and rete_cfg().get("hash")) or (os.environ.get("CACCIAPREZZI_SERVER") == "1" and bool(rete_cfg().get("hash")))
    try:
        m = migrazione.importa()
        if m.get("nuove"):
            log(f"Importate dalla versione 1.x: {m['nuove']} ricerche, {m['offerte']} offerte.")
    except Exception as e:                               # una migrazione che fallisce non deve impedire l'avvio
        log(f"Migrazione dalla 1.x non riuscita: {e}")
    p = Pianificatore(log)
    srv = Server(porta, rete, p)
    if pianificatore_attivo:
        p.start()
    threading.Thread(target=srv.serve_forever, daemon=True, name="server").start()
    (archivio.cartella() / "nucleo.porta").write_text(str(srv.server_address[1]))
    log(f"Nucleo CacciaPrezzi {__version__} acceso su http://127.0.0.1:{srv.server_address[1]}/" + (" (anche dalla rete, con codice)" if rete else ""))
    return srv

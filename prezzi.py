#!/usr/bin/env python3
"""CacciaPrezzi · Cosmo — comandi.

  prezzi.py              accende il nucleo (se non è già acceso) e apre l'app
  prezzi.py nucleo       solo il nucleo, senza finestra (servizio del Mac, NAS)
  prezzi.py apri         apre la finestra dell'app sul nucleo già acceso
  prezzi.py rete on CODICE / rete off   accesso dal telefono (Tailscale o rete di casa) con codice
  prezzi.py cerca "prodotto"            un giro di prova nel Terminale, con i risultati
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cacciaprezzi import archivio, impostazioni, nucleo  # noqa: E402


def porta_attiva():
    try:
        p = int((archivio.cartella() / "nucleo.porta").read_text())
    except (OSError, ValueError):
        p = nucleo.PORTA
    try:
        apri = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with apri.open(f"http://127.0.0.1:{p}/api/ping", timeout=1.5) as r:
            if json.load(r).get("app") == "cacciaprezzi":
                return p
    except Exception:
        return None
    return None


def apri_finestra(porta: int):
    url = f"http://127.0.0.1:{porta}/"
    candidati = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                 os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                 os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"), shutil.which("google-chrome") or ""]
    for c in candidati:
        if c and os.path.exists(c):
            profilo = archivio.cartella() / "profilo-finestra"
            subprocess.Popen([c, f"--app={url}", f"--user-data-dir={profilo}", "--window-size=1440,920", "--no-first-run", "--no-default-browser-check"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return
    webbrowser.open(url)


def cmd_avvia(a):
    p = porta_attiva()
    if p:
        apri_finestra(p)
        return
    srv = nucleo.avvia()
    if not a.senza_finestra:
        apri_finestra(srv.server_address[1])
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        srv.chiuso = True
        srv.pianificatore.motore.chiudi()


def cmd_nucleo(a):
    a.senza_finestra = True
    cmd_avvia(a)


def cmd_apri(a):
    p = porta_attiva()
    if not p:
        sys.exit("Il nucleo è spento: lancia «prezzi.py».")
    apri_finestra(p)


def cmd_rete(a):
    if a.azione == "off":
        impostazioni.salva({"rete": {"attiva": False}})
        print("Accesso dalla rete spento. Riavvia il nucleo.")
        return
    if not a.codice:
        sys.exit("Scrivi anche il codice: prezzi.py rete on IL-TUO-CODICE (almeno 6 caratteri)")
    nucleo.imposta_codice(a.codice)
    impostazioni.salva({"rete": {"attiva": True}})
    print("Accesso dalla rete attivo (porta 47615) con il codice scelto. Riavvia il nucleo.")


def cmd_cerca(a):
    from cacciaprezzi import classifica, giro, siti
    from cacciaprezzi.motore import Motore
    fonti = a.siti.split(",") if a.siti else [n for n, s in siti.tutti().items() if not s.sperimentale]
    from cacciaprezzi import controlli
    rid = archivio.nuova_ricerca(a.prodotto, 1, 24, None, fonti, controlli.predefiniti())
    m = Motore(schede=impostazioni.v("browser", "schede"))
    m.configura(impostazioni.carica())
    try:
        giro.esegui(rid, m)
    finally:
        m.chiudi()
    for v in classifica.di_ricerca(rid)["voci"]:
        print(f"{v['pos']:>2}. {v['totale']:>10.2f} €  {v['negozio']:<24} {v['titolo'][:70]}")
    for e in classifica.esiti_ultimo(rid):
        print(f"   {e['etichetta']:<26} {e['esito']:<8} {e['migliore'] or ''} {e['nota'] or ''}")
    if not a.tieni:
        archivio.elimina(rid)


def main():
    ap = argparse.ArgumentParser(prog="prezzi")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("avvia"); p.add_argument("--senza-finestra", action="store_true"); p.set_defaults(f=cmd_avvia)
    sub.add_parser("nucleo").set_defaults(f=cmd_nucleo)
    sub.add_parser("server").set_defaults(f=cmd_nucleo)
    sub.add_parser("apri").set_defaults(f=cmd_apri)
    p = sub.add_parser("rete"); p.add_argument("azione", choices=["on", "off"]); p.add_argument("codice", nargs="?"); p.set_defaults(f=cmd_rete)
    p = sub.add_parser("cerca"); p.add_argument("prodotto"); p.add_argument("--siti"); p.add_argument("--tieni", action="store_true"); p.set_defaults(f=cmd_cerca)
    a = ap.parse_args()
    if not a.cmd:
        a.senza_finestra = False
        return cmd_avvia(a)
    a.f(a)


if __name__ == "__main__":
    main()

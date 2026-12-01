"""Porta in Cosmo i dati della versione 1.x: ricerche, offerte (con prezzi, controlli e fiducia), esiti dei siti, pause.

Parte da sola al primo avvio se nella cartella dei dati c'è il vecchio «prezzi.db»; si può rilanciare (non duplica mai: ricorda
quali ricerche ha già portato) dalla schermata Archivio. Il vecchio file non viene toccato né cancellato.
Anche impostazioni.json, rete.json (codice di accesso) e i siti aggiunti da te (cataloghi/) sono gli stessi: continuano a funzionare.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from . import archivio

ESCLUSE = ("anomalo", "variante diversa", "da verificare", "filtrata")
NON_ACQUISTABILI = ("esaurito", "pagina sparita")
SOGLIA = 0.6


def _marca() -> Path:
    return archivio.cartella() / "migrato-da-1x.json"


def vecchio_db() -> Optional[Path]:
    p = archivio.cartella() / "prezzi.db"
    return p if p.exists() else None


def _filtri(grezzo) -> dict:
    try:
        f = json.loads(grezzo) if grezzo else {}
    except (ValueError, TypeError):
        f = {}
    return dict(prezzo_min=f.get("prezzo_min"), condizione=f.get("condizione", "tutte"), area=f.get("area", "mondo"), esatta=f.get("parole_esatte", True),
                escludi=f.get("escludi", []) if isinstance(f.get("escludi"), list) else [], includi=f.get("includi", []) if isinstance(f.get("includi"), list) else [],
                spedizione_max=f.get("spedizione_max"), extra_ue=f.get("extra_ue", "con_stima"), fiducia_min=f.get("fiducia_min", 0),
                solo_disponibili=bool(f.get("solo_disponibili", False)))


def importa(percorso: Optional[Path] = None) -> dict:
    """Ritorna {ricerche, offerte, nuove}. Idempotente."""
    p = percorso or vecchio_db()
    if p is None or not Path(p).exists():
        return dict(ricerche=0, offerte=0, nuove=0, trovato=False)
    try:
        fatte = json.loads(_marca().read_text())
    except (OSError, ValueError):
        fatte = {}
    vecchio = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    vecchio.row_factory = sqlite3.Row
    nuovo = archivio.connetti()
    n_off = n_ric = 0
    try:
        for r in vecchio.execute("SELECT * FROM ricerche ORDER BY id"):
            chiave = f"{Path(p).resolve()}#{r['id']}"
            if chiave in fatte:
                continue
            cur = nuovo.execute("INSERT INTO ricerche(query, creata, scadenza, ogni_ore, prezzo_max, filtri, fonti, stato, ultimo_giro, nota) VALUES(?,?,?,?,?,?,?,?,?,?)",
                                (r["query"], r["creata"], r["scadenza"], r["ogni_ore"], r["prezzo_max"],
                                 json.dumps(_filtri(r["filtri"] if "filtri" in r.keys() else None), ensure_ascii=False), r["fonti"],
                                 "attiva" if r["stato"] == "attiva" else ("ferma" if r["stato"] == "ferma" else "conclusa"), r["ultimo_giro"], "importata dalla 1.x"))
            nid = cur.lastrowid
            for o in vecchio.execute("SELECT * FROM offerte WHERE ricerca_id=?", (r["id"],)):
                k = o.keys() if hasattr(o, "keys") else []
                imp = o["importazione"] if "importazione" in k else None
                tot = round((o["prezzo"] or 0) + (o["spedizione"] or 0) + (imp or 0), 2)
                valida = (o["pertinenza"] or 0) >= SOGLIA and (o["affidabilita"] or "") not in ESCLUSE \
                    and ((o["disponibilita"] if "disponibilita" in k else "") or "") not in NON_ACQUISTABILI
                nuovo.execute(
                    "INSERT INTO offerte(ricerca_id, giro, fonte, negozio, titolo, prezzo, spedizione, totale, url, condizione, valida, motivo, prezzo_orig, valuta, fiducia, controlli,"
                    " extra_ue, importazione, disponibilita, verificata) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (nid, o["giro"], o["fonte"], o["negozio"], o["titolo"], o["prezzo"], o["spedizione"], tot, o["url"],
                     (o["condizione"] if "condizione" in k else None) or "nuovo", 1 if valida else 0, "" if valida else (o["affidabilita"] or "scartata dalla 1.x"),
                     o["prezzo_orig"] if "prezzo_orig" in k else None, o["valuta"], o["fiducia"] if "fiducia" in k else None,
                     o["controlli"] if "controlli" in k else None, o["extra_ue"] if "extra_ue" in k else 0, imp,
                     o["disponibilita"] if "disponibilita" in k else None, 1 if (o["affidabilita"] or "") == "verificata" else 0))
                n_off += 1
            for e in vecchio.execute("SELECT * FROM esiti WHERE ricerca_id=?", (r["id"],)):
                k = e.keys()
                nuovo.execute("INSERT INTO esiti(ricerca_id, giro, fonte, esito, offerte, migliore, nota) VALUES(?,?,?,?,?,?,?)",
                              (nid, e["giro"], e["fonte"], e["esito"], e["offerte"], e["migliore"] if "migliore" in k else None, None))
            fatte[chiave] = nid
            n_ric += 1
        # pause dei siti: ripartono da zero (la 1.x poteva averli sospesi per sempre; Cosmo non sospende mai)
        nuovo.commit()
    finally:
        vecchio.close()
    try:
        _marca().write_text(json.dumps(fatte))
    except OSError:
        pass
    if n_ric:
        archivio.evento("migrazione", None, ricerche=n_ric, offerte=n_off)
    return dict(ricerche=len(fatte), offerte=n_off, nuove=n_ric, trovato=True)

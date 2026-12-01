"""Cambi in euro: tassi ufficiali BCE aggiornati una volta al giorno; senza rete, l'ultimo salvato o una tabella indicativa."""
from __future__ import annotations

import json
import re
import time
import urllib.request

from . import archivio

RISERVA = {"EUR": 1.0, "USD": 1.08, "GBP": 0.85, "CHF": 0.95, "PLN": 4.3, "CZK": 25.0, "SEK": 11.4, "DKK": 7.46, "CAD": 1.48, "JPY": 165.0}
_cache: dict = {}


def tassi() -> dict:
    f = archivio.cartella() / "cambi.json"
    if _cache.get("t", 0) > time.time() - 3600:
        return _cache["d"]
    try:
        d = json.loads(f.read_text())
        if d.get("ts", 0) > time.time() - 86400:
            _cache.update(t=time.time(), d=d["tassi"])
            return d["tassi"]
    except (OSError, ValueError):
        d = None
    try:
        with urllib.request.urlopen("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml", timeout=10) as r:
            xml = r.read().decode()
        nuovi = {"EUR": 1.0, **{m.group(1): float(m.group(2)) for m in re.finditer(r"currency='([A-Z]{3})' rate='([\d.]+)'", xml)}}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(dict(ts=time.time(), tassi=nuovi)))
        _cache.update(t=time.time(), d=nuovi)
        return nuovi
    except Exception:
        vecchi = d["tassi"] if d else RISERVA
        _cache.update(t=time.time(), d=vecchi)
        return vecchi


def in_euro(importo: float, valuta: str) -> float:
    t = tassi().get(valuta) or RISERVA.get(valuta)
    if not t:
        from .eredita.valute import RISERVA as EURO_PER_UNITA      # tabella della 1.x: euro per 1 unità
        return round(importo * EURO_PER_UNITA.get(valuta, 1.0), 2)
    return round(importo / t, 2)

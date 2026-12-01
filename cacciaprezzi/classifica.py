"""La gara: per ogni negozio corre la sua offerta migliore; classifica, podio, record, medagliere, vetrina dei pianeti."""
from __future__ import annotations

import statistics as st
from collections import defaultdict
from typing import Dict, Optional

from . import archivio, siti


def _gara(righe) -> list:
    migliori: Dict[str, object] = {}
    for x in righe:
        k = x["negozio"] or x["fonte"]
        if k not in migliori or x["totale"] < migliori[k]["totale"]:
            migliori[k] = x
    return sorted(migliori.values(), key=lambda x: x["totale"])


def _per_giro(rid: int) -> Dict[str, list]:
    g: Dict[str, list] = defaultdict(list)
    for x in archivio.valide(rid):
        g[x["giro"]].append(x)
    return g


def record(rid: int) -> Optional[float]:
    v = archivio.connetti().execute("SELECT MIN(totale) FROM offerte WHERE ricerca_id=? AND valida=1", (rid,)).fetchone()[0]
    return v


def _url(u: str) -> Optional[str]:
    return u if isinstance(u, str) and u.startswith(("http://", "https://")) else None


def di_ricerca(rid: int, limite: int = 10) -> dict:
    per_giro = _per_giro(rid)
    giri = sorted(per_giro)
    cat = siti.tutti()
    if not giri:
        return dict(voci=[], controlli=0, partecipanti=0, mediana=None, record=None, nuovo_record=False, risparmio_pct=None,
                    variazione_pct=None, serie=[], firma="")
    gare = {g: _gara(per_giro[g]) for g in giri}
    ultima = gare[giri[-1]]
    prima = {(x["negozio"] or x["fonte"]): i for i, x in enumerate(gare[giri[-2]], 1)} if len(giri) >= 2 else None
    minimi = [gare[g][0]["totale"] for g in giri]
    mediana = round(st.median(x["totale"] for x in ultima), 2)
    capo = ultima[0]["totale"]
    voci = []
    for pos, x in enumerate(ultima[:limite], 1):
        k = x["negozio"] or x["fonte"]
        voci.append(dict(pos=pos, negozio=k, fonte=x["fonte"], etichetta=getattr(cat.get(x["fonte"]), "etichetta", x["fonte"]),
                         titolo=x["titolo"], totale=x["totale"], prezzo=x["prezzo"], spedizione=x["spedizione"], url=_url(x["url"]),
                         condizione=x["condizione"], fiducia=x["fiducia"], frase=x["frase"],
                         mov=None if prima is None else ("nuovo" if k not in prima else prima[k] - pos),
                         distacco=round(x["totale"] - capo, 2), quota=round(capo / x["totale"], 4) if x["totale"] else 0))
    return dict(voci=voci, controlli=len(giri), partecipanti=len(ultima), mediana=mediana, record=min(minimi),
                nuovo_record=len(minimi) >= 2 and minimi[-1] < min(minimi[:-1]) - 0.005,
                risparmio_pct=round((mediana - capo) / mediana * 100, 1) if mediana else None,
                variazione_pct=round((minimi[-1] - minimi[0]) / minimi[0] * 100, 1) if len(minimi) >= 2 else None,
                serie=[dict(giro=g, minimo=m) for g, m in zip(giri[-40:], minimi[-40:])],
                firma="|".join(f"{v['negozio']}:{v['totale']}" for v in voci))


def scartate(rid: int, limite: int = 40) -> list:
    r = archivio.ricerca(rid)
    if not r or not r["ultimo_giro"]:
        return []
    righe = archivio.connetti().execute("SELECT * FROM offerte WHERE ricerca_id=? AND giro=? AND valida=0 ORDER BY totale LIMIT ?",
                                        (rid, r["ultimo_giro"], limite)).fetchall()
    return [dict(negozio=x["negozio"], fonte=x["fonte"], titolo=x["titolo"], totale=x["totale"], url=_url(x["url"]), motivo=x["motivo"]) for x in righe]


def esiti_ultimo(rid: int) -> list:
    r = archivio.ricerca(rid)
    if not r or not r["ultimo_giro"]:
        return []
    cat = siti.tutti()
    return [dict(sito=e["fonte"], etichetta=getattr(cat.get(e["fonte"]), "etichetta", e["fonte"]), esito=e["esito"], migliore=e["migliore"],
                 nota=e["nota"]) for e in archivio.connetti().execute("SELECT * FROM esiti WHERE ricerca_id=? AND giro=?", (rid, r["ultimo_giro"]))]


def medagliere() -> dict:
    tab: Dict[str, list] = defaultdict(lambda: [0, 0, 0])
    gare = 0
    for r in archivio.tutte():
        for righe in _per_giro(r["id"]).values():
            g = _gara(righe)
            if len(g) < 2:
                continue
            gare += 1
            for i, x in enumerate(g[:3]):
                tab[x["negozio"] or x["fonte"]][i] += 1
    righe = sorted(({"negozio": k, "oro": v[0], "argento": v[1], "bronzo": v[2], "totale": sum(v)} for k, v in tab.items()),
                   key=lambda x: (-x["oro"], -x["argento"], -x["bronzo"], x["negozio"]))[:20]
    return dict(righe=righe, gare=gare)


def offerte_ultimo(rid: int, limite: int = 80) -> list:
    """Tutte le offerte valide dell'ultimo controllo (non solo una per negozio), con i controlli di fiducia."""
    import json
    r = archivio.ricerca(rid)
    if not r or not r["ultimo_giro"]:
        return []
    cat = siti.tutti()
    righe = archivio.connetti().execute("SELECT * FROM offerte WHERE ricerca_id=? AND giro=? AND valida=1 ORDER BY totale LIMIT ?", (rid, r["ultimo_giro"], limite)).fetchall()
    out = []
    for x in righe:
        try:
            ctrl = json.loads(x["controlli"]) if x["controlli"] else []
        except ValueError:
            ctrl = []
        out.append(dict(negozio=x["negozio"], fonte=x["fonte"], etichetta=getattr(cat.get(x["fonte"]), "etichetta", x["fonte"]), titolo=x["titolo"], prezzo=x["prezzo"],
                        spedizione=x["spedizione"], totale=x["totale"], url=_url(x["url"]), condizione=x["condizione"], fiducia=x["fiducia"], frase=x["frase"],
                        extra_ue=bool(x["extra_ue"]), importazione=x["importazione"], prezzo_orig=x["prezzo_orig"], valuta=x["valuta"], verificata=bool(x["verificata"]),
                        disponibilita=x["disponibilita"], controlli=ctrl))
    return out

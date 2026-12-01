"""Statistiche e trend di mercato (dalla 1.x): per ogni ricerca e per tutte insieme.

Tutto è calcolato sulle offerte VALIDE (il prodotto cercato) e in euro, spedizione compresa. I numeri sono descrittivi, non profezie:
la «previsione a 7 giorni» prolunga la retta dei prezzi minimi, resta entro ±25% e si calcola solo con almeno 3 controlli su 2 giorni.
"""
from __future__ import annotations

import statistics as st
from collections import Counter, defaultdict
from datetime import datetime
from typing import Dict, List, Optional

from . import archivio, siti
from .eredita.valute import PAESI as PAESI_1X


def _istogramma(valori: List[float], classi: int = 8) -> List[dict]:
    if not valori:
        return []
    lo, hi = min(valori), max(valori)
    if hi - lo < 1:
        return [dict(da=round(lo, 2), a=round(hi, 2), n=len(valori))]
    passo = (hi - lo) / classi
    out = [dict(da=round(lo + i * passo, 2), a=round(lo + (i + 1) * passo, 2), n=0) for i in range(classi)]
    for v in valori:
        out[min(classi - 1, int((v - lo) / passo))]["n"] += 1
    return out


def _regressione(punti: List[tuple]) -> Optional[dict]:
    if len(punti) < 3:
        return None
    xs, ys = [p[0] for p in punti], [p[1] for p in punti]
    mx, my = st.fmean(xs), st.fmean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    a = my - b * mx
    ss = sum((y - my) ** 2 for y in ys)
    r2 = 1 - sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys)) / ss if ss else 1.0
    return dict(euro_giorno=round(b, 2), pct_settimana=round(b * 7 / my * 100, 1) if my else 0.0, previsione_7g=max(0.0, a + b * (xs[-1] + 7)), affidabilita=round(max(0.0, r2), 2))


def _consiglio(attuale, record, reg, mediana) -> dict:
    if attuale is None:
        return dict(tipo="attesa", testo="Ancora nessun prezzo valido: aspetta i primi controlli.")
    if record and attuale <= record * 1.01:
        return dict(tipo="compra", testo="Il prezzo di adesso è il più basso visto finora: è un buon momento per comprare.")
    if reg and reg["affidabilita"] >= 0.4 and reg["pct_settimana"] <= -2:
        return dict(tipo="aspetta", testo=f"Il prezzo scende di circa {abs(reg['pct_settimana']):.1f}% a settimana: se non hai fretta, conviene aspettare.")
    if reg and reg["affidabilita"] >= 0.4 and reg["pct_settimana"] >= 2:
        return dict(tipo="compra", testo=f"Il prezzo sale di circa {reg['pct_settimana']:.1f}% a settimana: se ti serve, conviene comprare presto.")
    if mediana and attuale <= mediana * 0.9:
        return dict(tipo="compra", testo="Il migliore costa almeno il 10% in meno del prezzo tipico: offerta buona.")
    return dict(tipo="neutro", testo="Prezzo stabile: nessun segnale forte. Imposta un prezzo massimo e ti avviso io.")


def di_ricerca(rid: int) -> dict:
    r = archivio.ricerca(rid)
    if r is None:
        return {}
    cat = siti.tutti()
    righe = archivio.valide(rid)
    per_giro: Dict[str, list] = defaultdict(list)
    for x in righe:
        per_giro[x["giro"]].append(x)
    giri = sorted(per_giro)
    ultimo = per_giro[giri[-1]] if giri else []
    totali = [x["totale"] for x in ultimo]
    serie = [dict(giro=g, minimo=min(x["totale"] for x in per_giro[g]), mediana=round(st.median([x["totale"] for x in per_giro[g]]), 2)) for g in giri]
    reg = None
    if len(serie) >= 3:
        t0 = datetime.fromisoformat(serie[0]["giro"])
        punti = [((datetime.fromisoformat(s["giro"]) - t0).total_seconds() / 86400, s["minimo"]) for s in serie]
        if punti[-1][0] >= 2:
            reg = _regressione(punti)
            if reg:
                reg["previsione_7g"] = round(min(max(reg["previsione_7g"], serie[-1]["minimo"] * 0.75), serie[-1]["minimo"] * 1.25), 2)
    minimi = [s["minimo"] for s in serie]
    record, attuale = (min(minimi), minimi[-1]) if minimi else (None, None)
    mediana = round(st.median(totali), 2) if totali else None

    def gruppi(chiave):
        g: Dict[str, list] = defaultdict(list)
        for x in ultimo:
            g[chiave(x)].append(x["totale"])
        return [dict(nome=k, n=len(v), minimo=min(v), mediana=round(st.median(v), 2)) for k, v in sorted(g.items(), key=lambda kv: min(kv[1]))]
    negozi: Dict[str, float] = {}
    for x in ultimo:
        k = x["negozio"] or x["fonte"]
        negozi[k] = min(negozi.get(k, 1e12), x["totale"])
    fasce = None
    if len(serie) >= 6:
        pf: Dict[str, list] = defaultdict(list)
        for s in serie:
            h = datetime.fromisoformat(s["giro"]).hour
            pf["notte (0-6)" if h < 6 else "mattina (6-12)" if h < 12 else "pomeriggio (12-18)" if h < 18 else "sera (18-24)"].append(s["minimo"])
        fasce = [dict(nome=k, media=round(st.fmean(v), 2), n=len(v)) for k, v in sorted(pf.items(), key=lambda kv: st.fmean(kv[1]))]
    paese = lambda x: PAESI_1X.get(getattr(cat.get(x["fonte"]), "paese", "it"), ("?",))[0]
    tipo = lambda x: {"marketplace": "Marketplace", "comparatore": "Comparatori", "usato": "Usato e ricondizionato"}.get(getattr(cat.get(x["fonte"]), "tipo", "negozio"), "Negozi")
    return dict(id=rid, query=r["query"], controlli=len(giri), offerte_ultimo=len(ultimo), attuale=attuale, record=record, mediana=mediana,
                massimo=max(totali) if totali else None, risparmio=round(mediana - attuale, 2) if mediana and attuale else None,
                risparmio_pct=round((mediana - attuale) / mediana * 100, 1) if mediana and attuale else None,
                volatilita=round(st.pstdev(minimi) / st.fmean(minimi) * 100, 1) if len(minimi) >= 2 and st.fmean(minimi) else None,
                tendenza=reg, consiglio=_consiglio(attuale, record, reg, mediana), serie=serie, distribuzione=_istogramma(totali),
                per_negozio=[dict(nome=n, prezzo=p) for n, p in sorted(negozi.items(), key=lambda kv: kv[1])[:12]],
                per_paese=gruppi(paese), per_condizione=gruppi(lambda x: x["condizione"] or "nuovo"),
                ue=gruppi(lambda x: "Fuori dall'UE" if x["extra_ue"] else "Unione Europea"), per_tipo=gruppi(tipo), fasce=fasce)


def generali() -> dict:
    cat = siti.tutti()
    ricerche, vinc, paesi, tipi = [], Counter(), Counter(), Counter()
    offerte = 0
    for r in archivio.tutte():
        righe = archivio.valide(r["id"])
        offerte += len(righe)
        pg: Dict[str, list] = defaultdict(list)
        for x in righe:
            pg[x["giro"]].append(x)
        giri = sorted(pg)
        if not giri:
            ricerche.append(dict(id=r["id"], query=r["query"], stato=archivio.stato_effettivo(r), attuale=None))
            continue
        for g in giri:
            m = min(pg[g], key=lambda x: x["totale"])
            vinc[m["negozio"] or m["fonte"]] += 1
            paesi[PAESI_1X.get(getattr(cat.get(m["fonte"]), "paese", "it"), ("?",))[0]] += 1
            tipi[getattr(cat.get(m["fonte"]), "tipo", "negozio")] += 1
        primo, ultimo = min(x["totale"] for x in pg[giri[0]]), min(x["totale"] for x in pg[giri[-1]])
        med = st.median(x["totale"] for x in pg[giri[-1]])
        ricerche.append(dict(id=r["id"], query=r["query"], stato=archivio.stato_effettivo(r), attuale=ultimo, primo=primo, controlli=len(giri),
                             variazione_pct=round((ultimo - primo) / primo * 100, 1) if primo else 0.0, risparmio_pct=round((med - ultimo) / med * 100, 1) if med else 0.0))
    con = [x for x in ricerche if x.get("attuale") is not None]
    var = [x["variazione_pct"] for x in con if x["controlli"] >= 2]
    return dict(ricerche=ricerche, totale=len(ricerche), con_prezzo=len(con), offerte_analizzate=offerte,
                in_calo=sum(1 for v in var if v <= -2), stabili=sum(1 for v in var if -2 < v < 2), in_salita=sum(1 for v in var if v >= 2),
                variazione_media=round(st.fmean(var), 1) if var else None, risparmio_medio=round(st.fmean([x["risparmio_pct"] for x in con]), 1) if con else None,
                negozi_migliori=[dict(nome=n, volte=v) for n, v in vinc.most_common(10)], paesi_migliori=[dict(nome=n, volte=v) for n, v in paesi.most_common(8)],
                tipi_migliori=[dict(nome={"marketplace": "Marketplace", "comparatore": "Comparatori", "usato": "Usato e ricondizionato"}.get(n, "Negozi"), volte=v) for n, v in tipi.most_common()])

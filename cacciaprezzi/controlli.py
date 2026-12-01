"""Filtri della ricerca e controlli di fiducia su ogni offerta (portati dalla versione 1.x, adattati a Cosmo)."""
from __future__ import annotations

import re
import statistics
from typing import List, Optional

from . import impostazioni, testo

CONDIZIONI = ("tutte", "nuovo", "usato", "ricondizionato")
AREE = ("mondo", "ue", "it")
EXTRA_UE = ("con_stima", "includi", "escludi")


def predefiniti() -> dict:
    r = impostazioni.carica()["ricerca"]
    return dict(prezzo_min=None, condizione=r["condizione"], area=r["area"], esatta=r["esatta"], descrizione=r["descrizione"], escludi=[], includi=[],
                spedizione_max=None, extra_ue=r["extra_ue"], fiducia_min=r["fiducia_min"], solo_disponibili=r["solo_disponibili"])


def _parole(v) -> List[str]:
    if isinstance(v, str):
        v = v.split(",")
    return [str(x).strip()[:40] for x in (v or []) if str(x).strip()][:12]


def pulisci_filtri(g: dict) -> dict:
    """Controlla i filtri arrivati dall'interfaccia (valori sbagliati tornano al predefinito: nessun errore, nessuna sorpresa)."""
    f = predefiniti()
    g = g if isinstance(g, dict) else {}

    def numero(k, massimo=1e7):
        v = g.get(k)
        if v in (None, ""):
            return None
        try:
            v = float(str(v).replace(",", "."))
        except ValueError:
            return None
        return v if 0 <= v < massimo else None
    f["prezzo_min"] = numero("prezzo_min") or None
    f["spedizione_max"] = numero("spedizione_max", 1000)
    if g.get("condizione") in CONDIZIONI:
        f["condizione"] = g["condizione"]
    if g.get("area") in AREE:
        f["area"] = g["area"]
    if g.get("extra_ue") in EXTRA_UE:
        f["extra_ue"] = g["extra_ue"]
    for k in ("esatta", "descrizione", "solo_disponibili"):
        if isinstance(g.get(k), bool):
            f[k] = g[k]
    fid = numero("fiducia_min", 101)
    if fid is not None:
        f["fiducia_min"] = int(fid)
    f["escludi"], f["includi"] = _parole(g.get("escludi")), _parole(g.get("includi"))
    return f


def riassunto(f: dict) -> List[str]:
    """Etichette brevi dei filtri diversi dal solito, per il cruscotto."""
    out = []
    if f.get("prezzo_min"):
        out.append(f"da {f['prezzo_min']:g} €")
    if f.get("condizione", "tutte") != "tutte":
        out.append({"nuovo": "solo nuovo", "usato": "solo usato", "ricondizionato": "solo ricondizionato"}[f["condizione"]])
    if f.get("area", "mondo") != "mondo":
        out.append({"it": "solo Italia", "ue": "solo UE"}[f["area"]])
    if f.get("spedizione_max") is not None:
        out.append("spedizione gratis" if f["spedizione_max"] == 0 else f"spedizione ≤ {f['spedizione_max']:g} €")
    if f.get("includi"):
        out.append("con: " + ", ".join(f["includi"]))
    if f.get("escludi"):
        out.append("senza: " + ", ".join(f["escludi"]))
    if f.get("extra_ue") == "escludi":
        out.append("no extra-UE")
    if f.get("fiducia_min"):
        out.append(f"fiducia ≥ {f['fiducia_min']}")
    if f.get("solo_disponibili"):
        out.append("solo disponibili")
    if not f.get("esatta", True):
        out.append("parole non tutte obbligatorie")
    return out


def applica(o: dict, f: dict, sito) -> str:
    """'' se l'offerta rispetta i filtri, altrimenti il motivo (l'offerta resta visibile tra gli scartati)."""
    if f.get("prezzo_min") and o["totale"] < f["prezzo_min"]:
        return f"sotto il prezzo minimo ({f['prezzo_min']:g} €)"
    if f.get("condizione", "tutte") != "tutte" and o["condizione"] != f["condizione"]:
        return f"condizione «{o['condizione']}», cerchi «{f['condizione']}»"
    if f.get("area") == "ue" and not sito.ue:
        return "negozio fuori dall'Unione Europea"
    if f.get("area") == "it" and sito.paese != "it":
        return "negozio fuori dall'Italia"
    if f.get("extra_ue") == "escludi" and not sito.ue:
        return "negozio fuori dall'Unione Europea (escluso)"
    if f.get("spedizione_max") is not None and (o.get("spedizione") or 0) > f["spedizione_max"] + 1e-9:
        return f"spedizione {o['spedizione']:.2f} € oltre il tuo limite"
    t = set(testo.parole(o["titolo"]))
    for p in f.get("escludi", []):
        if testo.parole(p) and set(testo.parole(p)) <= t:
            return f"contiene «{p}»"
    for p in f.get("includi", []):
        if not set(testo.parole(p)) <= t:
            return f"nel titolo manca «{p}»"
    if f.get("solo_disponibili") and o.get("disponibilita") in ("esaurito", "pagina sparita"):
        return "esaurito"
    return ""


def stima_importazione(o: dict, sito, percentuale: float):
    """Negozio fuori dall'UE: IVA, dazi e dogana si stimano come % del prezzo (impostazione, 22%)."""
    o["extra_ue"] = not sito.ue
    if not sito.ue and percentuale:
        o["importazione"] = round(o["prezzo"] * percentuale / 100, 2)
        o["totale"] = round(o["totale"] + o["importazione"], 2)


def controlli(o: dict, sito, mediana: float, storico: Optional[float], f: dict) -> tuple:
    """La lista dei controlli («cosa ho verificato») e il punteggio di fiducia 0-100."""
    c: List[dict] = []

    def voce(nome, esito, dett):
        c.append(dict(nome=nome, esito=esito, dettaglio=dett))
    if o.get("frase"):
        voce("Corrispondenza", "ok", "il prodotto è nel titolo; le specifiche sono confermate dalla descrizione")
    else:
        voce("Corrispondenza", "ok", "il titolo contiene tutte le parole cercate")
    if o.get("verificata"):
        voce("Prezzo sul sito del negozio", "ok", "riletto sulla pagina del negozio")
    elif o.get("verifica_nota"):
        voce("Prezzo sul sito del negozio", "avviso", o["verifica_nota"])
    else:
        voce("Prezzo sul sito del negozio", "avviso", "non ancora riletto sulla pagina del negozio")
    if mediana:
        rapporto = o["totale"] / mediana
        if rapporto < 0.6:
            voce("Prezzo rispetto agli altri", "avviso", f"{(1 - rapporto) * 100:.0f}% sotto il prezzo tipico ({mediana:.0f} €): controlla bene")
        else:
            voce("Prezzo rispetto agli altri", "ok", f"in linea con il prezzo tipico ({mediana:.0f} €)")
    if storico:
        voce("Prezzo rispetto allo storico", "ok" if o["totale"] <= storico * 1.1 else "avviso", f"prezzo tipico dei controlli passati: {storico:.0f} €")
    voce("Spedizione", "ok" if o.get("spedizione") is not None else "avviso", "indicata" if o.get("spedizione") is not None else "non indicata: potrebbe esserci un costo in più")
    voce("Collegamento", "ok" if str(o["url"]).startswith("https://") else "avviso", "sicuro (https)" if str(o["url"]).startswith("https://") else "non cifrato (http)")
    if not sito.ue:
        voce("Negozio fuori dall'UE", "avviso", f"IVA, dazi e spedizione internazionale possono cambiare il totale" + (f" (stima inclusa: {o['importazione']:.2f} €)" if o.get("importazione") else ""))
    if o.get("valuta") and o["valuta"] != "EUR":
        voce("Valuta", "ok", f"{o.get('prezzo_orig')} {o['valuta']} convertiti in euro con il cambio della BCE")
    if o.get("disponibilita") in ("esaurito", "pagina sparita", "preordine"):
        voce("Disponibilità", "ko" if o["disponibilita"] != "preordine" else "avviso", o["disponibilita"])
    if sito.tipo == "usato" or o.get("condizione") in ("usato", "ricondizionato"):
        voce("Condizione", "avviso", f"{o.get('condizione', 'usato')}: controlla lo stato e la garanzia")
    pesi = {"ok": 100, "avviso": 55, "ko": 0}
    fid = round(sum(pesi[x["esito"]] for x in c) / len(c))
    if o.get("verificata"):
        fid = min(99, fid + 8)
    if sito.tipo in ("negozio", "comparatore"):
        fid = min(99, fid + 3)
    return c, max(5, min(99, fid))

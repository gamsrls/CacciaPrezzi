"""Le regole sul testo: prezzi, ricerca esatta in due passaggi (titolo = prodotto, descrizione = specifiche), condizione."""
from __future__ import annotations

import html as _html
import re
import unicodedata
from typing import List, Optional, Tuple

ACCESSORI = {"cover", "custodia", "custodie", "ricambio", "ricambi", "filtro", "filtri", "compatibile", "compatibili", "adattatore",
             "supporto", "pellicola", "spazzola", "spazzole", "cavo", "caricabatterie", "caricatore", "batteria", "accessorio", "accessori",
             "sacchetti", "guarnizione", "staffa", "replacement", "scatola", "vuota", "manuale", "zubehor", "ersatzteil", "hulle",
             "accessoire", "housse", "coque", "chargeur", "funda", "repuesto", "cargador"}
VARIANTI = {"pro", "max", "ultra", "plus", "mini", "lite", "slim", "fe"}
USATO = {"usato", "usata", "usati", "gebraucht", "occasion", "usado", "gebruikt", "used"}
RICONDIZIONATO = {"ricondizionato", "ricondizionata", "rigenerato", "rigenerata", "refurbished", "renewed", "reconditionne", "reacondicionado"}
VUOTE = {"il", "lo", "la", "i", "gli", "le", "un", "una", "di", "da", "con", "e", "a", "in", "the", "and", "of", "per"}
UNITA = r"gb|tb|mb|kb|mah|wh|kwh|kw|w|v|hz|ghz|mhz|mm|cm|kg|ml|mp|pollici|inch|core|cores"
_UNITA = re.compile(r"(\d+(?:[.,]\d+)?)\s*(" + UNITA + r")\b")
SPECIFICA = re.compile(r"^\d+(?:_\d+)?(?:" + UNITA + r")$")


def norm(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def parole(t: str) -> List[str]:
    """Parole utili; numero + unità diventano una parola sola («64 GB» = «64gb», «1,5 TB» = «1_5tb»)."""
    t = _UNITA.sub(lambda m: m.group(1).replace(",", ".").replace(".", "_") + m.group(2), norm(t))
    return [p for p in re.findall(r"[a-z0-9_]+", t) if p not in VUOTE]


def _presente(p: str, t: set) -> bool:
    """I codici con cifre valgono anche dentro una parola («v15» in «dysonv15»), mai in mezzo a un numero più lungo («64gb» ≠ «164gb»)."""
    if p in t:
        return True
    if len(p) >= 3 and re.search(r"\d", p):
        rx = re.compile((r"(?<![0-9])" if p[0].isdigit() else "") + re.escape(p) + (r"(?![0-9])" if p[-1].isdigit() else ""))
        return any(rx.search(w) for w in t)
    return False


def mancanti(query: str, titolo: str) -> List[str]:
    t, q = set(parole(titolo)), parole(query)
    unite = {"".join(q[i:j]) for i in range(len(q)) for j in range(i + 2, min(len(q), i + 3) + 1)}
    attaccate = {x for x in unite if x in t}                      # «MacStudio», «M5Pro»
    return [p for p in q if not (_presente(p, t) or any(p in x for x in attaccate))]


def esame_titolo(query: str, titolo: str) -> dict:
    """prodotto: parole del prodotto che mancano nel titolo (annuncio da scartare); specifiche: numero+unità da cercare nella descrizione."""
    m = mancanti(query, titolo)
    return dict(prodotto=[p for p in m if not SPECIFICA.match(p)], specifiche=[p for p in m if SPECIFICA.match(p)])


def difetti_titolo(query: str, titolo: str) -> Optional[str]:
    """Motivi per cui un titolo con tutte le parole non è comunque il prodotto: variante diversa o accessorio."""
    q, t = set(parole(query)), set(parole(titolo))
    diverse = (VARIANTI & t) - q
    if diverse:
        return "variante diversa: " + ", ".join(sorted(diverse))
    acc = (t & ACCESSORI) - q
    if acc:
        return "accessorio o ricambio: " + ", ".join(sorted(acc))
    return None


def condizione(titolo: str, tipo_sito: str = "negozio") -> str:
    t = set(parole(titolo))
    if t & RICONDIZIONATO:
        return "ricondizionato"
    if t & USATO or tipo_sito == "usato":
        return "usato"
    return "nuovo"


# ---------------------------------------------------------------- descrizione
ALTERNATIVA = re.compile(r"(\bnon\b|\bsenza\b|\banche\b|\boppure\b|\bversion[ei]\b|\bdisponibil\w*\b|\bcompatibil\w*\b|\bsimil\w*\b|\bno\b)[^.;!?]{0,25}$", re.I)
_LD = re.compile(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
_META = re.compile(r'<meta\s[^>]*?(?:name|property)=["\'](?:description|og:description|twitter:description)["\'][^>]*?>', re.I)
_CONT = re.compile(r'content=["\']([^"\']*)["\']', re.I)


def _descrizioni_json(nodo, out: list):
    if isinstance(nodo, dict):
        for k in ("description", "body", "descrizione"):
            if isinstance(nodo.get(k), str) and nodo[k].strip():
                out.append(nodo[k])
        for v in nodo.values():
            _descrizioni_json(v, out)
    elif isinstance(nodo, list):
        for v in nodo:
            _descrizioni_json(v, out)


def descrizione_pagina(html: str) -> str:
    """Solo la descrizione che la pagina dichiara (JSON-LD, meta): mai tutto il testo, dove ci sono gli «annunci simili»."""
    import json
    pezzi: List[str] = []
    for blocco in _LD.findall(html or ""):
        try:
            _descrizioni_json(json.loads(blocco.strip()), pezzi)
        except ValueError:
            pass
    for m in _META.finditer(html or ""):
        c = _CONT.search(m.group(0))
        if c:
            pezzi.append(c.group(1))
    return pulisci(" ".join(pezzi))


def pulisci(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _html.unescape(t or ""))).strip()


def cerca_specifiche(descrizione: str, specifiche: List[str]) -> Tuple[bool, str]:
    """(confermate?, frase da mostrare). Una specifica citata come alternativa o negata non vale."""
    if not descrizione:
        return False, "la pagina non ha una descrizione leggibile"
    t = set(parole(descrizione))
    manca = [s for s in specifiche if not _presente(s, t)]
    if manca:
        return False, "nella descrizione non compare " + ", ".join(manca)
    num, unita = re.match(r"(\d+(?:_\d+)?)(\D+)$", specifiche[0]).groups()
    m = re.search(r"(?<![0-9.,])" + re.escape(num).replace("_", "[.,]") + r"\s*" + unita + r"\b", descrizione, re.I)
    if not m:
        return True, descrizione[:140]
    a, b = max(0, m.start() - 60), min(len(descrizione), m.end() + 60)
    frase = ("…" if a else "") + descrizione[a:b].strip() + ("…" if b < len(descrizione) else "")
    if ALTERNATIVA.search(descrizione[max(0, m.start() - 40):m.start()]):
        return False, f"citata come alternativa o negata: «{frase}»"
    return True, frase


# ---------------------------------------------------------------- prezzi
SIMBOLI = {"EUR": ("€", "eur", "euro"), "USD": ("$", "usd", "us$"), "GBP": ("£", "gbp"), "CHF": ("chf", "fr."), "PLN": ("zł", "pln"),
           "SEK": ("kr", "sek"), "DKK": ("kr", "dkk"), "CAD": ("$", "cad", "c$"), "JPY": ("¥", "jpy", "円")}
_NUM = r"\d{1,3}(?:[.,\s' ]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
SOLO_PRIMA = {"$", "£", "¥", "us$", "c$"}          # simboli che si scrivono solo prima del numero


def a_numero(s: str) -> Optional[float]:
    s = re.sub(r"[\s' ]", "", s or "")
    if not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if re.search(r",\d{1,2}$", s) else s.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        s = s.replace(".", "")                         # «2.300» = duemilatrecento
    try:
        v = float(s)
    except ValueError:
        return None
    return v if 0 < v < 10_000_000 else None


def prezzi_nel_testo(t: str, valuta: str = "EUR") -> List[float]:
    """I prezzi scritti con il simbolo della valuta, prima o dopo il numero («1.200 €», «€ 1.200,50», «$1,049.99»)."""
    if valuta not in ("EUR", "USD", "GBP"):
        from .eredita.estrazione import prezzi_nel_testo as della_1x
        return della_1x(t or "", valuta)
    tutti = SIMBOLI.get(valuta, SIMBOLI["EUR"])
    prima = "|".join(re.escape(s) for s in tutti)
    dopo = "|".join(re.escape(s) for s in tutti if s not in SOLO_PRIMA) or "(?!x)x"
    out = []
    for m in re.finditer(rf"(?:(?:{prima})\s*({_NUM}))|(?:({_NUM})\s*(?:{dopo})(?![a-z]))", t or "", re.I):
        grezzo = m.group(1) or m.group(2)
        if valuta in ("USD", "GBP", "CAD", "JPY") and re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?", grezzo):
            grezzo = grezzo.replace(",", "")
        v = a_numero(grezzo)
        if v:
            out.append(v)
    return out

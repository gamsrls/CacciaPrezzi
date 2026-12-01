"""Estrazione di prezzi e offerte da HTML, senza modelli di IA.

Ordine di fiducia: dati strutturati (JSON-LD schema.org) > meta tag > microdata > testo.
"""
from __future__ import annotations

import contextlib
import contextvars
import json
import re
from typing import Iterable, List, Optional
from urllib.parse import urljoin

from .modelli import Offerta
from .valute import SIMBOLI

# La valuta in cui un parser deve leggere i prezzi del testo. Di norma euro; chi cerca su un sito che vende in altra
# valuta (amazon.com, amazon.co.uk, ...) la imposta con in_valuta(): tutti i parser esistenti (Amazon, eBay, Google,
# idealo, quello generico) la rispettano senza modifiche. Ogni thread ha il suo valore.
VALUTA_CORRENTE: contextvars.ContextVar = contextvars.ContextVar("valuta_corrente", default="EUR")


@contextlib.contextmanager
def in_valuta(valuta: Optional[str]):
    token = VALUTA_CORRENTE.set((valuta or "EUR").upper())
    try:
        yield
    finally:
        VALUTA_CORRENTE.reset(token)

JSONLD = re.compile(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
META = re.compile(r'<meta[^>]+(?:property|name|itemprop)=["\']([^"\']+)["\'][^>]+content=["\']([^"\']*)["\']', re.I)
META_REV = re.compile(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name|itemprop)=["\']([^"\']+)["\']', re.I)
ITEMPROP = re.compile(r'itemprop=["\']price["\'][^>]*content=["\']([^"\']+)["\']', re.I)
ITEMPROP_TESTO = re.compile(r'<[a-z]+[^>]*itemprop=["\']price["\'](?![^>]*content=)[^>]*>(.*?)</', re.I | re.S)
# Prezzi in euro scritti in italiano o in inglese: "€ 1.249,90", "1.249,90 €", "EUR 89.50"
PREZZO_TESTO = re.compile(
    # € prima del numero. Migliaia separate solo da punto o spazio non separabile (mai uno spazio normale, che
    # unirebbe due numeri: "€ 249 100 recensioni"); il lookahead impedisce di fermarsi a metà ("€ 1249,90" ≠ 124).
    r'(?:€|EUR)\s*(\d{1,3}(?:[.\u00a0\u202f]\d{3})+(?:,\d{1,2})?(?![.,]?\d)|\d+(?:[.,]\d{1,2})?(?![.,]?\d))'
    # € dopo il numero; il lookbehind impedisce di partire a metà di un numero.
    r'|(?<![\d.,])(\d{1,3}(?:[.\u00a0\u202f]\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*(?:€|EUR)',
    re.I,
)


def a_numero(raw) -> Optional[float]:
    """Converte '1.249,90', '1,249.90', '349.00', '1.249' (migliaia) in float."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw) if raw > 0 else None
    s = str(raw).strip().replace("\xa0", "").replace("\u202f", "").replace(" ", "").replace("€", "").replace("EUR", "")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    elif re.fullmatch(r"\d{1,3}\.\d{3}", s):
        # Un solo punto seguito da esattamente 3 cifre: separatore delle migliaia all'italiana.
        s = s.replace(".", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v > 0 else None


# Importi che non sono il prezzo: rate, canoni mensili, finanziamenti.
RATA_PRIMA = re.compile(r"(\brat[ae]\s+(?:da|di)\s*$|\brata\s*(?:da|di)?\s*:?\s*$|\bin\s+\d+\s+rate\s*(?:da|di)?\s*$|"
                        r"\btan\b|\btaeg\b|klarna|scalapay|paypal|\bcanone\b)", re.I)
RATA_DOPO = re.compile(r"^\s*(?:/\s*mese|al\s+mese|mensil|/\s*rata|x\s*\d+\s*rate|per\s+\d+\s+mesi|/\s*mo\b|/\s*month|"
                       r"per\s+month|a\s+month|monthly|/\s*mois|par\s+mois|/\s*monat|pro\s+monat)", re.I)
COMMENTI = re.compile(r"<!--.*?-->", re.S)


def senza_commenti(html: str) -> str:
    """Alcuni siti spezzano i prezzi con commenti HTML: '€<!-- -->90<!-- -->,74'."""
    return COMMENTI.sub("", html or "")


_NUM = r"\d{1,3}(?:[.,\u00a0\u202f]\d{3})+(?:[.,]\d{1,2})?(?![.,]?\d)|\d+(?:[.,]\d{1,2})?(?![.,]?\d)"
_REGEX_VALUTA: dict = {}


def _regex_valuta(valuta: str):
    """Un prezzo scritto con i simboli di quella valuta, prima o dopo il numero ('$1,249.90', '1.249,90 zł', '¥12,800')."""
    r = _REGEX_VALUTA.get(valuta)
    if r is None:
        simboli = sorted(SIMBOLI.get(valuta) or [valuta], key=len, reverse=True)
        alt = "|".join(re.escape(x) for x in simboli)
        # Simboli che si scrivono solo PRIMA del numero ($, £, ¥, R$…): dopo il numero sarebbero l'inizio del prezzo successivo
        # («…cleaner 1 $1,049.99» non contiene «1 $»).
        dopo = [x for x in simboli if not (x[-1] in "$£¥￥₹₩฿₱" or x in ("Rp", "RM", "R", "E£", "Rs.", "Fr.", "SFr."))] or simboli
        alt_dopo = "|".join(re.escape(x) for x in dopo)
        r = _REGEX_VALUTA[valuta] = re.compile(
            rf"(?<![A-Za-z])(?:{alt})(?![A-Za-z])\s*({_NUM})|(?<![\d.,])({_NUM})\s*(?:{alt_dopo})(?![A-Za-z])", re.I)
    return r


def _importo(testo_numero: str) -> Optional[float]:
    # "1,249" con tre cifre dopo la virgola, senza altro, sono migliaia all'americana, non 1,249
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", testo_numero or ""):
        testo_numero = testo_numero.replace(",", "")
    return a_numero(testo_numero)


def prezzi_nel_testo(testo: str, valuta: Optional[str] = None) -> List[float]:
    """Importi nella valuta data (di norma quella corrente: euro) nel testo, saltando rate e canoni
    ('3 rate da 183 €', '36,99 €/mese')."""
    testo = testo or ""
    valuta = (valuta or VALUTA_CORRENTE.get()).upper()
    rx = PREZZO_TESTO if valuta == "EUR" else _regex_valuta(valuta)
    out = []
    for m in rx.finditer(testo):
        if RATA_PRIMA.search(testo[max(0, m.start() - 22):m.start()]) or RATA_DOPO.search(testo[m.end():m.end() + 20]):
            continue
        v = a_numero(m.group(1) or m.group(2)) if valuta == "EUR" else _importo(m.group(1) or m.group(2))
        if v:
            out.append(v)
    return out


def _cammina(nodo):
    if isinstance(nodo, list):
        for n in nodo:
            yield from _cammina(n)
    elif isinstance(nodo, dict):
        yield nodo
        for v in nodo.values():
            yield from _cammina(v)


def _tipi(nodo) -> list:
    t = nodo.get("@type")
    return t if isinstance(t, list) else [t]


def blocchi_jsonld(html: str) -> list:
    out = []
    for blocco in JSONLD.findall(html or ""):
        try:
            out.append(json.loads(blocco.strip()))
        except ValueError:
            continue
    return out


LISTINO = re.compile(r"Strikethrough|ListPrice|SRP|MSRP", re.I)


def _e_listino(spec: dict) -> bool:
    """priceType StrikethroughPrice/ListPrice: è il prezzo barrato, non quello di vendita."""
    return bool(LISTINO.search(str(spec.get("priceType", ""))))


def _prezzo_offerta(off: dict):
    for chiave in ("price", "lowPrice"):
        if chiave in off:
            v = a_numero(off[chiave])
            if v:
                return v, off.get("priceCurrency") or None
    spec = off.get("priceSpecification")
    if spec:
        for s in _cammina(spec):
            if "price" in s and not _e_listino(s):
                v = a_numero(s.get("price"))
                if v:
                    return v, s.get("priceCurrency") or None
    return None


def gtin_valido(raw) -> Optional[str]:
    """Normalizza un GTIN/EAN a 14 cifre e controlla la cifra di controllo (mod 10). None se non valido."""
    cifre = re.sub(r"\D", "", str(raw or ""))
    if len(cifre) not in (8, 12, 13, 14):
        return None
    cifre = cifre.zfill(14)
    somma = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(cifre[:13]))
    return cifre if (10 - somma % 10) % 10 == int(cifre[13]) else None


def _gtin_nodo(nodo: dict) -> Optional[str]:
    for chiave in ("gtin13", "gtin", "gtin14", "gtin12", "gtin8", "ean"):
        g = gtin_valido(nodo.get(chiave))
        if g:
            return g
    return None


DISPONIBILE = {"instock", "instoreonly", "limitedavailability", "onlineonly"}
PREORDINE = {"presale", "preorder", "backorder"}
ESAURITO = {"outofstock", "soldout", "discontinued"}


def disponibilita_jsonld(off: dict) -> Optional[str]:
    """Da schema.org availability (normalizzazione come in changedetection.io, Apache-2.0) a una parola italiana."""
    raw = off.get("availability") if isinstance(off, dict) else None
    if not isinstance(raw, str) or not raw.strip():
        return None
    v = re.sub(r"\s+", "", re.sub(r"(?i)^(https?://)?schema\.org/", "", raw.strip(" \"'")).lower())
    if v in DISPONIBILE:
        return "disponibile"
    if v in PREORDINE:
        return "preordine"
    if v in ESAURITO:
        return "esaurito"
    return None


def candidati_prezzo(html: str) -> List[dict]:
    """Tutti i prezzi dichiarati in una pagina prodotto: ogni offerta JSON-LD, meta tag, microdata.

    Una pagina può contenere più prodotti (correlati, varianti): la scelta la fa chi conosce il prezzo atteso.
    """
    html = senza_commenti(html)
    out, visti = [], set()

    def aggiungi(prezzo, valuta, metodo, gtin=None, disp=None, nome=None):
        v = a_numero(prezzo)
        if v and (round(v, 2), metodo, nome) not in visti:
            visti.add((round(v, 2), metodo, nome))
            out.append(dict(prezzo=v, valuta=(valuta or VALUTA_CORRENTE.get()).upper(), metodo=metodo, gtin=gtin,
                            disponibilita=disp, nome=nome))

    for dati in blocchi_jsonld(html):
        for nodo in _cammina(dati):
            if "Product" not in _tipi(nodo) or not nodo.get("offers"):
                continue
            g = _gtin_nodo(nodo)
            nome = nodo.get("name") if isinstance(nodo.get("name"), str) else None
            for off in _cammina(nodo["offers"]):
                if not isinstance(off, dict) or _e_listino(off):
                    continue
                if "price" in off:
                    aggiungi(off["price"], off.get("priceCurrency"), "json-ld", g or _gtin_nodo(off), disponibilita_jsonld(off), nome)
                elif "lowPrice" in off:
                    aggiungi(off["lowPrice"], off.get("priceCurrency"), "json-ld (prezzo da)", g, disponibilita_jsonld(off), nome)
                spec = off.get("priceSpecification")
                if spec:
                    for sp in _cammina(spec):
                        if "price" in sp and not _e_listino(sp):
                            aggiungi(sp["price"], sp.get("priceCurrency"), "json-ld", g, disponibilita_jsonld(off), nome)
    metas = {k.lower(): v for k, v in META.findall(html)}
    metas.update({k.lower(): v for v, k in META_REV.findall(html)})
    for chiave in ("product:price:amount", "og:price:amount"):
        if metas.get(chiave):
            aggiungi(metas[chiave], metas.get("product:price:currency") or metas.get("og:price:currency"), "meta")
    for m in ITEMPROP.finditer(html):
        aggiungi(m.group(1), None, "microdata")
    for m in ITEMPROP_TESTO.finditer(html):
        p = prezzi_nel_testo(m.group(1)) or [a_numero(re.sub(r"<[^>]+>", "", m.group(1)))]
        if p and p[0]:
            aggiungi(p[0], None, "microdata")
    return out


def prezzo_pagina_prodotto(html: str) -> Optional[dict]:
    """Prezzo di una singola pagina prodotto. Ritorna dict(price, currency, source, confidence, gtin) o None."""
    html = senza_commenti(html)
    for dati in blocchi_jsonld(html):
        for nodo in _cammina(dati):
            if "Product" in _tipi(nodo) and nodo.get("offers"):
                for off in _cammina(nodo["offers"]):
                    got = _prezzo_offerta(off)
                    if got:
                        return dict(price=got[0], currency=got[1], source="json-ld", confidence="alta",
                                    gtin=_gtin_nodo(nodo) or _gtin_nodo(off))
    metas = {k.lower(): v for k, v in META.findall(html or "")}
    metas.update({k.lower(): v for v, k in META_REV.findall(html or "")})
    for chiave in ("product:price:amount", "og:price:amount", "price"):
        v = a_numero(metas.get(chiave, ""))
        if v:
            cur = metas.get("product:price:currency") or metas.get("og:price:currency") or VALUTA_CORRENTE.get()
            return dict(price=v, currency=cur, source=f"meta:{chiave}", confidence="alta")
    m = ITEMPROP.search(html or "")
    if m and a_numero(m.group(1)):
        return dict(price=a_numero(m.group(1)), currency=VALUTA_CORRENTE.get(), source="itemprop", confidence="media")
    # Ultima risorsa: il testo, senza menu, intestazioni e piè di pagina (lì stanno i prezzi di altri prodotti).
    testo = re.sub(r"<(script|style|nav|header|footer|aside)[^>]*>.*?</\1>", " ", html or "", flags=re.S | re.I)
    testo = re.sub(r"<[^>]+>", " ", testo)
    trovati = prezzi_nel_testo(testo)
    if trovati:
        return dict(price=trovati[0], currency=VALUTA_CORRENTE.get(), source="testo", confidence="bassa")
    return None


def offerte_da_jsonld(html: str, base_url: str, fonte: str) -> List[Offerta]:
    """Offerte da pagine di ricerca/listing che espongono ItemList o Product con offers."""
    out: List[Offerta] = []
    visti = set()
    for dati in blocchi_jsonld(html):
        for nodo in _cammina(dati):
            if "Product" not in _tipi(nodo):
                continue
            nome = (nodo.get("name") or "").strip()
            offers = nodo.get("offers")
            if not nome or not offers:
                continue
            for off in _cammina(offers):
                if not isinstance(off, dict) or not ({"Offer", "AggregateOffer"} & set(_tipi(off))):
                    continue
                got = _prezzo_offerta(off)
                if not got:
                    continue
                url = off.get("url") or nodo.get("url") or base_url
                url = urljoin(base_url, url)
                venditore = off.get("seller")
                negozio = venditore.get("name") if isinstance(venditore, dict) else None
                chiave = (url, got[0])
                if chiave in visti:
                    continue
                visti.add(chiave)
                out.append(Offerta(fonte=fonte, titolo=nome, prezzo=got[0], url=url, negozio=negozio,
                                   valuta=got[1], affidabilita="alta", gtin=_gtin_nodo(nodo)))
    return out


def unici(offerte: Iterable[Offerta]) -> List[Offerta]:
    visti, out = set(), []
    for o in offerte:
        k = (o.url.split("#")[0], round(o.prezzo, 2))
        if k not in visti:
            visti.add(k)
            out.append(o)
    return out

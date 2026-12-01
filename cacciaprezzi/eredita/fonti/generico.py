"""Estrazione generica di schede prodotto da una pagina di risultati, quando non c'è un parser dedicato.

Euristica: per ogni link, risale al contenitore più piccolo che contiene un prezzo e prende titolo e prezzo
da lì. I prezzi barrati (prezzo vecchio) vengono ignorati. Affidabilità sempre "bassa".
"""
from __future__ import annotations

import copy
import re
from typing import List, Optional
from urllib.parse import parse_qs, urljoin, urlparse

from ..estrazione import offerte_da_jsonld, prezzi_nel_testo, unici
from ..modelli import Offerta

# Classe di un prezzo vecchio/barrato: confronto sui pezzi del nome (price-old, a-text-strike, prezzo-barrato),
# non sottostringhe qualsiasi: "font-bold" e "price-holder" contengono "old" ma non sono prezzi barrati.
VECCHIO = re.compile(r"(?:^|[-_])(?:old|was|strike\w*|crossed|barrat\w*|list-?price|prezzo-?pieno|original)(?:$|[-_])|"
                     r"(?:old|was|original|list)price|line-through", re.I)


def pulisci_url(href: str, base_url: str) -> Optional[str]:
    if not href or href.startswith(("javascript:", "#", "mailto:", "tel:")):
        return None
    url = urljoin(base_url, href)
    p = urlparse(url)
    # Link di reindirizzamento di Google: /url?q=<destinazione> o /aclk?adurl=<destinazione>
    if p.netloc.endswith("google.com") or p.netloc.endswith("google.it"):
        qs = parse_qs(p.query)
        for chiave in ("q", "url", "adurl"):
            if p.path in ("/url", "/aclk", "/pagead/aclk") and qs.get(chiave):
                return qs[chiave][0]
    return url


def _testo_senza_barrati(nodo) -> str:
    copia = copy.copy(nodo)  # copia profonda: non toccare il documento originale
    for el in copia.find_all(["del", "s", "strike"]):
        el.decompose()
    for el in copia.find_all(class_=VECCHIO):
        el.decompose()
    return copia.get_text(" ", strip=True)


def _titolo(nodo, a) -> str:
    """Il titolo dell'annuncio, non il testo dell'intera scheda. In ordine di affidabilità: l'intestazione (h2-h4) della scheda,
    poi l'attributo title / aria-label del link, poi l'alt dell'immagine, e solo alla fine il testo del link.
    Prendere «il testo più lungo» farebbe entrare nel titolo anche descrizione, categoria e tag del sito: è così che
    un annuncio che non contiene le parole cercate sembrava contenerle."""
    def valido(c):
        return c and not prezzi_nel_testo(c) and len(c) >= 8

    gruppi = [
        [h.get_text(" ", strip=True) for h in nodo.find_all(["h2", "h3", "h4"])],
        [a.get("title") or "", a.get("aria-label") or ""],
        [img.get("alt") or "" for img in nodo.find_all("img")],
        [a.get_text(" ", strip=True)] + [altro.get_text(" ", strip=True) for altro in nodo.find_all("a")],
    ]
    for gruppo in gruppi:
        candidati = [c for c in gruppo if valido(c)]
        if candidati:
            return max(candidati, key=len)[:300]
    return ""


def offerte_euristiche(html: str, base_url: str, fonte: str, massimo: int = 80) -> List[Offerta]:
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return []
    soup = BeautifulSoup(html, "html.parser")
    # Via script e cornice della pagina (menu, intestazione, piè di pagina): lì ci sono prezzi di altri prodotti.
    for t in soup(["script", "style", "noscript", "svg", "template", "nav", "header", "footer", "aside"]):
        t.decompose()
    candidati = []  # (url, contenitore, titolo, prezzo, id degli antenati)
    visti = set()
    for a in soup.find_all("a", href=True):
        url = pulisci_url(a["href"], base_url)
        if not url or url in visti:
            continue
        nodo = a
        for _ in range(7):
            nodo = nodo.parent
            if nodo is None or nodo.name in ("body", "html"):
                break
            testo = nodo.get_text(" ", strip=True)
            if len(testo) > 700:
                break
            prezzi = prezzi_nel_testo(_testo_senza_barrati(nodo))
            if not prezzi:
                continue
            titolo = _titolo(nodo, a)
            if len(titolo) >= 12:
                visti.add(url)
                antenati = {id(p) for p in nodo.parents}
                candidati.append((url, nodo, titolo, prezzi[0], antenati))
            break
    # Un contenitore che racchiude la scheda di un altro link è un elenco, non una scheda: va scartato.
    antenati_altrui = {}
    for url, _, _, _, antenati in candidati:
        for i in antenati:
            antenati_altrui.setdefault(i, set()).add(url)
    out: List[Offerta] = []
    for url, nodo, titolo, prezzo, _ in candidati:
        if antenati_altrui.get(id(nodo), set()) - {url}:
            continue
        out.append(Offerta(fonte=fonte, titolo=titolo, prezzo=prezzo, url=url, affidabilita="bassa"))
        if len(out) >= massimo:
            break
    return out


def offerte_generiche(html: str, base_url: str, fonte: str) -> List[Offerta]:
    """Prima i dati strutturati (affidabili), poi l'euristica."""
    strutturate = offerte_da_jsonld(html, base_url, fonte)
    if len(strutturate) >= 3:
        return strutturate
    return unici(strutturate + offerte_euristiche(html, base_url, fonte))

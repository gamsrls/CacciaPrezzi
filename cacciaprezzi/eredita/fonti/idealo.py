"""idealo.it: comparatore europeo con storico prezzi proprio; blocca le richieste non da browser."""
from __future__ import annotations

import json
import re
import sys
from typing import List
from urllib.parse import quote_plus, urljoin

from ..estrazione import a_numero
from ..modelli import Offerta
from .base import cerca_con, primo, prezzo_da, testo, zuppa

NOME = "idealo"
ETICHETTA = "idealo.it"
PRIMA_HTTP = False
# Elemento che compare quando il listino è caricato: si aspetta lui invece di un tempo fisso.
PRONTO = "[class*=resultList__item], [class*=sr-resultItem]"

NEXT_DATA = re.compile(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)


def url(query: str) -> str:
    return f"https://www.idealo.it/MainSearchProductCategory.html?q={quote_plus(query)}"


def _da_next_data(html: str, base_url: str) -> List[Offerta]:
    """Se la pagina incorpora i dati di Next.js, cerca oggetti con titolo + prezzo + url."""
    m = NEXT_DATA.search(html)
    if not m:
        return []
    try:
        dati = json.loads(m.group(1))
    except ValueError:
        return []
    out = []

    def cammina(n):
        if isinstance(n, dict):
            titolo = n.get("title") or n.get("name") or n.get("productTitle")
            prezzo = n.get("price") or n.get("minPrice") or n.get("formattedPrice")
            if isinstance(prezzo, dict):
                prezzo = prezzo.get("value") or prezzo.get("amount")
            link = n.get("url") or n.get("href") or n.get("link")
            if isinstance(titolo, str) and prezzo is not None and isinstance(link, str) and a_numero(prezzo):
                out.append(Offerta(fonte=NOME, titolo=titolo, prezzo=a_numero(prezzo), url=urljoin(base_url, link),
                                   negozio="idealo.it", affidabilita="media"))
            for v in n.values():
                cammina(v)
        elif isinstance(n, list):
            for v in n:
                cammina(v)

    cammina(dati)
    return out


def estrai(html: str, base_url: str) -> List[Offerta]:
    out = _da_next_data(html, base_url)
    if out:
        return out
    for card in zuppa(html).select("[class*=resultList__item], [class*=sr-resultItem], [data-testid*=result], article"):
        titolo = testo(primo(card, "[class*=productSummary__title]", "[class*=title]", "h2", "h3"))
        prezzo = prezzo_da(primo(card, "[class*=detailedPriceInfo__price]", "[class*=price]"))
        link = primo(card, "a[href]")
        if titolo and prezzo and link is not None:
            # Il link porta alla scheda idealo con tutte le offerte dei negozi: il prezzo è il minimo trovato da idealo.
            out.append(Offerta(fonte=NOME, titolo=titolo, prezzo=prezzo, url=urljoin(base_url, link["href"]),
                               negozio="idealo.it (min.)", affidabilita="media"))
    return out


def cerca(motore, query):
    return cerca_con(sys.modules[__name__], motore, query)

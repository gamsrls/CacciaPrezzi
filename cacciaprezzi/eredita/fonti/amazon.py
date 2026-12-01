from __future__ import annotations

import sys
from typing import List
from urllib.parse import quote_plus

from ..modelli import Offerta, dominio
from .base import cerca_con, primo, prezzo_da, testo, zuppa

NOME = "amazon"
ETICHETTA = "Amazon.it"
PRIMA_HTTP = False
# Elemento che compare quando il listino è caricato: si aspetta lui invece di un tempo fisso.
PRONTO = 'div[data-component-type="s-search-result"]'


def url(query: str) -> str:
    return f"https://www.amazon.it/s?k={quote_plus(query)}"


def estrai(html: str, base_url: str) -> List[Offerta]:
    dom = dominio(base_url)                      # vale per tutti i paesi: amazon.it, amazon.de, amazon.fr…
    if "amazon." not in dom:
        dom = "amazon.it"
    out = []
    for card in zuppa(html).select('div[data-component-type="s-search-result"]'):
        asin = card.get("data-asin")
        if not asin:
            continue
        h2 = card.find("h2")
        titolo = (h2.get("aria-label") or testo(h2)) if h2 else ""
        prezzo = prezzo_da(primo(card, ".a-price:not(.a-text-price) .a-offscreen", ".a-price .a-offscreen"))
        if not titolo or not prezzo:
            continue
        sponsor = card.select_one(".puis-sponsored-label-text, .s-sponsored-label-text, [aria-label*='Sponsorizzato']")
        out.append(Offerta(fonte=NOME, titolo=("[Sponsorizzato] " if sponsor else "") + titolo, prezzo=prezzo,
                           url=f"https://www.{dom}/dp/{asin}", negozio=dom, affidabilita="alta"))
    return out


def cerca(motore, query):
    return cerca_con(sys.modules[__name__], motore, query)

"""Trovaprezzi.it: comparatore italiano, protetto da DataDome (serve il browser, a volte un CAPTCHA a mano)."""
from __future__ import annotations

import sys
from typing import List
from urllib.parse import quote_plus, urljoin

from ..modelli import Offerta
from .base import cerca_con, primo, prezzo_da, spedizione_da, testo, zuppa

NOME = "trovaprezzi"
ETICHETTA = "Trovaprezzi.it"
PRIMA_HTTP = False
# Elemento che compare quando il listino è caricato: si aspetta lui invece di un tempo fisso.
PRONTO = "[class*=listing_item]"


def url(query: str) -> str:
    return f"https://www.trovaprezzi.it/categoria.aspx?libera={quote_plus(query)}&id=-1"


def estrai(html: str, base_url: str) -> List[Offerta]:
    """Righe 'li.listing_item' (fonti: openformatproj ottobre 2026, rieko aprile 2026; da verificare sulle pagine vere)."""
    out = []
    for card in zuppa(html).select("li.listing_item, div.listing_item, [class*=listing_item]"):
        titolo = testo(primo(card, "a.item_name", ".item_name", "[class*=item_name]", "h2", "h3"))
        prezzo = prezzo_da(primo(card, ".item_basic_price", ".item_price", "[class*=basic_price]", "[class*=item_price]"))
        totale = prezzo_da(primo(card, ".item_total_price", "[class*=total_price]"))
        link = primo(card, "a.item_name[href]", "a[href*='/goto/']", "a[href]")
        logo = primo(card, ".merchant_name_and_logo img", "[class*=merchant] img")
        negozio = (logo.get("alt") if logo is not None else None) or testo(primo(card, ".merchant_name", "[class*=merchant_name]")) or None
        sped = None
        if totale and prezzo and totale >= prezzo:
            sped = round(totale - prezzo, 2)  # "Tot." di trovaprezzi include la spedizione
        else:
            sped = spedizione_da(testo(primo(card, ".item_delivery_price", "[class*=delivery]", "[class*=shipping]")))
        if titolo and prezzo and link is not None:
            out.append(Offerta(fonte=NOME, titolo=titolo, prezzo=prezzo, url=urljoin(base_url, link["href"]),
                               negozio=negozio, spedizione=sped, affidabilita="alta"))
    return out


def cerca(motore, query):
    return cerca_con(sys.modules[__name__], motore, query)

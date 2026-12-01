from __future__ import annotations

import re
import sys
from typing import List
from urllib.parse import quote_plus, urljoin

from ..modelli import Offerta, dominio
from .base import cerca_con, primo, prezzo_da, spedizione_da, testo, zuppa

NOME = "ebay"
ETICHETTA = "eBay.it"
PRIMA_HTTP = True  # eBay spesso risponde anche senza browser: si risparmia tempo e non si apre una finestra
# Elemento che compare quando il listino è caricato: si aspetta lui invece di un tempo fisso.
PRONTO = "li.s-item, li.s-card, li[data-viewport]"

SEGNAPOSTO = re.compile(r"^(shop on ebay|acquista su ebay|nuova inserzione|neues angebot|nouvelle annonce|nuevo anuncio|nieuwe aanbieding)$", re.I)
SPONSOR = re.compile(r"\b(sponsorizzat|gesponsert|sponsoris|patrocinad|gesponsord)", re.I)


def url(query: str) -> str:
    # Solo "Compralo Subito" e articoli nuovi: le aste e l'usato falserebbero il confronto.
    return f"https://www.ebay.it/sch/i.html?_nkw={quote_plus(query)}&LH_BIN=1&LH_ItemCondition=1000&_sop=15&_ipg=60"  # _sop=15: prezzo + spedizione crescente


def _dominio_ebay(base_url: str) -> str:
    d = dominio(base_url)
    return d if "ebay." in d else "ebay.it"


def estrai(html: str, base_url: str) -> List[Offerta]:
    out = []
    zz = zuppa(html)
    schede = zz.select("li.s-item") or zz.select("li.s-card") or zz.select("li[data-viewport]")
    for card in schede:
        titolo_el = primo(card, ".s-item__title", ".s-card__title", "[role=heading]", "h3")
        titolo = re.sub(r"^Nuova inserzione\s*", "", testo(titolo_el), flags=re.I).strip()
        if not titolo or SEGNAPOSTO.match(titolo):
            continue
        if SPONSOR.search(testo(card)):
            continue
        prezzo = prezzo_da(primo(card, ".s-item__price", ".s-card__price", "[class*=price]"))
        link = primo(card, "a.s-item__link", "a.su-link", "a[href*='/itm/']")
        if not prezzo or link is None:
            continue
        dest = urljoin(base_url, link.get("href", "")).split("?")[0]
        sped = spedizione_da(testo(primo(card, ".s-item__shipping", ".s-item__logisticsCost", "[class*=shipping]",
                                         "[class*=logistic]")))
        out.append(Offerta(fonte=NOME, titolo=titolo, prezzo=prezzo, url=dest, negozio=_dominio_ebay(base_url), spedizione=sped,
                           affidabilita="alta"))
    return out


def cerca(motore, query):
    return cerca_con(sys.modules[__name__], motore, query)

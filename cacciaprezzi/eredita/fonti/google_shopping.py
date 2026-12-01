"""Google Shopping: la fonte più ampia (raccoglie offerte da moltissimi negozi italiani).

La struttura HTML di Google cambia spesso e usa classi offuscate: qui si cercano le schede prodotto
tramite attributi stabili quando ci sono, altrimenti si usa il lettore generico.
"""
from __future__ import annotations

import sys
from typing import List
from urllib.parse import quote_plus

from ..modelli import Offerta, dominio
from .base import cerca_con, prezzo_da, primo, testo, zuppa
from .generico import offerte_euristiche, pulisci_url

NOME = "google"
ETICHETTA = "Google Shopping"
PRIMA_HTTP = False
# Elemento che compare quando il listino è caricato: si aspetta lui invece di un tempo fisso.
PRONTO = "#rso div[data-cid], div[data-docid]"


def url(query: str) -> str:
    # udm=28 è la scheda Shopping attuale; hl/gl forzano risultati italiani.
    return f"https://www.google.it/search?q={quote_plus(query)}&udm=28&hl=it&gl=it"


def estrai(html: str, base_url: str) -> List[Offerta]:
    """Schede '#rso div[data-oid][data-cid]' (struttura di settembre 2026, da omkarcloud/google-scraper).

    Le classi (.gkQHve titolo, .lmQWe prezzo, .DoCHT barrato, .WJMUdc venditore) sono offuscate e cambiano spesso:
    si provano per prime, poi si ripiega su attributi e testo. data-cid raggruppa lo stesso prodotto tra più venditori.
    """
    out: List[Offerta] = []
    zz = zuppa(html)
    schede = zz.select("#rso div[data-oid][data-cid]") or zz.select("div[data-cid]") or zz.select("[data-docid]")
    for card in schede:
        for barrato in card.select(".DoCHT, s, del"):
            barrato.decompose()
        titolo = testo(primo(card, ".gkQHve", "h3", "h4", "[role=heading]"))
        prezzo = prezzo_da(primo(card, ".lmQWe", "[aria-label*='€']"))
        if prezzo is None:
            for el in card.find_all("span"):
                prezzo = prezzo_da(el)
                if prezzo:
                    break
        negozio = testo(primo(card, ".WJMUdc")) or None
        a = card.find("a", href=True)
        if not (titolo and prezzo):
            continue
        dest = pulisci_url(a["href"], base_url) if a else None
        out.append(Offerta(fonte=NOME, titolo=titolo, prezzo=prezzo, url=dest or base_url,
                           negozio=negozio or (dominio(dest) if dest else "Google Shopping"), affidabilita="media"))
    if len(out) >= 3:
        return out
    return [o for o in offerte_euristiche(html, base_url, NOME) if "google." not in dominio(o.url) or "/shopping/" in o.url]


def cerca(motore, query):
    return cerca_con(sys.modules[__name__], motore, query)

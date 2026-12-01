"""Strumenti comuni alle fonti."""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from ..estrazione import a_numero, in_valuta, prezzi_nel_testo, unici
from ..valute import normalizza
from ..modelli import Offerta, Pagina
from .generico import offerte_generiche


def zuppa(html: str):
    from bs4 import BeautifulSoup
    return BeautifulSoup(html, "html.parser")


def testo(el) -> str:
    return el.get_text(" ", strip=True) if el is not None else ""


def primo(el, *selettori):
    """Il primo elemento che corrisponde a uno dei selettori CSS, nell'ordine dato."""
    for s in selettori:
        trovato = el.select_one(s)
        if trovato is not None:
            return trovato
    return None


def prezzo_da(el) -> Optional[float]:
    if el is None:
        return None
    # Prima senza separatori: '€<span>90</span><span>,74</span>' deve restare '€90,74', non '€ 90 ,74'.
    for t in (el.get_text("", strip=True), testo(el)):
        p = prezzi_nel_testo(t)
        if p:
            return p[0]
    return a_numero(testo(el))


SPEDIZIONE_CONDIZIONATA = re.compile(
    r"(gratis|gratuit\w*|free|kostenlos|gratuite?)(?:\s+(?:shipping|delivery|spedizione|consegna|versand|livraison|envío))?\s*"
    r"(?:per\s+ordini\s+)?(?:sopra|oltre|da|over|above|ab|dès|desde|a\s+partire\s+da)\s*"
    r"(?:i\s+)?(?:[€$£¥]\s*)?[\d.,]+\s*(?:€|eur|usd|gbp|\$|£|¥)?",
    re.I)
GRATIS = re.compile(r"gratis|gratuit|\bfree\b", re.I)


def spedizione_da(t: str) -> Optional[float]:
    """'+ 4,99 €' → 4.99; 'Spedizione gratuita' → 0; 'Spedizione 4,99 € (gratis sopra 49 €)' → 4.99."""
    t = t or ""
    if not t:
        return None
    senza = SPEDIZIONE_CONDIZIONATA.sub(" ", t)
    p = prezzi_nel_testo(senza)
    if p:
        return p[0]
    if senza == t and GRATIS.search(t):
        return 0.0
    return None  # solo "gratis sopra X €": il costo base non è scritto


def cerca_con(modulo, motore, query: str) -> Tuple[List[Offerta], Optional[Pagina]]:
    """Apre la pagina di ricerca del sito e ne legge le offerte, portandole in euro (vedi valute.py)."""
    valuta_sito = (getattr(modulo, "VALUTA", None) or "EUR").upper()
    paese = getattr(modulo, "paese", "it")
    pagina = motore.apri(modulo.url(query), prima_http=getattr(modulo, "PRIMA_HTTP", False), pronto=getattr(modulo, "PRONTO", None))
    if pagina.bloccata and (pagina.bloccata.startswith("HTTP") or len(pagina.html or "") < 3000):
        return [], pagina                  # risposta d'errore o pagina vuota: blocco vero
    with in_valuta(valuta_sito):           # i parser leggono i prezzi nella valuta del sito
        offerte = modulo.estrai(pagina.html, pagina.url)
        if not offerte:
            offerte = offerte_generiche(pagina.html, pagina.url, modulo.NOME)
    if pagina.bloccata:
        # PRIMA IL SUCCESSO: molte pagine contengono gli script anti-robot (o un CAPTCHA nel modulo di accesso) ma mostrano
        # comunque i prodotti. Se ci sono almeno 3 offerte, la pagina NON era bloccata: era un falso allarme.
        if len(offerte) >= 3:
            pagina.note.append(f"segnali anti-robot ({pagina.bloccata}) ignorati: la pagina mostra {len(offerte)} offerte")
            pagina.bloccata = None
        else:
            return [], pagina
    return unici(normalizza(offerte, valuta_sito, paese)), pagina

"""Valute, cambi e paesi.

Il programma ragiona SEMPRE in euro: un negozio che vende in dollari, sterline o yen viene convertito al momento della
lettura, e restano salvati il prezzo originale e il cambio usato (così nel cruscotto vedi «649 $ ≈ 598 €»).

Cambi: quelli ufficiali della Banca Centrale Europea (gratis, senza chiavi), scaricati al massimo una volta al giorno e
tenuti in un file. Senza internet si usa l'ultimo file; se non c'è mai stato, una tabella di riserva INDICATIVA (valori
approssimati, segnati come «di riserva»: il confronto resta utile ma non va preso al centesimo).

Extra-UE: un negozio fuori dall'Unione Europea (Stati Uniti, Regno Unito, Svizzera, Cina…) non ha lo stesso totale
di uno italiano: IVA, dazi e spedizione possono cambiarlo. Le sue offerte portano il segno «extra-UE», e per
confrontarle in modo onesto puoi aggiungere una stima di IVA/dazi (impostazione, 22% di base).
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional, Tuple

from . import archivio

URL_BCE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
VALIDITA_ORE = 24

# Euro per 1 unità. Valori di RISERVA: approssimati, usati solo se non c'è mai stato un aggiornamento dalla BCE.
RISERVA: Dict[str, float] = {
    "EUR": 1.0, "USD": 0.92, "GBP": 1.17, "CHF": 1.06, "JPY": 0.0061, "CAD": 0.67, "AUD": 0.61, "NZD": 0.56, "CNY": 0.127,
    "HKD": 0.118, "SGD": 0.69, "TWD": 0.029, "KRW": 0.00067, "INR": 0.011, "THB": 0.026, "MYR": 0.2, "IDR": 0.000058,
    "PHP": 0.016, "PLN": 0.234, "SEK": 0.089, "NOK": 0.086, "DKK": 0.134, "CZK": 0.04, "HUF": 0.0025, "RON": 0.2,
    "BGN": 0.511, "TRY": 0.027, "ILS": 0.25, "AED": 0.25, "SAR": 0.245, "EGP": 0.019, "ZAR": 0.05, "BRL": 0.17,
    "MXN": 0.05, "ARS": 0.001, "CLP": 0.00098, "COP": 0.00022,
}

# Simboli con cui i siti scrivono ogni valuta (i più lunghi per primi: «US$» prima di «$»).
SIMBOLI: Dict[str, List[str]] = {
    "EUR": ["€", "EUR"], "USD": ["US$", "USD", "$"], "GBP": ["£", "GBP"], "JPY": ["￥", "¥", "JPY", "円"],
    "CNY": ["CN¥", "RMB", "CNY", "¥", "元"], "CAD": ["CA$", "C$", "CAD", "$"], "AUD": ["AU$", "A$", "AUD", "$"],
    "NZD": ["NZ$", "NZD", "$"], "HKD": ["HK$", "HKD", "$"], "SGD": ["S$", "SGD", "$"], "TWD": ["NT$", "TWD", "$"],
    "MXN": ["MX$", "MXN", "$"], "ARS": ["AR$", "ARS", "$"], "CLP": ["CLP", "$"], "COP": ["COP", "$"], "BRL": ["R$", "BRL"],
    "CHF": ["CHF", "SFr.", "Fr."], "SEK": ["SEK", "kr"], "NOK": ["NOK", "kr"], "DKK": ["DKK", "kr"], "PLN": ["zł", "PLN"],
    "CZK": ["Kč", "CZK"], "HUF": ["Ft", "HUF"], "RON": ["lei", "RON"], "BGN": ["лв", "BGN"], "TRY": ["₺", "TRY", "TL"],
    "INR": ["₹", "Rs.", "INR"], "KRW": ["₩", "KRW"], "AED": ["AED", "د.إ"], "SAR": ["SAR", "SR", "ر.س"], "ILS": ["₪", "ILS"],
    "ZAR": ["ZAR", "R"], "THB": ["฿", "THB"], "EGP": ["EGP", "E£", "LE"], "MYR": ["RM", "MYR"], "IDR": ["Rp", "IDR"],
    "PHP": ["₱", "PHP"],
}

# paese → (nome, valuta, nell'Unione Europea?, continente)
PAESI: Dict[str, Tuple[str, str, bool, str]] = {
    "it": ("Italia", "EUR", True, "europa"), "de": ("Germania", "EUR", True, "europa"), "fr": ("Francia", "EUR", True, "europa"),
    "es": ("Spagna", "EUR", True, "europa"), "nl": ("Paesi Bassi", "EUR", True, "europa"), "be": ("Belgio", "EUR", True, "europa"),
    "at": ("Austria", "EUR", True, "europa"), "pt": ("Portogallo", "EUR", True, "europa"), "ie": ("Irlanda", "EUR", True, "europa"),
    "fi": ("Finlandia", "EUR", True, "europa"), "gr": ("Grecia", "EUR", True, "europa"), "lu": ("Lussemburgo", "EUR", True, "europa"),
    "sk": ("Slovacchia", "EUR", True, "europa"), "si": ("Slovenia", "EUR", True, "europa"), "hr": ("Croazia", "EUR", True, "europa"),
    "pl": ("Polonia", "PLN", True, "europa"), "se": ("Svezia", "SEK", True, "europa"), "dk": ("Danimarca", "DKK", True, "europa"),
    "cz": ("Repubblica Ceca", "CZK", True, "europa"), "hu": ("Ungheria", "HUF", True, "europa"), "ro": ("Romania", "RON", True, "europa"),
    "bg": ("Bulgaria", "BGN", True, "europa"),
    "gb": ("Regno Unito", "GBP", False, "europa"), "ch": ("Svizzera", "CHF", False, "europa"), "no": ("Norvegia", "NOK", False, "europa"),
    "tr": ("Turchia", "TRY", False, "europa"),
    "us": ("Stati Uniti", "USD", False, "nordamerica"), "ca": ("Canada", "CAD", False, "nordamerica"),
    "mx": ("Messico", "MXN", False, "sudamerica"), "br": ("Brasile", "BRL", False, "sudamerica"),
    "ar": ("Argentina", "ARS", False, "sudamerica"), "cl": ("Cile", "CLP", False, "sudamerica"), "co": ("Colombia", "COP", False, "sudamerica"),
    "cn": ("Cina", "CNY", False, "asia"), "hk": ("Hong Kong", "HKD", False, "asia"), "jp": ("Giappone", "JPY", False, "asia"),
    "kr": ("Corea del Sud", "KRW", False, "asia"), "tw": ("Taiwan", "TWD", False, "asia"), "sg": ("Singapore", "SGD", False, "asia"),
    "in": ("India", "INR", False, "asia"), "th": ("Thailandia", "THB", False, "asia"), "my": ("Malesia", "MYR", False, "asia"),
    "id": ("Indonesia", "IDR", False, "asia"), "ph": ("Filippine", "PHP", False, "asia"),
    "ae": ("Emirati Arabi", "AED", False, "mediooriente"), "sa": ("Arabia Saudita", "SAR", False, "mediooriente"),
    "il": ("Israele", "ILS", False, "mediooriente"), "eg": ("Egitto", "EGP", False, "mediooriente"),
    "za": ("Sudafrica", "ZAR", False, "africa"),
    "au": ("Australia", "AUD", False, "oceania"), "nz": ("Nuova Zelanda", "NZD", False, "oceania"),
    # negozi internazionali che sull'indirizzo italiano mostrano prezzi in euro con IVA (sistema IOSS)
    "mondo": ("Marketplace internazionali", "EUR", True, "mondo"),
    "personale": ("I tuoi siti", "EUR", True, "personale"),
}
CONTINENTI = {"europa": "Europa", "nordamerica": "Nord America", "sudamerica": "America Latina", "asia": "Asia",
              "mediooriente": "Medio Oriente", "africa": "Africa", "oceania": "Oceania", "mondo": "Marketplace internazionali",
              "personale": "I tuoi siti"}

# Estensione dell'indirizzo → (valuta, paese): per Amazon, eBay e simili che usano lo stesso modello in tanti paesi.
_TLD = [(".co.uk", "GBP", "gb"), (".uk", "GBP", "gb"), (".com.au", "AUD", "au"), (".au", "AUD", "au"), (".co.jp", "JPY", "jp"),
        (".jp", "JPY", "jp"), (".ca", "CAD", "ca"), (".in", "INR", "in"), (".com.br", "BRL", "br"), (".com.mx", "MXN", "mx"),
        (".se", "SEK", "se"), (".pl", "PLN", "pl"), (".ae", "AED", "ae"), (".sa", "SAR", "sa"), (".sg", "SGD", "sg"),
        (".com.tr", "TRY", "tr"), (".eg", "EGP", "eg"), (".ch", "CHF", "ch"), (".no", "NOK", "no"), (".dk", "DKK", "dk"),
        (".cz", "CZK", "cz"), (".hu", "HUF", "hu"), (".ro", "RON", "ro"), (".it", "EUR", "it"), (".de", "EUR", "de"),
        (".fr", "EUR", "fr"), (".es", "EUR", "es"), (".nl", "EUR", "nl"), (".be", "EUR", "be"), (".at", "EUR", "at"),
        (".pt", "EUR", "pt"), (".ie", "EUR", "ie"), (".com", "USD", "us")]


def valuta_e_paese_da_dominio(dom: str) -> Tuple[str, str]:
    """('GBP', 'gb') per amazon.co.uk; ('USD', 'us') per amazon.com. Per estensioni sconosciute: euro, Italia."""
    dom = (dom or "").lower().rstrip(".")
    for suffisso, valuta, paese in _TLD:
        if dom.endswith(suffisso):
            return valuta, paese
    return "EUR", "it"


def paese_ue(paese: Optional[str]) -> bool:
    info = PAESI.get((paese or "it").lower())
    return True if info is None else info[2]


def valuta_del_paese(paese: Optional[str]) -> str:
    info = PAESI.get((paese or "it").lower())
    return info[1] if info else "EUR"


# ------------------------------------------------------------------------------------------------ cambi
def _file():
    return archivio.CARTELLA / "cambi.json"


def _leggi_cache() -> Tuple[Dict[str, float], Optional[datetime]]:
    try:
        d = json.loads(_file().read_text(encoding="utf-8"))
        tabella = {k: float(v) for k, v in d["euro_per_unita"].items() if float(v) > 0}
        return tabella, datetime.fromisoformat(d["aggiornato"])
    except (OSError, ValueError, KeyError, TypeError):
        return {}, None


def da_xml_bce(xml: str) -> Dict[str, float]:
    """Dal file della BCE (unità di valuta per 1 euro) agli euro per 1 unità."""
    out = {}
    for codice, tasso in re.findall(r"currency=['\"]([A-Z]{3})['\"]\s+rate=['\"]([\d.]+)['\"]", xml or ""):
        try:
            t = float(tasso)
        except ValueError:
            continue
        if t > 0:
            out[codice] = 1.0 / t
    return out


def _scarica_bce() -> str:
    req = urllib.request.Request(URL_BCE, headers={"User-Agent": "CacciaPrezzi"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return r.read().decode("utf-8", errors="replace")


def aggiorna_cambi(forza: bool = False, scarica=None, ora: Optional[datetime] = None) -> bool:
    """Scarica i cambi della BCE se quelli salvati hanno più di un giorno. Ritorna True se ha aggiornato. Mai errori."""
    ora = ora or datetime.now()
    _, quando = _leggi_cache()
    if not forza and quando and ora - quando < timedelta(hours=VALIDITA_ORE):
        return False
    try:
        tabella = da_xml_bce((scarica or _scarica_bce)())
    except Exception:
        return False
    if len(tabella) < 10:                   # un file strano non deve sostituire quello buono
        return False
    archivio.CARTELLA.mkdir(parents=True, exist_ok=True)
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(aggiornato=ora.isoformat(timespec="seconds"), euro_per_unita=tabella), indent=1), encoding="utf-8")
    tmp.replace(_file())
    return True


def cambio(valuta: str) -> Tuple[float, str]:
    """(euro per 1 unità, origine) con origine = 'euro' | 'BCE' | 'BCE (non aggiornato)' | 'di riserva'. ValueError se ignota."""
    v = (valuta or "EUR").upper()
    if v == "EUR":
        return 1.0, "euro"
    tabella, quando = _leggi_cache()
    if v in tabella:
        fresco = quando is not None and datetime.now() - quando < timedelta(hours=VALIDITA_ORE * 3)
        return tabella[v], "BCE" if fresco else "BCE (non aggiornato)"
    if v in RISERVA:
        return RISERVA[v], "di riserva"
    raise ValueError(f"valuta sconosciuta: {v}")


def info_cambi() -> dict:
    tabella, quando = _leggi_cache()
    return dict(aggiornati=quando.isoformat(timespec="seconds") if quando else None, origine="BCE" if tabella else "di riserva",
                valute=len(tabella) or len(RISERVA))


# ------------------------------------------------------------------------------------------------ normalizzazione
def normalizza(offerte: Iterable, valuta_sito: str = "EUR", paese: str = "it", log=None) -> list:
    """Porta le offerte in euro. `valuta` None = quella del sito. Le offerte con valuta ignota vengono scartate."""
    out = []
    extra_ue = not paese_ue(paese)
    for o in offerte:
        v = (o.valuta or valuta_sito or "EUR").upper()
        try:
            tasso, _ = cambio(v)
        except ValueError:
            if log:
                log(f"  offerta scartata: valuta {v} non riconosciuta")
            continue
        o.valuta = v
        if v != "EUR":
            o.prezzo_orig = o.prezzo
            o.cambio = tasso
            o.prezzo = round(o.prezzo * tasso, 2)
            if o.spedizione:
                o.spedizione = round(o.spedizione * tasso, 2)
        o.extra_ue = extra_ue
        out.append(o)
    return out

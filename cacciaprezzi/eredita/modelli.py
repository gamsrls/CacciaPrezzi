from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse


@dataclass
class Offerta:
    fonte: str
    titolo: str
    prezzo: float
    url: str
    negozio: Optional[str] = None
    spedizione: Optional[float] = None
    valuta: Optional[str] = None       # None = quella del sito (vedi valute.normalizza); dopo la lettura è un codice come EUR, USD
    affidabilita: str = "media"
    pertinenza: float = 0.0
    gtin: Optional[str] = None
    disponibilita: str = "sconosciuta"  # disponibile | esaurito | preordine | pagina sparita | sconosciuta
    # Valute: `prezzo` e `spedizione` sono SEMPRE in euro (tutto il programma ragiona in euro); se il sito vende in altra
    # valuta, qui restano il prezzo originale e il cambio usato per convertire.
    prezzo_orig: Optional[float] = None
    cambio: Optional[float] = None
    extra_ue: bool = False             # negozio fuori dall'Unione Europea: IVA, dazi e spedizione possono cambiare il totale
    importazione: Optional[float] = None   # stima IVA/dazi in euro, sommata al totale (solo se l'utente lo sceglie)
    condizione: str = "sconosciuta"    # nuovo | usato | ricondizionato | sconosciuta
    controlli: Optional[list] = None   # [{"nome", "esito": ok|avviso|ko, "dettaglio"}] (vedi controlli.py)
    fiducia: Optional[int] = None      # 0-100, sintesi dei controlli

    def __post_init__(self):
        # Caratteri di controllo invisibili (a volte presenti nei titoli dei siti) rompono il file Excel.
        self.titolo = pulisci(self.titolo)
        self.negozio = pulisci(self.negozio) if self.negozio else self.negozio
        if not self.negozio and self.url:
            self.negozio = dominio(self.url)

    @property
    def totale(self) -> float:
        return round(self.prezzo + (self.spedizione or 0.0) + (self.importazione or 0.0), 2)


@dataclass
class Pagina:
    url: str
    html: str
    stato: Optional[int] = None
    bloccata: Optional[str] = None  # motivo del blocco, se rilevato
    motore: str = ""
    note: list = field(default_factory=list)
    immagine: Optional[bytes] = None   # screenshot JPEG della pagina (solo dal browser), per capire cosa è successo


CONTROLLO = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def pulisci(testo: Optional[str]) -> str:
    return re.sub(r"\s+", " ", CONTROLLO.sub(" ", testo or "")).strip()


def dominio(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host

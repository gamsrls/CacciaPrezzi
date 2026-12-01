"""Impostazioni di CacciaPrezzi Cosmo: un file JSON a sezioni (impostazioni.json), compatibile con quello della versione 1.x.

Ogni opzione è descritta UNA volta qui (titolo, aiuto, tipo, valori ammessi, predefinito) e da questa descrizione nascono sia i
controlli sia la pagina Impostazioni: un valore sbagliato viene scartato e resta quello di prima. Le variabili d'ambiente
(CACCIAPREZZI_SILENZIO) hanno la precedenza.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

from . import archivio

PALETTE = [("cosmo", "Cosmo (ciano e viola)"), ("aurora", "Aurora (verde e turchese)"), ("nova", "Nova (arancio e rosso)"),
           ("ghiaccio", "Ghiaccio (azzurro)"), ("magenta", "Magenta (rosa e viola)"), ("oro", "Oro (giallo e ambra)"), ("libero", "Colore libero…")]


def _c(chiave, titolo, aiuto, tipo, predefinito, **k) -> dict:
    return dict(chiave=chiave, titolo=titolo, aiuto=aiuto, tipo=tipo, predefinito=predefinito, **k)


SEZIONI: List[dict] = [
    dict(id="aspetto", titolo="Aspetto", icona="🎨", descrizione="Colori, tema e animazioni dell'universo.", campi=[
        _c("tema", "Tema", "Notte è lo spazio scuro; Alba è chiaro (più leggibile al sole); Automatico segue il computer.", "scelta", "notte",
           opzioni=[["notte", "Notte"], ["alba", "Alba"], ["auto", "Automatico"]]),
        _c("palette", "Palette dei colori", "Cambia i colori di pulsanti, numeri, orbite e podio.", "scelta", "cosmo", opzioni=[list(p) for p in PALETTE]),
        _c("colore", "Colore libero", "Usato con la palette «Colore libero».", "colore", "#4ef0ff"),
        _c("stelle", "Stelle", "Meno stelle = animazione più leggera.", "scelta", "normali", opzioni=[["poche", "Poche"], ["normali", "Normali"], ["tante", "Tante"]]),
        _c("velocita", "Velocità delle orbite", "", "scelta", "normale", opzioni=[["ferme", "Ferme"], ["lenta", "Lenta"], ["normale", "Normale"], ["veloce", "Veloce"]]),
        _c("movimento", "Animazioni ed effetti", "Orbite, razzi, coriandoli. Spegnile se il computer è lento.", "si_no", True),
        _c("etichette", "Nomi sui pianeti", "Mostra nome e prezzo sotto ogni pianeta.", "si_no", True),
        _c("testo", "Dimensione del testo", "", "scelta", 100, opzioni=[[90, "Piccolo"], [100, "Normale"], [112, "Grande"], [125, "Molto grande"]]),
    ]),
    dict(id="ricerca", titolo="Ricerca", icona="🔎", descrizione="Come cerca e quanto è severa. I valori «di partenza» riempiono la console di lancio.", campi=[
        _c("esatta", "Ricerca esatta", "Il prodotto deve stare nel titolo dell'annuncio, varianti e accessori fuori.", "si_no", True),
        _c("descrizione", "Specifiche nella descrizione", "Se il titolo non scrive «64 GB», leggo la descrizione dell'annuncio.", "si_no", True),
        _c("conferme_max", "Descrizioni da leggere per controllo", "Più annunci = più preciso ma più lento. Su un Mac sempre acceso conviene alto.", "scelta", 60,
           opzioni=[[20, "20"], [60, "60 (consigliato)"], [120, "120"], [300, "300 (massimo)"]]),
        _c("verifica_migliori", "Verifica sul sito del negozio", "Apro la pagina delle migliori offerte e ricontrollo il prezzo (0 = mai).", "scelta", 3,
           opzioni=[[0, "Mai"], [3, "Le 3 migliori"], [5, "Le 5 migliori"], [10, "Le 10 migliori"]]),
        _c("giorni", "Durata di partenza", "", "scelta", 7, opzioni=[[1, "1 giorno"], [3, "3 giorni"], [7, "7 giorni"], [14, "14 giorni"], [30, "30 giorni"], [60, "60 giorni"]]),
        _c("ogni_ore", "Frequenza di partenza", "", "scelta", 6, opzioni=[[1, "Ogni ora"], [3, "Ogni 3 ore"], [6, "Ogni 6 ore"], [12, "Ogni 12 ore"], [24, "Ogni giorno"]]),
        _c("condizione", "Condizione di partenza", "", "scelta", "tutte", opzioni=[["tutte", "Tutte"], ["nuovo", "Solo nuovo"], ["usato", "Solo usato"], ["ricondizionato", "Solo ricondizionato"]]),
        _c("area", "Zona di partenza", "", "scelta", "mondo", opzioni=[["mondo", "Tutto il mondo"], ["ue", "Unione Europea"], ["it", "Solo Italia"]]),
        _c("extra_ue", "Negozi fuori dall'Unione Europea", "IVA, dazi e spedizione internazionale cambiano il totale.", "scelta", "con_stima",
           opzioni=[["con_stima", "Includi con stima di IVA e dazi"], ["includi", "Includi senza stima"], ["escludi", "Escludi"]]),
        _c("maggiorazione_extra_ue", "Stima di IVA e dazi (%)", "Aggiunta al totale dei negozi extra-UE.", "numero", 22.0, minimo=0, massimo=100, passo=1),
        _c("fiducia_min", "Fiducia minima", "Scarta le offerte con punteggio di fiducia più basso (0-100).", "numero", 0, minimo=0, massimo=100, passo=5, intero=True),
        _c("solo_disponibili", "Solo disponibili", "Fuori gli esauriti.", "si_no", False),
    ]),
    dict(id="browser", titolo="Browser", icona="🌐", descrizione="Il Chrome che il nucleo comanda in background.", campi=[
        _c("schede", "Siti interrogati insieme", "Più schede = controlli più veloci. Ogni singolo sito resta rispettato con le sue pause.", "scelta", 4,
           opzioni=[[1, "1 alla volta"], [2, "2"], [4, "4 (consigliato)"], [6, "6"], [8, "8"]]),
        _c("blocca_risorse", "Non scaricare immagini e video", "Pagine più leggere e veloci.", "si_no", True),
        _c("banner", "Banner dei cookie", "Si chiudono da soli con un clic.", "scelta", "accetta", opzioni=[["accetta", "Accetta"], ["rifiuta", "Rifiuta i facoltativi"]]),
        _c("chiudi_popup", "Chiudi i popup", "Newsletter, «scarica l'app» e simili.", "si_no", True),
        _c("modo", "Come gira il browser", "Invisibile (consigliato): nessuna finestra, nessuna scheda, nessuna icona nel Dock o nella barra: non vedi niente. "
           "Fuori schermo: un Chrome vero con la finestra oltre il bordo; qualche sito lo tratta meglio, ma su Mac e Windows compare l'icona di Chrome durante i controlli.", "scelta", "invisibile",
           opzioni=[["invisibile", "Invisibile (nessuna finestra)"], ["fuori_schermo", "Fuori schermo (compare l'icona di Chrome)"]]),
        _c("pausa_min", "Pausa tra due pagine dello stesso sito (min, secondi)", "", "numero", 3, minimo=1, massimo=30, passo=1, intero=True),
        _c("pausa_max", "Pausa tra due pagine dello stesso sito (max, secondi)", "", "numero", 6, minimo=2, massimo=60, passo=1, intero=True),
        _c("chiudi_dopo_min", "Chiudi il browser dopo (minuti di riposo)", "Niente Chrome acceso inutilmente.", "scelta", 10, opzioni=[[2, "2"], [10, "10"], [30, "30"], [0, "Mai"]]),
    ]),
    dict(id="orchestratore", titolo="Anti-robot", icona="🛡", descrizione="Cosa succede quando un sito chiede di dimostrare che non sei un robot. I CAPTCHA non si risolvono né si aggirano.", campi=[
        _c("attivo", "Orchestratore automatico", "Mette da parte i siti che chiedono verifiche, li sostituisce con altri e li riprova da solo.", "si_no", True),
        _c("sostituti", "Sostituti per controllo", "Quanti siti al massimo interroga al posto di quelli in pausa.", "scelta", 3, opzioni=[[0, "Nessuno"], [2, "2"], [3, "3 (consigliato)"], [4, "4"], [6, "6"]]),
        _c("attesa_ore", "Riprova un sito in pausa dopo", "Si allunga se continua a bloccare (fino a 48 ore).", "scelta", 12, opzioni=[[2, "2 ore"], [6, "6 ore"], [12, "12 ore"], [24, "1 giorno"], [48, "2 giorni"]]),
    ]),
    dict(id="notifiche", titolo="Notifiche", icona="🔔", descrizione="Avvisi sul computer.", campi=[
        _c("attive", "Notifiche di sistema", "Prezzo sotto il tuo massimo, nuovo record, ricerca conclusa.", "si_no", True),
        _c("suono", "Con suono", "", "si_no", True),
        _c("silenzio", "Ore di silenzio", "Niente suoni in questa fascia (es. 23-8).", "fascia", "23-8"),
        _c("solo_sotto_massimo", "Solo se sotto il mio massimo", "Niente avvisi per i semplici record di prezzo.", "si_no", False),
    ]),
    dict(id="archivio", titolo="Archivio", icona="🗄", descrizione="Quanto tenere e quando pulire.", campi=[
        _c("ritenzione_giorni", "Cancella le ricerche concluse dopo", "0 = mai. Le ricerche attive non si cancellano mai da sole.", "scelta", 0,
           opzioni=[[0, "Mai"], [30, "30 giorni"], [90, "90 giorni"], [180, "6 mesi"], [365, "1 anno"]]),
        _c("max_ricerche_attive", "Ricerche attive al massimo", "", "numero", 40, minimo=1, massimo=200, passo=1, intero=True),
        _c("tieni_scartate", "Conserva gli annunci scartati", "Servono a capire perché un annuncio è stato escluso.", "si_no", True),
    ]),
    dict(id="valute", titolo="Valute", icona="💶", descrizione="I prezzi esteri si convertono in euro con i cambi della Banca Centrale Europea.", campi=[
        _c("aggiorna_cambi", "Aggiorna i cambi ogni giorno", "", "si_no", True),
    ]),
    dict(id="rete", titolo="Telefono e rete", icona="📱", descrizione="Aprire CacciaPrezzi dal telefono o da un altro computer (Tailscale o Wi-Fi di casa).", campi=[
        _c("attiva", "Accesso dalla rete", "Serve un codice di accesso. Riavvia il nucleo dopo averlo cambiato.", "si_no", False),
    ]),
    dict(id="avvio", titolo="Avvio", icona="🚀", descrizione="", campi=[
        _c("finestra_app", "Apri come app", "In una finestra tutta sua, senza schede.", "si_no", True),
    ]),
]
CAMPI = {(s["id"], c["chiave"]): c for s in SEZIONI for c in s["campi"]}


def predefinite() -> Dict[str, Dict[str, Any]]:
    return {s["id"]: {c["chiave"]: c["predefinito"] for c in s["campi"]} for s in SEZIONI}


def _controlla(campo: dict, v: Any) -> Any:
    t = campo["tipo"]
    if t == "si_no":
        if not isinstance(v, bool):
            raise ValueError("deve essere sì o no")
        return v
    if t == "scelta":
        validi = [o[0] for o in campo["opzioni"]]
        if v not in validi or isinstance(v, bool):
            raise ValueError("valore non ammesso")
        return v
    if t == "numero":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not campo["minimo"] <= v <= campo["massimo"]:
            raise ValueError(f"da {campo['minimo']} a {campo['massimo']}")
        return int(v) if campo.get("intero") else float(v)
    if t == "colore":
        if not isinstance(v, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            raise ValueError("colore non valido")
        return v.lower()
    if t == "fascia":
        if not isinstance(v, str) or not re.fullmatch(r"\d{1,2}-\d{1,2}", v) or any(int(x) > 24 for x in v.split("-")):
            raise ValueError("scrivi due ore separate da un trattino, per esempio 23-8")
        return v
    raise ValueError("tipo sconosciuto")


def _file():
    return archivio.cartella() / "impostazioni.json"


def carica() -> Dict[str, Dict[str, Any]]:
    out = predefinite()
    try:
        grezzo = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        grezzo = {}
    for sez, valori in (grezzo.items() if isinstance(grezzo, dict) else []):
        if isinstance(valori, dict):
            for k, v in valori.items():
                if (sez, k) in CAMPI:
                    try:
                        out[sez][k] = _controlla(CAMPI[(sez, k)], v)
                    except ValueError:
                        pass
    env = os.environ.get("CACCIAPREZZI_SILENZIO")
    if env:
        try:
            out["notifiche"]["silenzio"] = _controlla(CAMPI[("notifiche", "silenzio")], env)
        except ValueError:
            pass
    return out


def valida(modifiche: Any) -> Dict[str, Dict[str, Any]]:
    if not isinstance(modifiche, dict):
        raise ValueError("Richiesta non valida.")
    pulite: Dict[str, Dict[str, Any]] = {}
    for sez, valori in modifiche.items():
        if not isinstance(valori, dict):
            raise ValueError(f"Impostazione sconosciuta: {sez}")
        for k, v in valori.items():
            if (sez, k) not in CAMPI:
                raise ValueError(f"Impostazione sconosciuta: {sez}.{k}")
            try:
                pulite.setdefault(sez, {})[k] = _controlla(CAMPI[(sez, k)], v)
            except ValueError as e:
                raise ValueError(f"{CAMPI[(sez, k)]['titolo']}: {e}")
    return pulite


def salva(modifiche: Any) -> Dict[str, Dict[str, Any]]:
    pulite = valida(modifiche)
    attuali = carica()
    for sez, valori in pulite.items():
        attuali[sez].update(valori)
    return _scrivi(attuali)


def _scrivi(dati: dict) -> Dict[str, Dict[str, Any]]:
    archivio.cartella().mkdir(parents=True, exist_ok=True)
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, _file())
    return carica()


def ripristina() -> Dict[str, Dict[str, Any]]:
    try:
        _file().unlink()
    except OSError:
        pass
    return carica()


def schema() -> List[dict]:
    return SEZIONI


def v(sezione: str, chiave: str):
    return carica()[sezione][chiave]

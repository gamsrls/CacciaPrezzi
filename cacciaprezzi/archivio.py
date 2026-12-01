"""Archivio SQLite: ricerche, offerte, esiti dei siti, salute dei siti e il «flusso» (registro degli eventi in tempo reale).

Tutto ciò che succede (un sito parte, risponde, un record cade) è una riga del flusso: l'interfaccia non interroga a ripetizione,
ascolta il flusso. Una connessione per thread, modalità WAL: il server legge mentre il motore scrive.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Optional


def cartella() -> Path:
    d = os.environ.get("CACCIAPREZZI_HOME")
    if d:
        return Path(d)
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "CacciaPrezzi"
    return Path.home() / ".cacciaprezzi"


SCHEMA = """
CREATE TABLE IF NOT EXISTS ricerche(id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL, creata TEXT, scadenza TEXT,
  ogni_ore REAL, prezzo_max REAL, filtri TEXT, fonti TEXT, stato TEXT DEFAULT 'attiva', ultimo_giro TEXT);
CREATE TABLE IF NOT EXISTS offerte(id INTEGER PRIMARY KEY AUTOINCREMENT, ricerca_id INTEGER, giro TEXT, fonte TEXT, negozio TEXT,
  titolo TEXT, prezzo REAL, spedizione REAL, totale REAL, url TEXT, condizione TEXT, valida INTEGER, motivo TEXT, frase TEXT,
  prezzo_orig REAL, valuta TEXT, fiducia INTEGER);
CREATE INDEX IF NOT EXISTS offerte_ricerca ON offerte(ricerca_id, giro);
CREATE TABLE IF NOT EXISTS esiti(ricerca_id INTEGER, giro TEXT, fonte TEXT, esito TEXT, offerte INTEGER, migliore REAL, nota TEXT);
CREATE INDEX IF NOT EXISTS esiti_ricerca ON esiti(ricerca_id, giro);
CREATE TABLE IF NOT EXISTS flusso(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, ricerca_id INTEGER, tipo TEXT, dati TEXT);
CREATE TABLE IF NOT EXISTS salute(fonte TEXT PRIMARY KEY, blocchi INTEGER DEFAULT 0, riprova_dopo TEXT, ultimo_ok TEXT, ultimo_esito TEXT, nota TEXT);
"""
MIGRAZIONI = [
    "ALTER TABLE offerte ADD COLUMN controlli TEXT", "ALTER TABLE offerte ADD COLUMN extra_ue INTEGER DEFAULT 0",
    "ALTER TABLE offerte ADD COLUMN importazione REAL", "ALTER TABLE offerte ADD COLUMN disponibilita TEXT",
    "ALTER TABLE offerte ADD COLUMN verificata INTEGER DEFAULT 0", "ALTER TABLE esiti ADD COLUMN sostituto INTEGER DEFAULT 0",
    "ALTER TABLE ricerche ADD COLUMN nota TEXT",
]
_locale = threading.local()


def adesso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def connetti() -> sqlite3.Connection:
    """La connessione del thread corrente (una per thread e per cartella dati)."""
    percorso = str(cartella() / "cosmo.db")
    con = getattr(_locale, "con", None)
    if con is not None and getattr(_locale, "percorso", None) == percorso:
        return con
    cartella().mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(percorso, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.executescript(SCHEMA)
    for m in MIGRAZIONI:
        try:
            con.execute(m)
        except sqlite3.OperationalError:
            pass                                          # la colonna c'è già
    con.commit()
    _locale.con, _locale.percorso = con, percorso
    return con


# ---------------------------------------------------------------- flusso
def evento(tipo: str, ricerca_id: Optional[int] = None, **dati) -> int:
    """Scrive un evento nel flusso. Non deve mai far fallire un controllo."""
    try:
        con = connetti()
        cur = con.execute("INSERT INTO flusso(ts, ricerca_id, tipo, dati) VALUES(?,?,?,?)",
                          (adesso(), ricerca_id, tipo, json.dumps(dati, ensure_ascii=False)))
        con.commit()
        return cur.lastrowid
    except Exception:
        return 0


def eventi_dopo(ultimo: int, limite: int = 200) -> List[dict]:
    con = connetti()
    if ultimo < 0:      # «gli ultimi N»
        massimo = con.execute("SELECT COALESCE(MAX(id),0) FROM flusso").fetchone()[0]
        ultimo = max(0, massimo + ultimo)
    righe = con.execute("SELECT * FROM flusso WHERE id>? ORDER BY id LIMIT ?", (ultimo, limite)).fetchall()
    return [dict(id=r["id"], ts=r["ts"], ricerca_id=r["ricerca_id"], tipo=r["tipo"], dati=json.loads(r["dati"] or "{}")) for r in righe]


def ultimo_evento() -> int:
    return connetti().execute("SELECT COALESCE(MAX(id),0) FROM flusso").fetchone()[0]


# ---------------------------------------------------------------- ricerche
def nuova_ricerca(query: str, giorni: int, ogni_ore: float, prezzo_max: Optional[float], fonti: Iterable[str], filtri: dict) -> int:
    con = connetti()
    ora = datetime.now().replace(microsecond=0)
    cur = con.execute("INSERT INTO ricerche(query, creata, scadenza, ogni_ore, prezzo_max, filtri, fonti) VALUES(?,?,?,?,?,?,?)",
                      (query, ora.isoformat(), (ora + timedelta(days=giorni)).isoformat(), ogni_ore, prezzo_max,
                       json.dumps(filtri, ensure_ascii=False), ",".join(fonti)))
    con.commit()
    return cur.lastrowid


def ricerca(rid: int):
    return connetti().execute("SELECT * FROM ricerche WHERE id=?", (rid,)).fetchone()


def tutte():
    return connetti().execute("SELECT * FROM ricerche ORDER BY id").fetchall()


def stato_effettivo(r, ora: Optional[datetime] = None) -> str:
    if r["stato"] == "attiva" and datetime.fromisoformat(r["scadenza"]) <= (ora or datetime.now()):
        return "conclusa"
    return r["stato"]


def imposta_stato(rid: int, stato: str):
    con = connetti()
    con.execute("UPDATE ricerche SET stato=? WHERE id=?", (stato, rid))
    con.commit()


def elimina(rid: int):
    con = connetti()
    for t in ("offerte", "esiti", "flusso"):
        con.execute(f"DELETE FROM {t} WHERE ricerca_id=?", (rid,))
    con.execute("DELETE FROM ricerche WHERE id=?", (rid,))
    con.commit()


def salva_giro(rid: int, giro: str, offerte: List[dict], esiti: List[dict]):
    con = connetti()
    con.executemany(
        "INSERT INTO offerte(ricerca_id, giro, fonte, negozio, titolo, prezzo, spedizione, totale, url, condizione, valida, motivo, frase,"
        " prezzo_orig, valuta, fiducia, controlli, extra_ue, importazione, disponibilita, verificata) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(rid, giro, o["fonte"], o["negozio"], o["titolo"], o["prezzo"], o.get("spedizione"), o["totale"], o["url"], o.get("condizione"),
          1 if o.get("valida") else 0, o.get("motivo"), o.get("frase"), o.get("prezzo_orig"), o.get("valuta"), o.get("fiducia"),
          json.dumps(o["controlli"], ensure_ascii=False) if o.get("controlli") else None, 1 if o.get("extra_ue") else 0, o.get("importazione"),
          o.get("disponibilita"), 1 if o.get("verificata") else 0) for o in offerte])
    con.executemany("INSERT INTO esiti(ricerca_id, giro, fonte, esito, offerte, migliore, nota, sostituto) VALUES(?,?,?,?,?,?,?,?)",
                    [(rid, giro, e["fonte"], e["esito"], e.get("offerte", 0), e.get("migliore"), e.get("nota"), 1 if e.get("sostituto") else 0) for e in esiti])
    con.execute("UPDATE ricerche SET ultimo_giro=? WHERE id=?", (giro, rid))
    con.commit()


def valide(rid: int):
    return connetti().execute("SELECT * FROM offerte WHERE ricerca_id=? AND valida=1 ORDER BY giro, totale", (rid,)).fetchall()


def manutenzione(giorni_flusso: int = 3):
    con = connetti()
    con.execute("DELETE FROM flusso WHERE ts<?", ((datetime.now() - timedelta(days=giorni_flusso)).isoformat(),))
    # le offerte scartate dei controlli vecchi non servono più: resta solo l'ultimo controllo di ogni ricerca
    con.execute("DELETE FROM offerte WHERE valida=0 AND giro<(SELECT ultimo_giro FROM ricerche WHERE ricerche.id=offerte.ricerca_id)")
    con.commit()


# ---------------------------------------------------------------- salute dei siti (pause dopo i blocchi, mai sospensioni definitive)
PAUSE_ORE = [2, 4, 12, 24, 48]


def in_pausa(fonte: str, ora: Optional[datetime] = None) -> Optional[str]:
    r = connetti().execute("SELECT riprova_dopo FROM salute WHERE fonte=?", (fonte,)).fetchone()
    if r and r["riprova_dopo"] and datetime.fromisoformat(r["riprova_dopo"]) > (ora or datetime.now()):
        return r["riprova_dopo"]
    return None


def registra_salute(fonte: str, esito: str, nota: str = ""):
    con = connetti()
    r = con.execute("SELECT * FROM salute WHERE fonte=?", (fonte,)).fetchone()
    blocchi = r["blocchi"] if r else 0
    if esito == "blocco":
        blocchi += 1
        dopo = (datetime.now() + timedelta(hours=PAUSE_ORE[min(blocchi, len(PAUSE_ORE)) - 1])).replace(microsecond=0).isoformat()
        con.execute("INSERT INTO salute(fonte, blocchi, riprova_dopo, ultimo_esito, nota) VALUES(?,?,?,?,?) ON CONFLICT(fonte) DO UPDATE SET "
                    "blocchi=excluded.blocchi, riprova_dopo=excluded.riprova_dopo, ultimo_esito=excluded.ultimo_esito, nota=excluded.nota",
                    (fonte, blocchi, dopo, esito, nota))
    else:
        ok = adesso() if esito == "ok" else (r["ultimo_ok"] if r else None)
        con.execute("INSERT INTO salute(fonte, blocchi, riprova_dopo, ultimo_ok, ultimo_esito, nota) VALUES(?,?,?,?,?,?) ON CONFLICT(fonte) DO UPDATE SET "
                    "blocchi=excluded.blocchi, riprova_dopo=NULL, ultimo_ok=excluded.ultimo_ok, ultimo_esito=excluded.ultimo_esito, nota=excluded.nota",
                    (fonte, 0 if esito == "ok" else blocchi, None, ok, esito, nota))
    con.commit()


def salute() -> dict:
    return {r["fonte"]: dict(r) for r in connetti().execute("SELECT * FROM salute")}


def riprova_tutti():
    con = connetti()
    con.execute("UPDATE salute SET riprova_dopo=NULL, blocchi=0")
    con.commit()


# ---------------------------------------------------------------- pulizia
def ricerche_vecchie(giorni: int):
    """Le ricerche NON attive (concluse o ferme) senza movimenti da più di `giorni` giorni. Le attive non si toccano mai."""
    limite = datetime.now() - timedelta(days=giorni)
    out = []
    for r in tutte():
        if stato_effettivo(r) == "attiva":
            continue
        fine = r["ultimo_giro"] or r["creata"]
        if datetime.fromisoformat(min(fine, r["scadenza"]) if r["stato"] == "conclusa" else fine) < limite:
            out.append(r)
    return out


def elimina_vecchie(giorni: int) -> int:
    v = ricerche_vecchie(giorni)
    for r in v:
        elimina(r["id"])
    if v:
        connetti().execute("VACUUM")
    return len(v)


def conta() -> dict:
    con = connetti()
    return dict(ricerche=con.execute("SELECT COUNT(*) FROM ricerche").fetchone()[0], offerte=con.execute("SELECT COUNT(*) FROM offerte").fetchone()[0],
                flusso=con.execute("SELECT COUNT(*) FROM flusso").fetchone()[0],
                byte=(cartella() / "cosmo.db").stat().st_size if (cartella() / "cosmo.db").exists() else 0)

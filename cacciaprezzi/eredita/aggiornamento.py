"""Aggiornamento del programma da un file zip (quello che ricevi per una nuova versione).

Regole di sicurezza:
- il file deve essere davvero CacciaPrezzi (contiene prezzi.py e cacciaprezzi/__init__.py con una versione);
- nessun file dello zip può uscire dalla cartella del programma (niente percorsi assoluti o con «..»);
- prima di toccare qualcosa si salva una copia della versione attuale (cartella «copie-di-sicurezza» nei tuoi dati):
  se la nuova versione non parte, `prezzi ripristina` rimette quella di prima;
- i tuoi dati (ricerche, impostazioni, profili del browser) stanno altrove e non vengono mai toccati;
- si può fare solo dal computer che ospita CacciaPrezzi, mai da un altro computer della rete.
Un aggiornamento esegue codice nuovo sul tuo computer: installa solo zip di cui conosci la provenienza.
"""
from __future__ import annotations

import io
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from . import __version__, archivio

RADICE = Path(__file__).resolve().parent.parent.parent      # la cartella del programma (quella con prezzi.py)
MAX_BYTE = 40 * 1024 * 1024
MAX_FILE = 2000
# Cosa appartiene al programma (il resto della cartella — .venv, dati — non si tocca).
PARTI = ("cacciaprezzi", "tests", "strumenti", "nas", "prezzi.py", "requirements.txt", "LEGGIMI.md", "Installa.command",
         "installa-windows.ps1", "disinstalla-windows.ps1", "Installa-Windows.bat")
IGNORA = re.compile(r"(^|/)(__pycache__|\.pytest_cache|\.venv|\.git)(/|$)|\.pyc$")


class ErroreAggiornamento(Exception):
    pass


def _numeri(versione: str) -> Tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", versione or "")[:4]) or (0,)


def cartella_copie() -> Path:
    return archivio.CARTELLA / "copie-di-sicurezza"


def esamina(dati: bytes) -> dict:
    """Controlla lo zip senza estrarlo. Ritorna dict(versione, prefisso, file) o solleva ErroreAggiornamento."""
    if len(dati) > MAX_BYTE:
        raise ErroreAggiornamento("Il file è troppo grande per essere un aggiornamento di CacciaPrezzi.")
    try:
        z = zipfile.ZipFile(io.BytesIO(dati))
    except zipfile.BadZipFile:
        raise ErroreAggiornamento("Il file non è uno zip valido.")
    nomi = [i for i in z.infolist() if not i.is_dir()]
    if len(nomi) > MAX_FILE:
        raise ErroreAggiornamento("Lo zip contiene troppi file.")
    if sum(i.file_size for i in nomi) > 4 * MAX_BYTE:
        raise ErroreAggiornamento("Lo zip, una volta aperto, sarebbe troppo grande.")
    principali = [i.filename for i in nomi if i.filename.endswith("cacciaprezzi/__init__.py")]
    prefisso = None
    for n in principali:
        candidato = n[: -len("cacciaprezzi/__init__.py")]
        if any(i.filename == candidato + "prezzi.py" for i in nomi):
            prefisso = candidato
            break
    if prefisso is None:
        raise ErroreAggiornamento("Questo zip non contiene CacciaPrezzi (mancano prezzi.py e la cartella cacciaprezzi).")
    testo = z.read(prefisso + "cacciaprezzi/__init__.py").decode("utf-8", "replace")
    m = re.search(r'__version__\s*=\s*["\']([\d.]+)["\']', testo)
    if not m:
        raise ErroreAggiornamento("Nello zip non trovo il numero di versione.")
    file: List[str] = []
    for i in nomi:
        if not i.filename.startswith(prefisso):
            continue
        rel = i.filename[len(prefisso):]
        if not rel or IGNORA.search(rel):
            continue
        if rel.startswith(("/", "\\")) or ".." in Path(rel).parts or ":" in rel or "\\" in rel:
            raise ErroreAggiornamento(f"Lo zip contiene un percorso non ammesso: {rel[:60]}")
        if (i.external_attr >> 16) & 0o170000 == 0o120000:
            raise ErroreAggiornamento("Lo zip contiene collegamenti simbolici: non lo installo.")
        if rel.split("/")[0] in PARTI or rel.endswith((".command", ".bat", ".ps1")):
            file.append(rel)
    return dict(versione=m.group(1), attuale=__version__, prefisso=prefisso, file=file,
                piu_recente=_numeri(m.group(1)) > _numeri(__version__), uguale=_numeri(m.group(1)) == _numeri(__version__))


def _copia_di_sicurezza(radice: Path) -> Path:
    dest = cartella_copie() / f"{__version__}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    dest.mkdir(parents=True, exist_ok=True)
    for parte in PARTI:
        origine = radice / parte
        if origine.is_dir():
            shutil.copytree(origine, dest / parte, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"))
        elif origine.is_file():
            shutil.copy2(origine, dest / parte)
    for f in list(radice.glob("*.command")) + list(radice.glob("*.bat")) + list(radice.glob("*.ps1")):
        shutil.copy2(f, dest / f.name)
    # si tengono solo le ultime 3 copie
    for vecchia in sorted(p for p in cartella_copie().iterdir() if p.is_dir())[:-3]:
        shutil.rmtree(vecchia, ignore_errors=True)
    return dest


def applica(dati: bytes, radice: Optional[Path] = None, consenti_precedente: bool = False) -> dict:
    """Installa lo zip sopra la versione attuale, dopo averne salvato una copia. Ritorna dict(versione, copia, file)."""
    radice = Path(radice or RADICE)
    info = esamina(dati)
    if not info["piu_recente"] and not info["uguale"] and not consenti_precedente:
        raise ErroreAggiornamento(f"Lo zip contiene la versione {info['versione']}, più vecchia di quella installata ({__version__}).")
    copia = _copia_di_sicurezza(radice)
    z = zipfile.ZipFile(io.BytesIO(dati))
    try:
        for rel in info["file"]:
            dest = radice / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".nuovo")
            tmp.write_bytes(z.read(info["prefisso"] + rel))
            tmp.replace(dest)
            if rel.endswith((".command", ".py")) and "/" not in rel:
                dest.chmod(0o755)
        # file del programma che nella nuova versione non esistono più (solo dentro cacciaprezzi/: mai i tuoi dati)
        nuovi = set(info["file"])
        for vecchio in (radice / "cacciaprezzi").rglob("*"):
            rel = vecchio.relative_to(radice).as_posix()
            if vecchio.is_file() and not IGNORA.search(rel) and rel not in nuovi:
                vecchio.unlink()
    except Exception as e:
        ripristina(copia, radice)
        raise ErroreAggiornamento(f"Aggiornamento non riuscito ({type(e).__name__}): ho rimesso la versione di prima.")
    return dict(versione=info["versione"], precedente=__version__, copia=str(copia), file=len(info["file"]))


def copie() -> List[Path]:
    c = cartella_copie()
    return sorted(p for p in c.iterdir() if p.is_dir()) if c.exists() else []


def ripristina(copia: Optional[Path] = None, radice: Optional[Path] = None) -> Path:
    """Rimette la versione salvata (di norma l'ultima)."""
    radice = Path(radice or RADICE)
    if copia is None:
        tutte = copie()
        if not tutte:
            raise ErroreAggiornamento("Non c'è nessuna copia di sicurezza da ripristinare.")
        copia = tutte[-1]
    for voce in Path(copia).iterdir():
        dest = radice / voce.name
        if voce.is_dir():
            shutil.rmtree(dest, ignore_errors=True)
            shutil.copytree(voce, dest)
        else:
            shutil.copy2(voce, dest)
    return Path(copia)

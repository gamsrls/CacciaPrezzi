"""Ponte verso l'archivio di Cosmo: i moduli della 1.x leggono archivio.CARTELLA."""
from .. import archivio as _a


def __getattr__(nome):
    if nome == "CARTELLA":
        return _a.cartella()
    raise AttributeError(nome)

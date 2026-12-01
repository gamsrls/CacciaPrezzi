"""Esportazione: Excel (.xlsx, fogli Riepilogo / Classifica / Tutte le offerte / Scartate / Storico) e CSV."""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from . import archivio, classifica, statistiche


def nome_file(query: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")[:40] or "ricerca"


def csv_offerte(rid: int) -> bytes:
    righe = archivio.connetti().execute("SELECT * FROM offerte WHERE ricerca_id=? ORDER BY giro DESC, valida DESC, totale", (rid,)).fetchall()
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["controllo", "valida", "negozio", "sito", "titolo", "prezzo", "spedizione", "totale", "condizione", "fiducia", "motivo", "frase_descrizione", "indirizzo"])
    for x in righe:
        w.writerow([x["giro"], "sì" if x["valida"] else "no", x["negozio"], x["fonte"], x["titolo"], x["prezzo"], x["spedizione"], x["totale"], x["condizione"],
                    x["fiducia"], x["motivo"], x["frase"], x["url"]])
    return ("﻿" + out.getvalue()).encode("utf-8")        # BOM: Excel apre bene gli accenti


def excel(rid: int) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    r = archivio.ricerca(rid)
    cl, stat = classifica.di_ricerca(rid), statistiche.di_ricerca(rid)
    wb = Workbook()
    testa = PatternFill("solid", fgColor="1B1F4B")

    def foglio(ws, colonne, righe, larghezze=None):
        ws.append(colonne)
        for c in ws[1]:
            c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), testa, Alignment(vertical="center")
        for riga in righe:
            ws.append(riga)
        for i, col in enumerate(ws.columns):
            ws.column_dimensions[col[0].column_letter].width = (larghezze or {}).get(i, min(60, max(10, max(len(str(c.value or "")) for c in col) + 2)))
        ws.freeze_panes = "A2"
    ws = wb.active
    ws.title = "Riepilogo"
    for riga in [("Ricerca", r["query"]), ("Stato", archivio.stato_effettivo(r)), ("Prezzo migliore", stat.get("attuale")), ("Record", stat.get("record")),
                 ("Prezzo tipico (mediana)", stat.get("mediana")), ("Risparmio sul tipico (%)", stat.get("risparmio_pct")), ("Controlli fatti", stat.get("controlli")),
                 ("Avviso sotto", r["prezzo_max"]), ("Consiglio", (stat.get("consiglio") or {}).get("testo"))]:
        ws.append(list(riga))
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 28, 70
    for c in ws["A"]:
        c.font = Font(bold=True)
    foglio(wb.create_sheet("Classifica"), ["Pos.", "Negozio", "Totale €", "Prezzo €", "Spedizione €", "Fiducia", "Titolo", "Indirizzo"],
           [[v["pos"], v["negozio"], v["totale"], v["prezzo"], v["spedizione"], v["fiducia"], v["titolo"], v["url"]] for v in cl["voci"]])
    con = archivio.connetti()
    ultimo = r["ultimo_giro"]
    foglio(wb.create_sheet("Ultimo controllo"), ["Valida", "Negozio", "Titolo", "Totale €", "Condizione", "Fiducia", "Motivo / frase", "Indirizzo"],
           [["sì" if x["valida"] else "no", x["negozio"], x["titolo"], x["totale"], x["condizione"], x["fiducia"], x["frase"] or x["motivo"], x["url"]]
            for x in con.execute("SELECT * FROM offerte WHERE ricerca_id=? AND giro=? ORDER BY valida DESC, totale", (rid, ultimo))])
    foglio(wb.create_sheet("Storico"), ["Controllo", "Prezzo migliore €", "Prezzo tipico €"], [[s["giro"], s["minimo"], s["mediana"]] for s in stat.get("serie", [])])
    foglio(wb.create_sheet("Siti"), ["Sito", "Esito", "Prezzo migliore €", "Nota"],
           [[e["etichetta"], e["esito"], e["migliore"], e["nota"]] for e in classifica.esiti_ultimo(rid)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

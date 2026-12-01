"""Un «giro»: tutti i siti di una ricerca interrogati in parallelo, ogni passo raccontato nel flusso in tempo reale.

1. i siti rispondono (onda 1); quelli che chiedono verifiche anti-robot si mettono da parte e l'orchestratore interroga SOSTITUTI
   dello stesso paese (onda 2): non si risolve né si aggira nessun CAPTCHA, si passa ad altri siti e si riprova più tardi;
2. titolo = prodotto: le parole del prodotto devono stare nel titolo; varianti e accessori fuori;
3. descrizione = specifiche: se il titolo non scrive «64 GB» si legge la descrizione dell'annuncio;
4. filtri della ricerca, stima di IVA/dazi per i negozi extra-UE, prezzi anomali fuori;
5. verifica del prezzo sulla pagina del negozio per le migliori offerte;
6. controlli e fiducia 0-100, classifica, record, allarme se sotto il tuo massimo.
"""
from __future__ import annotations

import json
import statistics
from concurrent.futures import ThreadPoolExecutor
from typing import List

from . import archivio, classifica, controlli, impostazioni, siti, testo, valute

SCARTO_MAX = 0.15      # il prezzo riletto sulla pagina può differire al massimo del 15% da quello letto nell'elenco


def _leggi_sito(nome, s, motore, query, f, cfg, rid, sostituto=False):
    pausa = archivio.in_pausa(nome)
    if pausa:
        archivio.evento("sito_fine", rid, sito=nome, stato="pausa", nota=f"in pausa fino alle {pausa[11:16]}")
        return dict(fonte=nome, esito="pausa", nota=pausa), []
    archivio.evento("sito_parte", rid, sito=nome, sostituto=sostituto)
    try:
        p = motore.apri(s.url(query), s.prima_http)
    except Exception as e:
        archivio.registra_salute(nome, "errore", str(e)[:200])
        archivio.evento("sito_fine", rid, sito=nome, stato="errore", nota=(str(e).splitlines() or [type(e).__name__])[0][:120])
        return dict(fonte=nome, esito="errore", nota=str(e)[:200], sostituto=sostituto), []
    grezze = siti.leggi(s, p.html, p.url) if not p.blocco or len(p.html) > 30000 else []
    if p.blocco and len(grezze) < 3:
        archivio.registra_salute(nome, "blocco", p.blocco)
        archivio.evento("sito_fine", rid, sito=nome, stato="blocco", nota=p.blocco)
        return dict(fonte=nome, esito="blocco", nota=p.blocco, sostituto=sostituto), []
    trovate = []
    for g in grezze:
        prezzo = valute.in_euro(g["prezzo"], s.valuta) if s.valuta != "EUR" else g["prezzo"]
        sped = g.get("spedizione")
        sped = valute.in_euro(sped, s.valuta) if sped and s.valuta != "EUR" else sped
        o = dict(fonte=nome, negozio=g["negozio"], titolo=g["titolo"], prezzo=prezzo, spedizione=sped, url=g["url"], totale=round(prezzo + (sped or 0), 2),
                 condizione=testo.condizione(g["titolo"], s.tipo), descrizione=g.get("descrizione"), prezzo_orig=g["prezzo"] if s.valuta != "EUR" else None,
                 valuta=s.valuta, frase=None, disponibilita=None)
        controlli.stima_importazione(o, s, cfg["ricerca"]["maggiorazione_extra_ue"] if f.get("extra_ue", "con_stima") == "con_stima" else 0)
        esame = testo.esame_titolo(query, o["titolo"])
        difetto = testo.difetti_titolo(query, o["titolo"]) if f.get("esatta", True) else None
        if f.get("esatta", True) and esame["prodotto"]:
            o.update(valida=False, motivo="nel titolo manca: " + ", ".join(esame["prodotto"]))
        elif difetto:
            o.update(valida=False, motivo=difetto)
        elif f.get("esatta", True) and esame["specifiche"]:
            if f.get("descrizione", True):
                o.update(valida=None, motivo="da confermare nella descrizione: " + ", ".join(esame["specifiche"]), specifiche=esame["specifiche"])
            else:
                o.update(valida=False, motivo="nel titolo manca: " + ", ".join(esame["specifiche"]))
        else:
            o.update(valida=True, motivo="")
        if o["valida"] is not False:
            motivo = controlli.applica(o, f, s)
            if motivo:
                o.update(valida=False, motivo="filtro: " + motivo)
        trovate.append(o)
    buone = [o["totale"] for o in trovate if o["valida"]]
    archivio.registra_salute(nome, "ok" if grezze else "vuoto")
    archivio.evento("sito_fine", rid, sito=nome, stato="ok" if buone else ("da_confermare" if any(o["valida"] is None for o in trovate) else "vuoto"),
                    offerte=len(grezze), migliore=min(buone) if buone else None, sostituto=sostituto)
    return dict(fonte=nome, esito="ok" if grezze else "vuoto", offerte=len(grezze), migliore=min(buone) if buone else None, sostituto=sostituto), trovate


def sostituti(catalogo, nomi, mancanti, quanti, attesa_ore) -> List[str]:
    """Orchestratore: siti dello stesso paese che funzionano, al posto di quelli messi da parte."""
    if quanti <= 0:
        return []
    paesi = {catalogo[m].paese for m in mancanti if m in catalogo}
    salute = archivio.salute()
    pool = [n for n, s in catalogo.items() if n not in nomi and not s.sperimentale and not s.personale and s.paese in paesi and not archivio.in_pausa(n)]
    pool.sort(key=lambda n: (0 if (salute.get(n) or {}).get("ultimo_esito") == "ok" else 1, 0 if catalogo[n].tipo in ("negozio", "comparatore") else 1, n))
    return pool[:quanti]


def _verifica(motore, offerte, catalogo, rid, quante):
    """Apre la pagina del negozio delle migliori offerte: prezzo reale e disponibilità. Meglio un dubbio dichiarato che un prezzo sbagliato."""
    from .eredita.estrazione import candidati_prezzo, in_valuta
    scelte = sorted((o for o in offerte if o["valida"] and catalogo[o["fonte"]].tipo != "comparatore"), key=lambda o: o["totale"])[:quante]

    def apri(o):
        try:
            return motore.apri(o["url"], True), None
        except Exception as e:
            return None, e
    with ThreadPoolExecutor(max_workers=max(1, motore.schede)) as pool:
        aperte = list(pool.map(apri, scelte))
    for o, (p, err) in zip(scelte, aperte):
        if err is not None or p is None or p.blocco:
            o["verifica_nota"] = "pagina non leggibile (verifica anti-robot o errore): prezzo non riletto"
            continue
        valuta = o.get("valuta") or "EUR"
        atteso = o.get("prezzo_orig") or o["prezzo"]
        with in_valuta(valuta):
            cand = [c for c in candidati_prezzo(p.html) if c["valuta"] == valuta]
        mio = set(testo.parole(o["titolo"]))
        cand = [c for c in cand if not c["nome"] or len(set(testo.parole(c["nome"])) & mio) >= max(1, len(set(testo.parole(c["nome"]))) // 2)]
        if not cand:
            o["verifica_nota"] = "nessun prezzo del prodotto nella pagina del negozio"
            continue
        c = min(cand, key=lambda x: abs(x["prezzo"] - atteso))
        if c.get("disponibilita"):
            o["disponibilita"] = c["disponibilita"]
        if abs(c["prezzo"] - atteso) / atteso <= SCARTO_MAX:
            nuovo = c["prezzo"]
            if abs(nuovo - atteso) > 0.01:
                if valuta != "EUR":
                    o["prezzo_orig"], o["prezzo"] = nuovo, valute.in_euro(nuovo, valuta)
                else:
                    o["prezzo"] = nuovo
                o["totale"] = round(o["prezzo"] + (o.get("spedizione") or 0) + (o.get("importazione") or 0), 2)
            o["verificata"] = True
            if o.get("disponibilita") in ("esaurito", "pagina sparita"):
                o.update(valida=False, motivo="esaurito (letto sulla pagina del negozio)")
        else:
            o.update(valida=False, motivo=f"prezzo atteso {atteso:.2f}, nella pagina {c['prezzo']:.2f}: differenza oltre il 15%, da controllare a mano",
                     verifica_nota="prezzo diverso sulla pagina del negozio")
        archivio.evento("verifica", rid, sito=o["fonte"], ok=bool(o.get("verificata")), totale=o["totale"])


def esegui(rid: int, motore, log=print) -> dict:
    r = archivio.ricerca(rid)
    query = r["query"]
    f = controlli.pulisci_filtri(json.loads(r["filtri"] or "{}"))
    cfg = impostazioni.carica()
    catalogo = siti.tutti()
    nomi = [n for n in (r["fonti"] or "").split(",") if n in catalogo]
    giro = archivio.adesso()
    archivio.evento("giro_inizio", rid, query=query, siti=[dict(nome=n, etichetta=catalogo[n].etichetta, paese=catalogo[n].paese) for n in nomi])
    offerte: List[dict] = []
    esiti: List[dict] = []

    def onda(elenco, sostituto=False):
        with ThreadPoolExecutor(max_workers=max(2, motore.schede + 2)) as pool:
            for esito, trovate in pool.map(lambda n: _leggi_sito(n, catalogo[n], motore, query, f, cfg, rid, sostituto), elenco):
                esiti.append(esito)
                offerte.extend(trovate)
    onda(nomi)
    mancanti = [e["fonte"] for e in esiti if e["esito"] in ("blocco", "pausa") and not e.get("sostituto")]
    if cfg["orchestratore"]["attivo"] and mancanti:
        scelti = sostituti(catalogo, set(nomi), mancanti, min(cfg["orchestratore"]["sostituti"], 2 * len(mancanti)), cfg["orchestratore"]["attesa_ore"])
        if scelti:
            archivio.evento("sostituti", rid, mancanti=[catalogo[m].etichetta for m in mancanti], sostituti=[catalogo[s].etichetta for s in scelti])
            archivio.evento("giro_inizio_sostituti", rid, siti=[dict(nome=n, etichetta=catalogo[n].etichetta, paese=catalogo[n].paese) for n in scelti])
            onda(scelti, True)

    # ---- secondo passaggio: la descrizione
    da_confermare = sorted((o for o in offerte if o["valida"] is None), key=lambda o: o["totale"])
    limite = cfg["ricerca"]["conferme_max"]
    if da_confermare:
        archivio.evento("descrizioni", rid, totale=min(len(da_confermare), limite))

    def conferma(o):
        descr = o.get("descrizione")
        if not descr:
            try:
                p = motore.apri(o["url"], catalogo[o["fonte"]].prima_http)
                descr = "" if p.blocco else testo.descrizione_pagina(p.html)
            except Exception:
                descr = ""
        ok, frase = testo.cerca_specifiche(descr, o["specifiche"])
        o.update(valida=ok, frase=frase if ok else None, motivo="" if ok else "titolo senza " + ", ".join(o["specifiche"]) + "; " + frase)
        if ok:
            m = controlli.applica(o, f, catalogo[o["fonte"]])
            if m:
                o.update(valida=False, motivo="filtro: " + m)
        archivio.evento("descrizione", rid, sito=o["fonte"], ok=ok, totale=o["totale"], frase=frase[:200])
    with ThreadPoolExecutor(max_workers=max(2, motore.schede)) as pool:
        list(pool.map(conferma, da_confermare[:limite]))
    for o in da_confermare[limite:]:
        o.update(valida=False, motivo=f"descrizione non letta (limite di {limite} annunci per controllo)")

    # ---- prezzi anomali
    validi = [o for o in offerte if o["valida"]]
    mediana = statistics.median(o["totale"] for o in validi) if validi else 0
    if len(validi) >= 4:
        for o in validi:
            if o["totale"] < 0.4 * mediana:
                o.update(valida=False, motivo="prezzo anomalo: quasi sempre accessorio, errore o truffa")
    # ---- verifica sul sito del negozio
    if cfg["ricerca"]["verifica_migliori"]:
        _verifica(motore, offerte, catalogo, rid, cfg["ricerca"]["verifica_migliori"])
    # ---- controlli, fiducia, fiducia minima
    validi = [o for o in offerte if o["valida"]]
    mediana = statistics.median(o["totale"] for o in validi) if validi else 0
    minimi = [x["m"] for x in archivio.connetti().execute("SELECT MIN(totale) m FROM offerte WHERE ricerca_id=? AND valida=1 GROUP BY giro", (rid,)) if x["m"]]
    storico = statistics.median(minimi) if len(minimi) >= 2 else None
    for o in offerte:
        if o["valida"]:
            o["controlli"], o["fiducia"] = controlli.controlli(o, catalogo[o["fonte"]], mediana, storico, f)
            if o["fiducia"] < f.get("fiducia_min", 0):
                o.update(valida=False, motivo=f"fiducia {o['fiducia']} sotto il tuo minimo ({f['fiducia_min']})")
        else:
            o["fiducia"] = None
    for e in esiti:
        buone = [o["totale"] for o in offerte if o["fonte"] == e["fonte"] and o["valida"]]
        e["migliore"] = min(buone) if buone else None
    if not cfg["archivio"]["tieni_scartate"]:
        offerte = [o for o in offerte if o["valida"]]
    record_prima = classifica.record(rid)
    archivio.salva_giro(rid, giro, offerte, esiti)
    cl = classifica.di_ricerca(rid)
    migliore = cl["voci"][0]["totale"] if cl["voci"] else None
    nuovo_record = migliore is not None and record_prima is not None and migliore < record_prima - 0.005
    sotto = bool(migliore is not None and r["prezzo_max"] and migliore <= r["prezzo_max"])
    archivio.evento("giro_fine", rid, migliore=migliore, record=nuovo_record, sotto_massimo=sotto, podio=cl["voci"][:3],
                    valide=len([o for o in offerte if o["valida"]]), lette=len(offerte))
    if migliore is not None and (sotto or nuovo_record):
        archivio.evento("allarme", rid, query=query, migliore=migliore, negozio=cl["voci"][0]["negozio"], url=cl["voci"][0]["url"],
                        motivo="sotto il tuo massimo" if sotto else "nuovo record di prezzo", solo_record=not sotto)
    log(f"[{rid}] {query}: {len(offerte)} annunci letti, {len([o for o in offerte if o['valida']])} validi, migliore {migliore}")
    return cl

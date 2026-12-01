"""Il catalogo dei siti e la lettura delle pagine dei risultati.

Un sito è una riga di dati: nome, etichetta, paese, valuta, tipo e indirizzo di ricerca con {q}. La lettura è generica
(dati strutturati JSON-LD, poi schede euristiche) più tre lettori dedicati (eBay, Amazon, Subito). Si può estendere con file
JSON nella cartella «cataloghi» dei dati, senza toccare il programma.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import quote_plus, urljoin, urlparse

from . import archivio
from .testo import a_numero, prezzi_nel_testo, pulisci


@dataclass
class Sito:
    nome: str
    etichetta: str
    modello: str
    paese: str = "it"
    valuta: str = "EUR"
    tipo: str = "negozio"            # negozio | marketplace | comparatore | usato
    lettore: str = "generico"
    prima_http: bool = False
    sperimentale: bool = False
    ue: bool = True
    categoria: str = "generale"
    personale: bool = False

    def url(self, query: str) -> str:
        return self.modello.replace("{q}", quote_plus(query)).replace("{q-}", re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-"))

    def dominio(self) -> str:
        return urlparse(self.modello.replace("{q}", "x").replace("{q-}", "x")).netloc.replace("www.", "")


def _s(nome, etichetta, modello, paese="it", valuta="EUR", tipo="negozio", lettore="generico", prima_http=False, ue=True, **k):
    return Sito(nome, etichetta, modello, paese, valuta, tipo, lettore, prima_http, ue=ue, **k)


DATI = Path(__file__).resolve().parent / "dati" / "catalogo.json"


def _paese(paese: str):
    from .eredita import valute as v
    info = v.PAESI.get(paese)
    return (info[1], info[2]) if info else ("EUR", True)


def _modello(modulo) -> str:
    return modulo.url("QQQ").replace("QQQ", "{q}")


def _dedicati() -> List[Sito]:
    """I cinque siti con un lettore scritto apposta (dalla 1.x): stessi nomi, così le ricerche vecchie continuano a funzionare."""
    from .eredita.fonti import amazon, ebay, google_shopping, idealo, trovaprezzi
    return [Sito("google", "Google Shopping", _modello(google_shopping), tipo="comparatore", lettore="google", categoria="comparatori"),
            Sito("trovaprezzi", "Trovaprezzi", _modello(trovaprezzi), tipo="comparatore", lettore="trovaprezzi", categoria="comparatori"),
            Sito("idealo", "idealo.it", _modello(idealo), tipo="comparatore", lettore="idealo", categoria="comparatori"),
            Sito("amazon", "Amazon.it", _modello(amazon), tipo="marketplace", lettore="amazon", categoria="generale"),
            Sito("ebay", "eBay.it", _modello(ebay), tipo="marketplace", lettore="ebay", prima_http=True, categoria="generale")]


def _dal_catalogo() -> List[Sito]:
    """I 196 siti della 1.x (dati/catalogo.json): 45 paesi, negozi, marketplace, comparatori e usato."""
    try:
        voci = json.loads(DATI.read_text(encoding="utf-8"))["siti"]
    except (OSError, ValueError, KeyError):
        return []
    out = []
    for v in voci:
        valuta, ue = _paese(v.get("paese", "it"))
        lettore = v.get("estrattore") or ("subito" if v["nome"] == "subito" else "generico")
        out.append(Sito(v["nome"], v["etichetta"], v["modello"], v.get("paese", "it"), (v.get("valuta") or valuta).upper(),
                        v.get("tipo") or "negozio", lettore, prima_http=lettore == "ebay", ue=ue, categoria=v.get("categoria", "generale")))
    return out


NUOVI: List[Sito] = [
    # ---- Italia
    _s("amazon_it", "Amazon.it", "https://www.amazon.it/s?k={q}", tipo="marketplace", lettore="amazon"),
    _s("ebay_it", "eBay.it", "https://www.ebay.it/sch/i.html?_nkw={q}&LH_BIN=1&_sop=15", tipo="marketplace", lettore="ebay", prima_http=True),
    _s("subito", "Subito", "https://www.subito.it/annunci-italia/vendita/usato/?q={q}", tipo="usato", lettore="subito"),
    _s("trovaprezzi", "Trovaprezzi", "https://www.trovaprezzi.it/prezzo_{q-}.aspx", tipo="comparatore"),
    _s("idealo_it", "idealo.it", "https://www.idealo.it/cerca?q={q}", tipo="comparatore"),
    _s("google_shopping", "Google Shopping", "https://www.google.it/search?tbm=shop&hl=it&gl=it&q={q}", tipo="comparatore"),
    _s("mediaworld", "MediaWorld", "https://www.mediaworld.it/it/search.html?query={q}"),
    _s("unieuro", "Unieuro", "https://www.unieuro.it/online/?q={q}"),
    _s("euronics", "Euronics", "https://www.euronics.it/search?q={q}"),
    _s("expert", "Expert", "https://www.expertonline.it/search?q={q}"),
    _s("eprice", "ePRICE", "https://www.eprice.it/sa/?qs={q}", tipo="marketplace"),
    _s("monclick", "Monclick", "https://www.monclick.it/risultati_ricerca.htm?q={q}"),
    _s("yeppon", "Yeppon", "https://www.yeppon.it/search/?q={q}"),
    _s("bpm_power", "BPM Power", "https://www.bpm-power.com/it/search?q={q}"),
    _s("ollo", "Ollo Store", "https://www.ollo.it/cerca?q={q}"),
    _s("leroy_it", "Leroy Merlin", "https://www.leroymerlin.it/search?q={q}"),
    _s("manomano_it", "ManoMano", "https://www.manomano.it/ricerca/{q}", tipo="marketplace"),
    _s("ikea_it", "IKEA", "https://www.ikea.com/it/it/search/?q={q}"),
    _s("decathlon_it", "Decathlon", "https://www.decathlon.it/search?Ntt={q}"),
    _s("zalando_it", "Zalando", "https://www.zalando.it/catalogo/?q={q}"),
    _s("lafeltrinelli", "laFeltrinelli", "https://www.lafeltrinelli.it/search?q={q}"),
    _s("ebay_it_usato", "eBay usato", "https://www.ebay.it/sch/i.html?_nkw={q}&LH_BIN=1&LH_ItemCondition=3000&_sop=15", tipo="usato", lettore="ebay", prima_http=True),
    _s("amazon_it_usato", "Amazon Seconda Mano", "https://www.amazon.it/s?k={q}&i=warehouse-deals", tipo="usato", lettore="amazon"),
    _s("backmarket_it", "Back Market", "https://www.backmarket.it/it-it/search?q={q}", tipo="usato"),
    _s("refurbed_it", "refurbed", "https://www.refurbed.it/search/?query={q}", tipo="usato"),
    _s("swappie_it", "Swappie", "https://swappie.com/it/search/?q={q}", tipo="usato"),
    _s("vinted_it", "Vinted", "https://www.vinted.it/catalog?search_text={q}", tipo="usato"),
    _s("wallapop_it", "Wallapop", "https://it.wallapop.com/app/search?keywords={q}", tipo="usato"),
    # ---- Europa
    _s("amazon_de", "Amazon.de", "https://www.amazon.de/s?k={q}", "de", tipo="marketplace", lettore="amazon"),
    _s("amazon_fr", "Amazon.fr", "https://www.amazon.fr/s?k={q}", "fr", tipo="marketplace", lettore="amazon"),
    _s("amazon_es", "Amazon.es", "https://www.amazon.es/s?k={q}", "es", tipo="marketplace", lettore="amazon"),
    _s("ebay_de", "eBay.de", "https://www.ebay.de/sch/i.html?_nkw={q}&LH_BIN=1&_sop=15", "de", tipo="marketplace", lettore="ebay", prima_http=True),
    _s("ebay_fr", "eBay.fr", "https://www.ebay.fr/sch/i.html?_nkw={q}&LH_BIN=1&_sop=15", "fr", tipo="marketplace", lettore="ebay", prima_http=True),
    _s("idealo_de", "idealo.de", "https://www.idealo.de/preisvergleich/MainSearchProductCategory.html?q={q}", "de", tipo="comparatore"),
    _s("geizhals", "Geizhals", "https://geizhals.de/?fs={q}", "de", tipo="comparatore"),
    _s("mediamarkt_de", "MediaMarkt.de", "https://www.mediamarkt.de/de/search.html?query={q}", "de"),
    _s("otto", "OTTO", "https://www.otto.de/suche/{q}/", "de", tipo="marketplace"),
    _s("cyberport", "Cyberport", "https://www.cyberport.de/tools/search-results.html?q={q}", "de"),
    _s("notebooksbilliger", "notebooksbilliger", "https://www.notebooksbilliger.de/produkte/{q}", "de"),
    _s("rebuy_de", "reBuy", "https://www.rebuy.de/kaufen/suchen?q={q}", "de", tipo="usato"),
    _s("backmarket_de", "Back Market DE", "https://www.backmarket.de/de-de/search?q={q}", "de", tipo="usato"),
    _s("fnac", "Fnac", "https://www.fnac.com/SearchResult/ResultList.aspx?Search={q}", "fr"),
    _s("cdiscount", "Cdiscount", "https://www.cdiscount.com/search/10/{q}.html", "fr", tipo="marketplace"),
    _s("darty", "Darty", "https://www.darty.com/nav/recherche?text={q}", "fr"),
    _s("leboncoin", "leboncoin", "https://www.leboncoin.fr/recherche?text={q}", "fr", tipo="usato"),
    _s("pccomponentes", "PcComponentes", "https://www.pccomponentes.com/buscar/?query={q}", "es"),
    _s("elcorteingles", "El Corte Inglés", "https://www.elcorteingles.es/search/?s={q}", "es"),
    _s("bol", "bol.com", "https://www.bol.com/nl/nl/s/?searchtext={q}", "nl", tipo="marketplace"),
    _s("coolblue", "Coolblue", "https://www.coolblue.nl/zoeken?query={q}", "nl"),
    _s("tweakers", "Tweakers Pricewatch", "https://tweakers.net/zoeken/?keyword={q}", "nl", tipo="comparatore"),
    _s("alza", "Alza", "https://www.alza.cz/search.htm?exps={q}", "cz", "CZK"),
    _s("allegro", "Allegro", "https://allegro.pl/listing?string={q}", "pl", "PLN", tipo="marketplace"),
    _s("digitec", "Digitec", "https://www.digitec.ch/it/search?q={q}", "ch", "CHF", ue=False),
    _s("galaxus_de", "Galaxus", "https://www.galaxus.de/de/search?q={q}", "de"),
    # ---- Regno Unito e Nord America (fuori UE)
    _s("amazon_uk", "Amazon.co.uk", "https://www.amazon.co.uk/s?k={q}", "uk", "GBP", tipo="marketplace", lettore="amazon", ue=False),
    _s("ebay_uk", "eBay.co.uk", "https://www.ebay.co.uk/sch/i.html?_nkw={q}&LH_BIN=1&_sop=15", "uk", "GBP", tipo="marketplace", lettore="ebay", prima_http=True, ue=False),
    _s("currys", "Currys", "https://www.currys.co.uk/search?q={q}", "uk", "GBP", ue=False),
    _s("amazon_us", "Amazon.com", "https://www.amazon.com/s?k={q}", "us", "USD", tipo="marketplace", lettore="amazon", ue=False),
    _s("ebay_us", "eBay.com", "https://www.ebay.com/sch/i.html?_nkw={q}&LH_BIN=1&_sop=15", "us", "USD", tipo="marketplace", lettore="ebay", prima_http=True, ue=False),
    _s("bhphoto", "B&H Photo", "https://www.bhphotovideo.com/c/search?q={q}", "us", "USD", ue=False),
    _s("newegg", "Newegg", "https://www.newegg.com/p/pl?d={q}", "us", "USD", ue=False),
    _s("bestbuy", "Best Buy", "https://www.bestbuy.com/site/searchpage.jsp?st={q}", "us", "USD", ue=False),
    _s("aliexpress", "AliExpress", "https://it.aliexpress.com/w/wholesale-{q-}.html", "cn", tipo="marketplace", ue=False),
    _s("facebook_marketplace", "Facebook Marketplace", "https://www.facebook.com/marketplace/search/?query={q}", tipo="usato", sperimentale=True),
]


def _costruisci() -> List[Sito]:
    base = _dedicati() + _dal_catalogo()
    nomi = {s.nome for s in base}
    domini = {s.dominio() + "|" + s.modello.split("?")[0].rsplit("/", 1)[0] for s in base}
    gia = {s.dominio() for s in base}
    for s in NUOVI:
        if s.nome in nomi or (s.dominio() in gia and s.nome != "facebook_marketplace" and s.tipo != "usato"):
            continue
        if s.nome == "facebook_marketplace":
            s.categoria = "usato"
        base.append(s)
        nomi.add(s.nome)
    return base


CATALOGO: List[Sito] = _costruisci()


def PAESI_NOMI() -> Dict[str, str]:
    from .eredita import valute as v
    return {k: x[0] for k, x in v.PAESI.items()}


PAESI = PAESI_NOMI()


def voce_valida(v) -> Optional[Sito]:
    """Una voce di catalogo importato o un sito aggiunto da te: solo https, indirizzi pubblici, {q} dove va il testo cercato."""
    if not isinstance(v, dict) or not re.fullmatch(r"[a-z0-9_]{2,40}", str(v.get("nome", ""))):
        return None
    modello = str(v.get("modello", ""))
    if "{q" not in modello or not modello.startswith("https://"):
        return None
    host = urlparse(modello.replace("{q}", "x").replace("{q-}", "x")).hostname or ""
    if "." not in host or host == "localhost" or host.endswith((".local", ".lan", ".internal")) or re.fullmatch(r"[\d.]+|\[.*\]", host):
        return None
    paese = str(v.get("paese") or "personale").lower()
    valuta, ue = _paese(paese)
    return Sito(v["nome"], str(v.get("etichetta") or v["nome"])[:60], modello, paese, str(v.get("valuta") or valuta).upper()[:3],
                str(v.get("tipo") or "negozio") if v.get("tipo") in ("negozio", "marketplace", "comparatore", "usato") else "negozio",
                ue=ue, categoria=str(v.get("categoria") or "i tuoi siti")[:30], personale=bool(v.get("personale")))


def file_personali():
    return archivio.cartella() / "cataloghi" / "personali.json"


def _extra() -> List[Sito]:
    out = []
    d = archivio.cartella() / "cataloghi"
    for f in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            dati = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for v in (dati.get("siti", []) if isinstance(dati, dict) else dati if isinstance(dati, list) else []):
            s = voce_valida(v)
            if s:
                out.append(s)
    return out


def aggiungi_personale(nome: str, etichetta: str, modello: str) -> Sito:
    nome = re.sub(r"[^a-z0-9_]+", "_", (nome or etichetta or "").lower()).strip("_")[:40]
    s = voce_valida(dict(nome=nome, etichetta=etichetta, modello=modello, paese="personale", personale=True, categoria="i tuoi siti"))
    if s is None:
        raise ValueError("Indirizzo non valido: deve iniziare con https:// e contenere {q} dove va il testo cercato.")
    f = file_personali()
    f.parent.mkdir(parents=True, exist_ok=True)
    try:
        voci = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        voci = []
    voci = [v for v in voci if v.get("nome") != s.nome] + [dict(nome=s.nome, etichetta=s.etichetta, modello=s.modello, paese="personale",
                                                                 personale=True, categoria="i tuoi siti")]
    f.write_text(json.dumps(voci, ensure_ascii=False, indent=1), encoding="utf-8")
    return s


def togli_personale(nome: str):
    f = file_personali()
    try:
        voci = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    f.write_text(json.dumps([v for v in voci if v.get("nome") != nome], ensure_ascii=False, indent=1), encoding="utf-8")


def importa_catalogo(testo_json: str, nome_file: str) -> Tuple[int, List[str]]:
    try:
        dati = json.loads(testo_json)
    except ValueError:
        raise ValueError("Il file non è un JSON valido.")
    voci = dati.get("siti", []) if isinstance(dati, dict) else dati if isinstance(dati, list) else []
    buone, scarti = [], []
    for v in voci[:2000]:
        (buone.append(v) if voce_valida(v) else scarti.append(str(v.get("nome") if isinstance(v, dict) else v)[:40]))
    if not buone:
        raise ValueError("Nessun sito valido nel file.")
    d = archivio.cartella() / "cataloghi"
    d.mkdir(parents=True, exist_ok=True)
    (d / (re.sub(r"[^a-z0-9_-]+", "-", nome_file.lower()).strip("-")[:40] or "importato") ).with_suffix(".json").write_text(
        json.dumps(dict(siti=buone), ensure_ascii=False, indent=1), encoding="utf-8")
    return len(buone), scarti


def tutti() -> Dict[str, Sito]:
    out = {s.nome: s for s in CATALOGO}
    out.update({s.nome: s for s in _extra()})
    return out


# ================================================================ lettura delle pagine
def _zuppa(html: str):
    from bs4 import BeautifulSoup
    return BeautifulSoup(html, "html.parser")


def _offerta(titolo, prezzo, url, negozio=None, spedizione=None) -> Optional[dict]:
    titolo = pulisci(titolo)[:300]
    if not titolo or len(titolo) < 6 or not prezzo or not url or not url.startswith("http"):
        return None
    return dict(titolo=titolo, prezzo=round(float(prezzo), 2), url=url, negozio=negozio or urlparse(url).netloc.replace("www.", ""),
                spedizione=spedizione)


def da_jsonld(html: str, base: str) -> List[dict]:
    out = []

    def visita(n):
        if isinstance(n, list):
            for x in n:
                visita(x)
        elif isinstance(n, dict):
            t = n.get("@type")
            t = " ".join(t) if isinstance(t, list) else str(t or "")
            if "Product" in t:
                off = n.get("offers")
                off = off[0] if isinstance(off, list) and off else off
                if isinstance(off, dict):
                    p = off.get("price", off.get("lowPrice"))
                    p = a_numero(str(p)) if p is not None else None
                    o = _offerta(n.get("name", ""), p, urljoin(base, str(off.get("url") or n.get("url") or "")))
                    if o:
                        out.append(o)
            for k in ("itemListElement", "item", "@graph", "mainEntity"):
                if k in n:
                    visita(n[k])
    for blocco in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html or "", re.S | re.I):
        try:
            visita(json.loads(blocco.strip()))
        except ValueError:
            continue
    return out


VECCHIO = re.compile(r"(?:^|[-_])(?:old|was|strike\w*|crossed|barrat\w*|list-?price|original)(?:$|[-_])|line-through", re.I)


def euristica(html: str, base: str, valuta: str, massimo: int = 80) -> List[dict]:
    """Per ogni link risale al contenitore più piccolo con un prezzo; titolo = intestazione della scheda (mai tutto il testo)."""
    z = _zuppa(html)
    for t in z(["script", "style", "noscript", "svg", "nav", "header", "footer", "aside"]):
        t.decompose()
    out, visti = [], set()
    for a in z.find_all("a", href=True):
        url = urljoin(base, a["href"])
        if url in visti or not url.startswith("http") or url.split("#")[0] == base.split("#")[0]:
            continue
        nodo = a
        for _ in range(6):
            nodo = nodo.parent
            if nodo is None or nodo.name in ("body", "html"):
                break
            if len(nodo.get_text(" ", strip=True)) > 700:
                break
            for el in nodo.find_all(["del", "s", "strike"]) + nodo.find_all(class_=VECCHIO):
                el.decompose()
            prezzi = prezzi_nel_testo(nodo.get_text(" ", strip=True), valuta)
            if not prezzi:
                continue
            gruppi = [[h.get_text(" ", strip=True) for h in nodo.find_all(["h2", "h3", "h4"])], [a.get("title") or "", a.get("aria-label") or ""],
                      [i.get("alt") or "" for i in nodo.find_all("img")], [a.get_text(" ", strip=True)]]
            titolo = ""
            for g in gruppi:
                c = [x for x in g if x and len(x) >= 8 and not prezzi_nel_testo(x, valuta)]
                if c:
                    titolo = max(c, key=len)
                    break
            o = _offerta(titolo, prezzi[0], url)
            if o:
                visti.add(url)
                out.append(o)
            break
        if len(out) >= massimo:
            break
    return out


def lettore_ebay(html, base, valuta):
    out = []
    for c in _zuppa(html).select("li.s-item, li.s-card"):
        t = c.select_one(".s-item__title, .s-card__title, [role=heading]")
        p = c.select_one(".s-item__price, .s-card__price")
        a = c.select_one("a.s-item__link, a.su-link, a[href*='/itm/']")
        if not (t and p and a):
            continue
        tit = re.sub(r"^(Nuova inserzione|New listing)\s*", "", t.get_text(" ", strip=True), flags=re.I)
        if re.search(r"shop on ebay|acquista su ebay", tit, re.I):
            continue
        pz = prezzi_nel_testo(p.get_text("", strip=True), valuta) or prezzi_nel_testo(p.get_text(" ", strip=True), valuta)
        sp = c.select_one(".s-item__shipping, .s-item__logisticsCost, [class*=shipping]")
        spt = sp.get_text(" ", strip=True) if sp else ""
        sped = 0.0 if re.search(r"gratis|free|kostenlos|gratuit", spt, re.I) else (prezzi_nel_testo(spt, valuta) or [None])[0]
        o = _offerta(tit, pz[0] if pz else None, a["href"].split("?")[0], urlparse(base).netloc.replace("www.", ""), sped)
        if o:
            out.append(o)
    return out


def lettore_amazon(html, base, valuta):
    out = []
    for c in _zuppa(html).select("div[data-component-type='s-search-result']"):
        if c.select_one(".puis-sponsored-label-text, .s-sponsored-label-text"):
            continue
        t = c.select_one("h2")
        a = c.select_one("a.a-link-normal[href*='/dp/'], h2 a, a[href*='/dp/']")
        p = c.select_one(".a-price:not(.a-text-price) .a-offscreen")
        if not (t and a and p):
            continue
        pz = prezzi_nel_testo(p.get_text(strip=True), valuta)
        m = re.search(r"/dp/([A-Z0-9]{10})", a.get("href", ""))
        url = urljoin(base, f"/dp/{m.group(1)}" if m else a["href"])
        o = _offerta(t.get_text(" ", strip=True), pz[0] if pz else None, url, urlparse(base).netloc.replace("www.", ""))
        if o:
            out.append(o)
    return out


def lettore_subito(html, base, valuta):
    """Subito pubblica i risultati come dati (__NEXT_DATA__): titolo, prezzo e indirizzo dell'annuncio, senza indovinare."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html or "", re.S)
    out = []
    if m:
        try:
            dati = json.loads(m.group(1))
        except ValueError:
            dati = None

        def visita(n):
            if isinstance(n, dict):
                if "subject" in n and "urls" in n:
                    prezzo = None
                    feats = n.get("features") or {}
                    for f in (feats.values() if isinstance(feats, dict) else feats):
                        if isinstance(f, dict) and "price" in str(f.get("uri", "")) and f.get("values"):
                            prezzo = a_numero(str(f["values"][0].get("key", "")))
                    url = (n.get("urls") or {}).get("default")
                    o = _offerta(n.get("subject", ""), prezzo, url, "subito.it")
                    if o:
                        o["descrizione"] = pulisci(n.get("body", ""))[:2000]
                        out.append(o)
                for v in n.values():
                    visita(v)
            elif isinstance(n, list):
                for v in n:
                    visita(v)
        visita(dati)
    return out or euristica(html, base, valuta)


def _dalla_1x(modulo_nome: str) -> Callable:
    """Lettori scritti apposta nella 1.x (Google Shopping, idealo, Trovaprezzi): restituiscono offerte che qui diventano dizionari."""
    def lettore(html, base, valuta):
        from importlib import import_module
        from .eredita.estrazione import in_valuta
        modulo = import_module(f".eredita.fonti.{modulo_nome}", __package__)
        with in_valuta(valuta):
            offerte = modulo.estrai(html, base)
        out = []
        for o in offerte:
            d = _offerta(o.titolo, o.prezzo, o.url, o.negozio, o.spedizione)
            if d:
                out.append(d)
        return out
    return lettore


LETTORI: Dict[str, Callable] = {"ebay": lettore_ebay, "amazon": lettore_amazon, "subito": lettore_subito,
                                "google": _dalla_1x("google_shopping"), "idealo": _dalla_1x("idealo"), "trovaprezzi": _dalla_1x("trovaprezzi")}


def leggi(sito: Sito, html: str, base: str) -> List[dict]:
    lettore = LETTORI.get(sito.lettore)
    offerte = lettore(html, base, sito.valuta) if lettore else []
    if not offerte:
        offerte = da_jsonld(html, base)
        if len(offerte) < 3:
            offerte += euristica(html, base, sito.valuta)
    unici, visti = [], set()
    for o in offerte:
        k = (o["url"], o["prezzo"])
        if k not in visti:
            visti.add(k)
            unici.append(o)
    return unici

<div align="center">

![CacciaPrezzi · Cosmo](docs/img/hero.png)

# CacciaPrezzi · Cosmo

**Un nucleo sempre acceso che caccia il prezzo più basso su ~200 negozi. Un'interfaccia che è un sistema solare.**

[Scarica](../../releases) · [Installazione](#installazione) · [iPhone](#iphone) · [Per sviluppatori](#sviluppo)

</div>

Strumento **personale** per tenere d'occhio i prezzi: ogni ricerca è un pianeta in orbita, ogni controllo è una gara tra negozi
(podio, razzi in corsa, satelliti che si accendono in diretta). Python (solo libreria standard + Playwright), SQLite, nessun cloud.

## Cosa fa
- **Ricerca esatta in due passaggi**: il titolo deve contenere il prodotto; le specifiche («64 GB») si confermano dalla descrizione, mai da alternative o negazioni.
- **196 siti** (Italia, Europa, USA, usato), lettori dedicati per Google Shopping, idealo, Trovaprezzi, Amazon, eBay; 37 valute con cambi BCE.
- **Fiducia 0-100** per ogni offerta, verifica del prezzo sulla pagina del negozio, filtri (prezzo, spedizione, condizione, zona, IVA/dazi extra-UE, parole).
- Statistiche e previsione, medagliere dei negozi, archivio, export Excel/CSV, migrazione dal vecchio `prezzi.db`.
- Notifiche sui ribassi, controlli automatici da 1 a 24 ore, browser **invisibile** di default.

## iPhone
<p align="center">
<img src="docs/img/i-universo.png" width="200"> <img src="docs/img/i-vetrina.png" width="200"> <img src="docs/img/i-nuova.png" width="200"> <img src="docs/img/i-ricerche.png" width="200">
</p>

Grafica pensata per il telefono: barra a schede con «+» centrale, pannelli a scorrimento che si chiudono trascinando in basso,
safe area (notch e barra Home), elenchi in stile iOS, campi da 16 px (Safari non fa zoom), bersagli da almeno 44 pt.
Safari → Condividi → **Aggiungi alla schermata Home** e si apre a schermo intero come un'app.

Per raggiungerlo da fuori casa senza aprire porte sul router usa **Tailscale** (guida passo passo in [`nas/NAS-SYNOLOGY.md`](nas/NAS-SYNOLOGY.md)).

## Installazione
Scarica lo zip dell'ultima [release](../../releases) (la cartella si chiama `cacciaprezzi`).

| Dove | Come |
|---|---|
| **Mac** | Terminale: `bash ~/Downloads/cacciaprezzi/Installa.command` |
| **Windows** | doppio clic su `Installa-Windows.bat` |
| **NAS Synology** (x86, DSM 7.2) | cartella `nas/`, `docker-compose.yml` + Tailscale: vedi [`nas/NAS-SYNOLOGY.md`](nas/NAS-SYNOLOGY.md) |

Poi apri `http://localhost:47615`. Usa **un solo nucleo alla volta** (Mac *oppure* NAS).

## Sviluppo
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
python prezzi.py          # avvia il nucleo
```
Aggiungere `?sim=iphone` all'indirizzo simula la cornice iPhone sul desktop. Struttura: `cacciaprezzi/` (nucleo, motore, siti, statistiche),
`cacciaprezzi/web/` (interfaccia), `tests/`, `nas/`, `strumenti/`.

## Uso responsabile
- **I CAPTCHA non si risolvono né si aggirano**: il sito va in pausa e viene riprovato dopo qualche ora.
- Nessuno spoofing di user-agent o fingerprint. Facebook Marketplace solo anonimo e sperimentale, senza login.
- Uso personale e a basso volume, con pause per dominio. Molti siti vietano la lettura automatica nelle condizioni d'uso: verifica le tue.
- Gli indirizzi dei siti sono scritti a mano e possono cambiare; la schermata «Siti» mostra quali rispondono.

## Stato dei test
Test automatici (20) con Chromium in emulazione, inclusi tre formati iPhone. **Non** provato su un iPhone vero né con WebKit;
installer, Docker e siti reali non sono coperti dai test automatici.

Licenza: [MIT](LICENSE).

# CacciaPrezzi · Cosmo 2.2

Un'app nuova, costruita da zero intorno a un'idea: **un nucleo sempre acceso** che caccia i prezzi giorno e notte, e un'interfaccia
che non è un elenco di tabelle ma **un sistema solare**.

## Novità della 2.2: grafica iPhone
Barra a schede in basso con il «+» al centro, pannelli che si chiudono trascinando verso il basso, rispetto di notch e barra Home, elenchi in stile iOS, schede al posto delle tabelle. Su iPhone: Safari → Condividi → **Aggiungi alla schermata Home**. Provata con Chromium in emulazione (non su un iPhone vero).

## Novità della 2.1.1: nessun browser visibile
Le ricerche girano con Chrome **senza finestra**: niente schede, niente icona nel Dock o nella barra delle applicazioni. È il comportamento di base, anche se nella 1.3 avevi «Fuori schermo». Se un sito blocca troppo, in Impostazioni → Browser → «Come gira il browser» puoi scegliere «Fuori schermo» (un Chrome vero con la finestra oltre il bordo: tratta meglio qualche sito, ma su Mac e Windows compare l'icona di Chrome durante i controlli). L'unica finestra che vedi è quella di CacciaPrezzi stesso.

## Novità della 2.1: fusione con la tua versione 1.3
- **I tuoi dati tornano da soli.** Al primo avvio, se nella cartella dei dati c'è il vecchio `prezzi.db`, le ricerche, lo storico dei prezzi, i controlli di fiducia e le pause dei siti passano in Cosmo (senza duplicare niente; il vecchio file non si tocca). Anche `impostazioni.json`, il codice di accesso dalla rete (`rete.json`) e i siti aggiunti da te restano validi.
- **196 siti** (il catalogo della 1.3 più i nuovi), con i lettori dedicati di Google Shopping, idealo, Trovaprezzi, Amazon ed eBay, il riconoscimento dei prezzi in 37 valute, i cambi della BCE e il riconoscimento delle pagine di blocco collaudato sulle tue pagine di prova.
- **Più schermate**, dal menu a sinistra: Vetrina, Ricerche (elenco con cerca, filtri, ordina, duplica, esporta), Statistiche (trend, previsione, consiglio, distribuzione dei prezzi, per paese/condizione/ora), Medagliere, Siti (aggiungi un sito, importa un catalogo, «Prova i siti»), Verifiche (siti in pausa e orchestratore), Archivio (pulizia delle ricerche vecchie con anteprima, esportazione Excel/CSV, importazione dalla 1.x), Impostazioni, Guida.
- **Impostazioni rifatte**: 41 opzioni in 10 sezioni (Aspetto, Ricerca, Browser, Anti-robot, Notifiche, Archivio, Valute, Telefono e rete, Avvio, Aggiornamenti, Sistema). Palette di colori e colore libero, tema Notte/Alba/Automatico, stelle, velocità delle orbite, animazioni, dimensione del testo; filtri di partenza; verifica del prezzo sul sito del negozio; pause tra le pagine; ore di silenzio; cancellazione automatica delle ricerche concluse; aggiornamento del programma da uno zip con copia di sicurezza. Ogni modifica si salva e si applica subito, con il ↺ per tornare al valore di partenza.
- **Tutti i filtri e i controlli della 1.3** nella console «Rotta»: prezzo minimo e massimo, spedizione, condizione, zona, negozi extra-UE con stima di IVA e dazi, parole obbligatorie e da escludere, fiducia minima, solo disponibili, scelta dei siti (con scelte rapide). Ogni offerta ha la sua **fiducia 0-100**: cliccala per vedere i controlli.
- **Il tuo logo** (icona, favicon, app per Mac/Windows e per il telefono) è quello originale.

## Cosa vedi
- **Il nucleo** (il sole al centro): pulsa quando sta lavorando. Cliccalo per sapere cosa farà e quando.
- **I pianeti**: ogni ricerca è un pianeta in orbita, con sotto il miglior prezzo. Più è grande, più negozi sono in gara.
  Un **anello d'oro** vuol dire «sotto il tuo prezzo massimo». I pianeti grigi sono ricerche ferme o concluse.
- **La console di lancio** (in basso): scrivi il prodotto, «Rotta» per i filtri (prezzo minimo, avviso sotto, nuovo/usato, zona, durata,
  frequenza, parole da escludere), poi **🚀 Lancia**. Il pianeta nasce e il nucleo parte subito.
- **La missione** (clic su un pianeta): il prezzo più basso, il **podio** con oro, argento, bronzo e la corona, le posizioni 4-10 come
  **razzi in corsa verso il traguardo**, i **satelliti** (i siti) che si accendono in diretta durante il controllo, il grafico del prezzo,
  e gli annunci scartati con il motivo (es. «nel titolo manca: studio», «descrizione: citata come alternativa»).
- **La radio di bordo** (in basso a sinistra): racconta in diretta cosa succede, sito per sito.
- **Costellazioni**: il medagliere dei negozi su tutte le gare. **Satelliti**: tutti i siti, chi è in pausa, «Riprova subito tutti».
  **Elenco**: le ricerche come lista semplice, per chi preferisce.

## La ricerca esatta (in due passaggi)
1. **Titolo = prodotto**: con «Mac Studio M2 Pro 64 GB» il titolo deve contenere Mac, Studio, M2, Pro. Varianti diverse (Max, Ultra…)
   e accessori (cover, ricambi…) sono fuori. «64 GB» non viene mai trovato dentro «164 GB».
2. **Descrizione = specifiche**: se il titolo non scrive «64 GB», il nucleo legge la descrizione dell'annuncio (fino a 60 per controllo,
   regolabile). Conferma solo se c'è davvero, e ti mostra la frase. «Disponibile anche in versione 64 GB» non vale.

## Installazione
- **Mac** (consigliato su un Mac mini sempre acceso): apri il Terminale e incolla `bash ~/Downloads/cacciaprezzi/Installa.command`.
  Il nucleo parte da solo all'accensione, riparte se si ferma e tiene il Mac sveglio quando è collegato alla corrente.
- **Windows**: doppio clic su `Installa-Windows.bat`.
- **NAS Synology** (modelli x86 «+»): cartella `nas/`, file `docker-compose.yml`; copia `.env.esempio` in `.env` e compila. Poi dal telefono,
  con Tailscale acceso: `https://cacciaprezzi.<tua-tailnet>.ts.net` → «Aggiungi a schermata Home».
- **Dal telefono verso il Mac**: Terminale → `~/Library/Application\ Support/CacciaPrezzi/programma/.venv/bin/python ~/Library/Application\ Support/CacciaPrezzi/programma/prezzi.py rete on IL-TUO-CODICE`,
  poi dal telefono (Tailscale o Wi-Fi di casa) apri `http://<nome-del-mac>:47615`.
- **Usa un solo nucleo alla volta** (Mac mini *oppure* NAS): due nuclei interrogherebbero gli stessi siti due volte.

## Onestà
- Il catalogo ha 196 siti (Italia, Europa, USA, usato). Gli indirizzi sono scritti a mano: alcuni potrebbero non rispondere
  o cambiare. La finestra «Satelliti» mostra chi funziona. Si possono aggiungere siti con file JSON nella cartella `cataloghi` dei dati.
- I CAPTCHA non si risolvono né si aggirano: il sito va in pausa (2, 4, 12, 24, 48 ore) e il nucleo lo riprova da solo.
- Facebook Marketplace: fonte sperimentale senza account (spunta nella Rotta) e pulsante che lo apre nel tuo browser.
- Uso personale e a basso volume: molti siti vietano la lettura automatica nelle condizioni d'uso.

# CacciaPrezzi sul NAS Synology, con Tailscale

Il NAS resta acceso 24 ore su 24: CacciaPrezzi controlla i prezzi da solo (ogni ricerca alla sua ora) anche a Mac spento, e tu lo apri dal telefono
da qualsiasi posto, **senza aprire porte sul router**, grazie a Tailscale (rete privata cifrata tra i tuoi dispositivi).

## Requisiti del NAS

- **Processore Intel/AMD (x86_64)**: modelli «Plus» di Synology (es. serie DS7xx+, DS9xx+). Lì gira **Google Chrome vero**. Sui modelli ARM Chrome non esiste: si usa Chromium, che qualche sito blocca più spesso.
- **RAM**: Chrome con 4 siti in parallelo usa 1-1,5 GB durante un controllo. Con 2 GB totali imposta «Siti interrogati insieme» a 2; con 8 GB o più puoi salire a 6.
- **DSM 7.2 o successivo** con il pacchetto **Container Manager** (Centro pacchetti → Container Manager → Installa).

## 1. Tailscale (una volta sola, 5 minuti)

1. Crea un account gratuito su <https://login.tailscale.com> (va bene l'account Google o Apple).
2. Nella console di Tailscale → **DNS**: attiva **MagicDNS** e, più in basso, **HTTPS Certificates**.
3. Console → **Settings → Keys → Generate auth key**: lascia spenti «Reusable» ed «Ephemeral», genera e **copia** la chiave
   (inizia con `tskey-auth-`). Serve una volta sola: dopo il primo avvio il NAS resta collegato.
4. Sul telefono installa l'app **Tailscale** (App Store / Play Store) ed entra con lo stesso account.

## 2. Copia CacciaPrezzi sul NAS

1. File Station → cartella condivisa `docker` (la crea Container Manager) → crea la cartella `cacciaprezzi`.
2. Carica dentro **tutto il contenuto** dello zip (le cartelle `cacciaprezzi`, `nas`, `prezzi.py`, `requirements.txt`…).
3. Nella cartella `nas`: copia `.env.esempio`, rinominala **`.env`** e aprila con l'Editor di testo:
   - `TS_AUTHKEY=` → incolla la chiave del punto 1.3
   - `CACCIAPREZZI_CODICE=` → il codice per entrare dal telefono (almeno 6 caratteri, non `123456`)

   (I file che iniziano con il punto sono nascosti: in File Station → Impostazioni → «Mostra file nascosti».)

## 3. Avvia

Container Manager → **Progetto → Crea**:
- Nome: `cacciaprezzi`
- Percorso: `docker/cacciaprezzi/nas`
- Origine: **Usa docker-compose.yml esistente** → Avanti → Fine.

La prima volta scarica e costruisce tutto (10-20 minuti). Quando i due contenitori sono verdi, nella console di Tailscale
compare il dispositivo **cacciaprezzi**.

## 4. Apri dal telefono (e installalo come app)

Con Tailscale acceso sul telefono apri **`https://cacciaprezzi.<nome-tailnet>.ts.net`** (il nome esatto è nella console
Tailscale → DNS, alla voce «Tailnet name»). La prima apertura può metterci 30 secondi: Tailscale crea il certificato.

- **iPhone** (Safari): Condividi → **Aggiungi alla schermata Home**.
- **Android** (Chrome): menu ⋮ → **Installa app**.
- **Mac** (Chrome): icona di installazione nella barra degli indirizzi → **Installa**.

Scrivi il codice scelto al punto 2.3: il telefono resta collegato.
A casa, anche senza Tailscale: `http://IP-DEL-NAS:47615`.

## Cosa cambia rispetto al Mac

- Ogni ricerca si controlla **da sola, alla frequenza che hai scelto** (1-24 ore), anche a Mac spento.
- **Niente notifiche di sistema** (il NAS non ha uno schermo): i ribassi li vedi aprendo l'app.
- **Niente «Risolvi a mano»** delle verifiche anti-robot: non c'è uno schermo su cui farle. Ci pensa l'orchestratore
  (sostituti + nuovo tentativo dopo qualche ora). Chrome gira in un monitor virtuale, con finestra vera, non «headless».
- Ricerche, impostazioni e archivio stanno in `docker/cacciaprezzi/nas/dati`: includi questa cartella in Hyper Backup.
- **Usa un solo posto alla volta.** Il Mac e il NAS hanno archivi separati: se usi il NAS, sul Mac disattiva i controlli
  automatici (dal Terminale: `prezzi pianificazione off`) o disinstalla, altrimenti gli stessi siti vengono interrogati due volte e le verifiche aumentano.

## Aggiornare

Sostituisci i file nella cartella `docker/cacciaprezzi` con quelli del nuovo zip (lascia stare `nas/.env`, `nas/dati`,
`nas/tailscale`), poi Container Manager → Progetto → cacciaprezzi → **Azione → Crea** (ricostruisce).

## Se qualcosa non va

- Container Manager → Contenitore → `cacciaprezzi` → **Registro**: l'errore è lì.
- «Manca il codice di accesso»: il file `.env` non è stato letto o `CACCIAPREZZI_CODICE` è vuoto.
- Il dispositivo non compare in Tailscale: la chiave è scaduta o già usata → generane una nuova, mettila in `.env`,
  cancella la cartella `nas/tailscale` e ricrea il progetto.
- Pagina «Indirizzo non ammesso»: stai usando un nome diverso da `*.ts.net`, dall'IP di casa o dall'IP Tailscale.
  Se usi un nome tuo, aggiungilo nel `.env` come `CACCIAPREZZI_NOMI=nome1,nome2` e ricrea il progetto.

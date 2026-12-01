# Sicurezza

CacciaPrezzi è pensato per uso **personale**, su un tuo computer o NAS.

- Ascolta solo su rete locale / Tailscale; non esporlo su Internet aperto.
- L'accesso da altri dispositivi richiede un codice (salvato come hash PBKDF2).
- Richieste protette da token CSRF e controllo di Host/Origin; CSP restrittiva (nessuno script inline).
- Non ci sono password dei negozi: Facebook Marketplace funziona solo anonimo, senza login.

Per segnalare una vulnerabilità apri una *security advisory* privata dalla scheda «Security» del repository
(non una issue pubblica).

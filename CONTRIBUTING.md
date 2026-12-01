# Contribuire

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
```

Regole del progetto:
- Solo libreria standard + Playwright; nessun framework web.
- Niente stili inline né `eval` (la CSP li blocca).
- **Non** si aggiungono risolutori di CAPTCHA, spoofing di user-agent/fingerprint o login automatici.
- Uso a basso volume e rispetto dei siti: ritmo per dominio, un solo posto attivo alla volta.
- Ogni modifica all'interfaccia deve passare `tests/test_iphone.py` (tre formati iPhone).

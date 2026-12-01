"""Riconosce pagine di blocco anti-bot, CAPTCHA e schermate di consenso cookie."""
from __future__ import annotations

import re
from typing import Optional

SEGNALI = [
    ("DataDome", re.compile(r"captcha-delivery\.com|geo\.captcha-delivery|datadome", re.I)),
    ("Google: traffico insolito", re.compile(r"/sorry/index|unusual traffic|traffico insolito|id=\"captcha-form\"", re.I)),
    ("reCAPTCHA/hCaptcha", re.compile(r"g-recaptcha|recaptcha/api|hcaptcha\.com/1/api", re.I)),
    ("Cloudflare", re.compile(r"cf-chl-|challenges\.cloudflare\.com|Just a moment\.\.\.|Attention Required! \| Cloudflare", re.I)),
    ("PerimeterX", re.compile(r"px-captcha|_pxCaptcha|perimeterx", re.I)),
    ("Amazon: verifica robot", re.compile(r"validateCaptcha|Inserisci i caratteri che vedi|Robot Check|api-services-support@amazon", re.I)),
    ("Akamai", re.compile(r"_abck|Access Denied</H1>|errors\.edgesuite\.net", re.I)),
    ("idealo: blocco", re.compile(r"kundenservice\.idealo\.com/[^\"']*access-idealo", re.I)),
]
CONSENSO = re.compile(
    r"consent\.google\.|Prima di continuare su Google|Before you continue to Google|"
    r"id=\"onetrust-banner-sdk\"|didomi-notice|iubenda-cs-banner|CybotCookiebotDialog",
    re.I,
)


def motivo_blocco(html: str, stato: Optional[int] = None) -> Optional[str]:
    """Nome del sistema che blocca la pagina, oppure None se la pagina sembra normale."""
    if not html or len(html) < 200:
        return f"pagina vuota (HTTP {stato})" if stato else "pagina vuota"
    # Le pagine di blocco sono corte: evita falsi positivi su pagine vere che citano reCAPTCHA in un form.
    corta = len(html) < 60000
    for nome, rx in SEGNALI:
        if rx.search(html) and (corta or nome.startswith("Google") or nome.startswith("Amazon")):
            return nome
    if stato in (401, 403, 429, 503):
        return f"HTTP {stato}"
    return None


def errore_di_rete(html: str, url: str = "") -> Optional[str]:
    """Pagina d'errore del browser (sito irraggiungibile, niente internet): non è un blocco né una pagina vuota."""
    if (url or "").startswith("chrome-error://"):
        m = re.search(r"\b(ERR_[A-Z_]{6,})\b", html or "")
        return m.group(1) if m else "pagina d'errore del browser"
    if html and len(html) < 300000 and re.search(r'id="main-frame-error"|class="neterror"', html):
        m = re.search(r"\b(ERR_[A-Z_]{6,})\b", html)
        return m.group(1) if m else "pagina d'errore del browser"
    return None


def schermata_consenso(html: str) -> bool:
    """True se la pagina è solo una richiesta di consenso cookie (es. consent.google.com)."""
    return bool(html) and len(html) < 400000 and bool(CONSENSO.search(html)) and "consent.google." in html


# Verifiche pensate per distinguere una persona da un programma. CacciaPrezzi NON le risolve e non le aggira:
# le riconosce, mette il sito in pausa e ti chiede di superarle tu, una volta, quando vuoi (pagina "Verifiche").
VERIFICA_UMANA = ("DataDome", "Google: traffico insolito", "reCAPTCHA/hCaptcha", "Cloudflare", "PerimeterX",
                  "Amazon: verifica robot", "idealo: blocco")
# Pagine "un attimo…" che si risolvono da sole in un browser normale: basta aspettare, senza toccare nulla.
ATTESA_PASSIVA = ("Cloudflare",)


def richiede_verifica_umana(motivo: Optional[str]) -> bool:
    """True per CAPTCHA e simili (serve una persona); False per errori tecnici (HTTP 403/429, pagina vuota) e consensi."""
    return bool(motivo) and motivo in VERIFICA_UMANA

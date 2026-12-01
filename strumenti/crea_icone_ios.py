"""Genera le icone e le immagini di avvio per iPhone dal logo originale (cacciaprezzi/web/icona.png).

  python strumenti/crea_icone_ios.py     (serve Playwright con Chromium: già nei requisiti)
Scrive: icona-180.png (apple-touch-icon, a tutto campo, senza trasparenza) e splash/*.png (una per ogni famiglia di iPhone).
"""
import base64
import glob
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parent.parent / "cacciaprezzi" / "web"
LOGO = "data:image/png;base64," + base64.b64encode((WEB / "icona.png").read_bytes()).decode()
# (nome, larghezza pt, altezza pt, scala): tutti gli iPhone con Face ID / Dynamic Island, più i modelli con tasto Home ancora in uso
SCHERMI = [("iphone-16-pro-max", 440, 956, 3), ("iphone-16-pro", 402, 874, 3), ("iphone-15-pro-max", 430, 932, 3), ("iphone-15", 393, 852, 3),
           ("iphone-14-plus", 428, 926, 3), ("iphone-14", 390, 844, 3), ("iphone-x", 375, 812, 3), ("iphone-11", 414, 896, 2), ("iphone-se", 375, 667, 2)]
ICONA = f"""<html><body style="margin:0;width:180px;height:180px;background:linear-gradient(135deg,#6a63fa,#1ec0d9);overflow:hidden">
<img src="{LOGO}" style="width:180px;height:180px;display:block"></body></html>"""
AVVIO = """<html><body style="margin:0;width:100vw;height:100vh;display:grid;place-items:center;font-family:-apple-system,system-ui,sans-serif;color:#eef1ff;
background:radial-gradient(60vw 40vh at 80% 0%,rgba(110,60,255,.35),transparent 70%),radial-gradient(70vw 50vh at 10% 100%,rgba(0,200,255,.22),transparent 70%),#05060f">
<div style="display:grid;gap:18px;justify-items:center;margin-top:-6vh"><img src="__LOGO__" style="width:26vw;max-width:130px;border-radius:22%;box-shadow:0 0 60px rgba(78,240,255,.35)">
<div style="font-size:24px;font-weight:700;letter-spacing:.02em">CacciaPrezzi</div><div style="font-size:12px;letter-spacing:.3em;color:#9aa3cf">COSMO</div></div></body></html>""".replace("__LOGO__", LOGO)


def lancia(p):
    """Chromium di Playwright; se non è installato, un Chrome/Chromium già presente (variabile CHROME_PATH oppure cartelle note)."""
    try:
        return p.chromium.launch(args=["--no-sandbox"])
    except Exception:
        candidati = [os.environ.get("CHROME_PATH", "")] + sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")) + glob.glob("/usr/bin/chromium*") + glob.glob("/usr/bin/google-chrome*")
        for c in candidati:
            if c and os.path.exists(c):
                return p.chromium.launch(executable_path=c, args=["--no-sandbox"])
        raise


def main():
    with sync_playwright() as p:
        b = lancia(p)
        pg = b.new_page(viewport={"width": 180, "height": 180}, device_scale_factor=1)
        pg.set_content(ICONA)
        pg.screenshot(path=str(WEB / "icona-180.png"), omit_background=False)
        for nome, w, h, s in SCHERMI:
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=s)
            pg.set_content(AVVIO)
            pg.screenshot(path=str(WEB / "splash" / f"{nome}.png"))
            pg.close()
        b.close()
    print("icone e immagini di avvio pronte")


def tag_html():
    """Le righe <link> da mettere in index.html (una per schermo)."""
    out = []
    for nome, w, h, s in SCHERMI:
        out.append(f'<link rel="apple-touch-startup-image" media="(device-width: {w}px) and (device-height: {h}px) and (-webkit-device-pixel-ratio: {s}) and (orientation: portrait)" href="/splash/{nome}.png">')
    return "\n".join(out)


if __name__ == "__main__":
    main()

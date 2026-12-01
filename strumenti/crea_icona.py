"""Disegna l'icona di CacciaPrezzi in puro Python, senza librerie.

  python strumenti/crea_icona.py                      → cacciaprezzi/web/icona.png (1024x1024, per il Mac)
  python strumenti/crea_icona.py percorso/icona.ico   → icona per Windows (256x256, PNG dentro un file .ico)
  python strumenti/crea_icona.py icona-192.png        → icona dell'app per telefono (il numero nel nome è la misura)
"""
import math
import struct
import sys
import zlib
from pathlib import Path

_DEST = sys.argv[1] if len(sys.argv) > 1 else ""
import re as _re
_MISURA = _re.search(r"-(\d{2,4})\.png$", _DEST.lower())
N = 256 if _DEST.lower().endswith(".ico") else int(_MISURA.group(1)) if _MISURA else 1024
SC = N / 64.0  # coordinate come in favicon.svg (64x64)


def smooth(d):  # copertura del pixel dalla distanza con segno (d<0 = dentro)
    return min(1.0, max(0.0, 0.5 - d))


def seg(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def sdf_rrect(px, py, w, r):
    qx, qy = abs(px - w / 2) - (w / 2 - r), abs(py - w / 2) - (w / 2 - r)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


A, B = (0x6d, 0x5d, 0xfc), (0x17, 0xc3, 0xd8)
righe = bytearray()
cx, cy, R, W = 28 * SC, 27 * SC, 13 * SC, 5 * SC          # lente
for y in range(N):
    righe.append(0)
    for x in range(N):
        px, py = x + 0.5, y + 0.5
        a_fondo = smooth(sdf_rrect(px, py, N, 15 * SC))
        if a_fondo <= 0:
            righe += b"\0\0\0\0"
            continue
        col = mix(A, B, (px + py) / (2 * N))
        # forme bianche: anello, manico, freccia verso il basso
        d = min(abs(math.hypot(px - cx, py - cy) - R) - W / 2,
                seg(px, py, 38 * SC, 37 * SC, 49 * SC, 48 * SC) - 3 * SC,
                seg(px, py, 28 * SC, 21 * SC, 28 * SC, 32 * SC) - 1.8 * SC,
                seg(px, py, 23 * SC, 28 * SC, 28 * SC, 33 * SC) - 1.8 * SC,
                seg(px, py, 33 * SC, 28 * SC, 28 * SC, 33 * SC) - 1.8 * SC)
        bianco = smooth(d)
        col = mix(col, (255, 255, 255), bianco)
        righe += bytes((int(col[0]), int(col[1]), int(col[2]), int(255 * a_fondo)))


def chunk(tipo, dati):
    return struct.pack(">I", len(dati)) + tipo + dati + struct.pack(">I", zlib.crc32(tipo + dati) & 0xffffffff)


png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(righe), 9)) + chunk(b"IEND", b"")
destinazione = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "cacciaprezzi" / "web" / "icona.png")
if destinazione.suffix.lower() == ".ico":
    # ICONDIR (riservato, tipo 1 = icona, 1 immagine) + ICONDIRENTRY (0 = 256 px) + PNG: formato accettato da Windows Vista in poi
    png = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 6 + 16) + png
destinazione.write_bytes(png)
print("scritto", destinazione, len(png), "byte")

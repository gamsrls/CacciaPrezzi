#!/bin/bash
# CacciaPrezzi · Cosmo — installazione sul Mac (anche Mac mini sempre acceso). Nessuna password, nessun permesso da amministratore.
set -euo pipefail
SORGENTE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/Library/Application Support/CacciaPrezzi/programma"
APP="$HOME/Applications/CacciaPrezzi.app"
AGENTE="$HOME/Library/LaunchAgents/it.cacciaprezzi.nucleo.plist"
VERSIONE=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SORGENTE/cacciaprezzi/__init__.py")
echo "== CacciaPrezzi · Cosmo $VERSIONE  (dalla cartella: $SORGENTE)"

echo "1/6 Strumenti (uv e Python 3.13)…"
export PATH="$HOME/.local/bin:$PATH"
command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

echo "2/6 Fermo il nucleo vecchio, se c'è…"
launchctl bootout "gui/$(id -u)/it.cacciaprezzi.nucleo" 2>/dev/null || true
for vecchio in it.cacciaprezzi.server it.cacciaprezzi.aggiorna; do
  launchctl bootout "gui/$(id -u)/$vecchio" 2>/dev/null || true; rm -f "$HOME/Library/LaunchAgents/$vecchio.plist"
done
pkill -f "CacciaPrezzi/programma/prezzi.py" 2>/dev/null || true

echo "3/6 Copio il programma…"
mkdir -p "$DEST"
rsync -a --delete --exclude ".venv" --exclude "__pycache__" --exclude ".pytest_cache" "$SORGENTE/" "$DEST/"
uv venv --quiet --python 3.13 "$DEST/.venv"
uv pip install --quiet --python "$DEST/.venv/bin/python" -r "$DEST/requirements.txt"

echo "4/6 Browser…"
if [ -d "/Applications/Google Chrome.app" ]; then echo "   uso il tuo Google Chrome (con un profilo separato)";
else "$DEST/.venv/bin/python" -m playwright install chromium; fi

echo "5/6 Nucleo sempre acceso (riparte da solo, il Mac non va in stop quando è collegato alla corrente)…"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Application Support/CacciaPrezzi"
cat > "$AGENTE" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>it.cacciaprezzi.nucleo</string>
  <key>ProgramArguments</key><array><string>/usr/bin/caffeinate</string><string>-i</string><string>-s</string>
    <string>$DEST/.venv/bin/python</string><string>$DEST/prezzi.py</string><string>nucleo</string></array>
  <key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>ThrottleInterval</key><integer>10</integer>
  <key>StandardOutPath</key><string>$HOME/Library/Application Support/CacciaPrezzi/nucleo.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Application Support/CacciaPrezzi/nucleo.log</string>
  <key>EnvironmentVariables</key><dict><key>CACCIAPREZZI_HOME</key><string>$HOME/.cacciaprezzi</string>
    <key>PATH</key><string>/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
</dict></plist>
PLIST
launchctl bootstrap "gui/$(id -u)" "$AGENTE" 2>/dev/null || launchctl load -w "$AGENTE"

echo "6/6 L'app CacciaPrezzi (Launchpad, Applicazioni, Scrivania)…"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/CacciaPrezzi" <<SH
#!/bin/bash
export CACCIAPREZZI_HOME="\$HOME/.cacciaprezzi"
exec "$DEST/.venv/bin/python" "$DEST/prezzi.py"
SH
chmod +x "$APP/Contents/MacOS/CacciaPrezzi"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleName</key><string>CacciaPrezzi</string><key>CFBundleDisplayName</key><string>CacciaPrezzi</string>
<key>CFBundleIdentifier</key><string>it.cacciaprezzi.app</string><key>CFBundleShortVersionString</key><string>$VERSIONE</string>
<key>CFBundleExecutable</key><string>CacciaPrezzi</string><key>CFBundleIconFile</key><string>icona</string><key>CFBundlePackageType</key><string>APPL</string>
<key>LSUIElement</key><false/></dict></plist>
PLIST
ICONSET="$(mktemp -d)/icona.iconset"; mkdir -p "$ICONSET"
for n in 16 32 128 256 512; do
  sips -z $n $n "$DEST/cacciaprezzi/web/icona.png" --out "$ICONSET/icon_${n}x${n}.png" >/dev/null
  sips -z $((n*2)) $((n*2)) "$DEST/cacciaprezzi/web/icona.png" --out "$ICONSET/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/icona.icns" || true
ln -sf "$APP" "$HOME/Desktop/CacciaPrezzi"
cat > "$HOME/Desktop/Disinstalla CacciaPrezzi.command" <<SH
#!/bin/bash
launchctl bootout "gui/\$(id -u)/it.cacciaprezzi.nucleo" 2>/dev/null; rm -f "$AGENTE"
rm -rf "$APP" "$HOME/Desktop/CacciaPrezzi" "$HOME/Library/Application Support/CacciaPrezzi"
echo "CacciaPrezzi rimosso. Le tue ricerche restano in ~/.cacciaprezzi (cancellala a mano se non servono più)."; rm -f "\$0"
SH
chmod +x "$HOME/Desktop/Disinstalla CacciaPrezzi.command"
for i in $(seq 1 20); do curl -s -o /dev/null http://127.0.0.1:47615/api/ping && break; sleep 1; done
if curl -s http://127.0.0.1:47615/api/ping | grep -q "$VERSIONE"; then echo "✓ Nucleo $VERSIONE acceso."; else echo "! Il nucleo non risponde: guarda ~/Library/Application Support/CacciaPrezzi/nucleo.log"; fi
open "$APP"
echo "== Fatto. CacciaPrezzi è sulla Scrivania e nel Launchpad. Il nucleo resta acceso anche a finestra chiusa."

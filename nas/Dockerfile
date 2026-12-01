# CacciaPrezzi · Cosmo sul NAS (Synology Container Manager, x86_64). Chrome gira in uno schermo virtuale: è un browser vero, non «headless».
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 DISPLAY=:99 CACCIAPREZZI_HOME=/dati CACCIAPREZZI_SERVER=1 TZ=Europe/Rome
RUN apt-get update && apt-get install -y --no-install-recommends xvfb tini tzdata curl fonts-noto-color-emoji && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt && python -m playwright install --with-deps chromium
COPY . .
VOLUME /dati
EXPOSE 47615
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s CMD curl -fs http://127.0.0.1:47615/api/ping || exit 1
ENTRYPOINT ["/usr/bin/tini", "--", "sh", "-c", "rm -f /tmp/.X99-lock; Xvfb :99 -screen 0 1600x1000x24 -nolisten tcp & exec python /app/prezzi.py nucleo"]

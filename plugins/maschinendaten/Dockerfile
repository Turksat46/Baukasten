# Beispiel-Image für das Edge-Gateway (nicht für den Baukasten selbst).
#   docker build -t baukasten-gateway plugins/maschinendaten
#   docker run -d --name gateway --read-only --cap-drop ALL --restart unless-stopped \
#     -v "$PWD/gateway.toml:/konfig/gateway.toml:ro" -v gateway-daten:/daten \
#     -e BAUKASTEN_API_KEY baukasten-gateway
# In gateway.toml: puffer = "/daten/puffer.sqlite3" (Volume, sonst ist der Puffer beim Neuanlegen weg).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY . .
# Nur die Zusatzpakete einbauen, die gebraucht werden: mqtt, opcua, postgres.
# Für den Betrieb feste Versionen mit Prüfsummen verwenden (pip-compile --generate-hashes).
ARG EXTRAS="mqtt,opcua"
RUN pip install --no-cache-dir ".[${EXTRAS}]" && python -m pip uninstall -y pip \
 && useradd --uid 10001 --no-create-home gateway && install -d -o 10001 -g 10001 /daten
USER 10001
VOLUME /daten
HEALTHCHECK --interval=60s --timeout=10s --start-period=60s \
  CMD ["baukasten-gateway", "--config", "/konfig/gateway.toml", "--status"]
CMD ["baukasten-gateway", "--config", "/konfig/gateway.toml"]

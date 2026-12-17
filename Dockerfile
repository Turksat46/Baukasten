# Falls bei euch ein internes Basis-Image vorgeschrieben ist, hier austauschen.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Firmen-CA (optional): *.crt aus docker/ca/ in den Zertifikatsspeicher des Systems übernehmen.
# Alle Werkzeuge nutzen danach diesen Speicher statt ihrer eigenen Liste (certifi), also auch
# pip hinter einem Proxy mit TLS-Inspektion. Ohne .crt-Datei ändert sich nichts.
COPY docker/ca/ /usr/local/share/ca-certificates/baukasten/
RUN if ls /usr/local/share/ca-certificates/baukasten/*.crt >/dev/null 2>&1; then \
        update-ca-certificates; \
    fi
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    PIP_CERT=/etc/ssl/certs/ca-certificates.crt

# Proxy und Paketspiegel nur fürs Bauen (landen nicht im Image):
#   docker build --build-arg HTTPS_PROXY=http://proxy.firma:8080 --build-arg NO_PROXY=.firma \
#                --build-arg PIP_INDEX_URL=https://artifactory.firma/api/pypi/pypi/simple .
# HTTP(S)_PROXY und NO_PROXY kennt Docker von selbst; PIP_INDEX_URL wird hier freigegeben.
ARG PIP_INDEX_URL=""

# requirements.txt ist die Lockdatei: genaue Versionen mit Prüfsummen, erzeugt aus requirements*.in
# (siehe CONTRIBUTING.md). So baut dasselbe Commit immer dasselbe Image.
COPY requirements.txt ./
RUN if [ -n "$PIP_INDEX_URL" ]; then export PIP_INDEX_URL; else unset PIP_INDEX_URL; fi; \
    pip install --no-cache-dir --require-hashes -r requirements.txt

# PostgreSQL, MySQL/MariaDB und Databricks sind in requirements.in enthalten. Weitere Treiber:
#   docker build --build-arg EXTRA_PACKAGES="paket1 paket2" .
# SQL Server braucht zusätzlich den ODBC-Treiber 18 von Microsoft im Image (siehe Handbuch).
ARG EXTRA_PACKAGES=""
RUN if [ -n "$EXTRA_PACKAGES" ]; then \
        if [ -n "$PIP_INDEX_URL" ]; then export PIP_INDEX_URL; else unset PIP_INDEX_URL; fi; \
        pip install --no-cache-dir $EXTRA_PACKAGES; \
    fi

COPY . .
# Übersetzungen (.mo) sind Build-Ausgabe und nicht im Repository; ohne GNU gettext erzeugt.
RUN SECRET_KEY=nur-fuer-den-build python manage.py uebersetzungen kompilieren \
 && SECRET_KEY=nur-fuer-den-build python manage.py collectstatic --noinput

# pip wird zur Laufzeit nicht gebraucht (Bibliotheken kommen nur über die Lockdatei ins Image).
# Ohne pip fehlen auch dessen mitgelieferte Kopien von urllib3 und msgpack, die Scanner sonst
# als verwundbar melden, und niemand kann im laufenden Container Pakete nachinstallieren.
RUN python -m pip uninstall -y pip

RUN useradd --uid 10001 --no-create-home app
USER 10001

EXPOSE 8000
# Worker, Threads und Zeitlimits: gunicorn.conf.py (per Umgebungsvariable einstellbar)
CMD ["gunicorn", "config.wsgi:application", "--config", "gunicorn.conf.py"]

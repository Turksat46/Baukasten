"""Einstellungen. Alles Umgebungsabhängige kommt aus Umgebungsvariablen (siehe README)."""
import os
from pathlib import Path
from urllib.parse import urlparse

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


def _oidc_verify_ssl():
    raw = os.environ.get("OIDC_VERIFY_SSL", "1").strip()
    if raw.lower() in ("0", "false", "no", "off"):
        return False
    if raw.lower() in ("1", "true", "yes", "on", ""):
        return True
    return raw


DEBUG = env_bool("DEBUG", False)

SECRET_KEY = os.environ.get("SECRET_KEY") or ("nur-fuer-lokale-entwicklung" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY fehlt. Lokal: DEBUG=1 setzen. Produktiv: SECRET_KEY setzen.")

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "builder",  # vor admin, damit eigene Vorlagen (Anmeldung, Admin-Startseite) Vorrang haben
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "builder.middleware.HealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "builder.middleware.AppTranslationMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "builder.kern.audit.AuditMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "builder.kern.nur_lesen.NurLesenMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "builder.kern.security.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Bausteine in eigenen Ordnern bringen ihr Template mit: builder/bausteine/<name>/baustein.html
        "DIRS": [BASE_DIR / "builder" / "bausteine"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "builder.laufzeit.context.shell",
            ],
        },
    },
]

# Lokal SQLite, produktiv PostgreSQL über DATABASE_URL=postgres://user:pass@host:5432/db
# Jeder gunicorn-Thread hält eine eigene Verbindung offen. Pro Pod also bis zu
# GUNICORN_WORKERS × GUNICORN_THREADS Verbindungen – bei der Größe von PostgreSQL
# (max_connections) mitrechnen, siehe Handbuch „Skalierung“.
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=int(os.environ.get("DB_CONN_MAX_AGE", "60")),
        conn_health_checks=True,
    )
}
# SQLite im Dauerbetrieb (z. B. Raspberry Pi, pi-zero/): Webserver und Hintergrunddienst schreiben
# gleichzeitig. WAL erlaubt Lesen während des Schreibens, IMMEDIATE und das Zeitlimit vermeiden
# „database is locked“. Ohne SQLITE_WAL bleibt alles wie bisher.
if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3" and env_bool("SQLITE_WAL"):
    DATABASES["default"].setdefault("OPTIONS", {}).update({
        "timeout": int(os.environ.get("SQLITE_TIMEOUT", "20")),
        "transaction_mode": "IMMEDIATE",
        "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
    })

# Zwischenspeicher, gemeinsam für alle Pods: Ergebnisse von Abfragen, Sperren gegen
# Mehrfachabfragen und das Limit je Datenquelle hängen daran.
#   REDIS_URL gesetzt  -> Redis (empfohlen ab mehreren Pods mit viel Last)
#   sonst produktiv    -> Tabelle in der eigenen Datenbank (kein zusätzlicher Dienst nötig)
#   lokal mit DEBUG    -> Arbeitsspeicher des Prozesses
REDIS_URL = os.environ.get("REDIS_URL", "")
CACHE_BACKEND = os.environ.get("CACHE_BACKEND", "redis" if REDIS_URL else ("memory" if DEBUG else "database"))
if CACHE_BACKEND == "redis":
    # Ausfallsicher: ist Redis weg, gilt jeder Zugriff als Fehltreffer statt als Fehler (builder/kern/cache.py)
    CACHES = {"default": {"BACKEND": "builder.kern.cache.AusfallsichererRedisCache",
                          "LOCATION": REDIS_URL, "KEY_PREFIX": "baukasten", "TIMEOUT": 300,
                          "OPTIONS": {"socket_connect_timeout": 2, "socket_timeout": 2}}}
elif CACHE_BACKEND == "database":
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache",
                          "LOCATION": "baukasten_cache", "TIMEOUT": 300,
                          "OPTIONS": {"MAX_ENTRIES": 20000, "CULL_FREQUENCY": 4}}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                          "LOCATION": "baukasten", "TIMEOUT": 300}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
# Sitzungen: Standard zwei Wochen. Mit SESSION_SLIDING verlängert jede Anfrage die Sitzung, sie endet
# also erst nach SESSION_HOURS ohne Aktivität (Leerlauf-Abmeldung, z. B. 10 Stunden für eine Schicht).
SESSION_COOKIE_AGE = int(float(os.environ.get("SESSION_HOURS", "336")) * 3600)
SESSION_SAVE_EVERY_REQUEST = env_bool("SESSION_SLIDING", False)

# Anmeldung: nach LOGIN_MAX_FAILURES Fehlversuchen je Konto (je Adresse das Fünffache) ist sie
# LOGIN_LOCK_MINUTES gesperrt. 0 = keine Sperre. Zählt über den gemeinsamen Cache, also über alle Pods.
BAUKASTEN_LOGIN_MAX_FAILURES = int(os.environ.get("LOGIN_MAX_FAILURES", "10"))
BAUKASTEN_LOGIN_LOCK_MINUTES = int(os.environ.get("LOGIN_LOCK_MINUTES", "15"))
# So viele Proxys stehen vor der App (Ingress = 1, Load Balancer davor = 2). Dann zählt für
# Anmeldesperre und PUBLIC_RATE die Adresse aus X-Forwarded-For statt der des Ingress. 0 = REMOTE_ADDR.
BAUKASTEN_PROXY_HOPS = int(os.environ.get("PROXY_HOPS", "0"))
# Content-Security-Policy: on | report-only | off (builder/kern/security.py)
BAUKASTEN_CSP = os.environ.get("CSP", "on").strip().lower() or "on"
# API: höchstens so viele Anfragen je Schlüssel und Minute, 0 = keine Grenze
BAUKASTEN_API_RATE = int(os.environ.get("API_RATE", "600"))

# E-Mail (Alarmierung über ALERT_CHANNEL=email): SMTP-Relay des Unternehmens
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", "10"))
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "baukasten@localhost")

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "login"

# Deutsch ist die Ausgangssprache der Texte, Englisch liegt als Übersetzung bei
# (builder/locale/en). Die Sprache folgt der Wahl des Nutzers, sonst dem Browser.
LANGUAGE_CODE = "de"
LANGUAGES = [("de", "Deutsch"), ("en", "English")]
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

SECURE_REDIRECT_EXEMPT = [r"^healthz/?$", r"^readyz/?$", r"^metrics/?$"]

if not DEBUG:
    # Hinter dem Ingress: TLS endet dort, die App sieht den Header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = env_bool("COOKIE_SECURE", True)
    CSRF_COOKIE_SECURE = env_bool("COOKIE_SECURE", True)
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "0"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
    SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)
    if not CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS = [
            f"https://{h}" for h in ALLOWED_HOSTS
            if h and h not in ("localhost", "127.0.0.1", "*", "host.docker.internal") and not h.startswith(".")
        ]

# Gruppen, zu denen jede Person automatisch gehört (kommagetrennt). Leer lassen: keine.
DEFAULT_USER_GROUPS = env_list("DEFAULT_USER_GROUPS", "Viewer")

# Anmeldung über Keycloak (OpenID Connect). Ohne diese Variablen gilt die lokale Anmeldung.
OIDC_ISSUER = os.environ.get("OIDC_ISSUER", "").rstrip("/")  # z. B. https://keycloak.example.com/realms/firma
OIDC_ENABLED = bool(OIDC_ISSUER and os.environ.get("OIDC_CLIENT_ID"))
OIDC_ONLY = OIDC_ENABLED and env_bool("OIDC_ONLY", False)  # lokale Anmeldung ausblenden
OIDC_GROUPS_CLAIM = os.environ.get("OIDC_GROUPS_CLAIM", "groups")
OIDC_GROUP_PREFIX = os.environ.get("OIDC_GROUP_PREFIX", "")
OIDC_DESIGNER_ROLE = os.environ.get("OIDC_DESIGNER_ROLE", "baukasten-designer")
# Entra ID liefert Gruppen als Objekt-IDs: „<id>=Controlling,<id2>=Lager“ macht daraus Namen
OIDC_GROUP_MAP = os.environ.get("OIDC_GROUP_MAP", "")
OIDC_VERIFY_SSL = _oidc_verify_ssl()
if OIDC_ENABLED:
    INSTALLED_APPS.append("mozilla_django_oidc")
    AUTHENTICATION_BACKENDS = [
        # alter Pfad mit Absicht: Django merkt sich ihn in jeder Sitzung; ein neuer Name meldete alle ab
        "builder.auth.KeycloakBackend",
        "django.contrib.auth.backends.ModelBackend",
    ]
    from .oidc import endpoints as _oidc_endpoints

    # Vorlage keycloak (Standard), entra oder generic; einzelne Endpunkte per OIDC_*_ENDPOINT (config/oidc.py)
    OIDC_PROVIDER = os.environ.get("OIDC_PROVIDER", "keycloak")
    try:
        _oidc = _oidc_endpoints(OIDC_PROVIDER, OIDC_ISSUER, os.environ)
    except ValueError as exc:
        raise ImproperlyConfigured(str(exc)) from exc
    OIDC_RP_CLIENT_ID = os.environ["OIDC_CLIENT_ID"]
    OIDC_RP_CLIENT_SECRET = os.environ.get("OIDC_CLIENT_SECRET", "")
    if not OIDC_RP_CLIENT_SECRET and not DEBUG:
        raise ImproperlyConfigured("OIDC_CLIENT_SECRET fehlt bei eingeschaltetem OIDC.")
    OIDC_OP_AUTHORIZATION_ENDPOINT = _oidc["authorization"]
    OIDC_OP_TOKEN_ENDPOINT = _oidc["token"]
    OIDC_OP_USER_ENDPOINT = _oidc["user"]
    OIDC_OP_JWKS_ENDPOINT = _oidc["jwks"]
    OIDC_OP_LOGOUT_ENDPOINT = _oidc["logout"]
    OIDC_RP_SIGN_ALGO = "RS256"
    OIDC_RP_SCOPES = os.environ.get("OIDC_SCOPES", "openid email profile")
    OIDC_STORE_ID_TOKEN = True
    OIDC_OP_LOGOUT_URL_METHOD = "builder.kern.auth.provider_logout"
    OIDC_TIMEOUT = 10

# Skripte (siehe Handbuch, Abschnitt „Skripte“)
BAUKASTEN_SCRIPT_TIMEOUT = float(os.environ.get("SCRIPT_TIMEOUT", "10"))
BAUKASTEN_SCRIPT_MEMORY_MB = int(os.environ.get("SCRIPT_MEMORY_MB", "512"))
BAUKASTEN_SCRIPT_MAX_CALLS = int(os.environ.get("SCRIPT_MAX_CALLS", "1000"))

# Automatisierungen: echtes Python im Hintergrunddienst (siehe Handbuch, Abschnitt „Automatisierungen“)
# Gleichzeitige Läufe (Dauerläufer zählen nicht mit), Speicher je Lauf, längstes erlaubtes Zeitlimit,
# Zugriffe auf Tabellen/Abfragen je Lauf (0 = unbegrenzt).
BAUKASTEN_AUTOMATION_PARALLEL = int(os.environ.get("AUTOMATION_PARALLEL", "4"))
BAUKASTEN_AUTOMATION_MEMORY_MB = int(os.environ.get("AUTOMATION_MEMORY_MB", "2048"))
BAUKASTEN_AUTOMATION_MAX_TIMEOUT_MINUTES = int(os.environ.get("AUTOMATION_MAX_TIMEOUT_MINUTES", "240"))
BAUKASTEN_AUTOMATION_MAX_CALLS = int(os.environ.get("AUTOMATION_MAX_CALLS", "0"))

# Version (siehe CHANGELOG.md) und Überwachung: /metrics nur mit METRICS_TOKEN (sonst 404)
BAUKASTEN_VERSION = "1.0.0"
BAUKASTEN_METRICS_TOKEN = os.environ.get("METRICS_TOKEN", "")

# Änderungsprotokoll: Einträge nach so vielen Tagen löschen (0 = nie). Enthält auch geänderte Werte,
# also personenbezogene Daten: Frist mit dem Datenschutz abstimmen.
BAUKASTEN_AUDIT_RETENTION_DAYS = int(os.environ.get("AUDIT_RETENTION_DAYS", "365"))

# KI-Zugang zum Designer (/mcp/designer/): Änderungen je persönlichem Schlüssel in 10 Minuten (0 = keine Grenze)
BAUKASTEN_AI_WRITES = int(os.environ.get("AI_WRITES", "30"))

# KI-Modelle (Verbindungen der Art „KI-Modell“, builder/anbindung/ki.py): Fragen je Person und Tag
# an den Baustein „KI-Chat“ (0 = keine Grenze) und Gesamtzeit einer Antwort in Sekunden.
# KI_TIMEOUT muss unter GUNICORN_TIMEOUT liegen.
BAUKASTEN_KI_ANFRAGEN_PRO_TAG = int(os.environ.get("KI_ANFRAGEN_PRO_TAG", "200"))
BAUKASTEN_KI_TIMEOUT = float(os.environ.get("KI_TIMEOUT", "45"))

# KI-Anbieter, die App-Verwalter in ihrer App mit eigenem API-Schlüssel auswählen (Designer → App →
# „KI-Modelle“). Je Anbieter: Adresse der OpenAI-kompatiblen Schnittstelle bis /v1, höchste
# Schutzklasse der Daten, die an ihn gehen dürfen, und ob seine Modelle Werkzeuge aufrufen können.
# Ohne Adresse lässt sich der Anbieter nur mit eigener Adresse je App nutzen (Host in HTTP_ALLOWED_HOSTS).
BAUKASTEN_KI_ANBIETER = {
    key: {
        "name": os.environ.get(f"KI_{prefix}_NAME", name),
        "base_url": os.environ.get(f"KI_{prefix}_URL", "").strip().rstrip("/"),
        "max_schutzklasse": os.environ.get(f"KI_{prefix}_SCHUTZKLASSE", "SC1").strip().upper(),
        "tools": env_bool(f"KI_{prefix}_WERKZEUGE", True),
    }
    for key, prefix, name in (("litellm", "LITELLM", "LiteLLM"), ("modelfarm", "MODELFARM", "Bosch Model Farm"))
}
# API-Schlüssel der Apps liegen verschlüsselt in der Datenbank. Schlüssel dafür: KI_SCHLUESSEL_KEY
# (beliebiger langer Text); ohne ihn wird er aus SECRET_KEY abgeleitet. Wer ihn ändert, muss die
# API-Schlüssel der Apps neu eingeben.
BAUKASTEN_KI_SCHLUESSEL_KEY = os.environ.get("KI_SCHLUESSEL_KEY", "") or SECRET_KEY

# Öffentliche Seiten: höchstens so viele Anfragen von Gästen je Adresse und Minute (0 = keine Grenze).
# Hinter einem Ingress teilen sich Gäste oft eine Adresse – dann großzügig wählen.
BAUKASTEN_PUBLIC_RATE = int(os.environ.get("PUBLIC_RATE", "120"))

# Externe Datenquellen unter Last (siehe builder/anbindung/datasources.py und Handbuch „Skalierung“):
# Zeitlimit für Abfragen, auf die eine Seite wartet. Muss unter GUNICORN_TIMEOUT liegen.
BAUKASTEN_QUERY_TIMEOUT = int(os.environ.get("QUERY_TIMEOUT", "25"))
# Zeitlimit für das Spiegeln im Hintergrund (darf ein schlafendes Warehouse wecken).
BAUKASTEN_SYNC_TIMEOUT = int(os.environ.get("SYNC_TIMEOUT", "300"))
# Höchstens so viele Abfragen laufen gleichzeitig je Datenquelle – im ganzen Cluster,
# nicht pro Pod. Je Quelle überschreibbar: QUERY_PARALLEL_<NAME>=… (z. B. QUERY_PARALLEL_DWH=2)
BAUKASTEN_QUERY_PARALLEL = int(os.environ.get("QUERY_PARALLEL", "4"))
BAUKASTEN_QUERY_PARALLEL_BY_SOURCE = {
    key[len("QUERY_PARALLEL_"):].lower(): int(value)
    for key, value in os.environ.items() if key.startswith("QUERY_PARALLEL_") and value.strip().isdigit()
}
# So lange wartet eine Anfrage auf einen freien Platz oder auf dieselbe, gerade laufende
# Abfrage, bevor sie „wird geladen“ meldet und den Thread freigibt (der Browser fragt nach).
BAUKASTEN_QUERY_WAIT = float(os.environ.get("QUERY_WAIT", "2"))
# Bausteine mit Datenbank-Abfragen erst nach dem Seitenaufbau laden.
BAUKASTEN_LAZY_QUERIES = env_bool("LAZY_QUERIES", True)

# Externe Datenquellen: DATASOURCE_<NAME>=<adresse>, siehe builder/anbindung/datasources.py
# Verbindungen unter /admin/ (builder/anbindung/connections.py): so oft prüft der Hintergrunddienst sie (0 = nie)
BAUKASTEN_CONNECTION_CHECK_MINUTES = int(os.environ.get("CONNECTION_CHECK_MINUTES", "10"))
BAUKASTEN_DATASOURCES = {
    key[len("DATASOURCE_"):].lower(): value
    for key, value in os.environ.items()
    if key.startswith("DATASOURCE_") and value
}
# Beispiel-Datenquelle für „python manage.py demo“, nur beim Entwickeln.
DEMO_DATASOURCE_FILE = Path(os.environ.get("DEMO_DATASOURCE_FILE", BASE_DIR / "demo-datenquelle.sqlite3"))
if DEBUG and DEMO_DATASOURCE_FILE.exists():
    BAUKASTEN_DATASOURCES.setdefault("demo", f"sqlite:///{DEMO_DATASOURCE_FILE.as_posix()}")

# Web-Requests aus Bausteinen und Erweiterungen dürfen nur diese Hosts erreichen.
BAUKASTEN_HTTP_ALLOWED_HOSTS = env_list("HTTP_ALLOWED_HOSTS")
# Die Hosts der KI-Anbieter oben hat der Betrieb selbst eingetragen: Sie gelten als freigegeben.
BAUKASTEN_HTTP_ALLOWED_HOSTS += [
    host for host in (urlparse(a["base_url"]).hostname for a in BAUKASTEN_KI_ANBIETER.values() if a["base_url"])
    if host and host not in BAUKASTEN_HTTP_ALLOWED_HOSTS
]

# Baustein „Einbettung“: Webseiten und Dashboards (Power BI, Grafana …) nur von diesen https-Hosts
BAUKASTEN_EMBED_HOSTS = env_list("EMBED_HOSTS")

# Tableau einbetten (Baustein „Tableau-Ansicht“, siehe builder/bausteine/tableau.py und Handbuch „Tableau“)
BAUKASTEN_TABLEAU_HOSTS = env_list("TABLEAU_HOSTS")
BAUKASTEN_TABLEAU_CLIENT_ID = os.environ.get("TABLEAU_CONNECTED_APP_CLIENT_ID", "")
BAUKASTEN_TABLEAU_SECRET_ID = os.environ.get("TABLEAU_CONNECTED_APP_SECRET_ID", "")
BAUKASTEN_TABLEAU_SECRET_VALUE = os.environ.get("TABLEAU_CONNECTED_APP_SECRET_VALUE", "")

# Fehler-Alarmierung bei Hintergrundarbeiten (Automatisierungen, Zeitplan-Skripte, Datenquellen-Abgleich):
# ALERT_CHANNEL: off | teams | email | api
BAUKASTEN_ALERT_CHANNEL = os.environ.get("ALERT_CHANNEL", "off").strip().lower() or "off"
BAUKASTEN_ALERT_TARGET = os.environ.get("ALERT_TARGET", "").strip()
BAUKASTEN_ALERT_AUTH_HEADER = os.environ.get("ALERT_AUTH_HEADER", "").strip()
BAUKASTEN_ALERT_REPEAT_MINUTES = int(os.environ.get("ALERT_REPEAT_MINUTES", "60"))
# Link „Problem melden“ in der Fußzeile und auf der Fehlerseite, z. B.
# https://github.com/<besitzer>/<repo>/issues/new?template=fehler.yml oder mailto:it@firma.de. Leer = kein Link.
BAUKASTEN_PROBLEM_MELDEN_URL = os.environ.get("PROBLEM_MELDEN_URL", "").strip()
# Nur lesen (Wartung): alle sehen alles, speichern geht nicht, Hintergrund startet nichts Neues.
# Auch unter /admin/ → Einstellungen schaltbar; die Umgebung ist der Standard. Für Major-Updates,
# Datenbank-Umzug, Rücksicherung. Normale Updates brauchen das nicht (siehe BETRIEB.md).
BAUKASTEN_READ_ONLY = env_bool("READ_ONLY")
BAUKASTEN_READ_ONLY_TEXT = os.environ.get("READ_ONLY_TEXT", "").strip()
# Schichtmodell: je Zeile (oder mit Semikolon getrennt) Name=Beginn-Ende. Auch unter /admin/ → Einstellungen.
# Lücken sind erlaubt, Überlappungen nicht (builder/kern/schicht.py).
BAUKASTEN_SHIFTS = (os.environ.get("SHIFTS", "").replace(";", "\n").strip()
                    or "Früh=06:00-14:00\nSpät=14:00-22:00\nNacht=22:00-06:00")
BAUKASTEN_TABLEAU_USER_ATTRIBUTE = os.environ.get("TABLEAU_USER_ATTRIBUTE", "email")
BAUKASTEN_HTTP_TIMEOUT = float(os.environ.get("HTTP_TIMEOUT", "10"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"zeit": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "zeit"},
        # Fehler 500 an den Alarmkanal (ALERT_CHANNEL), siehe builder/anbindung/alerts.py
        "alarm": {"class": "builder.anbindung.alerts.WebFehlerHandler", "level": "ERROR"},
    },
    "loggers": {"django.request": {"handlers": ["alarm"], "level": "ERROR"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}

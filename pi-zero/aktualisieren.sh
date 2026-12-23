#!/usr/bin/env bash
# Rollt auf dem Pi Zero den neuesten Stand von GitHub aus (ohne Kubernetes/Docker), ohne dass die App
# dabei weg ist. Läuft per systemd-Timer alle drei Minuten (eingerichtet von einrichten.sh) und tut
# nichts, solange sich nichts geändert hat.
#
# Ordner:
#   /opt/baukasten/app                 Git-Klon, holt neue Stände (läuft nicht selbst)
#   /opt/baukasten/versionen/<…>       je ausgerollter Version ein Ordner (die zwei letzten bleiben)
#   /opt/baukasten/aktuell             Verweis auf den Ordner der laufenden Version; daraus laufen die Dienste
#   /opt/baukasten/venvs/<pakete>      Python-Umgebungen, je Stand der requirements-Dateien eine
#
# Ablauf bei einem neuen Commit auf BRANCH (Standard: main):
#   1. Auf GitHub nachsehen, ob der Workflow „Tests“ für diesen Commit grün ist
#      (läuft er noch: später wieder; rot: diesen Commit überspringen)
#   2. Neue Version in einem eigenen Ordner vorbereiten: Code, Python-Pakete (nur wenn geändert, in einer
#      Kopie der Umgebung), statische Dateien. Die laufende Version merkt davon nichts.
#   3. Datenbank migrieren, während die alte Version weiterläuft. Nur wenn eine Migration Spalten oder
#      Tabellen entfernt oder umbenennt (passt nicht mehr zur alten Version), zeigt Caddy für die
#      Umstellung die Wartungsseite.
#   4. Umschalten: Verweis „aktuell“ auf den neuen Ordner, gunicorn startet einen Worker mit der neuen
#      Version, und erst wenn der bereit ist, endet der alte. Anfragen laufen dabei ohne Pause weiter.
#      Neustart nur, wenn sich Python-Pakete oder Dienst-Einstellungen geändert haben (Caddy hält
#      Anfragen dann bis zu einer Minute fest, danach Wartungsseite).
#   5. Kommt die neue Version nicht hoch: Verweis zurück, Datenbank-Stand von vor der Migration zurück.
#
# Von Hand anstoßen:          sudo systemctl start baukasten-aktualisieren
# Zuschauen:                  journalctl -fu baukasten-aktualisieren
# Erneut versuchen erzwingen: sudo ERZWINGEN=1 /opt/baukasten/aktuell/pi-zero/aktualisieren.sh
set -euo pipefail

KONF=/etc/baukasten
ZUSTAND=/var/lib/baukasten
BASIS=/opt/baukasten
APP=$BASIS/app
AKTUELL=$BASIS/aktuell
VERSIONEN=$BASIS/versionen
VENVS=$BASIS/venvs
VENV=$BASIS/venv              # erste Python-Umgebung (einrichten.sh)
DB="$ZUSTAND/baukasten.sqlite3"
BEREIT=/run/baukasten-web     # Bereit-Dateien der gunicorn-Worker (gunicorn.conf.py, dienste.sh)
WARTUNG=/var/lib/baukasten-www/wartung.aktiv
HIER=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")

# shellcheck source=/dev/null
source "$KONF/pi.env"
BRANCH="${BRANCH:-main}"
TESTS_ABWARTEN="${TESTS_ABWARTEN:-ja}"
BEISPIELE="${BEISPIELE:-nein}"
DOMAIN="${DOMAIN:-}"
# Mit DOMAIN steht Caddy (HTTPS) davor und gunicorn lauscht nur intern auf 8000 (siehe dienste.sh).
if [ -n "$DOMAIN" ]; then PORT=8000; else PORT=80; fi
: "${REPO_SLUG:?REPO_SLUG fehlt in $KONF/pi.env}"

exec 9>"$ZUSTAND/lauf.lock"
flock -n 9 || { echo "Läuft schon."; exit 0; }
# Von einrichten.sh beim ersten Mal gesetzt: den geklonten Stand ohne Warten auf GitHub installieren.
if [ -f "$ZUSTAND/erzwingen" ]; then ERZWINGEN=1; rm -f "$ZUSTAND/erzwingen"; fi

# manage.py einer bestimmten Version mit denselben Umgebungsvariablen wie die Dienste ausführen.
manage_in() {  # $1: Benutzer, $2: Versionsordner, danach die Argumente für manage.py
    local nutzer="$1" ordner="$2"
    shift 2
    runuser -u "$nutzer" -- bash -c 'set -a; . /etc/baukasten/baukasten.env; [ -f /etc/baukasten/https.env ] && . /etc/baukasten/https.env; . /var/lib/baukasten/netz.env; set +a
        cd "$0" && exec "$0/.venv/bin/python" manage.py "$@"' "$ordner" "$@"
}
manage() { manage_in "$1" "$AKTUELL" "${@:2}"; }

# Alarm über die Alarmierung des Baukastens (ALERT_CHANNEL/ALERT_TARGET in baukasten.env oder /admin/ →
# Einstellungen). Ohne Kanal passiert nichts. Jeder Fehlschlag kommt je Commit nur einmal hier an
# (danach steht er in „uebersprungen“), der Schlüssel verhindert Wiederholungen zusätzlich.
melden() {  # $1: was schiefging, $2: Schlüssel für den Wiederholungsschutz
    [ -f "$AKTUELL/builder/management/commands/alarm.py" ] || return 0
    printf '%s\n' "$1" | manage baukasten alarm --titel "Pi: Update fehlgeschlagen" --text - \
        --quelle pi-aktualisieren --schluessel "${2:-pi-update}" >/dev/null 2>&1 || true
}

db_sichern() {  # $1: Zieldatei
    [ -f "$DB" ] || return 0
    python3 -c 'import sqlite3, sys; s = sqlite3.connect(sys.argv[1]); d = sqlite3.connect(sys.argv[2]); s.backup(d); d.close()' "$DB" "$1"
}

wartung_an() {
    if [ -n "$DOMAIN" ] && [ -d "${WARTUNG%/*}" ] && [ ! -f "$WARTUNG" ]; then
        touch "$WARTUNG"
        trap 'rm -f "$WARTUNG"' EXIT
    fi
}

warten_bis_bereit() {  # bis zu 5 Minuten (der Start dauert auf dem Pi Zero)
    for _ in $(seq 1 60); do
        curl -fsS -o /dev/null "http://127.0.0.1:$PORT/readyz" 2>/dev/null && return 0
        sleep 5
    done
    return 1
}

verweis_setzen() {  # $1: Ordner, auf den „aktuell“ zeigen soll (atomar umbenannt)
    ln -sfn "$1" "$AKTUELL.neu"
    mv -Tf "$AKTUELL.neu" "$AKTUELL"
}

# Python-Umgebung für eine Version: vorhandene wiederverwenden, sonst die laufende kopieren und nur die
# Unterschiede installieren. Die laufende Umgebung wird nie verändert.
venv_bereitstellen() {  # $1: Versionsordner
    local ordner="$1" stand ziel quelle tmp groesse frei
    stand=$(cat "$ordner/requirements.in" "$ordner/requirements-automation.in" "$ordner/requirements.txt" | sha256sum | cut -c1-16)
    if [ -x "$VENVS/$stand/bin/python" ]; then
        ziel="$VENVS/$stand"
    elif [ "$(cat "$ZUSTAND/pakete" 2>/dev/null)" = "$stand" ] && [ -x "$VENV/bin/python" ]; then
        ziel="$VENV"   # Umgebung aus der Zeit vor den Versionsordnern
    else
        quelle=$(readlink -f "$AKTUELL/.venv" 2>/dev/null || true)
        [ -n "$quelle" ] && [ -x "$quelle/bin/python" ] || quelle="$VENV"
        groesse=$(du -sm "$quelle" | cut -f1)
        frei=$(df -Pm "$BASIS" | awk 'NR == 2 {print $4}')
        if [ "$frei" -lt $((groesse + 300)) ]; then
            echo "FEHLER: zu wenig Platz für eine neue Python-Umgebung (frei: ${frei} MB, nötig: $((groesse + 300)) MB)." >&2
            return 1
        fi
        echo "==> Python-Pakete in neuer Umgebung venvs/$stand (dauert auf dem Pi Zero eine Weile)"
        install -d -m 755 "$VENVS"
        rm -rf "$VENVS/$stand.tmp"
        cp -a "$quelle" "$VENVS/$stand.tmp"
        tmp=$(mktemp -d)
        # Ohne Databricks (zieht pandas/numpy/pyarrow nach, gibt es für ARMv6 nicht fertig) und ohne
        # PostgreSQL-Treiber (der Pi nimmt SQLite). cryptography kommt aus Debian (python3-cryptography).
        grep -hvE '^\s*(#|$)' "$ordner/requirements.in" "$ordner/requirements-automation.in" \
            | grep -viE '^(databricks|psycopg)' >"$tmp/pakete.txt"
        # Dieselben Versionen wie im getesteten Image, soweit vorhanden.
        grep -oE '^[A-Za-z0-9_.-]+==[^ ;\\]+' "$ordner/requirements.txt" \
            | grep -viE '^(cryptography|cffi|pycparser)==' >"$tmp/versionen.txt"
        # „python -m pip“: Die Startskripte in bin/ der Kopie zeigen noch auf die alte Umgebung.
        if ! "$VENVS/$stand.tmp/bin/python" -m pip install --quiet --disable-pip-version-check --prefer-binary \
            -r "$tmp/pakete.txt" -c "$tmp/versionen.txt"; then
            rm -rf "$tmp" "$VENVS/$stand.tmp"
            return 1
        fi
        rm -rf "$tmp"
        mv -T "$VENVS/$stand.tmp" "$VENVS/$stand"
        ziel="$VENVS/$stand"
    fi
    ln -sfn "$ziel" "$ordner/.venv"
}

# Läuft als Bedingung („if vorbereiten“), dort greift set -e nicht: jeden Schritt selbst prüfen.
vorbereiten() {  # $1: neuer Versionsordner
    local ordner="$1"
    install -d -m 755 "$VERSIONEN"
    rm -rf "$ordner"
    mkdir -m 755 "$ordner"
    git -C "$APP" archive "$ZIEL" | tar -x -C "$ordner" || { echo "FEHLER: Code auspacken" >&2; return 1; }
    chmod +x "$ordner/pi-zero/"*.sh
    venv_bereitstellen "$ordner" || { echo "FEHLER: Python-Pakete" >&2; return 1; }
    echo "==> Statische Dateien"
    # Als root: legt auch die kompilierten Übersetzungen im (für den Dienst schreibgeschützten) Ordner an.
    manage_in root "$ordner" collectstatic --noinput >/dev/null || { echo "FEHLER: collectstatic" >&2; return 1; }
    # Vorübersetzter Python-Code: Der Dienst darf im Ordner nicht schreiben, ohne das übersetzt der Pi
    # Zero bei jedem Start alles neu.
    "$ordner/.venv/bin/python" -m compileall -q -x '/(tests|docs|beispiele)/' "$ordner" >/dev/null 2>&1 || true
}

# Wechselt den Webserver auf die Version, auf die „aktuell“ inzwischen zeigt.
bereit_gemeldet() {  # $1: PIDs; wahr, wenn alle eine Bereit-Datei haben
    local p
    for p in $1; do [ -e "$BEREIT/$p" ] || return 1; done
}
neue_bereit() {  # $1: Hauptprozess, $2: PIDs der alten Worker; gibt die Zahl bereiter neuer Worker aus
    local p z=0
    for p in $(pgrep -P "$1" || true); do
        grep -qx "$p" <<<"$2" && continue
        [ -e "$BEREIT/$p" ] && z=$((z + 1))
    done
    echo "$z"
}
web_wechseln() {  # $1: Ordner der bisherigen Version, $2: Ordner der neuen
    local haupt alte n
    if ! systemctl is-active --quiet baukasten-web || [ -f "$ZUSTAND/neustart-noetig" ] \
        || [ "$(readlink -f "$1/.venv")" != "$(readlink -f "$2/.venv")" ]; then
        echo "==> Webserver neu starten (geänderte Pakete oder Einstellungen; Caddy hält Anfragen bis zu einer Minute fest)"
        rm -f "$ZUSTAND/neustart-noetig"
        systemctl restart baukasten-web || return 1
        warten_bis_bereit
        return
    fi
    haupt=$(systemctl show -p MainPID --value baukasten-web)
    alte=$(pgrep -P "$haupt" || true)
    n=$(grep -c . <<<"$alte" || true)
    if [ "$n" -eq 0 ] || ! bereit_gemeldet "$alte"; then
        # gunicorn lief noch mit einer gunicorn.conf.py ohne Bereit-Meldung: Worker auf einmal tauschen.
        # Anfragen warten dabei, bis der neue Worker geladen ist.
        echo "==> Webserver lädt die neue Version nach"
        kill -HUP "$haupt" || return 1
        sleep 10
        warten_bis_bereit
        return
    fi
    echo "==> Neue Version startet neben der laufenden ($n Worker)"
    for _ in $(seq "$n"); do kill -TTIN "$haupt"; sleep 1; done
    for _ in $(seq 1 150); do  # bis zu 5 Minuten
        if [ "$(systemctl show -p MainPID --value baukasten-web)" != "$haupt" ]; then
            echo "FEHLER: Der Webserver ist beim Laden der neuen Version abgestürzt." >&2
            return 1
        fi
        [ "$(neue_bereit "$haupt" "$alte")" -ge "$n" ] && break
        sleep 2
    done
    if [ "$(neue_bereit "$haupt" "$alte")" -lt "$n" ]; then
        echo "FEHLER: Die neue Version meldet sich nicht bereit." >&2
        return 1
    fi
    echo "==> Neue Version bereit, alte Worker beenden"
    # TTOU beendet jeweils den ältesten Worker; laufende Anfragen dürfen noch fertig werden.
    for _ in $(seq "$n"); do kill -TTOU "$haupt"; sleep 1; done
    warten_bis_bereit
}

# Ordner, in dem der gunicorn-Hauptprozess gestartet wurde: Er bleibt, solange der Prozess läuft.
startordner_web() {
    local haupt
    haupt=$(systemctl show -p MainPID --value baukasten-web 2>/dev/null || echo 0)
    [ "${haupt:-0}" != 0 ] && readlink -f "/proc/$haupt/cwd" 2>/dev/null || true
}

# Alte Versionen und nicht mehr genutzte Python-Umgebungen entfernen. Es bleiben: die laufende, die
# vorherige (für den Rückfall) und die, aus der der gunicorn-Hauptprozess gestartet wurde.
aufraeumen() {  # $1: vorherige Version
    local behalten genutzt d v
    behalten=$(printf '%s\n' "$(readlink -f "$AKTUELL")" "$1" "$(startordner_web)")
    for d in "$VERSIONEN"/*/; do
        d=${d%/}
        [ -d "$d" ] || continue
        grep -qxF "$d" <<<"$behalten" && continue
        echo "    entferne Version ${d##*/}"
        rm -rf "$d"
    done
    genutzt=$(for d in "$APP" "$VERSIONEN"/*/; do readlink -f "${d%/}/.venv" 2>/dev/null || true; done)
    for v in "$VENVS"/*/; do
        v=${v%/}
        [ -d "$v" ] || continue
        grep -qxF "$v" <<<"$genutzt" && continue
        echo "    entferne Python-Umgebung ${v##*/}"
        rm -rf "$v"
    done
}

# ---- Einmalig: Umstellung auf Versionsordner, Dienste aktuell halten ----
# Installationen von vor den Versionsordnern liefen direkt aus $APP. „aktuell“ zeigt dann zuerst auf
# $APP, das nächste Update legt den ersten Versionsordner an.
if [ ! -L "$AKTUELL" ]; then
    echo "==> Umstellung auf Versionsordner: $AKTUELL zeigt auf $APP"
    [ -e "$APP/.venv" ] || ln -sfn "$VENV" "$APP/.venv"
    verweis_setzen "$APP"
fi
if [ -f "$ZUSTAND/umstellung-fehlgeschlagen" ]; then
    echo "FEHLER: Die Dienste starten mit den neuen Einstellungen nicht (siehe LIESMICH.md, „Updates pausiert“)." >&2
    echo "        Die bisherige Version läuft weiter, Updates sind pausiert." >&2
    melden "Updates sind pausiert: Die Dienste starten mit den neuen Einstellungen nicht (pi-zero/LIESMICH.md, „Updates pausiert“)." pi-update-pausiert
    exit 1
fi
# Caddyfile und Wartungsseite bei jedem Lauf prüfen (lädt Caddy nur bei Änderungen neu). So kommen
# Änderungen an caddy.sh auch auf Pis, deren Update noch mit einer älteren Fassung dieses Skripts lief.
if [ -n "$DOMAIN" ]; then
    bash "$HIER/caddy.sh" || echo "WARNUNG: Caddy-Konfiguration nicht aktualisiert (pi-zero/caddy.sh)." >&2
fi
DIENSTE_VORHER=$(mktemp -d)
cp -a /etc/systemd/system/baukasten-web.service /etc/systemd/system/baukasten-worker.service \
    /etc/systemd/system/baukasten-aktualisieren.service "$DIENSTE_VORHER/" 2>/dev/null || true
bash "$HIER/dienste.sh"
if [ -f "$ZUSTAND/neustart-noetig" ] && [ -f "$ZUSTAND/ausgerollt" ]; then
    # Geänderte Dienst-Einstellungen gleich übernehmen und prüfen. Starten die Dienste damit nicht,
    # gelten wieder die alten Einstellungen, und Updates pausieren (ohne SSH sonst nicht zu beheben).
    echo "==> Dienste mit neuen Einstellungen neu starten"
    rm -f "$ZUSTAND/neustart-noetig"
    systemctl restart baukasten-web baukasten-worker || true
    if ! warten_bis_bereit; then
        echo "FEHLER: Mit den neuen Dienst-Einstellungen antwortet die App nicht, die alten kommen zurück." >&2
        journalctl -u baukasten-web -n 30 --no-pager || true
        wartung_an
        cp -a "$DIENSTE_VORHER"/. /etc/systemd/system/
        systemctl daemon-reload
        systemctl restart baukasten-web baukasten-worker || true
        touch "$ZUSTAND/umstellung-fehlgeschlagen"
        warten_bis_bereit || echo "FEHLER: Auch mit den alten Einstellungen antwortet die App nicht." >&2
        melden "Mit den neuen Dienst-Einstellungen antwortet die App nicht. Die alten sind zurück, Updates pausieren." pi-update-pausiert
        exit 1
    fi
fi
rm -rf "$DIENSTE_VORHER"

# ---- Adressen, unter denen der Pi erreichbar ist (DHCP kann die IP ändern) ----
NAME=$(hostname)
IPS4=$(hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9]+(\.[0-9]+){3}$' | paste -sd, - || true)
# IPv6-Adressen in eckigen Klammern (so steht der Host im Browser: http://[2003:…]/)
IPS6=$(hostname -I 2>/dev/null | tr ' ' '\n' | grep ':' | sed 's/.*/[&]/' | paste -sd, - || true)
IPS="$IPS4${IPS6:+${IPS4:+,}$IPS6}"
NETZ="ALLOWED_HOSTS=${DOMAIN:+$DOMAIN,}localhost,127.0.0.1,$NAME,$NAME.local${IPS:+,$IPS}${EXTRA_HOSTS:+,$EXTRA_HOSTS}"
if [ "$(cat "$ZUSTAND/netz.env" 2>/dev/null)" != "$NETZ" ]; then
    echo "$NETZ" >"$ZUSTAND/netz.env"
    if [ -f "$ZUSTAND/ausgerollt" ]; then
        echo "==> Adresse geändert, Dienste neu starten"
        systemctl restart baukasten-web baukasten-worker
    fi
fi

# ---- Beispiel-Apps auf Wunsch, ohne SSH ----
# Ändert sich der Inhalt von pi-zero/beispiele.stand im ausgerollten Stand, installiert der nächste Lauf
# alle Beispiel-Apps (vorhandene bleiben, wie bei den Befehlen ohne --neu). Stehen in der Datei unter der
# Zahl Befehle (je Zeile einer, nur demo und beispiel_*), laufen nur diese, der Reihe nach. Vorher wird die
# Datenbank nach vor-beispielen.sqlite3 gesichert. Fehler einzelner Apps stoppen nichts; der Stand gilt
# danach als erledigt.
STAND_DATEI="$AKTUELL/pi-zero/beispiele.stand"
if [ -f "$STAND_DATEI" ] && [ -f "$ZUSTAND/ausgerollt" ] \
    && [ "$(cat "$STAND_DATEI")" != "$(cat "$ZUSTAND/beispiele" 2>/dev/null)" ]; then
    echo "==> Beispiel-Apps installieren (pi-zero/beispiele.stand; auf dem Pi Zero dauert das)"
    db_sichern "$ZUSTAND/vor-beispielen.sqlite3"
    mapfile -t BEFEHLE < <(grep -E '^(demo|beispiel_[a-z]+)( |$)' "$STAND_DATEI" || true)
    [ "${#BEFEHLE[@]}" -gt 0 ] || BEFEHLE=(demo beispiel_einwilligung beispiel_einsatzplanung beispiel_berichte
        beispiel_datascience beispiel_werk)
    for befehl in "${BEFEHLE[@]}"; do
        echo "--> $befehl"
        read -ra TEILE <<<"$befehl"
        manage baukasten "${TEILE[@]}" || echo "WARNUNG: $befehl ist fehlgeschlagen." >&2
    done
    cat "$STAND_DATEI" >"$ZUSTAND/beispiele"
    echo "==> Beispiel-Apps fertig"
fi

# ---- 1. Neuen Stand holen und prüfen ----
git -C "$APP" fetch --quiet origin "$BRANCH"
ZIEL=$(git -C "$APP" rev-parse FETCH_HEAD)
KURZ=${ZIEL:0:7}

if [ -z "${ERZWINGEN:-}" ]; then
    [ "$(cat "$ZUSTAND/ausgerollt" 2>/dev/null)" = "$ZIEL" ] && exit 0
    [ "$(cat "$ZUSTAND/uebersprungen" 2>/dev/null)" = "$ZIEL" ] && exit 0
fi

if [ "$TESTS_ABWARTEN" = "ja" ] && [ -z "${ERZWINGEN:-}" ]; then
    ERGEBNIS=$(python3 - "$REPO_SLUG" "$ZIEL" "${GITHUB_TOKEN:-}" <<'EOF'
import json, sys, urllib.request
slug, sha, token = sys.argv[1:4]
req = urllib.request.Request(f"https://api.github.com/repos/{slug}/actions/runs?head_sha={sha}&event=push&per_page=50",
                             headers={"Accept": "application/vnd.github+json", "User-Agent": "baukasten-pi"})
if token:
    req.add_header("Authorization", f"Bearer {token}")
try:
    runs = json.load(urllib.request.urlopen(req, timeout=20))["workflow_runs"]
except Exception as exc:
    print(f"fehler {exc}")
    sys.exit()
tests = [r for r in runs if r["name"] == "Tests"]
if not tests:
    print("ausstehend")
elif tests[0]["status"] != "completed":
    print("ausstehend")
else:
    print(tests[0]["conclusion"])
EOF
)
    case "$ERGEBNIS" in
        success) ;;
        ausstehend) echo "Commit $KURZ: Tests laufen noch auf GitHub, später wieder."; exit 0 ;;
        fehler*) echo "GitHub nicht erreichbar (${ERGEBNIS#fehler }), später wieder."; exit 0 ;;
        *) echo "Commit $KURZ: Tests sind '$ERGEBNIS' – wird übersprungen, die bisherige Version läuft weiter."
           echo "$ZIEL" >"$ZUSTAND/uebersprungen"; exit 0 ;;
    esac
fi

VORHER=$(cat "$ZUSTAND/ausgerollt" 2>/dev/null || true)
ALT=$(readlink -f "$AKTUELL")
NEU="$VERSIONEN/$(date +%Y%m%d-%H%M%S)-$KURZ"
MIGRIERT=

# Geht etwas schief, nachdem die Datenbank migriert oder umgeschaltet wurde: alles zurück.
zurueck() {  # $1: was schiefging
    echo "FEHLER: $1 – $KURZ wird nicht ausgerollt." >&2
    journalctl -u baukasten-web -u baukasten-worker -n 40 --no-pager || true
    echo "$ZIEL" >"$ZUSTAND/uebersprungen"
    VERMERK="$1"
    if [ -z "$VORHER" ]; then exit 1; fi  # erste Installation: keine Version, zu der es zurückginge
    echo "==> Zurück auf ${VORHER:0:7}"
    wartung_an
    verweis_setzen "$ALT"
    if [ -n "$DOMAIN" ]; then bash "$ALT/pi-zero/caddy.sh" || true; fi
    if [ -n "$MIGRIERT" ] && [ -f "$ZUSTAND/vor-update.sqlite3" ]; then
        echo "==> Datenbank-Stand von vor der Migration zurück"
        systemctl stop baukasten-web baukasten-worker || true
        rm -f "$DB-wal" "$DB-shm"
        install -o baukasten -g baukasten -m 600 "$ZUSTAND/vor-update.sqlite3" "$DB"
    fi
    systemctl restart baukasten-web baukasten-worker || true
    if warten_bis_bereit; then
        melden "$KURZ wurde nicht ausgerollt ($VERMERK). Die vorherige Version ${VORHER:0:7} läuft wieder." "pi-update-$ZIEL"
    else
        echo "FEHLER: Auch die vorherige Version antwortet nicht." >&2
        melden "$KURZ wurde nicht ausgerollt ($VERMERK), und auch die vorherige Version ${VORHER:0:7} antwortet nicht." "pi-update-$ZIEL"
    fi
    rm -rf "$NEU"
    exit 1
}

# ---- 2. Neue Version neben der laufenden vorbereiten ----
echo "==> Bereite $KURZ vor${VORHER:+ (läuft: ${VORHER:0:7}, bleibt dabei erreichbar)}"
if ! vorbereiten "$NEU"; then
    echo "FEHLER: $KURZ ließ sich nicht vorbereiten – die bisherige Version läuft unverändert weiter." >&2
    echo "$ZIEL" >"$ZUSTAND/uebersprungen"
    melden "$KURZ ließ sich nicht vorbereiten (Pakete, statische Dateien). Die bisherige Version läuft weiter." "pi-update-$ZIEL"
    rm -rf "$NEU"
    exit 1
fi

# ---- 3. Datenbank migrieren, während die alte Version weiterläuft ----
if ! PLAN=$(manage_in baukasten "$NEU" migrate --plan 2>&1); then
    echo "$PLAN" | tail -20 >&2
    echo "FEHLER: $KURZ startet nicht (migrate --plan) – die bisherige Version läuft unverändert weiter." >&2
    echo "$ZIEL" >"$ZUSTAND/uebersprungen"
    melden "$KURZ startet nicht (migrate --plan). Die bisherige Version läuft weiter." "pi-update-$ZIEL"
    rm -rf "$NEU"
    exit 1
fi
if ! grep -q "No planned migration operations" <<<"$PLAN"; then
    # Diese Operationen passen nicht zur alten Version (sie fände Spalten oder Tabellen nicht mehr).
    UNVERTRAEGLICH=$(grep -E "(Remove field|Delete model|Rename field|Rename model|Raw SQL operation)" <<<"$PLAN" || true)
    if [ -n "$UNVERTRAEGLICH" ]; then
        echo "==> Migration passt nicht zur laufenden Version, Wartungsseite bis zum Umschalten:"
        echo "$UNVERTRAEGLICH"
        wartung_an
    fi
    db_sichern "$ZUSTAND/vor-update.sqlite3"
    echo "==> Datenbank migrieren"
    MIGRIERT=1
    manage_in baukasten "$NEU" migrate --noinput || zurueck "Migration fehlgeschlagen"
fi
manage_in baukasten "$NEU" createcachetable || zurueck "Cache-Tabelle"

# ---- 4. Umschalten ----
echo "==> Umschalten auf $KURZ"
verweis_setzen "$NEU"
if [ -n "$DOMAIN" ]; then
    bash "$NEU/pi-zero/caddy.sh" || echo "WARNUNG: Caddy-Konfiguration nicht aktualisiert (pi-zero/caddy.sh)." >&2
fi
web_wechseln "$ALT" "$NEU" || zurueck "$KURZ ist nicht hochgekommen"
systemctl restart baukasten-worker || echo "WARNUNG: Hintergrunddienst startet nicht neu (journalctl -u baukasten-worker)." >&2

if [ ! -f "$ZUSTAND/eingerichtet" ]; then
    echo "==> Erstes Einrichten: Verwalter-Konto (Beispiel-Apps: $BEISPIELE)"
    ARGS=()
    [ "$BEISPIELE" = "ja" ] || ARGS+=(--ohne-beispiele)
    manage baukasten lokal_einrichten "${ARGS[@]}" \
        || echo "WARNUNG: Einrichten unvollständig – von Hand wiederholen, siehe LIESMICH.md."
    touch "$ZUSTAND/eingerichtet"
fi
echo "$ZIEL" >"$ZUSTAND/ausgerollt"
rm -f "$ZUSTAND/uebersprungen"

# ---- 5. Aufräumen ----
aufraeumen "$ALT"
# Den Git-Klon auf denselben Stand bringen (für Befehle wie /opt/baukasten/app/pi-zero/einrichten.sh),
# sobald die laufende Version nicht mehr aus ihm kommt. (Ist er noch der Startordner von gunicorn, schadet
# das nicht: Code lädt gunicorn über den Verweis „aktuell“.)
if [ "$(readlink -f "$AKTUELL")" != "$APP" ]; then
    git -C "$APP" checkout --quiet --force --detach "$ZIEL" || true
fi
if [ -n "$DOMAIN" ]; then ADRESSE="https://$DOMAIN/"; else ADRESSE="http://$NAME.local/"; fi
echo "==> Fertig: $KURZ läuft unter $ADRESSE"

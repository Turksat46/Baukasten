#!/usr/bin/env bash
# Schreibt die systemd-Dienste des Baukastens (Webserver, Hintergrund, Ausrollen, Sicherung).
# Aufruf von einrichten.sh und bei jedem Lauf von aktualisieren.sh. Startet nichts neu: Hat sich der
# Webserver- oder Hintergrunddienst geändert, merkt es sich das in $ZUSTAND/neustart-noetig, und das
# nächste Update startet die Dienste neu statt die neue Version nur nachzuladen.
#
# Alle Dienste laufen aus /opt/baukasten/aktuell, einem Verweis auf den Ordner der ausgerollten Version
# (/opt/baukasten/versionen/<zeit>-<commit>, siehe aktualisieren.sh).
set -euo pipefail

BASIS=/opt/baukasten
AKTUELL=$BASIS/aktuell
KONF=/etc/baukasten
ZUSTAND=/var/lib/baukasten

# shellcheck source=/dev/null
DOMAIN=$(. "$KONF/pi.env"; echo "${DOMAIN:-}")
if [ -n "$DOMAIN" ]; then
    BIND=127.0.0.1:8000   # Caddy (HTTPS) steht davor
elif [ -f /proc/net/if_inet6 ] && [ "$(cat /proc/sys/net/ipv6/bindv6only 2>/dev/null)" = 0 ]; then
    # [::] nimmt unter Linux IPv6 und IPv4 an (bindv6only=0). Wichtig, wenn Rechner im Heimnetz den Pi
    # nur über IPv6 erreichen. Ohne IPv6 nur IPv4.
    BIND="[::]:80"
else
    BIND=0.0.0.0:80
fi

geaendert=
app_geaendert=
schreiben() {  # $1: Name der Unit, Inhalt auf stdin
    local neu
    neu=$(mktemp)
    cat >"$neu"
    if ! cmp -s "$neu" "/etc/systemd/system/$1"; then
        install -m 644 "$neu" "/etc/systemd/system/$1"
        geaendert=1
        case "$1" in baukasten-web.service|baukasten-worker.service) app_geaendert=1 ;; esac
    fi
    rm -f "$neu"
}

# Webserver: --chdir auf den Verweis (-P: den Startordner nicht zusätzlich in sys.path). Startet gunicorn einen Worker nach (Signal TTIN), lädt dieser den
# Code aus dem Ordner, auf den der Verweis dann zeigt – so wechselt aktualisieren.sh die Version, ohne
# dass der Webserver weg ist. GUNICORN_BEREIT_DIR: Jeder Worker legt dort nach dem Start eine Datei mit
# seiner PID an (gunicorn.conf.py), daran sieht aktualisieren.sh, dass die neue Version bereit ist.
schreiben baukasten-web.service <<EOF
[Unit]
Description=Baukasten (Webserver)
After=network-online.target
Wants=network-online.target

[Service]
User=baukasten
Group=baukasten
WorkingDirectory=$AKTUELL
EnvironmentFile=$KONF/baukasten.env
EnvironmentFile=-$KONF/https.env
EnvironmentFile=-$ZUSTAND/netz.env
Environment=GUNICORN_BEREIT_DIR=/run/baukasten-web
RuntimeDirectory=baukasten-web
# Port 80 ohne root
AmbientCapabilities=CAP_NET_BIND_SERVICE
ExecStart=$AKTUELL/.venv/bin/python -P -m gunicorn config.wsgi:application --config gunicorn.conf.py --chdir $AKTUELL --bind $BIND
ExecReload=/bin/kill -HUP \$MAINPID
Restart=always
RestartSec=10
TimeoutStartSec=5min
NoNewPrivileges=true
ProtectSystem=full
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

schreiben baukasten-worker.service <<EOF
[Unit]
Description=Baukasten (Hintergrunddienst: Automatisierungen, Zeitpläne)
After=baukasten-web.service

[Service]
User=baukasten
Group=baukasten
WorkingDirectory=$AKTUELL
EnvironmentFile=$KONF/baukasten.env
EnvironmentFile=-$KONF/https.env
EnvironmentFile=-$ZUSTAND/netz.env
ExecStart=$AKTUELL/.venv/bin/python manage.py hintergrund --dauerhaft
Restart=always
RestartSec=30
TimeoutStopSec=45
NoNewPrivileges=true
ProtectSystem=full
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

schreiben baukasten-aktualisieren.service <<EOF
[Unit]
Description=Baukasten: neuesten Stand von GitHub ausrollen
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=$AKTUELL/pi-zero/aktualisieren.sh
TimeoutStartSec=2h
EOF

schreiben baukasten-aktualisieren.timer <<EOF
[Unit]
Description=Baukasten: alle drei Minuten auf neue Version prüfen

[Timer]
OnBootSec=3min
OnUnitInactiveSec=3min

[Install]
WantedBy=timers.target
EOF

schreiben baukasten-sichern.service <<EOF
[Unit]
Description=Baukasten: Datenbank sichern

[Service]
Type=oneshot
ExecStart=$AKTUELL/pi-zero/sichern.sh
EOF

schreiben baukasten-sichern.timer <<EOF
[Unit]
Description=Baukasten: tägliche Sicherung

[Timer]
OnCalendar=*-*-* 03:30
Persistent=true

[Install]
WantedBy=timers.target
EOF

if [ -n "$geaendert" ]; then
    systemctl daemon-reload
    echo "Dienste aktualisiert (systemd)."
fi
# Laufende Dienste nutzen die alten Einstellungen weiter, bis sie neu gestartet werden.
if [ -n "$app_geaendert" ] && systemctl is-active --quiet baukasten-web; then
    touch "$ZUSTAND/neustart-noetig"
fi

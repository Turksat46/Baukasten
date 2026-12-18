#!/usr/bin/env bash
# Schreibt die Caddy-Konfiguration für HTTPS (DOMAIN in pi.env) und die Wartungsseite.
# Aufruf von einrichten.sh und bei jedem Update von aktualisieren.sh. Lädt Caddy nur neu,
# wenn sich etwas geändert hat (Caddyfile oder wartung.html).
#
# Wartungsseite (wartung.html): Caddy zeigt sie mit Status 503,
#   - solange /var/lib/baukasten-www/wartung.aktiv existiert (setzt aktualisieren.sh während des Updates),
#   - wenn die App länger als eine Minute nicht antwortet (502/504). Kürzere Pausen, etwa beim Neustart
#     des Webservers, überbrückt Caddy: Er hält die Anfrage fest und versucht es jede Sekunde wieder.
# Fehler 500 der App selbst zeigt die App mit ihrer eigenen Seite (builder/templates/500.html).
#
# Von Hand ein- und ausschalten:
#   sudo touch /var/lib/baukasten-www/wartung.aktiv
#   sudo rm /var/lib/baukasten-www/wartung.aktiv
set -euo pipefail

KONF=/etc/baukasten
HIER=$(cd "$(dirname "$0")" && pwd)
WWW=/var/lib/baukasten-www   # für Caddy lesbar (anders als /var/lib/baukasten)

# shellcheck source=/dev/null
DOMAIN=$(. "$KONF/pi.env"; echo "${DOMAIN:-}")
[ -n "$DOMAIN" ] || exit 0
command -v caddy >/dev/null || { echo "Caddy fehlt: einrichten.sh ausführen." >&2; exit 1; }

install -d -m 755 "$WWW"
geaendert=
if ! cmp -s "$HIER/wartung.html" "$WWW/wartung.html"; then
    install -m 644 "$HIER/wartung.html" "$WWW/wartung.html"
    geaendert=1
fi

neu=$(mktemp)
cat >"$neu" <<CADDY
# Erzeugt von pi-zero/caddy.sh – Änderungen dort machen.
# Caddy holt und erneuert das Zertifikat selbst und leitet http:// auf https:// um.
$DOMAIN {
	encode gzip

	# Während eines Updates (aktualisieren.sh) die Wartungsseite statt halb ausgetauschter App
	@wartung file {
		root $WWW
		try_files wartung.aktiv
	}
	route {
		error @wartung 503
		# Neustart des Webservers: Anfrage festhalten und erneut versuchen statt Fehlerseite
		reverse_proxy 127.0.0.1:8000 {
			lb_try_duration 60s
			lb_try_interval 1s
		}
	}

	# App nicht erreichbar (Neustart, Update) oder Wartung: Wartungsseite mit dem Fehlerstatus
	handle_errors {
		@ausfall expression \`{err.status_code} in [502, 503, 504]\`
		handle @ausfall {
			root * $WWW
			rewrite * /wartung.html
			header Cache-Control "no-store"
			header Retry-After "60"
			file_server
		}
	}
}

# Aufrufe im Heimnetz über den alten Namen ebenfalls auf HTTPS umleiten.
http://$(hostname).local {
	redir https://$DOMAIN{uri} permanent
}
CADDY

if ! cmp -s "$neu" /etc/caddy/Caddyfile; then
    if ! caddy validate --adapter caddyfile --config "$neu" >/dev/null 2>&1; then
        echo "FEHLER: neue Caddy-Konfiguration ungültig, die bisherige bleibt:" >&2
        caddy validate --adapter caddyfile --config "$neu" >&2 || true
        rm -f "$neu"
        exit 1
    fi
    install -m 644 "$neu" /etc/caddy/Caddyfile
    geaendert=1
fi
rm -f "$neu"

if [ -n "$geaendert" ] && systemctl is-active --quiet caddy; then
    systemctl reload caddy
fi

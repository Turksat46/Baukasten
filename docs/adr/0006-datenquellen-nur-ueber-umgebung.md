# 0006: Datenquellen nur über Umgebungsvariablen und nur lesend

Status: angenommen · Datum: 2026-11-17

## Kontext

Apps sollen Daten aus Datenbanken und Databricks anzeigen. Zugangsdaten dürfen nicht im
Designer landen, und eine langsame Quelle darf den Baukasten nicht lahmlegen.

## Entscheidung

Quellen richtet nur der Betrieb ein (`DATASOURCE_<NAME>`); der Designer wählt nur den Namen.
Erlaubt sind Abfragen mit `SELECT`/`WITH`, die eigentliche Sicherheit ist ein Benutzer mit
reinen Leserechten. Gegen Last: gemeinsamer Cache, eine laufende Abfrage wird nicht doppelt
geschickt, höchstens `QUERY_PARALLEL` Abfragen je Quelle im Cluster, kurze Zeitlimits für
Seiten.

## Folgen

- Keine Zugangsdaten im Designer oder in Versionen.
- Neue Quelle = Secret ändern und neu starten; Designer können sie nicht selbst anlegen.

## Nachtrag (Stand 12/2026)

Der Grundsatz gilt weiter, der Weg ist breiter geworden: Neben `DATASOURCE_<NAME>` richtet der
Betrieb Quellen auch unter `/admin/` → **Verbindungen** ein, ohne Neustart und optional auf
einzelne Apps beschränkt. Zugangsdaten stehen dort nie im Klartext, sondern als
`{secret:NAME}` aus `CONNECTION_SECRET_<NAME>`. Designer können Quellen weiterhin nicht selbst
anlegen. MySQL und MariaDB sind seit 12/2026 ohne eigenes Image anbindbar (`mariadb://`,
`mysql://`), das Zeitlimit greift auch auf dem Datenbank-Server.

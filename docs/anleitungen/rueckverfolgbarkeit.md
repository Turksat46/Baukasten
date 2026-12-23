# Rückverfolgbarkeit an das MES anbinden

**Wofür:** Die Werks-App „Rückverfolgbarkeit“ zeigt nach dem Scan den Lebenslauf eines Teils. Mitgeliefert sind
erfundene Daten. Diese Anleitung ersetzt sie durch die Daten eures MES. Der Baukasten liest dort nur.

**Zwei Wege, auch zusammen:**

| | Weg 1: spiegeln (empfohlen) | Weg 2: live abfragen |
|---|---|---|
| Wie | Abfragen füllen die Tabellen der App, z. B. alle 5 Minuten | Skript auf einer eigenen Seite fragt mit dem gescannten Code |
| Seiten der App | bleiben, wie sie sind, samt Urteil und Chargensuche | zusätzliche Seite, kein Urteil |
| MES steht | letzter Stand bleibt sichtbar | keine Auskunft |
| Grenze | höchstens 50.000 Zeilen je Abfrage, darum Zeitraum eingrenzen | höchstens 1.000 Zeilen je Abfrage, 10 Sekunden je Skript |

**Das geht heute nicht:** Der Baustein „Datenbank-Abfrage“ kennt den Code aus der Adresse nicht. Eine gespeicherte
Abfrage mit `:code` zeigt dort einen Fehler. Für „Abfrage mit gescanntem Code“ bleibt Weg 2.

**Was du brauchst**

- die App: `python manage.py beispiel_werk --nur gmd-fehlerteile,gmd-rueckverfolgung`
- Adresse des MES und einen Benutzer, der **nur lesen** darf ([datenquelle.md](datenquelle.md), Weg A)
- jemanden, der weiß, in welchen Tabellen Teile, Messwerte und Chargen stehen

Zum Üben ohne MES gibt es den Treiber `mesdemo` mit erfundenen Daten. Alle Beispiele unten passen zu ihm:

```powershell
pip install ./plugins/maschinendaten
$env:DATASOURCE_MES = "mesdemo://?teile=500&seed=1&stand=2026-12-01"    # Linux: export DATASOURCE_MES="mesdemo://…"
python manage.py runserver
```

## Weg 1: spiegeln

1. **Beispieldaten löschen:** nicht nötig, der erste Abgleich ersetzt sie.
2. **Drei Abfragen anlegen:** App im Designer öffnen → **Datenquellen** → neue Abfrage, Datenquelle `mes`. Bei
   „In Tabelle spiegeln“ die Tabelle wählen, bei „Automatisch abgleichen“ z. B. `5` Minuten.

   Die Spalten müssen so heißen wie die **Kurznamen der Felder**, darum das `AS`.

   *Teile* → Tabelle **Teile**, Schlüsselspalte `dmc`:
   ```sql
   SELECT teil_id AS dmc, sachnummer AS teil, sachnummer, linie, substr(gefertigt_am, 1, 10) AS gefertigt,
          CASE WHEN ergebnis = 'i.O.' THEN 'i. O.' ELSE 'n. i. O.' END AS ergebnis, '' AS standort
   FROM teile WHERE gefertigt_am >= '2026-11-01'
   ```
   *Prozessschritte* → Tabelle **Prozessschritte**, Schlüsselspalte leer:
   ```sql
   SELECT teil_id AS dmc, ROW_NUMBER() OVER (PARTITION BY teil_id ORDER BY zeit) AS nr, schritt, messgroesse AS merkmal,
          wert, einheit, untergrenze AS unten, obergrenze AS oben,
          CASE WHEN ergebnis = 'i.O.' THEN 'i. O.' ELSE 'n. i. O.' END AS ergebnis,
          station, substr(zeit, 1, 10) AS datum, substr(zeit, 12, 5) AS uhrzeit
   FROM prozesse WHERE zeit >= '2026-11-01'
   ```
   *Komponenten* → Tabelle **Komponenten**, Schlüsselspalte leer:
   ```sql
   SELECT c.teil_id AS dmc, c.komponente, c.charge, c.lieferant, t.sachnummer AS teil, t.linie,
          substr(t.gefertigt_am, 1, 10) AS verbaut, '' AS standort
   FROM chargen c JOIN teile t ON t.teil_id = c.teil_id WHERE t.gefertigt_am >= '2026-11-01'
   ```
   *Chargen* → Tabelle **Chargen**, Schlüsselspalte `charge`:
   ```sql
   SELECT charge, MIN(komponente) AS komponente, MIN(lieferant) AS lieferant FROM chargen GROUP BY charge
   ```
   Für das echte MES Tabellen- und Spaltennamen anpassen und statt des festen Datums den Zeitraum rechnen
   (SQL Server: `>= DATEADD(day, -30, GETDATE())`; Datum als Text: `CONVERT(char(10), gefertigt_am, 23)`).
3. **Einmal abgleichen:** An jeder Abfrage **„Speichern und jetzt spiegeln“**. Danach übernimmt der Hintergrunddienst
   (`python manage.py hintergrund --dauerhaft`); ohne ihn bleibt der Stand stehen.
4. **Standort ergänzen**, wenn das MES oder das Lagersystem ihn kennt. Bleibt er leer, zählt die Chargensuche alle
   Teile als „Noch im Werk“, auch ausgelieferte. Dann die beiden Kennzahlen „Noch im Werk“ und „Ausgeliefert“
   von der Seite „Chargensuche“ nehmen.
5. **Hinweise ändern:** Auf der Seite „Quelle“ den gelben Kasten „Beispieldaten“ entfernen.

**Was „in Ordnung“ heißt:** Grün wird ein Teil nur mit dem Ergebnis `i. O.` (auch `i.O.` oder `IO`), mindestens einem
Prozessschritt und ohne offenes Fehlerteil oder Sperrung. Jede andere Schreibweise zählt als nicht in Ordnung.
Schreibt euer MES `OK`, muss das `CASE` im SQL es übersetzen.

## Weg 2: live abfragen

1. **Seite anlegen**, z. B. „Live aus dem MES“, Kurzname `live`. Darauf:
   - Baustein **Scannen**: Tabelle Teile, Feld „Teile-ID (DMC)“, Zielseite `live`, „Zielseite auch öffnen, wenn nichts gefunden wurde“ an,
   - Baustein **Ausgabe** mit dem Namen `werte`.
2. **Skript anlegen:** Designer → **Skripte** → neu, Python, Auslöser „Beim Öffnen einer Seite“, Seite `live`:
   ```python
   code = (params.get("code") or "").strip()
   if not code:
       ui.set("werte", text="Teil scannen.")
   else:
       try:
           zeilen = db.query("mes", """
               SELECT schritt, station, zeit, messgroesse, wert, einheit, ergebnis
               FROM prozesse WHERE teil_id = :code ORDER BY zeit
           """, {"code": code})
       except ScriptError as fehler:
           print(fehler)
           ui.set("werte", text="Das MES antwortet gerade nicht. Das sagt nichts über das Teil.")
       else:
           if zeilen:
               ui.set("werte", rows=zeilen)
           else:
               ui.set("werte", text=f"{code}: im MES keine Messwerte gefunden.")
   ```
   Den Code immer als Parameter (`:code`) übergeben, nie in den SQL-Text einsetzen: Ein gescannter Code ist eine
   Eingabe von außen.
3. **Rechte bedenken:** Das Skript liest mit dem Zugang der Datenquelle. Was es anzeigt, sieht jede Person, die die Seite
   öffnen darf.

## Prüfen, ob es geklappt hat

- `LG261201-00001` scannen: Prozessschritte „Verschraubung“ und „Endprüfung“, drei Komponenten.
- Chargensuche `SR-010004`: viele betroffene Teile; mehrere davon sind nach dem Öffnen rot.
- Einen erfundenen Code scannen: gelber Hinweis „im MES-Spiegel nicht gefunden“, nie grün.
- In „Fehlerteile & Sperrung“ eine Sperrung für `SR-010004` anlegen: Teile mit dieser Charge werden rot.
- Mit echten Daten: drei Teile im MES öffnen und Wert für Wert vergleichen, eines davon n. i. O.

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| Neue Spalten statt gefüllter Felder | Spaltenname im SQL passt nicht zum Kurznamen des Feldes | `AS dmc`, `AS merkmal` …; überzählige Felder im Designer löschen |
| Alle Teile sind rot | Das MES schreibt „OK“ oder „1“ | Ergebnis im SQL mit `CASE` übersetzen |
| „mehr als 50000 Zeilen“ | Zeitraum zu groß | Zeitraum im SQL eingrenzen; ältere Teile über Weg 2 zeigen |
| „nicht vollständig geprüft“ | Freigabe der Tabelle „Sperrungen“ oder „Fehlerteile“ fehlt, oder es gibt keine Prozessschritte | in „Fehlerteile & Sperrung“ die Tabellen für diese App freigeben |
| Daten bleiben alt | Hintergrunddienst läuft nicht | `python manage.py hintergrund --dauerhaft`; letzter Abgleich steht an der Abfrage |
| Abfrage-Baustein meldet einen fehlenden Parameter | `:code` in einer gespeicherten Abfrage | Weg 2 nehmen |
| „Datenquelle … nicht eingerichtet“ | `DATASOURCE_MES` gilt nur im aktuellen Fenster | dort setzen und neu starten, oder unter `/admin/` → Verbindungen anlegen |

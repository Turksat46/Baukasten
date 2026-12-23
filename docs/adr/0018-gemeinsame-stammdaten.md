# 0018: Gemeinsame Stammdaten: Tabellen anderer Apps nur lesen

Status: angenommen · Datum: 2026-12-23

## Kontext

Linien, Anlagen und Stationen braucht fast jede App im Werk. Bisher pflegt jede App ihre eigene
Kopie, und eine Tafel kann keine Kennzahl aus einer anderen App zeigen. Apps sind zugleich die
Grenze für Rechte, Versionen, API und Löschen; diese Grenze soll bleiben.

## Entscheidung

- **Freigabe statt gemeinsamer Tabelle.** Eine Tabelle gehört weiter genau einer App.
  `Entity.shared_apps` nennt die Apps, die sie **nur lesen** dürfen. Freigeben kann, wer die
  Quell-App bearbeiten darf, und nur für Apps, die er selbst bearbeiten darf. Entziehen wirkt sofort.
- **Adresse `app:tabelle`** überall, wo sonst der Kurzname steht: Bausteine, Verweisfelder,
  `app.table(…)`, Versionen, Textform, KI-Format. `kern/freigaben.py` löst sie auf und markiert das
  Ergebnis (`entity.fremd_in`). An einer markierten Tabelle sind Anlegen, Bearbeiten, Löschen und API
  aus, `policy.darf` erlaubt nur `LESEN`, `save()` verweigert. Ein Baustein, der von fremden
  Tabellen nichts weiß, zeigt sie deshalb nur an.
- **Leserecht in einer Funktion:** `policy.darf_lesen_in(user, app, entity)`. Lesen darf, wer die
  nutzende App regulär benutzt; Zugang zur Quell-App ist nicht nötig. Die Lesegruppen der
  Quelltabelle gelten weiter. Gäste öffentlicher Seiten sehen fremde Tabellen nie, auch nicht über
  ein Python-Skript. Sonst gäbe eine App die Daten einer anderen ins offene Netz.
- **Namen hinter Verweisen** kommen nur, wenn auch die Zieltabelle freigegeben und lesbar ist,
  sonst steht dort „#id“. Eine Freigabe gilt für eine Tabelle, nicht für alles, worauf sie zeigt.
- **Checklisten** holen Prüfpunkte nur aus Tabellen der eigenen App: Die Punkte sind Teil des
  Formulars und erscheinen ohne Prüfung der Leserechte. Designer, KI und Import lehnen fremde Tabellen
  dort ab; steht doch eine am Feld, liefert `kern/checkliste.py` nichts.
- **REST, MCP je App und CSV-Export** liefern fremde Tabellen nicht: Ein API-Schlüssel der einen App
  soll kein Schlüssel für die andere sein.
- **Freigaben stehen nie in einer Datei.** Export, Version, Kopie und KI-Definition enthalten nur
  die Adresse. Fehlt beim Einspielen die Freigabe, bleibt der Verweis offen
  (`Field.reference_offen` merkt sich die Adresse), es gibt eine Warnung, und mit der Freigabe wird
  daraus wieder ein echter Verweis. Dasselbe gilt, wenn die Quell-App gelöscht wird.

Verworfen: eine besondere „Stammdaten-App“ (zweite Mechanik neben Apps, und wer sie pflegt, ist je
Werk verschieden); Kopien mit Abgleich (veralten, Konflikte); Schreiben über die Grenze (Rechte,
Skripte und Protokoll der Quell-App wären von außen auslösbar).

## Folgen

- Wer eine Tabelle freigibt, gibt sie allen Nutzern der anderen App zu lesen, auch später
  dazukommenden. Der Designer sagt das neben den Häkchen; „Lesen dürfen“ grenzt weiter ein.
- Ein Verweisfeld auf eine nicht (mehr) freigegebene Tabelle ist gesperrt und nie Pflicht: Der Wert
  bleibt, sonst ließe sich nach dem Entzug kein Eintrag mehr speichern.
- Python-Skripte laufen wie bisher mit den Rechten der Bearbeiter: Für sie zählt die Freigabe, nicht
  die Lesegruppen der Quelltabelle.
- Rückweg: Eine ältere Version kennt `app:tabelle` nicht; Bausteine darauf melden dort „keine
  Tabelle ausgewählt“, Verweisfelder zeigen den Namen ohne Prüfung der Freigabe. Eine App, der eine
  Tabelle freigegeben ist oder deren Tabelle freigegeben ist, kann sie nicht löschen (Fremdschlüssel,
  siehe [RELEASES.md](../RELEASES.md#9-rückweg-rollback)).
- Neue Bausteine: zum Schreiben `entity.adresse` an `TableOps` geben, nie `entity.slug` (träfe eine
  gleichnamige eigene Tabelle). Bausteine, die nur schreiben, setzen `"own": True` an der Einstellung.

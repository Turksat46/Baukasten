# Am Baukasten mitarbeiten

Kurzanleitung für alle, die den Baukasten weiterentwickeln oder betreuen. Wie das System
aufgebaut ist, steht in [docs/TECHNISCHE_DOKUMENTATION.md](docs/TECHNISCHE_DOKUMENTATION.md),
warum es so gebaut ist, in den [Architekturentscheidungen](docs/adr/README.md), der Betrieb in
[docs/BETRIEB.md](docs/BETRIEB.md).

## Einrichten

```powershell
python -m venv .venv
.venv\Scripts\activate                     # Linux/macOS: source .venv/bin/activate
pip install -r requirements.in -r requirements-automation.in
pip install "ruff==0.17.6" "packaging>=24" "pyyaml>=6"   # Werkzeuge, dieselben Versionen wie in der CI
$env:DEBUG=1                               # Linux/macOS: export DEBUG=1
python manage.py migrate
python manage.py demo
python manage.py runserver
```

## Vor jedem Pull Request

```powershell
ruff check .                               # Codeprüfung (Regeln in pyproject.toml)
bandit -q -c pyproject.toml -r builder config extensions clients --severity-level medium   # Sicherheit
python manage.py test builder --parallel   # alle Tests, ein Prozess je Kern (pip install tblib)
python manage.py makemigrations --check --dry-run
python tools/architektur_pruefen.py         # Modulkarte vollständig, Importe nur nach unten
```

Die CI ([.github/workflows/tests.yml](.github/workflows/tests.yml)) prüft dasselbe, zusätzlich
mit PostgreSQL, mit Python 3.11 und ob das Docker-Image baut und startet. Außerdem: bekannte
Schwachstellen (pip-audit), Testabdeckung (Untergrenze in `.coverage-grenze`; nur anheben, nie
senken), Stückliste und Schwachstellen-Scan des Images (Trivy) und CodeQL
([codeql.yml](.github/workflows/codeql.yml)). Eine bandit-Meldung, die geprüft und harmlos ist,
bekommt am Zeilenende `# Begründung  # nosec Bxxx`.

- **Schritt-für-Schritt-Anleitungen** für Plugin, Baustein, Feldtyp, Datenquelle, Werks-App,
  Migration und Release: [docs/anleitungen/](docs/anleitungen/README.md).
- **Wohin mit neuem Code:** [docs/MODULKARTE.md](docs/MODULKARTE.md). Neues Modul = eine Zeile dort;
  importiert wird über die neuen Pfade (`builder.bausteine.blocks`, nicht `builder.blocks`).
- **Tests** liegen in [builder/tests/](builder/tests/), eine Datei je Bereich (Laufzeit, Designer,
  API, Skripte, …). Gemeinsame Testdaten: `Base` in [builder/tests/base.py](builder/tests/base.py).
  Neue Testklassen erben von `Base` oder `TestCase` aus `base.py`, nicht von `django.test.TestCase`:
  Der leert vor jedem Test den Cache, sonst hängen Ergebnisse unter `--parallel` von der Reihenfolge ab.
  Einzelne Bereiche: `python manage.py test builder.tests.test_designer`.
- **Formatierung:** `ruff format` ist bewusst nicht eingeschaltet, damit die Historie
  (`git blame`) lesbar bleibt. Neuer Code orientiert sich am umgebenden Stil, Zeilen bis 120 Zeichen.
- **Updates ohne Bruch:** Beim Ausrollen laufen alte und neue Pods kurz nebeneinander. Die Regeln
  dafür stehen in der technischen Dokumentation unter „Rückwärtskompatibilität bei Updates“.
- **Texte** sind auf Deutsch, Englisch ist Übersetzung:
  `python manage.py uebersetzungen ergaenzen`, Übersetzungen eintragen, dann `… kompilieren`.
- **CHANGELOG.md** bekommt zu jeder sichtbaren Änderung einen Eintrag unter „Unveröffentlicht“.
  Daraus entstehen die Release Notes in der App (`python -m builder.release_notes pruefen <version>`).
- **Größere Entscheidungen** als neue Datei in [docs/adr/](docs/adr/README.md) festhalten.

## Abhängigkeiten

| Datei | Inhalt | Wer ändert sie |
|---|---|---|
| `requirements.in` | Bibliotheken des Baukastens mit Versionsgrenzen | Entwickler |
| `requirements-automation.in` | zusätzliche Bibliotheken für Automatisierungen | Betrieb, Entwickler |
| `requirements-plugins.in` | Plugins für das Image (eigene Pakete mit Entry Point, siehe ADR 0013) | Betrieb, Entwickler |
| `requirements.txt` | **Lockdatei**: genaue Versionen mit Prüfsummen, daraus baut das Image | wird erzeugt, nie von Hand |

Nach jeder Änderung an einer `.in`-Datei die Lockdatei neu erzeugen. Der Befehl läuft im selben
Python wie das Image (Linux, 3.13) und braucht nur Docker:

```powershell
docker run --rm -v "${PWD}:/src" -w /src python:3.13-slim sh -c "pip install -q pip-tools && pip-compile -q --generate-hashes --strip-extras --allow-unsafe --no-emit-index-url --output-file=requirements.txt requirements.in requirements-automation.in requirements-plugins.in"
```

Ohne `--upgrade` bleiben alle übrigen Versionen, wie sie sind. Alles neu auflösen:
`--upgrade` anhängen; ein einzelnes Paket: `--upgrade-package django`.

`python tools/lockdatei_pruefen.py` meldet, wenn Lockdatei und `.in`-Dateien nicht zusammenpassen
(läuft auch in der CI). Dependabot hält die Lockdatei wöchentlich aktuell
([.github/dependabot.yml](.github/dependabot.yml)); neue Django-Hauptversionen plant ihr von Hand.

## Commits und Pull Requests

Neu dabei? Erst [docs/EINARBEITUNG.md](docs/EINARBEITUNG.md) lesen.

- Ein Thema je Pull Request, Branch von `main` (`feat/…`, `fix/…`, `chore/…`).
- Pull Requests brauchen grüne CI und die Freigabe einer anderen Person als des Autors
  (`.github/CODEOWNERS`; im Branch-Schutz von `main` „Require review from Code Owners“
  einschalten). Die Prüfliste steht in der Vorlage für Pull Requests.
- Zu Codeänderungen gehört ein CHANGELOG-Eintrag; die CI prüft das. Ausnahme mit dem Label
  `keine-doku` (Refaktorierung, nur Tests, Dependabot).
- Die Doku muss zum Code passen: `python manage.py doku pruefen` (läuft auch als Test).
  Abschnitte zwischen `<!-- auto:… -->` erzeugt `python manage.py doku aktualisieren`.
- Ein Release entsteht über den Tag `v<version>`; siehe [.github/workflows/release.yml](.github/workflows/release.yml).

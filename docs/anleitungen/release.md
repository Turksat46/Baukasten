# Eine neue Version veröffentlichen und ausrollen

**Wofür:** Was auf `main` liegt, kommt zu den Nutzern. Das ist die Kurzfassung zum Abhaken;
Rollen, Wochenrhythmus, Go/No-Go und Sperrzeiten stehen in [RELEASES.md](../RELEASES.md), die
Technik und der Notfall in [BETRIEB.md](../BETRIEB.md#3-neue-version-einspielen).

**Was du brauchst:** Schreibrecht auf das Repository (für den Tag), Zugang zum Cluster
(`kubectl` für den Namespace `baukasten`), eine zweite Person für Review und Go/No-Go.

Im Beispiel: von **1.0.0** auf **1.1.0**. Neue Funktionen → zweite Zahl hoch; nur Fehler behoben
→ dritte Zahl; etwas bricht für Apps, API oder Betrieb → erste Zahl.

## Teil 1: Version vorbereiten (Release-PR)

1. Neuen Branch von `main`: `git switch main; git pull; git switch -c release-pr/1.1.0`
2. **`CHANGELOG.md`:** Aus `## Unveröffentlicht` wird `## 1.1.0 – 2026-12-16`. Darunter müssen
   stehen: `**Kurz gesagt:** …` (ein Satz, wird der Titel), `### Für Nutzer`, dann die technischen
   Abschnitte.
3. **`config/settings.py`:** `BAUKASTEN_VERSION = "1.1.0"`.
4. **Image-Tags in genau drei Dateien:** `k8s/app.yaml`, `k8s/worker.yaml`, `k8s/migrate-job.yaml`
   (`ghcr.io/turksat46/baukasten:1.1.0`). Die Dateien in `k8s/lokal/` und `k8s/gitops-lokal/`
   nutzen den Tag `lokal` und bleiben, wie sie sind.
5. **Prüfen:**
   ```powershell
   python manage.py release_notes pruefen        # „CHANGELOG und Version passen zusammen.“
   python manage.py test builder --parallel
   ```
6. Pull Request „Release 1.1.0“, Review, mergen.

## Teil 2: Tag setzen, Image entsteht von selbst

7. Auf dem Merge-Stand den Tag setzen:
   ```powershell
   git switch main; git pull
   git tag -a v1.1.0 -m "Baukasten 1.1.0"
   git push origin v1.1.0
   ```
8. Auf GitHub unter **Actions → Release** zusehen. Der Workflow prüft Tag, Version, CHANGELOG und
   die drei Image-Tags, baut das Image `ghcr.io/turksat46/baukasten:1.1.0` und legt das
   GitHub-Release an. Den **Digest** (`sha256:…`) aus dem Release ins Deploy-Protokoll übernehmen.

## Teil 3: Ausrollen (erst Test, dann Produktion)

9. **Ankündigen:** `/admin/` → Systemmeldungen, Art „Information“ mit Zeitfenster.
10. **Nur Produktion: Sicherung** der Datenbank direkt vorher ([BETRIEB.md, 4.1](../BETRIEB.md#41-sichern)).
11. **Erst migrieren, dann ausrollen:**
    ```powershell
    kubectl -n baukasten delete job baukasten-migrate --ignore-not-found
    kubectl -n baukasten apply -f k8s/migrate-job.yaml
    kubectl -n baukasten wait --for=condition=complete job/baukasten-migrate --timeout=300s
    kubectl -n baukasten set image deploy/baukasten web=ghcr.io/turksat46/baukasten:1.1.0
    kubectl -n baukasten set image deploy/baukasten-worker worker=ghcr.io/turksat46/baukasten:1.1.0
    kubectl -n baukasten rollout status deploy/baukasten
    kubectl -n baukasten rollout status deploy/baukasten-worker
    ```
    Lokal zum Üben erledigt das alles `k8s\lokal\deploy.ps1 -OhneBeispiele`.
12. **Smoke-Test** nach [RELEASES.md, 14.1](../RELEASES.md#141-smoke-test) (etwa 15 Minuten).
13. 30 Minuten beobachten: Alarme, Fehler 500 ([BETRIEB.md, 5](../BETRIEB.md#5-überwachung-und-alarme)).

## Prüfen, ob es geklappt hat

- `/metrics` zeigt `baukasten_info{version="1.1.0"}` und `baukasten_worker_up 1`.
- Unter „Über den Baukasten“ (`/ueber/`) steht „Was ist neu“ für 1.1.0 (entsteht beim Migrieren von selbst).

## Zurück, wenn etwas schiefgeht

```powershell
kubectl -n baukasten rollout undo deploy/baukasten
kubectl -n baukasten rollout undo deploy/baukasten-worker
```
Hat die Migration Daten verändert, braucht es die Sicherung aus Schritt 10
([BETRIEB.md, 4.2](../BETRIEB.md#42-zurückspielen-überschreibt-die-datenbank)). Ablauf und
Entscheidung: [RELEASES.md, 9](../RELEASES.md#9-rückweg-rollback).

## Typische Fehler

| Was du siehst | Ursache | Lösung |
|---|---|---|
| Workflow „Release“ rot: „Tag … passt nicht zu BAUKASTEN_VERSION“ | Tag gesetzt, bevor der Release-PR gemergt war, oder Tippfehler | Tag löschen (`git push origin :refs/tags/v1.1.0`, lokal `git tag -d v1.1.0`), Stand korrigieren, neu taggen |
| Workflow rot: „Image-Tags in k8s/*.yaml … passen nicht“ | eine der drei Dateien vergessen | Schritt 4 |
| `release_notes pruefen`: „Es fehlt die Zeile **Kurz gesagt** …“ | die Zeile unter der Versionsüberschrift fehlt | `**Kurz gesagt:** ein Satz` ergänzen; Format aus älteren Versionen in `CHANGELOG.md` abschauen |
| Migrations-Job läuft nicht durch | Job vom letzten Mal existiert noch, oder Migration scheitert | `delete job` (Schritt 11, erste Zeile); Log: `kubectl -n baukasten logs job/baukasten-migrate` |
| Pods starten nicht (`ImagePullBackOff`) | Image privat, Cluster hat keinen Zugang | `imagePullSecret` einrichten ([BETRIEB.md, 6.2](../BETRIEB.md#62-pods-starten-nicht-crashloopbackoff-pending)) |

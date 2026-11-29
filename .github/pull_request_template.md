## Was und warum

<!-- Ein, zwei Sätze. Bei Fehlern: wie man sie nachstellt. -->

## Prüfliste

- [ ] Test für die Änderung (oder Begründung, warum keiner nötig ist)
- [ ] `CHANGELOG.md` unter „Unveröffentlicht“ ergänzt (sichtbare Änderung) – sonst Label `keine-doku`
- [ ] Handbuch DE **und** EN angepasst, `python manage.py doku pruefen` grün
- [ ] Neue Texte übersetzt (`python manage.py uebersetzungen ergaenzen`, dann `kompilieren`)
- [ ] Rückwärtskompatibel beim Ausrollen (alte und neue Pods gleichzeitig), Migrationen ohne Datenverlust
- [ ] Größere Entscheidung als ADR in `docs/adr/` festgehalten
